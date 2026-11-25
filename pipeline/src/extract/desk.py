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


def scale_filter_for(size: str, vertical: bool) -> str | None:
    """ffmpeg scale+pad filter for a size preset; None means no rescale."""
    if size not in SIZE_PRESETS:
        raise DeskExtractError(f"size must be one of {sorted(SIZE_PRESETS)}")
    dims = SIZE_PRESETS[size]
    if dims is None:
        return None
    w, h = dims
    if vertical:
        w, h = h, w
    # Fit inside the preset box keeping aspect, then pad to the exact box.
    return (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color=black"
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
) -> dict[str, Any]:
    """``snapshot(source, t_ms, size, vertical)`` -> ``{stem}_snap_{t_ms}ms.png``."""
    src = _check_source(Path(source))
    if src.is_dir():
        raise DeskExtractError("snapshot needs a video file, not a folder")
    if t_ms < 0:
        raise DeskExtractError("t_ms must be >= 0")
    vp = probe_video(src)
    scale = scale_filter_for(size, vertical)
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
    return {
        "written": True,
        "output_path": str(out_path),
        "t_ms": int(t_ms),
        "size": size,
        "vertical": bool(vertical),
        "width": vp.width,
        "height": vp.height,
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
) -> dict[str, Any]:
    """Muted GIF/MP4 range export -> ``{stem}_{start_ms}ms_{end_ms}ms.{gif,mp4}``."""
    src = _check_source(Path(source))
    if src.is_dir():
        raise DeskExtractError("export_range needs a video file, not a folder")
    if format not in EXPORT_FORMATS:
        raise DeskExtractError(f"format must be one of {EXPORT_FORMATS}")
    if start_ms < 0 or end_ms <= start_ms:
        raise DeskExtractError("range needs 0 <= start_ms < end_ms")
    if fps < 1 or fps > 60:
        raise DeskExtractError("fps must be in 1..60")
    vp = probe_video(src)
    if vp.duration and vp.duration > 0:
        end_ms = min(end_ms, int(vp.duration * 1000))
        if end_ms <= start_ms:
            raise DeskExtractError("range is outside the video duration")
    scale = scale_filter_for(size, vertical)
    width_cap: int | None = None
    if format == "gif" and scale is None:
        # Native/Player GIFs keep the source width, which balloons (62 MB for 8 s
        # of 1080p). Cap at 720 px unless a larger preset was picked explicitly.
        width_cap = GIF_DEFAULT_MAX_WIDTH
        scale = f"scale='min({width_cap},iw)':-2:flags=lanczos"
    out = _check_out_dir(Path(out_dir), source=src) if out_dir is not None else data_root() / "extract" / "exports"
    out.mkdir(parents=True, exist_ok=True)
    out_path = out / f"{src.stem}_{int(start_ms)}ms_{int(end_ms)}ms.{format}"
    ffmpeg = _require_bin("ffmpeg")
    seek = ["-ss", f"{start_ms / 1000:.3f}", "-t", f"{(end_ms - start_ms) / 1000:.3f}", "-i", str(src)]
    if format == "mp4":
        vf = ",".join(p for p in (f"fps={fps}", scale) if p)
        cmd = [
            ffmpeg, "-hide_banner", "-y", *seek,
            "-map", "0:v:0", "-an", "-sn", "-dn",  # muted
            "-vf", vf,
            "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart",
            str(out_path),
        ]
        _run_capture_stderr(cmd, check=True)
    else:
        # Two-pass palette GIF (fps option included); GIF carries no audio.
        palette_path = out / f"{src.stem}_{int(start_ms)}ms_{int(end_ms)}ms.palette.png"
        vf = ",".join(p for p in (f"fps={fps}", scale) if p)
        _run_capture_stderr(
            [ffmpeg, "-hide_banner", "-y", *seek, "-vf", f"{vf},palettegen=max_colors=256",
             "-frames:v", "1", str(palette_path)],
            check=True,
        )
        _run_capture_stderr(
            [ffmpeg, "-hide_banner", "-y", *seek,
             "-i", str(palette_path),
             "-lavfi", f"{vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4",
             str(out_path)],
            check=True,
        )
        palette_path.unlink(missing_ok=True)
    if not out_path.is_file():
        raise DeskExtractError(f"ffmpeg produced no {format} for {src}")
    size_bytes = out_path.stat().st_size
    result: dict[str, Any] = {
        "written": True,
        "output_path": str(out_path),
        "format": format,
        "start_ms": int(start_ms),
        "end_ms": int(end_ms),
        "fps": int(fps),
        "size": size,
        "vertical": bool(vertical),
        "muted": True,
        "size_bytes": size_bytes,
        "width_cap": width_cap,
    }
    if size_bytes > EXPORT_WARN_BYTES:
        result["warning"] = (
            f"{format.upper()} output is {size_bytes / (1024 * 1024):.0f} MB (over "
            f"{EXPORT_WARN_BYTES // (1024 * 1024)} MB): shorten the range, lower the FPS or "
            f"pick a smaller size{' (MP4 is far smaller than GIF)' if format == 'gif' else ''}."
        )
    return result


def _smart_vf(mode: str, *, interval: int, scene_threshold: float) -> tuple[str, str]:
    """Return (video_filter, mode_used) for the Smart Extract / interval modes.

    ``showinfo`` sits between the selector and ``setpts`` so it logs the real
    source ``pts_time`` of each kept frame; ``setpts`` then renumbers frames
    so the image2 muxer does not duplicate to fill the gaps.
    """
    if mode == "interval":
        return f"select='not(mod(n\\,{interval}))',showinfo,setpts=N/FRAME_RATE/TB", "interval"
    if mode == "scene":
        return (
            f"select='gt(scene\\,{scene_threshold})',showinfo,setpts=N/FRAME_RATE/TB",
            "scene",
        )
    if mode == "mpdecimate":
        if ffmpeg_has_filter("mpdecimate"):
            return "mpdecimate,showinfo,setpts=N/FRAME_RATE/TB", "mpdecimate"
        # mpdecimate is GPL-2.0+; LGPL-only ffmpeg builds fall back to decimate.
        return "decimate,showinfo,setpts=N/FRAME_RATE/TB", "mpdecimate:decimate-fallback"
    raise DeskExtractError(f"unknown mode {mode!r}")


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
    bit_depth: int = 8,
    max_frames: int | None = None,
    content_tier: str = "T1",
    job_id: str | None = None,
) -> dict[str, Any]:
    """Extract kept frames with a Smart Extract / Frame Interval ffmpeg filter.

    Writes ``frames/frame_%06d.png``, ``frames.jsonl`` (provenance, incl.
    ``t_ms`` per kept frame) and ``extractor_report.json``
    (``rp-extractor-report@1``). Returns a result dict with ``mode_used``.
    """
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
    vf_smart, mode_used = _smart_vf(mode, interval=interval, scene_threshold=scene_threshold)
    scale = scale_filter_for(size, vertical)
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
