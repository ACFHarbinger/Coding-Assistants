"""MCP server for game audio, SFX processing, mixing, and Godot OGV video workflows.

Uses system FFmpeg/FFprobe (discovered via env overrides FFMPEG_BIN / FFPROBE_BIN or PATH)
and pure-Python procedural WAV synthesis for rapid game audio prototyping.
"""

from __future__ import annotations

import json
import math
import os
import random
import re
import shutil
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

SERVER_NAME = "audio-video-mcp"
CHECKED_CODECS = ("libtheora", "libvorbis", "libopus", "pcm_s16le")
POST_FILTERS = {
    "hqdn3d": "hqdn3d=4:3:6:4.5",
    "nlmeans": "nlmeans=s=1.0:p=7:r=15",
}
POST_ALIASES = {"denoise": "hqdn3d"}
AUDIO_CODEC_BY_EXT = {
    ".ogg": "libvorbis",
    ".oga": "libvorbis",
    ".opus": "libopus",
    ".wav": "pcm_s16le",
    ".flac": "flac",
    ".mp3": "libmp3lame",
    ".m4a": "aac",
}
TOOL_NAMES = [
    "health",
    "media_info",
    "probe_media",
    "process_sfx",
    "generate_sfx_tone",
    "mix_audio",
    "convert_to_ogv",
    "extract_frames",
    "make_contact_sheet",
]

mcp = FastMCP(SERVER_NAME)


def _cap_text(text: str, limit: int = 3000) -> str:
    """Keep stderr/stdout tails compact for MCP tool responses."""
    if len(text) <= limit:
        return text
    return f"...(truncated {len(text) - limit} chars)...\n" + text[-limit:]


def _resolve_path(path: str) -> Path:
    return Path(path).expanduser().resolve()


def _find_binary(env_var: str, name: str) -> str | None:
    override = os.environ.get(env_var)
    if override:
        candidate = Path(override).expanduser()
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate.resolve())
        found = shutil.which(override)
        if found:
            return found
    return shutil.which(name)


