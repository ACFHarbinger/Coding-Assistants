"""Tiny ffmpeg lavfi clip helpers shared by the montage and idle-loop tests."""

import shutil
import subprocess
from pathlib import Path

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def make_clip(path: Path, size=(96, 128), frames=8, fps=16) -> Path:
    """Write an 8-frame Theora testsrc clip of the given (w, h)."""
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"testsrc=size={size[0]}x{size[1]}:rate={fps}",
            "-frames:v",
            str(frames),
            "-c:v",
            "libtheora",
            "-q:v",
            "7",
            "-an",
            str(path),
        ],
        check=True,
    )
    return path


def probe(path: Path) -> tuple[int, int, int]:
    """(width, height, frame count) of the first video stream."""
    raw = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-count_frames",
            "-show_entries",
            "stream=width,height,nb_read_frames",
            "-of",
            "csv=p=0",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    w, h, n = raw.split(",")
    return int(w), int(h), int(n)
