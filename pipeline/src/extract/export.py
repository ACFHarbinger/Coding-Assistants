"""GIF/MP4 range export engine (job ``extract`` with ``action: "export"``).

Behaviour port of Image-Toolkit's GIF and video workers (never pasted):

* ffmpeg ``-progress pipe:1`` drives ``emit(progress, status)`` from
  ``out_time`` versus the kept duration (after cuts and speed);
* SIGTERM/SIGINT (desk cancel) terminates the ffmpeg child, deletes the
  partial output and the palette, and raises ``job._Cancelled``;
* ``fps`` is clamped to 1..60 and ``speed`` to 0.25..4 (a note is added to
  ``warning``), ``colors`` (GIF palette) to 2..256;
* ``cuts_ms`` are Image-Toolkit's CUT-OUT ranges (absolute source ms). The
  export keeps the rest of ``[start_ms, end_ms]`` and concatenates the kept
  pieces (``select`` + ``setpts=N/FRAME_RATE/TB``; audio ``aselect``);
* filter order is cuts -> speed (``setpts=PTS/speed``) -> ``fps`` -> scale/fit,
  so a fast clip still samples real source frames;
* MP4 is muted unless ``audio`` is true (owner default: muted); GIF never has
  audio; audio speed uses chained ``atempo``;
* the GIF is capped to 720 px wide when no explicit size preset is chosen
  (Native/Player), keeping the target aspect (also for Vertical).

Writes ``<name>.part.<ext>`` and renames on success, so a cancelled or failed
export never leaves a half file under the final name.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import subprocess
import tempfile
import threading
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from . import desk
from .desk import DeskExtractError, _check_out_dir, _check_source, data_root, scale_filter_for
from .ffmpeg_decode import _require_bin, probe_video

Emit = Callable[[float, str], None]

FPS_MIN, FPS_MAX = 1, 60
SPEED_MIN, SPEED_MAX = 0.25, 4.0
COLORS_MIN, COLORS_MAX = 2, 256


def keep_regions(
    cuts_ms: Sequence[Sequence[int]] | None, start_ms: int, end_ms: int
) -> list[tuple[float, float]]:
    """Kept ``(start_s, end_s)`` regions RELATIVE to ``start_ms`` (cuts removed).

    Mirrors Image-Toolkit ``get_keep_regions``: cuts are clipped to the range,
    merged, and the complement is returned. No cuts -> the whole range.
    """
    t0, t1 = start_ms / 1000.0, end_ms / 1000.0
    cuts = sorted(
        (max(t0, float(c[0]) / 1000.0), min(t1, float(c[1]) / 1000.0))
        for c in (cuts_ms or [])
    )
    merged: list[list[float]] = []
    for a, b in cuts:
        if a >= b:
            continue
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    keep: list[tuple[float, float]] = []
    cur = t0
    for a, b in merged:
        if a > cur:
            keep.append((cur - t0, a - t0))
        cur = max(cur, b)
    if cur < t1:
        keep.append((cur - t0, t1 - t0))
    return keep


def _atempo_chain(speed: float) -> list[str]:
    parts: list[str] = []
    s = speed
    while s > 2.0:
        parts.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5")
        s /= 0.5
    parts.append(f"atempo={s:.6g}")
    return parts


def _gif_capped_scale(size: str, vertical: bool, fit: str, src: tuple[int, int]) -> str:
    """GIF with Native/Player size: cap width at 720 keeping the target aspect."""
    w, h = (src[1], src[0]) if vertical else src
    cap = desk.GIF_DEFAULT_MAX_WIDTH
    if w <= cap:
        return scale_filter_for(size, vertical, fit, src) or ""
    h2 = max(2, round(h * cap / w / 2) * 2)
    # fit needs a box; reuse the box filter so pad/crop/stretch all apply.
    return desk._fit_filter(cap, h2, fit)


def _has_audio(src: Path) -> bool:
    out = subprocess.run(
        [_require_bin("ffprobe"), "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=codec_type", "-of", "csv=p=0", str(src)],
        capture_output=True, text=True, check=False,
    ).stdout
    return "audio" in out


def _tail(path: str, n: int = 12) -> str:
    try:
        return "\n".join(Path(path).read_text(errors="replace").splitlines()[-n:])
    except OSError:
        return ""


def _run_ffmpeg(
    cmd: list[str],
    duration_s: float,
    base: float,
    span: float,
    emit: Emit,
    label: str,
    cancel: threading.Event,
) -> None:
    """Run one ffmpeg pass; map ``out_time_us`` to ``base .. base+span`` progress."""
    from .job import _Cancelled  # lazy: job imports this module

    errf = tempfile.NamedTemporaryFile(prefix="rp_exp_", suffix=".log", delete=False)
    errf.close()
    proc: subprocess.Popen | None = None
    try:
        proc = subprocess.Popen(
            [*cmd[:1], "-progress", "pipe:1", "-nostats", "-loglevel", "error", *cmd[1:]],
            stdout=subprocess.PIPE,
            stderr=open(errf.name, "wb"),
            text=True,
        )
        assert proc.stdout is not None
        last = -1.0
        for line in proc.stdout:
            if cancel.is_set():
                raise _Cancelled()
            if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
                raw = line.split("=", 1)[1].strip()
                try:
                    secs = int(raw) / 1_000_000.0
                except ValueError:
                    continue
                if secs < 0 or duration_s <= 0:
                    continue
                frac = min(0.99, secs / duration_s)
                p = base + span * frac
                if p - last >= 0.005:
                    last = p
                    emit(round(p, 4), f"{label} {int(frac * 100)}%")
        rc = proc.wait()
        if rc != 0:
            raise DeskExtractError(f"ffmpeg {label} failed ({rc}): {_tail(errf.name)}")
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if proc is not None and proc.stdout is not None:
            proc.stdout.close()
        with contextlib.suppress(OSError):
            os.remove(errf.name)


def run_export(
    params: Mapping[str, Any],
    emit: Emit | None = None,
    *,
    install_signal_handlers: bool = True,
) -> dict[str, Any]:
    """Run one export. ``params``::

        source, start_ms, end_ms (or range:{start_ms,end_ms}), format "gif"|"mp4",
        fps=24 (clamped 1..60), size="native", vertical=False, fit="pad",
        out_dir=None, colors=256 (GIF, 2..256), audio=False (mp4 only),
        speed=1.0 (0.25..4), cuts_ms=None ([[start,end],...] removed ranges)

    Returns ``{ok, written, output_path, size_bytes, width, height, warning,
    format, start_ms, end_ms, fps, speed, colors, size, vertical, fit, muted,
    width_cap, kept_ms, cuts_ms}``. Raises :class:`DeskExtractError` on bad input
    and ``job._Cancelled`` on SIGTERM/SIGINT (partial files removed).
    """
    from . import job as _job

    emit = emit or (lambda _p, _s: None)
    src = _check_source(Path(str(params.get("source") or "")))
    if src.is_dir():
        raise DeskExtractError("export needs a video file, not a folder")
    rng = params.get("range")
    start_ms = int(params.get("start_ms", (rng or {}).get("start_ms", 0)))
    end_ms = int(params.get("end_ms", (rng or {}).get("end_ms", 0)))
    fmt = str(params.get("format") or "mp4")
    if fmt not in desk.EXPORT_FORMATS:
        raise DeskExtractError(f"format must be one of {desk.EXPORT_FORMATS}")
    if start_ms < 0 or end_ms <= start_ms:
        raise DeskExtractError("range needs 0 <= start_ms < end_ms")
    notes: list[str] = []
    fps = int(params.get("fps", 24))
    if not FPS_MIN <= fps <= FPS_MAX:
        fps = max(FPS_MIN, min(FPS_MAX, fps))
        notes.append(f"fps clamped to {fps} (allowed {FPS_MIN}..{FPS_MAX})")
    speed = float(params.get("speed") or 1.0)
    if not SPEED_MIN <= speed <= SPEED_MAX:
        speed = max(SPEED_MIN, min(SPEED_MAX, speed))
        notes.append(f"speed clamped to {speed:g} (allowed {SPEED_MIN:g}..{SPEED_MAX:g})")
    colors = int(params.get("colors") or 256)
    colors = max(COLORS_MIN, min(COLORS_MAX, colors))
    audio = bool(params.get("audio", False)) and fmt == "mp4"
    size = str(params.get("size") or "native")
    vertical = bool(params.get("vertical", False))
    fit = str(params.get("fit") or "pad")
    cuts_raw = params.get("cuts_ms") or []
    cuts = [[int(c[0]), int(c[1])] for c in cuts_raw]

    vp = probe_video(src, sample_frames=0)
    if vp.duration and vp.duration > 0:
        end_ms = min(end_ms, int(vp.duration * 1000))
        if end_ms <= start_ms:
            raise DeskExtractError("range is outside the video duration")
    keeps = keep_regions(cuts, start_ms, end_ms)
    if not keeps:
        raise DeskExtractError("cuts remove the whole range")
    kept_s = sum(b - a for a, b in keeps)
    out_duration = kept_s / speed

    src_dims = (vp.width, vp.height)
    scale = scale_filter_for(size, vertical, fit, src_dims)
    width_cap: int | None = None
    if fmt == "gif" and desk.SIZE_PRESETS[size] is None:
        width_cap = desk.GIF_DEFAULT_MAX_WIDTH
        if scale is None:
            scale = f"scale='min({width_cap},iw)':-2:flags=lanczos"
        else:  # vertical Native/Player: cap the swapped box too
            scale = _gif_capped_scale(size, vertical, fit, src_dims)

    out = (
        _check_out_dir(Path(str(params["out_dir"])), source=src)
        if params.get("out_dir")
        else data_root() / "extract" / "exports"
    )
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{src.stem}_{start_ms}ms_{end_ms}ms"
    if cuts:
        stem += "_cuts" + hashlib.sha1(repr(sorted(cuts)).encode()).hexdigest()[:6]
    if speed != 1.0:
        stem += f"_x{speed:g}"
    final = out / f"{stem}.{fmt}"
    part = out / f"{stem}.part.{fmt}"
    palette = out / f"{stem}.palette.png"

    cancel = params.get("_cancel_event")
    if not isinstance(cancel, threading.Event):
        cancel = threading.Event()
    installed = _job._install_cancel_handlers(cancel) if install_signal_handlers else []

    chain: list[str] = []
    if cuts:
        expr = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in keeps)
        chain += [f"select='{expr}'", "setpts=N/FRAME_RATE/TB"]
    if speed != 1.0:
        chain.append(f"setpts=PTS/{speed:.6g}")
    chain.append(f"fps={fps}")
    if scale:
        chain.append(scale)
    vf = ",".join(chain)
    ff = _require_bin("ffmpeg")
    seek = ["-ss", f"{start_ms / 1000:.3f}", "-t", f"{(end_ms - start_ms) / 1000:.3f}", "-i", str(src)]
    base = [ff, "-hide_banner", "-y"]
    try:
        emit(0.01, "starting export")
        if fmt == "mp4":
            cmd = [*base, *seek, "-map", "0:v:0", "-vf", vf]
            if audio and _has_audio(src):
                # aselect does not drop samples reliably (ffmpeg gap-fills the
                # timestamps), so cuts use atrim + concat on the audio graph.
                n = len(keeps)
                if cuts:
                    split = "".join(f"[s{i}]" for i in range(n))
                    g = f"[0:a:0]asplit={n}{split};"
                    g += "".join(
                        f"[s{i}]atrim=start={a:.3f}:end={b:.3f},asetpts=PTS-STARTPTS[t{i}];"
                        for i, (a, b) in enumerate(keeps)
                    )
                    g += "".join(f"[t{i}]" for i in range(n)) + f"concat=n={n}:v=0:a=1"
                else:
                    g = "[0:a:0]anull"
                if speed != 1.0:
                    g += "," + ",".join(_atempo_chain(speed))
                cmd += ["-filter_complex", g + "[ao]", "-map", "[ao]", "-c:a", "aac", "-b:a", "128k"]
            else:
                cmd += ["-an"]
            cmd += [
                "-sn", "-dn", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart", "-f", "mp4", str(part),
            ]
            _run_ffmpeg(cmd, out_duration, 0.02, 0.96, emit, "encoding mp4", cancel)
        else:
            p1 = [*base, *seek, "-map", "0:v:0", "-an", "-sn", "-dn",
                  "-vf", f"{vf},palettegen=max_colors={colors}:reserve_transparent=0:stats_mode=diff",
                  "-frames:v", "1", str(palette)]
            _run_ffmpeg(p1, out_duration, 0.02, 0.45, emit, "palette", cancel)
            p2 = [*base, *seek, "-i", str(palette), "-an", "-sn", "-dn",
                  "-lavfi", f"{vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4",
                  "-f", "gif", str(part)]
            _run_ffmpeg(p2, out_duration, 0.47, 0.51, emit, "encoding gif", cancel)
        if not part.is_file() or part.stat().st_size == 0:
            raise DeskExtractError(f"ffmpeg produced no {fmt} for {src}")
        os.replace(part, final)
    except BaseException:
        with contextlib.suppress(OSError):
            part.unlink()
        raise
    finally:
        with contextlib.suppress(OSError):
            palette.unlink()
        _job._restore_handlers(installed)

    size_bytes = final.stat().st_size
    ow, oh = vp.width, vp.height
    try:
        op = probe_video(final, sample_frames=0)
        ow, oh = op.width, op.height
    except Exception:  # noqa: BLE001 - dims are informational
        pass
    if size_bytes > desk.EXPORT_WARN_BYTES:
        notes.append(
            f"{fmt.upper()} output is {size_bytes / (1024 * 1024):.0f} MB (over "
            f"{desk.EXPORT_WARN_BYTES // (1024 * 1024)} MB): shorten the range, lower the FPS or "
            f"pick a smaller size{' (MP4 is far smaller than GIF)' if fmt == 'gif' else ''}."
        )
    emit(1.0, f"done: {final.name}")
    return {
        "ok": True,
        "written": True,
        "output_path": str(final),
        "size_bytes": size_bytes,
        "width": ow,
        "height": oh,
        "warning": " ".join(notes) if notes else None,
        "format": fmt,
        "start_ms": start_ms,
        "end_ms": end_ms,
        "fps": fps,
        "speed": speed,
        "colors": colors,
        "size": size,
        "vertical": vertical,
        "fit": fit,
        "muted": not (audio and _has_audio(src)),
        "width_cap": width_cap,
        "kept_ms": int(kept_s * 1000),
        "cuts_ms": cuts,
    }
