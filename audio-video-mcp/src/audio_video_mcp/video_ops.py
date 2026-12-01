"""Godot Ogg Theora (.ogv) video conversion, frame extraction, and contact sheets."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

from mcp_common import error_response, ok_response

from audio_video_mcp.media import (
    POST_ALIASES,
    POST_FILTERS,
    cap_text,
    find_binary,
    probe_media_internal,
    resolve_path,
    run_cmd,
)


def convert_to_ogv_impl(
    input_path: str,
    output_path: str,
    quality: int = 8,
    framerate: float | None = None,
    keep_audio: bool = False,
    post_filter: str | None = None,
    timeout: int = 180,
) -> dict[str, Any]:
    ffmpeg_bin = find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return error_response("ffmpeg binary not found on PATH or FFMPEG_BIN")
    if not (0 <= quality <= 10):
        return error_response(f"quality must be in 0..10 (default 8), got {quality}")
    if framerate is not None and framerate <= 0:
        return error_response(f"framerate must be > 0, got {framerate}")

    vf_filters: list[str] = []
    if post_filter and post_filter != "off":
        key = POST_ALIASES.get(post_filter, post_filter)
        if key not in POST_FILTERS:
            return error_response(
                f"post_filter must be off, denoise, hqdn3d, or nlmeans; got {post_filter!r}"
            )
        vf_filters.append(POST_FILTERS[key])

    dst = resolve_path(output_path)
    dst.parent.mkdir(parents=True, exist_ok=True)

    raw_in = Path(input_path).expanduser()
    is_printf_pattern = "%" in raw_in.name
    resolved_in = raw_in.resolve()

    argv = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"]
    input_mode = "video"

    if is_printf_pattern:
        input_mode = "sequence_pattern"
        fps = framerate if framerate is not None else 12.0
        argv.extend(["-framerate", f"{fps:g}", "-i", str(resolved_in)])
    elif resolved_in.is_dir():
        input_mode = "sequence_dir"
        pngs = sorted(resolved_in.glob("*.png"))
        if not pngs:
            return error_response(f"No PNG files found in directory: {resolved_in}")
        fps = framerate if framerate is not None else 12.0
        argv.extend(
            [
                "-framerate",
                f"{fps:g}",
                "-pattern_type",
                "glob",
                "-i",
                str(resolved_in / "*.png"),
            ]
        )
    elif resolved_in.is_file():
        argv.extend(["-i", str(resolved_in)])
        if framerate is not None:
            vf_filters.append(f"fps={framerate:g}")
    else:
        return error_response(f"Input path not found: {resolved_in}")

    if vf_filters:
        argv.extend(["-vf", ",".join(vf_filters)])

    argv.extend(["-c:v", "libtheora", "-q:v", str(quality)])
    if keep_audio and input_mode == "video":
        argv.extend(["-c:a", "libvorbis", "-q:a", "5"])
    else:
        argv.append("-an")
    argv.append(str(dst))

    try:
        proc = run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return error_response(f"ffmpeg timed out after {timeout}s")
    except OSError as exc:
        return error_response(f"Failed to run ffmpeg: {exc}")

    if proc.returncode != 0 or not dst.is_file():
        return error_response(
            f"ffmpeg OGV conversion failed with code {proc.returncode}",
            stderr=cap_text(proc.stderr),
            command=argv,
        )

    probe = probe_media_internal(dst, count_frames=True, timeout=60)
    video = probe.get("video") if probe.get("ok") else None
    verified = bool(
        probe.get("ok")
        and video
        and video.get("codec_name") == "theora"
        and (video.get("width") or 0) > 0
        and (video.get("height") or 0) > 0
        and (video.get("nb_frames") or 0) > 0
    )
    if not verified:
        return error_response(
            "Converted OGV failed ffprobe stream integrity verification",
            output_path=str(dst),
            verified=False,
            probe=probe,
            command=argv,
        )

    return ok_response(
        input_path=str(resolved_in),
        input_mode=input_mode,
        output_path=str(dst),
        quality=quality,
        verified=True,
        stream=video,
        size_bytes=dst.stat().st_size,
        command=argv,
    )


def extract_frames_impl(
    input_path: str,
    output_dir: str,
    fps: float | None = None,
    start_sec: float | None = None,
    duration_sec: float | None = None,
    max_frames: int | None = None,
    prefix: str = "frame_",
    image_format: str = "png",
    timeout: int = 120,
) -> dict[str, Any]:
    ffmpeg_bin = find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return error_response("ffmpeg binary not found on PATH or FFMPEG_BIN")

    src = resolve_path(input_path)
    out_dir = resolve_path(output_dir)
    if not src.is_file():
        return error_response(f"Input video not found: {src}")
    fmt = image_format.lower().lstrip(".")
    if fmt not in ("png", "jpg", "jpeg", "webp"):
        return error_response(f"Unsupported image_format: {image_format!r}")
    if fps is not None and fps <= 0:
        return error_response(f"fps must be > 0, got {fps}")
    if max_frames is not None and max_frames <= 0:
        return error_response(f"max_frames must be > 0, got {max_frames}")

    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = out_dir / f"{prefix}%04d.{fmt}"

    argv = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"]
    if start_sec is not None:
        if start_sec < 0:
            return error_response(f"start_sec must be >= 0, got {start_sec}")
        argv.extend(["-ss", f"{start_sec:g}"])
    argv.extend(["-i", str(src)])
    if duration_sec is not None:
        if duration_sec <= 0:
            return error_response(f"duration_sec must be > 0, got {duration_sec}")
        argv.extend(["-t", f"{duration_sec:g}"])
    if fps is not None:
        argv.extend(["-vf", f"fps={fps:g}"])
    if max_frames is not None:
        argv.extend(["-frames:v", str(max_frames)])
    argv.append(str(pattern))

    try:
        proc = run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return error_response(f"ffmpeg timed out after {timeout}s")
    except OSError as exc:
        return error_response(f"Failed to run ffmpeg: {exc}")

    if proc.returncode != 0:
        return error_response(
            f"ffmpeg frame extraction failed with code {proc.returncode}",
            stderr=cap_text(proc.stderr),
            command=argv,
        )

    extracted = sorted(str(p) for p in out_dir.glob(f"{prefix}*.{fmt}"))
    max_listed = 200
    return ok_response(
        input_path=str(src),
        output_dir=str(out_dir),
        frame_count=len(extracted),
        frames=extracted[:max_listed],
        frames_truncated=len(extracted) > max_listed,
        command=argv,
    )


def make_contact_sheet_impl(
    input_path: str,
    output_path: str,
    cols: int = 4,
    rows: int | None = None,
    thumb_width: int = 320,
    fps: float | None = None,
    max_frames: int | None = None,
    padding: int = 4,
    background: str = "black",
    timeout: int = 120,
) -> dict[str, Any]:
    ffmpeg_bin = find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return error_response("ffmpeg binary not found on PATH or FFMPEG_BIN")
    if cols <= 0:
        return error_response(f"cols must be > 0, got {cols}")
    if rows is not None and rows <= 0:
        return error_response(f"rows must be > 0, got {rows}")
    if thumb_width <= 0:
        return error_response(f"thumb_width must be > 0, got {thumb_width}")
    if padding < 0:
        return error_response(f"padding must be >= 0, got {padding}")
    if fps is not None and fps <= 0:
        return error_response(f"fps must be > 0, got {fps}")

    src = resolve_path(input_path)
    dst = resolve_path(output_path)
    if not src.exists():
        return error_response(f"Input path not found: {src}")

    estimated_frames: int | None = None
    argv = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"]

    if src.is_dir():
        pngs = sorted(src.glob("*.png"))
        if not pngs:
            return error_response(f"No PNG files found in directory: {src}")
        estimated_frames = len(pngs)
        argv.extend(["-pattern_type", "glob", "-i", str(src / "*.png")])
    elif src.is_file():
        argv.extend(["-i", str(src)])
        probe = probe_media_internal(src, count_frames=True, timeout=30)
        if probe.get("ok") and probe.get("video"):
            nb = probe["video"].get("nb_frames")
            dur = probe.get("duration_sec")
            if fps is not None and dur:
                estimated_frames = max(1, int(math.ceil(dur * fps)))
            elif nb:
                estimated_frames = int(nb)
    else:
        return error_response(f"Unsupported input path: {src}")

    if rows is None:
        cap = (
            max_frames
            if max_frames is not None
            else min(estimated_frames or (cols * 4), cols * 8)
        )
        target_count = max(1, min(cap, estimated_frames or cap))
        actual_rows = max(1, math.ceil(target_count / cols))
    else:
        actual_rows = rows
        target_count = max_frames if max_frames is not None else cols * actual_rows

    vf_parts: list[str] = []
    if fps is not None and src.is_file():
        vf_parts.append(f"fps={fps:g}")
    vf_parts.append(f"scale={thumb_width}:-1:flags=lanczos")
    vf_parts.append(
        f"tile={cols}x{actual_rows}:padding={padding}:margin={padding}:color={background}"
    )

    dst.parent.mkdir(parents=True, exist_ok=True)
    argv.extend(["-vf", ",".join(vf_parts), "-frames:v", "1", str(dst)])

    try:
        proc = run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return error_response(f"ffmpeg timed out after {timeout}s")
    except OSError as exc:
        return error_response(f"Failed to run ffmpeg: {exc}")

    if proc.returncode != 0 or not dst.is_file():
        return error_response(
            f"ffmpeg contact sheet failed with code {proc.returncode}",
            stderr=cap_text(proc.stderr),
            command=argv,
        )

    out_probe = probe_media_internal(dst, timeout=30)
    video = out_probe.get("video") if out_probe.get("ok") else None
    return ok_response(
        input_path=str(src),
        output_path=str(dst),
        cols=cols,
        rows=actual_rows,
        thumb_width=thumb_width,
        width=video.get("width") if video else None,
        height=video.get("height") if video else None,
        size_bytes=dst.stat().st_size,
        command=argv,
    )