def _run_cmd(argv: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _get_version_line(binary: str | None) -> str | None:
    if not binary:
        return None
    try:
        proc = _run_cmd([binary, "-version"], timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    first = proc.stdout.splitlines()[0].strip() if proc.stdout else ""
    return first or None


def _detect_encoders(ffmpeg_bin: str | None) -> set[str]:
    if not ffmpeg_bin:
        return set()
    try:
        proc = _run_cmd([ffmpeg_bin, "-hide_banner", "-encoders"], timeout=15)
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


def _parse_fps(rate_str: str | None) -> float | None:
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


def _parse_int(value: Any) -> int | None:
    if value is None or value == "N/A":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _parse_float(value: Any) -> float | None:
    if value is None or value == "N/A":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _atempo_chain(factor: float) -> list[str]:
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


def _audio_codec_args(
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


def _probe_media_internal(
    path: Path,
    *,
    measure_loudness: bool = False,
    count_frames: bool = False,
    timeout: int = 60,
) -> dict[str, Any]:
    ffprobe_bin = _find_binary("FFPROBE_BIN", "ffprobe")
    if not ffprobe_bin:
        return {"ok": False, "error": "ffprobe binary not found on PATH or FFPROBE_BIN"}
    if not path.is_file():
        return {"ok": False, "error": f"File not found: {path}"}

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
        proc = _run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"ffprobe timed out after {timeout}s"}
    except OSError as exc:
        return {"ok": False, "error": f"Failed to run ffprobe: {exc}"}

    if proc.returncode != 0:
        return {
            "ok": False,
            "error": f"ffprobe exited with code {proc.returncode}",
            "stderr": _cap_text(proc.stderr),
        }

    try:
        raw = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"Invalid ffprobe JSON output: {exc}"}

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
            "duration_sec": _parse_float(s.get("duration")),
            "bit_rate": _parse_int(s.get("bit_rate")),
        }
        if ctype == "video":
            fps = _parse_fps(s.get("avg_frame_rate")) or _parse_fps(s.get("r_frame_rate"))
            nb_frames = _parse_int(s.get("nb_frames")) or _parse_int(s.get("nb_read_frames"))
            item.update(
                {
                    "width": _parse_int(s.get("width")),
                    "height": _parse_int(s.get("height")),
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
                    "sample_rate": _parse_int(s.get("sample_rate")),
                    "channels": _parse_int(s.get("channels")),
                    "channel_layout": s.get("channel_layout"),
                    "sample_fmt": s.get("sample_fmt"),
                }
            )
            if audio_summary is None:
                audio_summary = dict(item)
        streams.append(item)

    # OGV containers often omit nb_frames in headers; count frames when missing or requested.
    if video_summary is not None and (count_frames or video_summary.get("nb_frames") is None):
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
            cproc = _run_cmd(count_argv, timeout=timeout)
            if cproc.returncode == 0:
                cdata = json.loads(cproc.stdout)
                cstreams = cdata.get("streams", [])
                if cstreams:
                    counted = _parse_int(cstreams[0].get("nb_read_frames"))
                    if counted is not None:
                        video_summary["nb_frames"] = counted
                        for st in streams:
                            if st.get("codec_type") == "video" and st.get("index") == video_summary.get("index"):
                                st["nb_frames"] = counted
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
            pass

    loudness: dict[str, Any] | None = None
    if measure_loudness and audio_summary is not None:
        ffmpeg_bin = _find_binary("FFMPEG_BIN", "ffmpeg")
        if ffmpeg_bin:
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
                lproc = _run_cmd(l_argv, timeout=timeout)
                match = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", lproc.stderr, re.DOTALL)
                if match:
                    ldata = json.loads(match.group(0))
                    loudness = {
                        "integrated_lufs": _parse_float(ldata.get("input_i")),
                        "true_peak_dbtp": _parse_float(ldata.get("input_tp")),
                        "loudness_range_lu": _parse_float(ldata.get("input_lra")),
                        "threshold_lufs": _parse_float(ldata.get("input_thresh")),
                    }
            except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
                loudness = None

    return {
        "ok": True,
        "path": str(path),
        "size_bytes": path.stat().st_size,
        "format_name": fmt.get("format_name"),
        "duration_sec": _parse_float(fmt.get("duration")),
        "bit_rate": _parse_int(fmt.get("bit_rate")),
        "has_video": video_summary is not None,
        "has_audio": audio_summary is not None,
        "video": video_summary,
        "audio": audio_summary,
        "streams": streams,
        "loudness": loudness,
    }


def _build_info_payload() -> dict[str, Any]:
    ffmpeg_bin = _find_binary("FFMPEG_BIN", "ffmpeg")
    ffprobe_bin = _find_binary("FFPROBE_BIN", "ffprobe")
    ffmpeg_ver = _get_version_line(ffmpeg_bin)
    ffprobe_ver = _get_version_line(ffprobe_bin)
    encoders = _detect_encoders(ffmpeg_bin)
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


@mcp.tool()
def health() -> dict[str, Any]:
    """Check server health, FFmpeg/FFprobe availability, versions, and key game codecs."""
    return _build_info_payload()


@mcp.tool()
def media_info() -> dict[str, Any]:
    """Inspect FFmpeg/FFprobe paths, versions, and codec support (libtheora, libvorbis, libopus, pcm_s16le)."""
    return _build_info_payload()


@mcp.tool()
def probe_media(
    path: str,
    measure_loudness: bool = False,
    count_frames: bool = False,
    timeout: int = 60,
) -> dict[str, Any]:
    """Probe an audio or video file with ffprobe and return duration, streams, codec, resolution, fps, and optional loudness stats."""
    resolved = _resolve_path(path)
    return _probe_media_internal(
        resolved,
        measure_loudness=measure_loudness,
        count_frames=count_frames,
        timeout=timeout,
    )


