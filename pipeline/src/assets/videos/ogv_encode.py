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
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

DEFAULT_QUALITY = 8

# `--post denoise` is hqdn3d. nlmeans is the heavier CPU filter.
POST_FILTERS = {
    "hqdn3d": "hqdn3d=4:3:6:4.5",
    "nlmeans": "nlmeans=s=1.0:p=7:r=15",
}
POST_ALIASES = {"denoise": "hqdn3d"}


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


def resolve_post(name: str | None) -> str | None:
    """``denoise`` means hqdn3d. ``off`` and empty mean no post file."""
    if name is None or name == "off":
        return None
    key = POST_ALIASES.get(name, name)
    if key not in POST_FILTERS:
        raise ValueError(f"post must be off, denoise, hqdn3d or nlmeans, got {name!r}")
    return key


def post_ogv_path(ogv: Path) -> Path:
    """The denoised sibling. The raw ``.ogv`` keeps its name."""
    return ogv.with_name(f"{ogv.stem}.post.ogv")


def post_argv(mp4: Path, ogv: Path, name: str, quality: int = DEFAULT_QUALITY) -> list[str]:
    """Theora encode with a CPU denoise filter in front of the codec."""
    filt = POST_FILTERS[name]
    return [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(mp4),
        "-vf",
        filt,
        "-c:v",
        "libtheora",
        "-q:v",
        str(quality),
        "-an",
        str(ogv),
    ]


def convert_post(mp4: Path, ogv: Path, name: str, quality: int = DEFAULT_QUALITY) -> list[str]:
    """Write the denoised ``.ogv``. Does not replace the raw encode."""
    argv = post_argv(mp4, ogv, name, quality)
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


def crossfade_frames(frames: list[Image.Image], n: int) -> list[Image.Image]:
    """Blend the last ``n`` frames toward frame 0 so the clip can loop.

    Frame 0 is left as the still match. The last frame becomes a copy of frame 0.
    Frames before the tail are unchanged. ``n`` must be at least 1 and shorter
    than the clip.
    """
    if n < 1 or n >= len(frames):
        raise ValueError(f"loop crossfade n must be in 1..{len(frames) - 1}, got {n}")
    out = [frame.copy() for frame in frames]
    opening = frames[0].convert("RGB")
    length = len(frames)
    for step in range(n):
        toward = (step + 1) / n
        tail = frames[length - n + step].convert("RGB")
        out[length - n + step] = Image.blend(tail, opening, toward)
    return out


def crossfade_mp4(mp4: Path, n: int) -> None:
    """Rewrite ``mp4`` so its last ``n`` frames dissolve into its first frame. CPU only."""
    if n <= 0:
        return
    probe = probe_video(mp4)
    with tempfile.TemporaryDirectory() as raw:
        tmp = Path(raw)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(mp4),
                str(tmp / "f%04d.png"),
            ],
            check=True,
        )
        paths = sorted(tmp.glob("f*.png"))
        if not paths:
            raise RuntimeError(f"ffmpeg extracted no frames from {mp4}")
        opened = [Image.open(path).convert("RGB") for path in paths]
        blended = crossfade_frames(opened, n)
        for path, image in zip(paths, blended, strict=True):
            image.save(path)
        start = int(paths[0].stem.removeprefix("f"))
        looped = tmp / "looped.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-framerate",
                f"{probe.fps:.6f}",
                "-start_number",
                str(start),
                "-i",
                str(tmp / "f%04d.png"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(looped),
            ],
            check=True,
        )
        mp4.write_bytes(looped.read_bytes())
