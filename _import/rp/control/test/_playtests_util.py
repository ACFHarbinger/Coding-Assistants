"""Shared helpers for the Playtests tests: synthetic media made at test time, nothing committed."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from src.artlab.png_edit import encode_png

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "playtests"
SAMPLE_JSONL = FIXTURES / "telemetry_sample.jsonl"

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def make_png(path: Path, colour: tuple[int, int, int] = (9, 8, 7)) -> Path:
    path.write_bytes(encode_png(2, 2, 3, [bytearray(colour * 2), bytearray(colour * 2)]))
    return path


def make_video(path: Path, seconds: float = 1.0, codec: str = "libx264") -> Path:
    """Tiny synthetic clip; rate 1 fps for long ones so it stays fast."""
    rate = 10 if seconds <= 5 else 1
    args = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=size=64x48:rate={rate}:duration={seconds}"]
    if path.suffix == ".mp4":
        args += ["-pix_fmt", "yuv420p", "-c:v", codec]
    else:
        args += ["-c:v", "libvpx"]
    subprocess.run([*args, str(path)], check=True, timeout=120)
    return path


def jsonl_lines(*events: dict) -> bytes:
    import json

    return ("\n".join(json.dumps(e) for e in events) + "\n").encode()
