"""Game-audio DSP processing and multi-track audio mixing via FFmpeg."""

from __future__ import annotations

import math
import subprocess
from pathlib import Path
from typing import Any

from mcp_common import error_response, ok_response

from audio_video_mcp.media import (
    atempo_chain,
    audio_codec_args,
    cap_text,
    find_binary,
    probe_media_internal,
    resolve_path,
    run_cmd,
)


def process_sfx_impl(
    input_path: str,
    output_path: str,
    trim_silence: bool = False,
    silence_threshold_db: float = -45.0,
    normalize: bool = False,
    target_lufs: float = -16.0,
    true_peak_db: float = -1.5,
    fade_in_sec: float = 0.0,
    fade_out_sec: float = 0.0,
    pitch_semitones: float = 0.0,
    tempo: float = 1.0,
    lowpass_hz: float | None = None,
    highpass_hz: float | None = None,
    gain_db: float = 0.0,
    sample_rate: int | None = None,
    channels: int | None = None,
    codec: str | None = None,
    quality: float | None = None,
    timeout: int = 120,
) -> dict[str, Any]:
    ffmpeg_bin = find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return error_response("ffmpeg binary not found on PATH or FFMPEG_BIN")

    src = resolve_path(input_path)
    dst = resolve_path(output_path)
    if not src.is_file():
        return error_response(f"Input file not found: {src}")
    if tempo <= 0:
        return error_response(f"tempo must be > 0, got {tempo}")
    if fade_in_sec < 0 or fade_out_sec < 0:
        return error_response("fade_in_sec and fade_out_sec must be >= 0")
    if lowpass_hz is not None and lowpass_hz <= 0:
        return error_response(f"lowpass_hz must be > 0, got {lowpass_hz}")
    if highpass_hz is not None and highpass_hz <= 0:
        return error_response(f"highpass_hz must be > 0, got {highpass_hz}")
    if channels is not None and channels not in (1, 2):
        return error_response(f"channels must be 1 or 2, got {channels}")

    filters: list[str] = []
    if highpass_hz is not None:
        filters.append(f"highpass=f={highpass_hz:g}")
    if lowpass_hz is not None:
        filters.append(f"lowpass=f={lowpass_hz:g}")
    if trim_silence:
        th = f"{silence_threshold_db:g}dB"
        filters.append(
            f"silenceremove=start_periods=1:start_threshold={th}:detection=peak,"
            f"areverse,silenceremove=start_periods=1:start_threshold={th}:detection=peak,areverse"
        )
    if not math.isclose(pitch_semitones, 0.0, abs_tol=1e-6):
        in_probe = probe_media_internal(src, timeout=30)
        in_sr = 44100
        if (
            in_probe.get("ok")
            and in_probe.get("audio")
            and in_probe["audio"].get("sample_rate")
        ):
            in_sr = int(in_probe["audio"]["sample_rate"])
        pitch_factor = 2.0 ** (pitch_semitones / 12.0)
        filters.append(f"asetrate={in_sr * pitch_factor:.6f}")
        filters.append(f"aresample={in_sr}")
        filters.extend(atempo_chain(1.0 / pitch_factor))
    if not math.isclose(tempo, 1.0, abs_tol=1e-6):
        filters.extend(atempo_chain(tempo))
    if not math.isclose(gain_db, 0.0, abs_tol=1e-6):
        filters.append(f"volume={gain_db:g}dB")
    if normalize:
        filters.append(f"loudnorm=I={target_lufs:g}:TP={true_peak_db:g}:LRA=11")
    if fade_in_sec > 0:
        filters.append(f"afade=t=in:st=0:d={fade_in_sec:g}")
    if fade_out_sec > 0:
        filters.append(f"areverse,afade=t=in:st=0:d={fade_out_sec:g},areverse")

    dst.parent.mkdir(parents=True, exist_ok=True)
    same_file = src == dst
    actual_dst = dst.with_name(f".{dst.stem}.tmp{dst.suffix}") if same_file else dst

    chosen_codec, codec_args = audio_codec_args(dst, codec=codec, quality=quality)
    argv = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-vn",
    ]
    if filters:
        argv.extend(["-af", ",".join(filters)])
    if sample_rate is not None:
        argv.extend(["-ar", str(sample_rate)])
    if channels is not None:
        argv.extend(["-ac", str(channels)])
    argv.extend(codec_args)
    argv.append(str(actual_dst))

    try:
        proc = run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        if same_file and actual_dst.exists():
            actual_dst.unlink(missing_ok=True)
        return error_response(f"ffmpeg timed out after {timeout}s")
    except OSError as exc:
        return error_response(f"Failed to run ffmpeg: {exc}")

    if proc.returncode != 0 or not actual_dst.is_file():
        if same_file and actual_dst.exists():
            actual_dst.unlink(missing_ok=True)
        return error_response(
            f"ffmpeg failed with code {proc.returncode}",
            stderr=cap_text(proc.stderr),
            command=argv,
        )

    if same_file:
        actual_dst.replace(dst)

    probe = probe_media_internal(dst, timeout=30)
    return ok_response(
        input_path=str(src),
        output_path=str(dst),
        codec=chosen_codec,
        filters=filters,
        command=argv,
        probe=probe if probe.get("ok") else None,
    )


