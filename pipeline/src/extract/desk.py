"""Desk extractor backend (Round 10 issue #198, contract: docs/planning/extract-stitch-desk-contract.md).

Extends extractor v0 with the Image-Toolkit Extractor v1 controls, ported as
behaviour (never pasted): Frame Interval (1-1000), Smart Extract (FFmpeg
``mpdecimate`` de-duplicate, with an LGPL ``decimate`` fallback when the local
ffmpeg build lacks the GPL filter; or ``scene`` change thresholds
0.1/0.2/0.4/0.6), output sizes Native/Player/480p/720p/1080p/1440p/4K plus a
Vertical Output swap, an in-player range, ``probe``, ``snapshot``
(``{stem}_snap_{timestamp_ms}ms.png``) and muted GIF/MP4 ``export_range``
(``{stem}_{start}ms_{end}ms.{gif,mp4}``, GIF FPS option).

v0 (SBD + hold dedup) stays the default extraction path and is untouched.
Everything here is CPU-only ffmpeg/ffprobe subprocess work on read-only
sources; outputs land under ``$ROGUE_PLAY_DATA`` (default ``~/RoguePlay-Data``)
or a caller-picked folder — never ``~/Downloads/Data``,
``Rogue-Play-Datasets/Outfits`` or ``game/``. Stdlib only; no new dependency.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .ffmpeg_decode import (
    _SHOWINFO_PTS_RE,
    _require_bin,
    _select_expr,
    _run_capture_stderr,
    build_color_filter,
    ffmpeg_has_filter,
    probe_video,
)
from .image_ops import decode_png_analysis
from .runner import SCHEMA_EXTRACTOR, _build_catalog_row, _default_parent_video_id

DATA_ROOT_ENV = "ROGUE_PLAY_DATA"
DEFAULT_DATA_ROOT = "~/RoguePlay-Data"

EXTRACT_MODES = frozenset({"v0", "interval", "scene", "mpdecimate"})
INTERVAL_MIN, INTERVAL_MAX = 1, 1000
SCENE_THRESHOLDS = (0.1, 0.2, 0.4, 0.6)
# Image-Toolkit Extractor resolution presets (behaviour port): Native and
# Player both mean "no rescale" (the player fits the frame); the p-presets are
# exact output boxes. Vertical Output swaps width/height of the chosen box.
SIZE_PRESETS: dict[str, tuple[int, int] | None] = {
    "native": None,
    "player": None,
    "480p": (854, 480),
    "720p": (1280, 720),
    "1080p": (1920, 1080),
    "1440p": (2560, 1440),
    "4k": (3840, 2160),
}
BIT_DEPTHS = (8, 16)
CONTENT_TIERS = ("T0", "T1", "T2")
EXPORT_FORMATS = ("gif", "mp4")

FORBIDDEN_OUT_PARTS = ("Downloads/Data", "Rogue-Play-Datasets")

# The repo checkout this module lives in (pipeline/src/extract/desk.py -> repo root).
REPO_ROOT = Path(__file__).resolve().parents[3]
REPO_GAME_DIR = REPO_ROOT / "game"

# Native-size GIFs are huge (62 MB for 8 s of 1080p); GIF width is capped unless
# the caller explicitly picks a larger size preset.
GIF_DEFAULT_MAX_WIDTH = 720
EXPORT_WARN_BYTES = 50 * 1024 * 1024


class DeskExtractError(ValueError):
    """A desk extractor call has invalid params or a failed subprocess."""


def data_root(env: Mapping[str, str] | None = None) -> Path:
    environ = os.environ if env is None else env
    return Path(environ.get(DATA_ROOT_ENV, DEFAULT_DATA_ROOT)).expanduser()


def _check_out_dir(out_dir: Path, *, source: Path | None = None) -> Path:
    resolved = out_dir.expanduser().resolve()
    parts = resolved.parts
    for i, part in enumerate(parts):
        if part == "Rogue-Play-Datasets":
            raise DeskExtractError("out_dir may not be under Rogue-Play-Datasets")
        if part == "Downloads" and i + 1 < len(parts) and parts[i + 1] == "Data":
            raise DeskExtractError("out_dir may not be under ~/Downloads/Data")
    # The desk never writes into the repo's game/ tree (the repo's own game/,
    # resolved from this file's location, or anything inside it) nor into any
    # directory literally named game.
    if resolved.name == "game" or resolved == REPO_GAME_DIR or REPO_GAME_DIR in resolved.parents:
        raise DeskExtractError("out_dir may not be the repo game/ directory or inside it")
    if source is not None:
        # #206 read-only sources: never write inside the source (or read the
        # source out of an output tree that contains it).
        src = source.expanduser().resolve()
        if resolved == src or src in resolved.parents:
            raise DeskExtractError("out_dir may not be inside the source (sources are read-only)")
        if resolved in src.parents:
            raise DeskExtractError("out_dir may not contain the source (sources are read-only)")
    return resolved


def _check_source(source: Path) -> Path:
    resolved = source.expanduser().resolve()
    if not resolved.exists():
        raise DeskExtractError(f"source does not exist: {resolved}")
    return resolved


FIT_MODES = ("pad", "stretch", "crop")
NAMING_MODES = ("index", "t_ms")
SMART_METHODS = ("mpdecimate", "scene")


def scale_filter_for(
    size: str,
    vertical: bool,
    fit: str = "pad",
    src_dims: tuple[int, int] | None = None,
) -> str | None:
    """ffmpeg scale filter for a size preset; None means no rescale.

    Target box: the preset's ``(w, h)``; Native/Player resolve to the source's
    own ``src_dims``. ``vertical`` swaps the box to portrait, exactly like
    Image-Toolkit (``_get_target_size``: ``(w, h) -> (h, w)``).

    Vertical on Native/Player (decided here, documented): Image-Toolkit only
    swaps when a target size exists, so Native (the source size) becomes the
    swapped source size and Player (no rescale) ignores the checkbox. The desk
    treats Native and Player alike (both "the source size"), so BOTH become the
    swapped source box (a 1920x1080 clip -> 1080x1920, i.e. 9:16 portrait). How
    the picture enters the box is ``fit``: ``pad`` (default) letterboxes with
    black (nothing is lost), ``stretch`` squeezes to the box (Image-Toolkit's
    behaviour), ``crop`` centre-crops to fill. Without ``src_dims`` a vertical
    Native/Player request cannot be resolved and stays unscaled.
    """
    if size not in SIZE_PRESETS:
        raise DeskExtractError(f"size must be one of {sorted(SIZE_PRESETS)}")
    if fit not in FIT_MODES:
        raise DeskExtractError(f"fit must be one of {FIT_MODES}")
    dims = SIZE_PRESETS[size]
    if dims is None:
        if not (vertical and src_dims):
            return None
        dims = (src_dims[0], src_dims[1])
    w, h = dims
    if vertical:
        w, h = h, w
    return _fit_filter(w, h, fit)


def _fit_filter(w: int, h: int, fit: str) -> str:
    w, h = max(2, w // 2 * 2), max(2, h // 2 * 2)
    if fit == "stretch":
        return f"scale={w}:{h}:flags=lanczos,setsar=1"
    if fit == "crop":
        return (
            f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={w}:{h},setsar=1"
        )
    # Fit inside the preset box keeping aspect, then pad to the exact box.
    return (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1"
    )


def _range_args(range_ms: Mapping[str, Any] | None, duration_s: float | None) -> list[str]:
    if range_ms is None:
        return [], None
    start_ms = int(range_ms.get("start_ms", 0))
    end_ms = int(range_ms.get("end_ms", 0))
    if start_ms < 0 or end_ms <= start_ms:
        raise DeskExtractError("range needs 0 <= start_ms < end_ms")
    if duration_s is not None and duration_s > 0:
        end_ms = min(end_ms, int(duration_s * 1000))
        if end_ms <= start_ms:
            raise DeskExtractError("range is outside the video duration")
    return ["-ss", f"{start_ms / 1000:.3f}", "-t", f"{(end_ms - start_ms) / 1000:.3f}"], (start_ms, end_ms)


def _probe_file(src: Path) -> dict[str, Any]:
    vp = probe_video(src)
    return {
        "available": True,
        "path": str(src),
        "name": src.name,
        "width": vp.width,
        "height": vp.height,
        "fps": vp.avg_frame_rate or vp.r_frame_rate,
        "r_frame_rate": vp.r_frame_rate,
        "duration_ms": int(vp.duration * 1000) if vp.duration else None,
        "duration_seconds": vp.duration,
        "codec": vp.codec_name,
        "profile": vp.profile,
        "bit_depth": vp.bit_depth,
        "pix_fmt": vp.pix_fmt,
        "color_space": vp.color_space,
        "field_order": vp.field_order,
        "nb_frames": vp.nb_frames,
        "is_folder": False,
    }


def probe_source(source: Path | str) -> dict[str, Any]:
    """``probe(source)``: duration_ms, fps, width, height, stream info.

    #206: an episode folder probes as the folder plus one entry per video
    (``videos``), with ``video_count`` and ``total_duration_ms`` aggregated;
    single files keep the flat shape with ``is_folder: false``.
    """
    src = _check_source(Path(source))
    if src.is_dir():
        videos = [_probe_file(v) for v in _video_files(src)]
        durations = [v["duration_ms"] for v in videos if v["duration_ms"]]
        return {
            "available": True,
            "path": str(src),
            "is_folder": True,
            "video_count": len(videos),
            "total_duration_ms": sum(durations) if durations else None,
            "videos": videos,
        }
    return _probe_file(src)


def _video_files(folder: Path) -> list[Path]:
    from .runner import VIDEO_SUFFIXES

    return sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_SUFFIXES)


def snapshot_frame(
    source: Path | str,
    t_ms: int,
    out_dir: Path | str | None = None,
    *,
    size: str = "native",
    vertical: bool = False,
    fit: str = "pad",
) -> dict[str, Any]:
    """``snapshot(source, t_ms, size, vertical, fit)`` -> ``{stem}_snap_{t_ms}ms.png``.

    ``fit`` (pad|stretch|crop) says how the frame enters a size/vertical box;
    see :func:`scale_filter_for`.
    """
    src = _check_source(Path(source))
    if src.is_dir():
        raise DeskExtractError("snapshot needs a video file, not a folder")
    if t_ms < 0:
        raise DeskExtractError("t_ms must be >= 0")
    vp = probe_video(src)
    scale = scale_filter_for(size, vertical, fit, (vp.width, vp.height))
    out = _check_out_dir(Path(out_dir), source=src) if out_dir is not None else data_root() / "extract" / "snapshots"
    out.mkdir(parents=True, exist_ok=True)
    out_path = out / f"{src.stem}_snap_{int(t_ms)}ms.png"
    vf = ",".join(p for p in (scale, build_color_filter(vp, bit_depth=8)) if p)
    cmd = [
        _require_bin("ffmpeg"), "-hide_banner", "-y",
        "-ss", f"{t_ms / 1000:.3f}", "-i", str(src),
        "-frames:v", "1", "-an", "-sn", "-dn",
        "-vf", vf,
        str(out_path),
    ]
    _run_capture_stderr(cmd, check=True)
    if not out_path.is_file():
        raise DeskExtractError(f"ffmpeg produced no snapshot for {src}")
    from .image_ops import png_dimensions

    dims = png_dimensions(out_path.read_bytes())
    return {
        "written": True,
        "output_path": str(out_path),
        "t_ms": int(t_ms),
        "size": size,
        "vertical": bool(vertical),
        "fit": fit,
        "width": dims[0] if dims else vp.width,
        "height": dims[1] if dims else vp.height,
    }


def export_range(
    source: Path | str,
    start_ms: int,
    end_ms: int,
    format: str = "mp4",
    *,
    fps: int = 24,
    size: str = "native",
    vertical: bool = False,
    out_dir: Path | str | None = None,
    fit: str = "pad",
    colors: int = 256,
    audio: bool = False,
    speed: float = 1.0,
    cuts_ms: Sequence[Sequence[int]] | None = None,
) -> dict[str, Any]:
    """Synchronous GIF/MP4 range export -> ``{stem}_{start_ms}ms_{end_ms}ms.{gif,mp4}``.

    Thin wrapper over :func:`pipeline.src.extract.export.run_export` (the job
    engine) kept for back-compat: muted by default, same result keys as before
    (``warning`` only present when set).
    """
    from . import export as _export

    res = _export.run_export(
        {
            "source": str(source), "start_ms": start_ms, "end_ms": end_ms,
            "format": format, "fps": fps, "size": size, "vertical": vertical,
            "out_dir": str(out_dir) if out_dir is not None else None, "fit": fit,
            "colors": colors, "audio": audio, "speed": speed, "cuts_ms": cuts_ms,
        },
        None,
        install_signal_handlers=False,
    )
    if res.get("warning") is None:
        res.pop("warning", None)
    return res


def _smart_vf(
    mode: str, *, interval: int, scene_threshold: float, smart: str | None = None
) -> tuple[str, str]:
    """Return (video_filter, mode_used) for the Smart Extract / interval modes.

    Image-Toolkit semantics: Frame Interval (``select not(mod(n,N))``) and the
    Smart Extract method (``mpdecimate`` or ``select gt(scene,T)``) are chained,
    interval FIRST, so they apply together. Here ``mode`` picks the primary
    filter; ``interval > 1`` always applies before a scene/mpdecimate mode, and
    ``smart`` (mpdecimate|scene) adds the smart filter after ``mode="interval"``
    (``mode_used`` becomes e.g. ``interval+scene``).

    ``showinfo`` sits between the selector and ``setpts`` so it logs the real
    source ``pts_time`` of each kept frame; ``setpts`` then renumbers frames
    so the image2 muxer does not duplicate to fill the gaps.
    """
    if mode not in ("interval", "scene", "mpdecimate"):
        raise DeskExtractError(f"unknown mode {mode!r}")
    smart_method = mode if mode != "interval" else smart
    if smart is not None and smart not in SMART_METHODS:
        raise DeskExtractError(f"smart must be one of {SMART_METHODS}")
    parts: list[str] = []
    used: list[str] = []
    if mode == "interval" or interval > 1:
        parts.append(f"select='not(mod(n\\,{interval}))'")
        used.append("interval")
    if smart_method == "scene":
        parts.append(f"select='gt(scene\\,{scene_threshold})'")
        used.append("scene")
    elif smart_method == "mpdecimate":
        if ffmpeg_has_filter("mpdecimate"):
            parts.append("mpdecimate")
            used.append("mpdecimate")
        else:
            # mpdecimate is GPL-2.0+; LGPL-only ffmpeg builds fall back to decimate.
            parts.append("decimate")
            used.append("mpdecimate:decimate-fallback")
    parts += ["showinfo", "setpts=N/FRAME_RATE/TB"]
    return ",".join(parts), "+".join(used)


def _even_picks(total: int, count: int) -> list[int]:
    """``count`` indices spread evenly over ``range(total)`` (first and last included)."""
    if count <= 1:
        return [0]
    return sorted({round(i * (total - 1) / (count - 1)) for i in range(count)})


def extract_frames_smart(
    video_path: Path | str,
    out_dir: Path | str,
    *,
    range_ms: Mapping[str, Any] | None = None,
    mode: str = "mpdecimate",
    interval: int = 1,
    scene_threshold: float = 0.2,
    size: str = "native",
    vertical: bool = False,
    fit: str = "pad",
    smart: str | None = None,
    naming: str = "index",
    bit_depth: int = 8,
    max_frames: int | None = None,
    content_tier: str = "T1",
    job_id: str | None = None,
) -> dict[str, Any]:
    """Extract kept frames with a Smart Extract / Frame Interval ffmpeg filter.

    Writes ``frames/frame_%06d.png``, ``frames.jsonl`` (provenance, incl.
    ``t_ms`` per kept frame) and ``extractor_report.json``
    (``rp-extractor-report@1``). Returns a result dict with ``mode_used``.

    ``naming="t_ms"`` renames each PNG to ``{stem}_{t_ms}ms.png`` (Image-Toolkit
    style; a duplicate ms gets ``_{index}``); default ``"index"`` keeps
    ``frame_%06d.png``. ``fit`` is pad|stretch|crop (see :func:`scale_filter_for`).
    """
    if naming not in NAMING_MODES:
        raise DeskExtractError(f"naming must be one of {NAMING_MODES}")
    if mode not in ("interval", "scene", "mpdecimate"):
        raise DeskExtractError(f"mode must be one of interval|scene|mpdecimate, got {mode!r}")
    if not (INTERVAL_MIN <= interval <= INTERVAL_MAX):
        raise DeskExtractError(f"interval must be in [{INTERVAL_MIN}, {INTERVAL_MAX}]")
    if mode == "scene" and scene_threshold not in SCENE_THRESHOLDS:
        raise DeskExtractError(f"scene_threshold must be one of {SCENE_THRESHOLDS}")
    if bit_depth not in BIT_DEPTHS:
        raise DeskExtractError(f"bit_depth must be one of {BIT_DEPTHS}")
    if content_tier not in CONTENT_TIERS:
        raise DeskExtractError(f"content_tier must be one of {CONTENT_TIERS}")

    vpath = _check_source(Path(video_path))
    odir = _check_out_dir(Path(out_dir), source=vpath)
    frames_dir = odir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    pvid = _default_parent_video_id(vpath)

    vp = probe_video(vpath)
    vf_smart, mode_used = _smart_vf(
        mode, interval=interval, scene_threshold=scene_threshold, smart=smart
    )
    scale = scale_filter_for(size, vertical, fit, (vp.width, vp.height))
    vf = ",".join(p for p in (vf_smart, scale, build_color_filter(vp, bit_depth=bit_depth)) if p)
    seek, clamped = _range_args(range_ms, vp.duration)
    # Input-side -ss resets timestamps to 0, so showinfo reports range-relative
    # times; add the range start back to get source times.
    t_offset = (clamped[0] / 1000.0) if clamped else 0.0

    ffmpeg_bin = _require_bin("ffmpeg")
    if max_frames is not None and max_frames > 0:
        # Pass 1 (no PNGs): count what the selector keeps. If that exceeds the
        # cap, sample it evenly across the WHOLE range (stride) instead of
        # cutting the later part off, and let pass 2 write only those frames.
        _, _, count_log = _run_capture_stderr(
            [ffmpeg_bin, "-hide_banner", "-nostats", "-y", *seek, "-i", str(vpath),
             "-map", "0:v:0", "-an", "-sn", "-dn", "-vf", vf_smart, "-f", "null", "-"],
            check=True,
        )
        n_selected = len(_SHOWINFO_PTS_RE.findall(count_log))
        if n_selected > max_frames:
            picks = _even_picks(n_selected, max_frames)
            sampled = (
                f"{vf_smart.split(',showinfo')[0]},select='{_select_expr(picks)}',"
                f"showinfo,setpts=N/FRAME_RATE/TB"
            )
            vf = ",".join(p for p in (sampled, scale, build_color_filter(vp, bit_depth=bit_depth)) if p)
    cmd = [
        ffmpeg_bin, "-hide_banner", "-y", *seek, "-i", str(vpath),
        "-map", "0:v:0", "-an", "-sn", "-dn",
        "-vf", vf,
    ]
    if max_frames is not None and max_frames > 0:
        cmd += ["-frames:v", str(max_frames)]
    cmd += ["-compression_level", "3", str(frames_dir / "frame_%06d.png")]
    _, _, stderr_text = _run_capture_stderr(cmd, check=True)
    pts_times = [t_offset + float(m.group(1)) for m in _SHOWINFO_PTS_RE.finditer(stderr_text)]
    png_files = sorted(frames_dir.glob("frame_*.png"))
    if not png_files:
        raise DeskExtractError(f"ffmpeg kept no frames for {vpath} (mode={mode})")
    pts_times = pts_times[: len(png_files)]
    if len(pts_times) < len(png_files):
        # showinfo lines can be truncated by loglevel; fall back to fps spacing.
        fps = vp.avg_frame_rate or vp.r_frame_rate or 24.0
        base = pts_times[0] if pts_times else t_offset
        while len(pts_times) < len(png_files):
            pts_times.append(base + len(pts_times) / fps)

    if naming == "t_ms":
        renamed: list[Path] = []
        for i, png in enumerate(png_files):
            ms = int(round(pts_times[i] * 1000))
            target = frames_dir / f"{vpath.stem}_{ms}ms.png"
            if target.exists() or target in renamed:
                target = frames_dir / f"{vpath.stem}_{ms}ms_{i}.png"
            renamed.append(target)
        # Two-phase rename: a target may equal another frame's temp name.
        for png, target in zip(png_files, renamed):
            png.rename(target)
        png_files = renamed

    frame_records: list[dict[str, Any]] = []
    report_frames: list[dict[str, Any]] = []
    catalog_rows: list[dict[str, Any]] = []
    fps = vp.avg_frame_rate or vp.r_frame_rate or 24.0
    for i, png in enumerate(png_files):
        t_start = pts_times[i]
        t_end = t_start + 1.0 / fps
        frame_records.append(
            {
                "index": i,
                "parent_video_id": pvid,
                "t_ms": round(t_start * 1000, 3),
                "t_start": t_start,
                "t_end": t_end,
                "mode": mode_used,
                "size": size,
                "vertical": bool(vertical),
                "fit": fit,
                "shot_id": 0,
                "label": mode_used,
                "hold_id": 0,
                "keep": True,
                "flags": [],
                "blob_path": str(png.resolve()),
            }
        )
        report_frames.append(
            {
                "index": i,
                "t_start": t_start,
                "t_end": t_end,
                # The rp-extractor-report@1 harness vocabulary only knows v0
                # labels; kept smart-extract frames map to "pose_change" (kept,
                # distinct). The desk mode stays in frames.jsonl + method.
                "label": "pose_change",
                "hold_id": 0,
                "flags": [],
            }
        )
        analysis = decode_png_analysis(png.read_bytes())
        catalog_rows.append(
            _build_catalog_row(
                png_path=png,
                analysis_frame=analysis,
                parent_video_id=pvid,
                t_start=t_start,
                t_end=t_end,
                content_tier=content_tier,
                source_site="owner",
                licence="owner",
                job_id=job_id,
            )
        )

    frames_jsonl = odir / "frames.jsonl"
    frames_jsonl.write_text(
        "\n".join(json.dumps(rec, separators=(",", ":")) for rec in frame_records) + "\n",
        encoding="utf-8",
    )
    report_payload = {
        "schema": SCHEMA_EXTRACTOR,
        "case_id": vpath.stem,
        "method": f"rp-extract-{mode_used}",
        "parent_video_id": pvid,
        "frames": report_frames,
    }
    report_json = odir / "extractor_report.json"
    report_json.write_text(json.dumps(report_payload, indent=2) + "\n", encoding="utf-8")
    catalog_rows_jsonl = odir / "catalog_rows.jsonl"
    catalog_rows_jsonl.write_text(
        "\n".join(json.dumps(row, separators=(",", ":")) for row in catalog_rows) + "\n",
        encoding="utf-8",
    )
    return {
        "ok": True,
        "mode_used": mode_used,
        "video_path": str(vpath),
        "out_dir": str(odir),
        "frames": [
            {"path": rec["blob_path"], "t_ms": rec["t_ms"], "index": rec["index"]}
            for rec in frame_records
        ],
        "frames_jsonl": str(frames_jsonl),
        "report_path": str(report_json),
        "catalog_rows": catalog_rows,
        "catalog_rows_jsonl": str(catalog_rows_jsonl),
        "total_frames": len(frame_records),
        "kept_frames": len(frame_records),
    }
