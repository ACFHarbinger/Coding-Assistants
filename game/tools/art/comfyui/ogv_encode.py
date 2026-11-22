#!/usr/bin/env python3
"""The one pinned mp4-to-ogv conversion step for clip takes (T90, #98/#111).

Godot 4.7.2 loads only Theora/Vorbis `.ogv` (docs/planning/godot-video-support-check.md),
so every generator mp4 is converted once, here, with one documented command:

    ffmpeg -y -hide_banner -loglevel error -i IN.mp4 -c:v libtheora -q:v 8 -an OUT.ogv

Quality default `-q:v 8`, measured on take 1 (`measured-cut_blade-ready_seed7_fast.mp4`,
480x640, 16 fps, 65 frames, 0.90 MB): q3 0.24 MB / PSNR 32.1 dB, q5 0.46 MB / 35.0 dB,
q8 1.15 MB / 38.7 dB, q10 1.95 MB / 40.6 dB (PSNR vs the mp4). q8 is kept: beyond it
+1.8 dB costs +70% size, below it flat cel gradients and line edges visibly soften;
q8 also matches the take-1 file already on disk. Per-take acceptance is decided by
`clip_metrics.score_take` gates (T89), not by this constant. Audio is dropped (`-an`):
the pilot carries a Vorbis track but audibility was never verified (P0-4 check).

GPU-free. `probe_video` shells out to ffprobe.
"""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

DEFAULT_QUALITY = 8


@dataclass
class VideoProbe:
    width: int
    height: int
    frames: int
    fps: float


def ogv_argv(mp4: Path, ogv: Path, quality: int = DEFAULT_QUALITY) -> list[str]:
    """The pinned ffmpeg command for the engine-loadable file."""
    return [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(mp4),
        "-c:v",
        "libtheora",
        "-q:v",
        str(quality),
        "-an",
        str(ogv),
    ]


def convert_mp4_to_ogv(mp4: Path, ogv: Path, quality: int = DEFAULT_QUALITY) -> list[str]:
    """Encode `mp4` to `ogv`; returns the argv used. Raises when ffmpeg writes nothing."""
    argv = ogv_argv(mp4, ogv, quality)
    subprocess.run(argv, check=True)
    if not ogv.is_file():
        raise RuntimeError(f"ffmpeg wrote no ogv at {ogv}")
    return argv


def probe_video(path: Path) -> VideoProbe:
    """width/height/frames/fps from ffprobe (video stream 0)."""
    argv = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-count_frames",
        "-show_entries",
        "stream=width,height,nb_read_frames,r_frame_rate",
        "-of",
        "json",
        str(path),
    ]
    out = subprocess.run(argv, check=True, capture_output=True, text=True).stdout
    streams = json.loads(out).get("streams", [])
    if not streams:
        raise RuntimeError(f"no video stream in {path}")
    stream = streams[0]
    num, _, den = str(stream.get("r_frame_rate", "0/1")).partition("/")
    fps = float(num) / float(den or 1)
    return VideoProbe(
        width=int(stream["width"]),
        height=int(stream["height"]),
        # ogv containers often lack nb_frames; -count_frames gives nb_read_frames
        frames=int(stream.get("nb_read_frames") or stream.get("nb_frames") or 0),
        fps=fps,
    )