def mix_audio_impl(
    tracks: list[dict[str, Any]],
    output_path: str,
    duration_mode: str = "longest",
    normalize: bool = False,
    sample_rate: int = 44100,
    channels: int = 2,
    codec: str | None = None,
    quality: float | None = None,
    timeout: int = 120,
) -> dict[str, Any]:
    ffmpeg_bin = find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return error_response("ffmpeg binary not found on PATH or FFMPEG_BIN")
    if not tracks:
        return error_response(
            "tracks must be a non-empty list of {path, gain_db?, offset_sec?}"
        )
    if duration_mode not in ("longest", "shortest", "first"):
        return error_response(
            f"duration_mode must be longest, shortest, or first; got {duration_mode!r}"
        )
    if channels not in (1, 2):
        return error_response(f"channels must be 1 or 2, got {channels}")

    dst = resolve_path(output_path)
    resolved_tracks: list[tuple[Path, float, float]] = []
    for idx, entry in enumerate(tracks):
        if not isinstance(entry, dict) or not entry.get("path"):
            return error_response(f"Track {idx} must be a dict containing 'path'")
        tpath = resolve_path(str(entry["path"]))
        if not tpath.is_file():
            return error_response(f"Track {idx} file not found: {tpath}")
        gain_db = float(entry.get("gain_db", 0.0))
        offset_sec = float(entry.get("offset_sec", 0.0))
        if offset_sec < 0:
            return error_response(
                f"Track {idx} offset_sec must be >= 0, got {offset_sec}"
            )
        resolved_tracks.append((tpath, gain_db, offset_sec))

    dst.parent.mkdir(parents=True, exist_ok=True)
    collides = any(tpath == dst for tpath, _, _ in resolved_tracks)
    actual_dst = dst.with_name(f".{dst.stem}.tmp{dst.suffix}") if collides else dst

    argv = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"]
    filter_parts: list[str] = []
    mix_labels: list[str] = []

    for idx, (tpath, gain_db, offset_sec) in enumerate(resolved_tracks):
        argv.extend(["-i", str(tpath)])
        chain: list[str] = []
        if not math.isclose(gain_db, 0.0, abs_tol=1e-6):
            chain.append(f"volume={gain_db:g}dB")
        if offset_sec > 0:
            delay_ms = int(round(offset_sec * 1000.0))
            chain.append(f"adelay={delay_ms}:all=1")
        if chain:
            label = f"a{idx}"
            filter_parts.append(f"[{idx}:a]{','.join(chain)}[{label}]")
            mix_labels.append(f"[{label}]")
        else:
            mix_labels.append(f"[{idx}:a]")

    amix = f"{''.join(mix_labels)}amix=inputs={len(resolved_tracks)}:duration={duration_mode}:dropout_transition=0:normalize=0"
    if normalize:
        filter_parts.append(f"{amix},loudnorm=I=-16:TP=-1.5:LRA=11[out]")
    else:
        filter_parts.append(f"{amix}[out]")

    chosen_codec, codec_args = audio_codec_args(dst, codec=codec, quality=quality)
    argv.extend(
        [
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[out]",
            "-ar",
            str(sample_rate),
            "-ac",
            str(channels),
            *codec_args,
            str(actual_dst),
        ]
    )

    try:
        proc = run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        if collides and actual_dst.exists():
            actual_dst.unlink(missing_ok=True)
        return error_response(f"ffmpeg timed out after {timeout}s")
    except OSError as exc:
        return error_response(f"Failed to run ffmpeg: {exc}")

    if proc.returncode != 0 or not actual_dst.is_file():
        if collides and actual_dst.exists():
            actual_dst.unlink(missing_ok=True)
        return error_response(
            f"ffmpeg mix failed with code {proc.returncode}",
            stderr=cap_text(proc.stderr),
            command=argv,
        )

    if collides:
        actual_dst.replace(dst)

    probe = probe_media_internal(dst, timeout=30)
    return ok_response(
        output_path=str(dst),
        track_count=len(resolved_tracks),
        duration_mode=duration_mode,
        codec=chosen_codec,
        command=argv,
        probe=probe if probe.get("ok") else None,
    )
