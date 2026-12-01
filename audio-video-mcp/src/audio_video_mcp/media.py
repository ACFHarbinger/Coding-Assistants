"""FFmpeg/FFprobe discovery, probing, parsing, and shared codec helpers."""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from mcp_common import (
    error_response,
    find_system_binary,
    load_text_asset,
    ok_response,
    safe_path,
    truncate_text,
)

_PRESETS_DATA: dict[str, Any] = json.loads(
    load_text_asset(__file__, "data", "presets.json")
)

SERVER_NAME: str = _PRESETS_DATA["server_name"]
CHECKED_CODECS: tuple[str, ...] = tuple(_PRESETS_DATA["checked_codecs"])
POST_FILTERS: dict[str, str] = dict(_PRESETS_DATA["post_filters"])
POST_ALIASES: dict[str, str] = dict(_PRESETS_DATA["post_aliases"])
AUDIO_CODEC_BY_EXT: dict[str, str] = dict(_PRESETS_DATA["audio_codec_by_ext"])
TOOL_NAMES: list[str] = list(_PRESETS_DATA["tool_names"])
SFX_PRESETS: dict[str, dict[str, float]] = dict(_PRESETS_DATA["sfx_presets"])


def cap_text(text: str, limit: int = 3000) -> str:
    """Keep stderr/stdout tails compact for MCP tool responses."""
    return truncate_text(text, max_chars=limit)


def resolve_path(path: str) -> Path:
    """Expand and resolve a filesystem path."""
    return safe_path(path)


def find_binary(env_var: str, name: str) -> str | None:
    """Locate an executable via env override (file path or PATH name) or system PATH."""
    override = os.environ.get(env_var, "").strip()
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate.resolve())
        found_override = shutil.which(override)
        if found_override:
            return found_override
    found = find_system_binary(name, env_var=None)
    return str(found) if found is not None else None


