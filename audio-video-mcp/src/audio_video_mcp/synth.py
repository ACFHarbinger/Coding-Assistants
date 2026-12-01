"""Pure-Python procedural SFX synthesizer and WAV/encoded audio writer."""

from __future__ import annotations

import math
import random
import struct
import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

from mcp_common import error_response, ok_response

from audio_video_mcp.media import (
    SFX_PRESETS,
    audio_codec_args,
    cap_text,
    find_binary,
    resolve_path,
    run_cmd,
)


def oscillator(waveform: str, phase: float, rng: random.Random) -> float:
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


def synth_samples(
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

    if preset_key not in SFX_PRESETS:
        raise ValueError(
            f"Unknown preset {preset!r}. Choose from: {', '.join(sorted(SFX_PRESETS))}"
        )

    cfg = SFX_PRESETS[preset_key]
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
            alpha = min(
                0.95,
                max(
                    0.01,
                    (2.0 * math.pi * cutoff) / (sample_rate + 2.0 * math.pi * cutoff),
                ),
            )
            noise = rng.uniform(-1.0, 1.0)
            lp_state += alpha * (noise - lp_state)
            lp_state2 += alpha * (lp_state - lp_state2)
            sample = lp_state2 * bell * env * 2.2
        elif preset_key == "thud":
            freq = f0 * ((f1 / f0) ** (progress**0.55))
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
            sample = (
                (0.65 * oscillator("saw", phase, rng) + 0.35 * math.sin(phase))
                * decay
                * env
            )
        elif preset_key == "coin":
            note_freq = f0 if t < min(0.085, dur * 0.3) else f1
            phase += 2.0 * math.pi * note_freq / sample_rate
            decay = math.exp(-max(0.0, t - 0.08) * 6.5)
            sample = (
                (0.6 * oscillator("triangle", phase, rng) + 0.4 * math.sin(phase * 2.0))
                * decay
                * env
            )
        else:
            freq = f0 + (f1 - f0) * progress
            phase += 2.0 * math.pi * freq / sample_rate
            sample = oscillator(waveform, phase, rng) * env

        out[i] = max(-1.0, min(1.0, sample * volume))

    return out, dur


def write_wav_16bit(
    path: Path, samples: list[float], sample_rate: int, channels: int
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        if channels == 1:
            packed = struct.pack(
                f"<{len(samples)}h", *(int(round(s * 32767.0)) for s in samples)
            )
        else:
            interleaved: list[int] = []
            for s in samples:
                val = int(round(s * 32767.0))
                interleaved.append(val)
                interleaved.append(val)
            packed = struct.pack(f"<{len(interleaved)}h", *interleaved)
        wf.writeframes(packed)


def generate_sfx_tone_impl(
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
    if not (0.0 <= volume <= 1.0):
        return error_response(f"volume must be in [0.0, 1.0], got {volume}")
    if not (8000 <= sample_rate <= 192000):
        return error_response(
            f"sample_rate must be in [8000, 192000], got {sample_rate}"
        )
    if channels not in (1, 2):
        return error_response(f"channels must be 1 or 2, got {channels}")

    dst = resolve_path(output_path)
    try:
        samples, actual_dur = synth_samples(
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
        return error_response(str(exc))

    ext = dst.suffix.lower()
    if ext in ("", ".wav"):
        if ext == "":
            dst = dst.with_suffix(".wav")
        write_wav_16bit(dst, samples, sample_rate, channels)
    else:
        ffmpeg_bin = find_binary("FFMPEG_BIN", "ffmpeg")
        if not ffmpeg_bin:
            return error_response(
                f"ffmpeg is required to encode {ext} output (use .wav for pure-Python output)"
            )
        dst.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_wav = Path(tmpdir) / "synth.wav"
            write_wav_16bit(tmp_wav, samples, sample_rate, channels)
            _, codec_args = audio_codec_args(dst)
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
                proc = run_cmd(argv, timeout=60)
            except (OSError, subprocess.SubprocessError) as exc:
                return error_response(f"Failed to encode {ext}: {exc}")
            if proc.returncode != 0 or not dst.is_file():
                return error_response(
                    f"ffmpeg failed with code {proc.returncode}",
                    stderr=cap_text(proc.stderr),
                )

    return ok_response(
        output_path=str(dst),
        preset=preset.lower().strip(),
        duration_sec=round(actual_dur, 6),
        sample_rate=sample_rate,
        channels=channels,
        frames=len(samples),
        size_bytes=dst.stat().st_size,
    )
