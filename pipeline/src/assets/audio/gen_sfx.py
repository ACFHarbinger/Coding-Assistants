#!/usr/bin/env python3
"""Procedural SFX kit generator for Rogue Play (#151).

Synthesizes the ten UI/combat sounds in ``game/assets/audio/sfx/`` as
16-bit mono WAV (22050 Hz) using only the stdlib (``wave`` + ``math``) —
no downloads, no installs, no samples. Each sound is a small jsfxr-style
recipe: oscillators with pitch envelopes, noise bursts, and exponential
decays. Rerun to regenerate; output is deterministic.

    python3 pipeline/src/assets/audio/gen_sfx.py
"""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

SR = 22050
OUT = Path(__file__).resolve().parents[4] / "game" / "assets" / "audio" / "sfx"


def env_exp(t: float, decay: float) -> float:
    return math.exp(-t / max(decay, 1e-4))


def sine(freq: float, t: float) -> float:
    return math.sin(2.0 * math.pi * freq * t)


def square(freq: float, t: float) -> float:
    return 1.0 if sine(freq, t) >= 0.0 else -1.0


def noise(t: float, seed: int) -> float:
    # deterministic cheap hash noise
    x = math.sin(t * 12345.678 + seed * 0.6180339887) * 43758.5453
    return 2.0 * (x - math.floor(x)) - 1.0


def render(seconds: float, fn) -> list[float]:
    n = int(SR * seconds)
    return [fn(i / SR) for i in range(n)]


def save(name: str, samples: list[float]) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.wav"
    peak = max(1e-6, max(abs(s) for s in samples))
    scale = 0.89 / peak  # headroom
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s * scale)) * 32767)) for s in samples))
    return path


def click(t: float) -> float:
    f = 1800.0 * env_exp(t, 0.012) + 900.0
    return 0.7 * sine(f, t) * env_exp(t, 0.018) + 0.3 * noise(t, 1) * env_exp(t, 0.008)


def hover(t: float) -> float:
    f = 700.0 + 120.0 * sine(6.0, t)
    return 0.5 * sine(f, t) * env_exp(t, 0.05)


def card_draw(t: float) -> float:
    f = 300.0 + 500.0 * env_exp(t, 0.05)
    return 0.6 * square(f, t) * env_exp(t, 0.06) + 0.25 * noise(t, 2) * env_exp(t, 0.04)


def card_play(t: float) -> float:
    f = 520.0 - 260.0 * env_exp(t, 0.07)
    thump = 0.8 * sine(f, t) * env_exp(t, 0.09)
    snap = 0.4 * noise(t, 3) * env_exp(t, 0.012)
    return thump + snap


def hit(t: float) -> float:
    f = 220.0 - 160.0 * env_exp(t, 0.06)
    return 0.9 * sine(f, t) * env_exp(t, 0.08) + 0.5 * noise(t, 4) * env_exp(t, 0.02)


def block(t: float) -> float:
    f = 140.0 + 60.0 * env_exp(t, 0.05)
    return 0.8 * square(f, t) * env_exp(t, 0.10) + 0.2 * noise(t, 5) * env_exp(t, 0.03)


def heal(t: float) -> float:
    f = 620.0 + 380.0 * (t / 0.45)
    return 0.6 * sine(f, t) * env_exp(t, 0.22) + 0.3 * sine(2 * f, t) * env_exp(t, 0.15)


def coin(t: float) -> float:
    f = 1320.0 if t < 0.06 else 1760.0
    return 0.6 * sine(f, t) * env_exp(t, 0.14) + 0.3 * sine(2 * f, t) * env_exp(t, 0.08)


def victory(t: float) -> float:
    notes = [523.25, 659.25, 783.99, 1046.5]  # C5 E5 G5 C6
    seg = 0.16
    i = min(int(t / seg), len(notes) - 1)
    f = notes[i]
    lt = t - i * seg
    return 0.6 * (sine(f, lt) + 0.4 * sine(2 * f, lt)) * env_exp(lt, 0.12)


def defeat(t: float) -> float:
    f = 392.0 - 200.0 * (t / 0.7)
    return 0.6 * (sine(f, t) + 0.3 * square(f / 2, t)) * env_exp(t, 0.35)


RECIPES = {
    "click": (0.08, click),
    "hover": (0.12, hover),
    "card_draw": (0.25, card_draw),
    "card_play": (0.30, card_play),
    "hit": (0.30, hit),
    "block": (0.35, block),
    "heal": (0.45, heal),
    "coin": (0.40, coin),
    "victory": (0.68, victory),
    "defeat": (0.75, defeat),
}


def main() -> int:
    for name, (seconds, fn) in RECIPES.items():
        path = save(name, render(seconds, fn))
        print(f"{name}: {path.relative_to(Path(__file__).resolve().parents[4])} ({seconds:.2f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