def run_cmd(argv: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    """Run an external command without a shell and capture text output."""
    return subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def get_version_line(binary: str | None) -> str | None:
    if not binary:
        return None
    try:
        proc = run_cmd([binary, "-version"], timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    first = proc.stdout.splitlines()[0].strip() if proc.stdout else ""
    return first or None


def detect_encoders(ffmpeg_bin: str | None) -> set[str]:
    if not ffmpeg_bin:
        return set()
    try:
        proc = run_cmd([ffmpeg_bin, "-hide_banner", "-encoders"], timeout=15)
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode != 0:
        return set()
    found: set[str] = set()
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 6:
            found.add(parts[1])
    return found


def parse_fps(rate_str: str | None) -> float | None:
    if not rate_str or rate_str in ("0/0", "N/A"):
        return None
    if "/" in rate_str:
        num_s, _, den_s = rate_str.partition("/")
        try:
            num = float(num_s)
            den = float(den_s)
            if den == 0:
                return None
            return round(num / den, 6)
        except ValueError:
            return None
    try:
        return round(float(rate_str), 6)
    except ValueError:
        return None


def parse_int(value: Any) -> int | None:
    if value is None or value == "N/A":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def parse_float(value: Any) -> float | None:
    if value is None or value == "N/A":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def atempo_chain(factor: float) -> list[str]:
    """Build chained FFmpeg atempo filters for any positive tempo factor."""
    if factor <= 0:
        raise ValueError(f"tempo factor must be > 0, got {factor}")
    filters: list[str] = []
    remaining = factor
    while remaining < 0.5:
        filters.append("atempo=0.5")
        remaining /= 0.5
    while remaining > 2.0:
        filters.append("atempo=2.0")
        remaining /= 2.0
    if not math.isclose(remaining, 1.0, rel_tol=1e-4, abs_tol=1e-4):
        filters.append(f"atempo={remaining:.6f}")
    return filters


def audio_codec_args(
    output_path: Path,
    codec: str | None = None,
    quality: float | None = None,
) -> tuple[str, list[str]]:
    ext = output_path.suffix.lower()
    chosen = codec or AUDIO_CODEC_BY_EXT.get(ext, "pcm_s16le")
    args = ["-c:a", chosen]
    if chosen == "libvorbis":
        q = 5.0 if quality is None else quality
        args.extend(["-q:a", f"{q:g}"])
    elif chosen == "libmp3lame" and quality is not None:
        args.extend(["-q:a", f"{quality:g}"])
    elif chosen == "libopus":
        bitrate = f"{int(quality)}k" if quality is not None else "128k"
        args.extend(["-b:a", bitrate])
    return chosen, args


def _count_video_frames(
    ffprobe_bin: str,
    path: Path,
    video_summary: dict[str, Any],
    streams: list[dict[str, Any]],
    timeout: int,
) -> None:
    """Count video frames when container headers omit nb_frames (common in OGV)."""
    count_argv = [
        ffprobe_bin,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-count_frames",
        "-show_entries",
        "stream=nb_read_frames",
        "-of",
        "json",
        str(path),
    ]
    try:
        cproc = run_cmd(count_argv, timeout=timeout)
        if cproc.returncode != 0:
            return
        cdata = json.loads(cproc.stdout)
        cstreams = cdata.get("streams", [])
        if not cstreams:
            return
        counted = parse_int(cstreams[0].get("nb_read_frames"))
        if counted is None:
            return
        video_summary["nb_frames"] = counted
        for st in streams:
            if st.get("codec_type") == "video" and st.get("index") == video_summary.get(
                "index"
            ):
                st["nb_frames"] = counted
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        pass


def _measure_ebu_loudness(path: Path, timeout: int) -> dict[str, Any] | None:
    ffmpeg_bin = find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return None
    l_argv = [
        ffmpeg_bin,
        "-hide_banner",
        "-i",
        str(path),
        "-af",
        "loudnorm=print_format=json",
        "-f",
        "null",
        "-",
    ]
    try:
        lproc = run_cmd(l_argv, timeout=timeout)
        match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", lproc.stderr, re.DOTALL)
        if not match:
            return None
        ldata = json.loads(match.group(0))
        return {
            "integrated_lufs": parse_float(ldata.get("input_i")),
            "true_peak_dbtp": parse_float(ldata.get("input_tp")),
            "loudness_range_lu": parse_float(ldata.get("input_lra")),
            "threshold_lufs": parse_float(ldata.get("input_thresh")),
        }
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return None


def probe_media_internal(
    path: Path,
    *,
    measure_loudness: bool = False,
    count_frames: bool = False,
    timeout: int = 60,
) -> dict[str, Any]:
    ffprobe_bin = find_binary("FFPROBE_BIN", "ffprobe")
    if not ffprobe_bin:
        return error_response("ffprobe binary not found on PATH or FFPROBE_BIN")
    if not path.is_file():
        return error_response(f"File not found: {path}")

    argv = [
        ffprobe_bin,
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    try:
        proc = run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return error_response(f"ffprobe timed out after {timeout}s")
    except OSError as exc:
        return error_response(f"Failed to run ffprobe: {exc}")

    if proc.returncode != 0:
        return error_response(
            f"ffprobe exited with code {proc.returncode}",
            stderr=cap_text(proc.stderr),
        )

    try:
        raw = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return error_response(f"Invalid ffprobe JSON output: {exc}")

    fmt = raw.get("format", {})
    streams_raw = raw.get("streams", [])
    streams: list[dict[str, Any]] = []
    video_summary: dict[str, Any] | None = None
    audio_summary: dict[str, Any] | None = None

    for s in streams_raw:
        ctype = s.get("codec_type")
        item: dict[str, Any] = {
            "index": s.get("index"),
            "codec_type": ctype,
            "codec_name": s.get("codec_name"),
            "duration_sec": parse_float(s.get("duration")),
            "bit_rate": parse_int(s.get("bit_rate")),
        }
        if ctype == "video":
            fps = parse_fps(s.get("avg_frame_rate")) or parse_fps(s.get("r_frame_rate"))
            nb_frames = parse_int(s.get("nb_frames")) or parse_int(
                s.get("nb_read_frames")
            )
            item.update(
                {
                    "width": parse_int(s.get("width")),
                    "height": parse_int(s.get("height")),
                    "pix_fmt": s.get("pix_fmt"),
                    "fps": fps,
                    "nb_frames": nb_frames,
                }
            )
            if video_summary is None:
                video_summary = dict(item)
        elif ctype == "audio":
            item.update(
                {
                    "sample_rate": parse_int(s.get("sample_rate")),
                    "channels": parse_int(s.get("channels")),
                    "channel_layout": s.get("channel_layout"),
                    "sample_fmt": s.get("sample_fmt"),
                }
            )
            if audio_summary is None:
                audio_summary = dict(item)
        streams.append(item)

    if video_summary is not None and (
        count_frames or video_summary.get("nb_frames") is None
    ):
        _count_video_frames(ffprobe_bin, path, video_summary, streams, timeout)

    loudness = (
        _measure_ebu_loudness(path, timeout)
        if (measure_loudness and audio_summary is not None)
        else None
    )

    return ok_response(
        path=str(path),
        size_bytes=path.stat().st_size,
        format_name=fmt.get("format_name"),
        duration_sec=parse_float(fmt.get("duration")),
        bit_rate=parse_int(fmt.get("bit_rate")),
        has_video=video_summary is not None,
        has_audio=audio_summary is not None,
        video=video_summary,
        audio=audio_summary,
        streams=streams,
        loudness=loudness,
    )


def build_info_payload() -> dict[str, Any]:
    ffmpeg_bin = find_binary("FFMPEG_BIN", "ffmpeg")
    ffprobe_bin = find_binary("FFPROBE_BIN", "ffprobe")
    ffmpeg_ver = get_version_line(ffmpeg_bin)
    ffprobe_ver = get_version_line(ffprobe_bin)
    encoders = detect_encoders(ffmpeg_bin)
    codecs = {name: (name in encoders) for name in CHECKED_CODECS}
    capabilities = [name for name, available in codecs.items() if available]
    ok = bool(ffmpeg_bin and ffprobe_bin)
    payload: dict[str, Any] = {
        "ok": ok,
        "server": SERVER_NAME,
        "binary": ffmpeg_bin,
        "version": ffmpeg_ver,
        "ffmpeg": {"path": ffmpeg_bin, "version": ffmpeg_ver},
        "ffprobe": {"path": ffprobe_bin, "version": ffprobe_ver},
        "codecs": codecs,
        "capabilities": capabilities,
        "tools": TOOL_NAMES,
    }
    if not ok:
        missing = []
        if not ffmpeg_bin:
            missing.append("ffmpeg")
        if not ffprobe_bin:
            missing.append("ffprobe")
        payload["error"] = f"Missing required binaries: {', '.join(missing)}"
    return payload