@mcp.tool()
def process_sfx(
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
    """Apply game-audio DSP via FFmpeg filters and export Godot-ready .ogg or .wav audio."""
    ffmpeg_bin = _find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return {"ok": False, "error": "ffmpeg binary not found on PATH or FFMPEG_BIN"}

    src = _resolve_path(input_path)
    dst = _resolve_path(output_path)
    if not src.is_file():
        return {"ok": False, "error": f"Input file not found: {src}"}
    if tempo <= 0:
        return {"ok": False, "error": f"tempo must be > 0, got {tempo}"}
    if fade_in_sec < 0 or fade_out_sec < 0:
        return {"ok": False, "error": "fade_in_sec and fade_out_sec must be >= 0"}
    if lowpass_hz is not None and lowpass_hz <= 0:
        return {"ok": False, "error": f"lowpass_hz must be > 0, got {lowpass_hz}"}
    if highpass_hz is not None and highpass_hz <= 0:
        return {"ok": False, "error": f"highpass_hz must be > 0, got {highpass_hz}"}
    if channels is not None and channels not in (1, 2):
        return {"ok": False, "error": f"channels must be 1 or 2, got {channels}"}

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
        in_probe = _probe_media_internal(src, timeout=30)
        in_sr = 44100
        if in_probe.get("ok") and in_probe.get("audio") and in_probe["audio"].get("sample_rate"):
            in_sr = int(in_probe["audio"]["sample_rate"])
        pitch_factor = 2.0 ** (pitch_semitones / 12.0)
        filters.append(f"asetrate={in_sr * pitch_factor:.6f}")
        filters.append(f"aresample={in_sr}")
        filters.extend(_atempo_chain(1.0 / pitch_factor))
    if not math.isclose(tempo, 1.0, abs_tol=1e-6):
        filters.extend(_atempo_chain(tempo))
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

    chosen_codec, codec_args = _audio_codec_args(dst, codec=codec, quality=quality)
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
        proc = _run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        if same_file and actual_dst.exists():
            actual_dst.unlink(missing_ok=True)
        return {"ok": False, "error": f"ffmpeg timed out after {timeout}s"}
    except OSError as exc:
        return {"ok": False, "error": f"Failed to run ffmpeg: {exc}"}

    if proc.returncode != 0 or not actual_dst.is_file():
        if same_file and actual_dst.exists():
            actual_dst.unlink(missing_ok=True)
        return {
            "ok": False,
            "error": f"ffmpeg failed with code {proc.returncode}",
            "stderr": _cap_text(proc.stderr),
            "command": argv,
        }

    if same_file:
        actual_dst.replace(dst)

    probe = _probe_media_internal(dst, timeout=30)
    return {
        "ok": True,
        "input_path": str(src),
        "output_path": str(dst),
        "codec": chosen_codec,
        "filters": filters,
        "command": argv,
        "probe": probe if probe.get("ok") else None,
    }


def _oscillator(waveform: str, phase: float, rng: random.Random) -> float:
    """Compute one sample in [-1.0, 1.0] for the given waveform and phase (radians)."""
    if waveform == "sine":
        return math.sin(phase)
    frac = (phase / (2.0 * math.pi)) % 1.0
    if waveform == "square":
        return 1.0 if frac < 0.5 else -1.0
    if waveform == "saw":
        return 2.0 * frac - 1.0
    if waveform == "triangle":
        return 4.0 * abs(frac - 0.5) - 1.0
    if waveform == "noise":
        return rng.uniform(-1.0, 1.0)
    raise ValueError(f"Unsupported waveform: {waveform}")


def _synth_samples(
    preset: str,
    *,
    duration_sec: float | None,
    frequency_hz: float | None,
    end_frequency_hz: float | None,
    waveform: str,
    attack_sec: float | None,
    release_sec: float | None,
    volume: float,
    sample_rate: int,
    seed: int | None,
) -> tuple[list[float], float]:
    """Generate mono float samples in [-1.0, 1.0] for a procedural SFX preset."""
    rng = random.Random(seed)
    preset_key = preset.lower().strip()

    defaults: dict[str, dict[str, float | str]] = {
        "click": {"dur": 0.06, "f0": 1200.0, "f1": 380.0, "atk": 0.002, "rel": 0.05},
        "chime": {"dur": 0.65, "f0": 880.0, "f1": 880.0, "atk": 0.006, "rel": 0.60},
        "whoosh": {"dur": 0.50, "f0": 250.0, "f1": 1600.0, "atk": 0.18, "rel": 0.25},
        "thud": {"dur": 0.28, "f0": 145.0, "f1": 40.0, "atk": 0.004, "rel": 0.24},
        "laser": {"dur": 0.25, "f0": 1400.0, "f1": 200.0, "atk": 0.003, "rel": 0.20},
        "coin": {"dur": 0.36, "f0": 987.77, "f1": 1318.51, "atk": 0.004, "rel": 0.26},
        "custom": {"dur": 0.30, "f0": 440.0, "f1": 440.0, "atk": 0.01, "rel": 0.10},
    }
    if preset_key not in defaults:
        raise ValueError(
            f"Unknown preset {preset!r}. Choose from: {', '.join(sorted(defaults))}"
        )

    cfg = defaults[preset_key]
    dur = float(duration_sec if duration_sec is not None else cfg["dur"])
    f0 = float(frequency_hz if frequency_hz is not None else cfg["f0"])
    f1 = float(end_frequency_hz if end_frequency_hz is not None else cfg["f1"])
    atk = float(attack_sec if attack_sec is not None else cfg["atk"])
    rel = float(release_sec if release_sec is not None else cfg["rel"])

    if dur <= 0 or dur > 30.0:
        raise ValueError(f"duration_sec must be in (0, 30], got {dur}")
    if f0 <= 0 or f1 <= 0:
        raise ValueError("frequency_hz and end_frequency_hz must be > 0")

    n_samples = max(1, int(round(dur * sample_rate)))
    out: list[float] = [0.0] * n_samples
    phase = 0.0
    lp_state = 0.0
    lp_state2 = 0.0

    for i in range(n_samples):
        t = i / sample_rate
        progress = i / max(1, n_samples - 1)

        # Attack/release envelope
        env = 1.0
        if atk > 0 and t < atk:
            env *= t / atk
        if rel > 0 and (dur - t) < rel:
            env *= max(0.0, (dur - t) / rel)

        if preset_key == "click":
            freq = f0 * ((f1 / f0) ** min(1.0, progress * 3.0))
            phase += 2.0 * math.pi * freq / sample_rate
            decay = math.exp(-t * 55.0)
            transient = rng.uniform(-1.0, 1.0) * math.exp(-t * 140.0) * 0.45
            sample = (math.sin(phase) * 0.75 + transient) * decay * env
        elif preset_key == "chime":
            phase += 2.0 * math.pi * f0 / sample_rate
            decay1 = math.exp(-t * 4.5)
            decay2 = math.exp(-t * 7.5)
            decay3 = math.exp(-t * 11.0)
            sample = (
                0.60 * math.sin(phase) * decay1
                + 0.28 * math.sin(phase * 2.0) * decay2
                + 0.12 * math.sin(phase * 3.01) * decay3
            ) * env
        elif preset_key == "whoosh":
            bell = math.sin(math.pi * progress) ** 1.4
            cutoff = f0 + (f1 - f0) * math.sin(math.pi * progress)
            alpha = min(0.95, max(0.01, (2.0 * math.pi * cutoff) / (sample_rate + 2.0 * math.pi * cutoff)))
            noise = rng.uniform(-1.0, 1.0)
            lp_state += alpha * (noise - lp_state)
            lp_state2 += alpha * (lp_state - lp_state2)
            sample = lp_state2 * bell * env * 2.2
        elif preset_key == "thud":
            freq = f0 * ((f1 / f0) ** (progress ** 0.55))
            phase += 2.0 * math.pi * freq / sample_rate
            decay = math.exp(-t * 13.0)
            noise = rng.uniform(-1.0, 1.0)
            lp_state += 0.12 * (noise - lp_state)
            impact = lp_state * math.exp(-t * 40.0) * 0.65
            sample = (math.sin(phase) * decay * 0.85 + impact) * env
        elif preset_key == "laser":
            freq = f0 * ((f1 / f0) ** progress)
            phase += 2.0 * math.pi * freq / sample_rate
            decay = math.exp(-t * 5.0)
            sample = (0.65 * _oscillator("saw", phase, rng) + 0.35 * math.sin(phase)) * decay * env
        elif preset_key == "coin":
            note_freq = f0 if t < min(0.085, dur * 0.3) else f1
            phase += 2.0 * math.pi * note_freq / sample_rate
            decay = math.exp(-max(0.0, t - 0.08) * 6.5)
            sample = (0.6 * _oscillator("triangle", phase, rng) + 0.4 * math.sin(phase * 2.0)) * decay * env
        else:
            freq = f0 + (f1 - f0) * progress
            phase += 2.0 * math.pi * freq / sample_rate
            sample = _oscillator(waveform, phase, rng) * env

        out[i] = max(-1.0, min(1.0, sample * volume))

    return out, dur


def _write_wav_16bit(path: Path, samples: list[float], sample_rate: int, channels: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        if channels == 1:
            packed = struct.pack(f"<{len(samples)}h", *(int(round(s * 32767.0)) for s in samples))
        else:
            interleaved: list[int] = []
            for s in samples:
                val = int(round(s * 32767.0))
                interleaved.append(val)
                interleaved.append(val)
            packed = struct.pack(f"<{len(interleaved)}h", *interleaved)
        wf.writeframes(packed)


@mcp.tool()
def generate_sfx_tone(
    output_path: str,
    preset: str = "click",
    duration_sec: float | None = None,
    frequency_hz: float | None = None,
    end_frequency_hz: float | None = None,
    waveform: str = "sine",
    attack_sec: float | None = None,
    release_sec: float | None = None,
    volume: float = 0.8,
    sample_rate: int = 44100,
    channels: int = 1,
    seed: int | None = 42,
) -> dict[str, Any]:
    """Generate procedural game SFX (click, chime, whoosh, thud, laser, coin, or custom waveform) as .wav or .ogg."""
    if not (0.0 <= volume <= 1.0):
        return {"ok": False, "error": f"volume must be in [0.0, 1.0], got {volume}"}
    if not (8000 <= sample_rate <= 192000):
        return {"ok": False, "error": f"sample_rate must be in [8000, 192000], got {sample_rate}"}
    if channels not in (1, 2):
        return {"ok": False, "error": f"channels must be 1 or 2, got {channels}"}

    dst = _resolve_path(output_path)
    try:
        samples, actual_dur = _synth_samples(
            preset,
            duration_sec=duration_sec,
            frequency_hz=frequency_hz,
            end_frequency_hz=end_frequency_hz,
            waveform=waveform,
            attack_sec=attack_sec,
            release_sec=release_sec,
            volume=volume,
            sample_rate=sample_rate,
            seed=seed,
        )
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}

    ext = dst.suffix.lower()
    if ext in ("", ".wav"):
        if ext == "":
            dst = dst.with_suffix(".wav")
        _write_wav_16bit(dst, samples, sample_rate, channels)
    else:
        ffmpeg_bin = _find_binary("FFMPEG_BIN", "ffmpeg")
        if not ffmpeg_bin:
            return {
                "ok": False,
                "error": f"ffmpeg is required to encode {ext} output (use .wav for pure-Python output)",
            }
        dst.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_wav = Path(tmpdir) / "synth.wav"
            _write_wav_16bit(tmp_wav, samples, sample_rate, channels)
            _, codec_args = _audio_codec_args(dst)
            argv = [
                ffmpeg_bin,
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(tmp_wav),
                *codec_args,
                str(dst),
            ]
            try:
                proc = _run_cmd(argv, timeout=60)
            except (OSError, subprocess.SubprocessError) as exc:
                return {"ok": False, "error": f"Failed to encode {ext}: {exc}"}
            if proc.returncode != 0 or not dst.is_file():
                return {
                    "ok": False,
                    "error": f"ffmpeg failed with code {proc.returncode}",
                    "stderr": _cap_text(proc.stderr),
                }

    return {
        "ok": True,
        "output_path": str(dst),
        "preset": preset.lower().strip(),
        "duration_sec": round(actual_dur, 6),
        "sample_rate": sample_rate,
        "channels": channels,
        "frames": len(samples),
        "size_bytes": dst.stat().st_size,
    }


@mcp.tool()
def mix_audio(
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
    """Mix/layer multiple audio tracks with per-track gain_db and offset_sec into .wav or .ogg."""
    ffmpeg_bin = _find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return {"ok": False, "error": "ffmpeg binary not found on PATH or FFMPEG_BIN"}
    if not tracks:
        return {"ok": False, "error": "tracks must be a non-empty list of {path, gain_db?, offset_sec?}"}
    if duration_mode not in ("longest", "shortest", "first"):
        return {"ok": False, "error": f"duration_mode must be longest, shortest, or first; got {duration_mode!r}"}
    if channels not in (1, 2):
        return {"ok": False, "error": f"channels must be 1 or 2, got {channels}"}

    dst = _resolve_path(output_path)
    resolved_tracks: list[tuple[Path, float, float]] = []
    for idx, entry in enumerate(tracks):
        if not isinstance(entry, dict) or not entry.get("path"):
            return {"ok": False, "error": f"Track {idx} must be a dict containing 'path'"}
        tpath = _resolve_path(str(entry["path"]))
        if not tpath.is_file():
            return {"ok": False, "error": f"Track {idx} file not found: {tpath}"}
        gain_db = float(entry.get("gain_db", 0.0))
        offset_sec = float(entry.get("offset_sec", 0.0))
        if offset_sec < 0:
            return {"ok": False, "error": f"Track {idx} offset_sec must be >= 0, got {offset_sec}"}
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

    chosen_codec, codec_args = _audio_codec_args(dst, codec=codec, quality=quality)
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
        proc = _run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        if collides and actual_dst.exists():
            actual_dst.unlink(missing_ok=True)
        return {"ok": False, "error": f"ffmpeg timed out after {timeout}s"}
    except OSError as exc:
        return {"ok": False, "error": f"Failed to run ffmpeg: {exc}"}

    if proc.returncode != 0 or not actual_dst.is_file():
        if collides and actual_dst.exists():
            actual_dst.unlink(missing_ok=True)
        return {
            "ok": False,
            "error": f"ffmpeg mix failed with code {proc.returncode}",
            "stderr": _cap_text(proc.stderr),
            "command": argv,
        }

    if collides:
        actual_dst.replace(dst)

    probe = _probe_media_internal(dst, timeout=30)
    return {
        "ok": True,
        "output_path": str(dst),
        "track_count": len(resolved_tracks),
        "duration_mode": duration_mode,
        "codec": chosen_codec,
        "command": argv,
        "probe": probe if probe.get("ok") else None,
    }


@mcp.tool()
def convert_to_ogv(
    input_path: str,
    output_path: str,
    quality: int = 8,
    framerate: float | None = None,
    keep_audio: bool = False,
    post_filter: str | None = None,
    timeout: int = 180,
) -> dict[str, Any]:
    """Convert MP4/WebM video or a PNG frame sequence (directory or printf pattern) to Godot-loadable Ogg Theora (.ogv) and verify stream integrity."""
    ffmpeg_bin = _find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return {"ok": False, "error": "ffmpeg binary not found on PATH or FFMPEG_BIN"}
    if not (0 <= quality <= 10):
        return {"ok": False, "error": f"quality must be in 0..10 (default 8), got {quality}"}
    if framerate is not None and framerate <= 0:
        return {"ok": False, "error": f"framerate must be > 0, got {framerate}"}

    vf_filters: list[str] = []
    if post_filter and post_filter != "off":
        key = POST_ALIASES.get(post_filter, post_filter)
        if key not in POST_FILTERS:
            return {
                "ok": False,
                "error": f"post_filter must be off, denoise, hqdn3d, or nlmeans; got {post_filter!r}",
            }
        vf_filters.append(POST_FILTERS[key])

    dst = _resolve_path(output_path)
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
            return {"ok": False, "error": f"No PNG files found in directory: {resolved_in}"}
        fps = framerate if framerate is not None else 12.0
        argv.extend(["-framerate", f"{fps:g}", "-pattern_type", "glob", "-i", str(resolved_in / "*.png")])
    elif resolved_in.is_file():
        argv.extend(["-i", str(resolved_in)])
        if framerate is not None:
            vf_filters.append(f"fps={framerate:g}")
    else:
        return {"ok": False, "error": f"Input path not found: {resolved_in}"}

    if vf_filters:
        argv.extend(["-vf", ",".join(vf_filters)])

    argv.extend(["-c:v", "libtheora", "-q:v", str(quality)])
    if keep_audio and input_mode == "video":
        argv.extend(["-c:a", "libvorbis", "-q:a", "5"])
    else:
        argv.append("-an")
    argv.append(str(dst))

    try:
        proc = _run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"ffmpeg timed out after {timeout}s"}
    except OSError as exc:
        return {"ok": False, "error": f"Failed to run ffmpeg: {exc}"}

    if proc.returncode != 0 or not dst.is_file():
        return {
            "ok": False,
            "error": f"ffmpeg OGV conversion failed with code {proc.returncode}",
            "stderr": _cap_text(proc.stderr),
            "command": argv,
        }

    probe = _probe_media_internal(dst, count_frames=True, timeout=60)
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
        return {
            "ok": False,
            "error": "Converted OGV failed ffprobe stream integrity verification",
            "output_path": str(dst),
            "verified": False,
            "probe": probe,
            "command": argv,
        }

    return {
        "ok": True,
        "input_path": str(resolved_in),
        "input_mode": input_mode,
        "output_path": str(dst),
        "quality": quality,
        "verified": True,
        "stream": video,
        "size_bytes": dst.stat().st_size,
        "command": argv,
    }


@mcp.tool()
def extract_frames(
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
    """Extract video frames to an output directory using FFmpeg."""
    ffmpeg_bin = _find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return {"ok": False, "error": "ffmpeg binary not found on PATH or FFMPEG_BIN"}

    src = _resolve_path(input_path)
    out_dir = _resolve_path(output_dir)
    if not src.is_file():
        return {"ok": False, "error": f"Input video not found: {src}"}
    fmt = image_format.lower().lstrip(".")
    if fmt not in ("png", "jpg", "jpeg", "webp"):
        return {"ok": False, "error": f"Unsupported image_format: {image_format!r}"}
    if fps is not None and fps <= 0:
        return {"ok": False, "error": f"fps must be > 0, got {fps}"}
    if max_frames is not None and max_frames <= 0:
        return {"ok": False, "error": f"max_frames must be > 0, got {max_frames}"}

    out_dir.mkdir(parents=True, exist_ok=True)
    pattern = out_dir / f"{prefix}%04d.{fmt}"

    argv = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"]
    if start_sec is not None:
        if start_sec < 0:
            return {"ok": False, "error": f"start_sec must be >= 0, got {start_sec}"}
        argv.extend(["-ss", f"{start_sec:g}"])
    argv.extend(["-i", str(src)])
    if duration_sec is not None:
        if duration_sec <= 0:
            return {"ok": False, "error": f"duration_sec must be > 0, got {duration_sec}"}
        argv.extend(["-t", f"{duration_sec:g}"])
    if fps is not None:
        argv.extend(["-vf", f"fps={fps:g}"])
    if max_frames is not None:
        argv.extend(["-frames:v", str(max_frames)])
    argv.append(str(pattern))

    try:
        proc = _run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"ffmpeg timed out after {timeout}s"}
    except OSError as exc:
        return {"ok": False, "error": f"Failed to run ffmpeg: {exc}"}

    if proc.returncode != 0:
        return {
            "ok": False,
            "error": f"ffmpeg frame extraction failed with code {proc.returncode}",
            "stderr": _cap_text(proc.stderr),
            "command": argv,
        }

    extracted = sorted(str(p) for p in out_dir.glob(f"{prefix}*.{fmt}"))
    max_listed = 200
    return {
        "ok": True,
        "input_path": str(src),
        "output_dir": str(out_dir),
        "frame_count": len(extracted),
        "frames": extracted[:max_listed],
        "frames_truncated": len(extracted) > max_listed,
        "command": argv,
    }


@mcp.tool()
def make_contact_sheet(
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
    """Build a thumbnail contact sheet image from a video file or directory of PNG frames via FFmpeg."""
    ffmpeg_bin = _find_binary("FFMPEG_BIN", "ffmpeg")
    if not ffmpeg_bin:
        return {"ok": False, "error": "ffmpeg binary not found on PATH or FFMPEG_BIN"}
    if cols <= 0:
        return {"ok": False, "error": f"cols must be > 0, got {cols}"}
    if rows is not None and rows <= 0:
        return {"ok": False, "error": f"rows must be > 0, got {rows}"}
    if thumb_width <= 0:
        return {"ok": False, "error": f"thumb_width must be > 0, got {thumb_width}"}
    if padding < 0:
        return {"ok": False, "error": f"padding must be >= 0, got {padding}"}
    if fps is not None and fps <= 0:
        return {"ok": False, "error": f"fps must be > 0, got {fps}"}

    src = _resolve_path(input_path)
    dst = _resolve_path(output_path)
    if not src.exists():
        return {"ok": False, "error": f"Input path not found: {src}"}

    estimated_frames: int | None = None
    argv = [ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error"]

    if src.is_dir():
        pngs = sorted(src.glob("*.png"))
        if not pngs:
            return {"ok": False, "error": f"No PNG files found in directory: {src}"}
        estimated_frames = len(pngs)
        argv.extend(["-pattern_type", "glob", "-i", str(src / "*.png")])
    elif src.is_file():
        argv.extend(["-i", str(src)])
        probe = _probe_media_internal(src, count_frames=True, timeout=30)
        if probe.get("ok") and probe.get("video"):
            nb = probe["video"].get("nb_frames")
            dur = probe.get("duration_sec")
            if fps is not None and dur:
                estimated_frames = max(1, int(math.ceil(dur * fps)))
            elif nb:
                estimated_frames = int(nb)
    else:
        return {"ok": False, "error": f"Unsupported input path: {src}"}

    if rows is None:
        cap = max_frames if max_frames is not None else min(estimated_frames or (cols * 4), cols * 8)
        target_count = max(1, min(cap, estimated_frames or cap))
        actual_rows = max(1, math.ceil(target_count / cols))
    else:
        actual_rows = rows
        target_count = max_frames if max_frames is not None else cols * actual_rows

    vf_parts: list[str] = []
    if fps is not None and src.is_file():
        vf_parts.append(f"fps={fps:g}")
    vf_parts.append(f"scale={thumb_width}:-1:flags=lanczos")
    vf_parts.append(f"tile={cols}x{actual_rows}:padding={padding}:margin={padding}:color={background}")

    dst.parent.mkdir(parents=True, exist_ok=True)
    argv.extend(["-vf", ",".join(vf_parts), "-frames:v", "1", str(dst)])

    try:
        proc = _run_cmd(argv, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"ffmpeg timed out after {timeout}s"}
    except OSError as exc:
        return {"ok": False, "error": f"Failed to run ffmpeg: {exc}"}

    if proc.returncode != 0 or not dst.is_file():
        return {
            "ok": False,
            "error": f"ffmpeg contact sheet failed with code {proc.returncode}",
            "stderr": _cap_text(proc.stderr),
            "command": argv,
        }

    out_probe = _probe_media_internal(dst, timeout=30)
    video = out_probe.get("video") if out_probe.get("ok") else None
    return {
        "ok": True,
        "input_path": str(src),
        "output_path": str(dst),
        "cols": cols,
        "rows": actual_rows,
        "thumb_width": thumb_width,
        "width": video.get("width") if video else None,
        "height": video.get("height") if video else None,
        "size_bytes": dst.stat().st_size,
        "command": argv,
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")
