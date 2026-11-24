#!/usr/bin/env python3
"""Build ``roster-<subject>-montage.ogv`` review grids from roster idle takes.

CPU only. Each tile is a labelled idle take (prompt and seed, e.g.
``shield-guard_alert s11``) scaled to a fixed width, stacked with ffmpeg ``xstack``
in a uniform grid and written as Theora without audio. ``<take>.loop.ogv`` is
preferred; a take with no loop file falls back to its plain ``*_fast.ogv``.
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
from pathlib import Path

SUBJECTS = ("strike", "block", "advance")
COLUMNS = 4
TILE_WIDTH = 240
QUALITY = 7
FONT_SIZE = 16
LABEL_X = 6
LABEL_Y = 6

_LABEL_RE = re.compile(r"^[a-z]+_(?P<prompt>.+?)_seed(?P<seed>\d+)(?:_fast)?$")


def label_for(path: Path) -> str:
    """``strike_blade-guard_idle-alert_seed11_fast.loop.ogv`` -> ``blade-guard_alert s11``."""
    stem = path.name.removesuffix(".ogv").removesuffix(".loop")
    m = _LABEL_RE.match(stem)
    if not m:
        return stem
    prompt = m["prompt"].replace("_idle-", "_")
    return f"{prompt} s{m['seed']}"


def pick_clips(clips_root: Path, subject: str) -> list[Path]:
    """Loop file per take when present, else the plain ``*_fast.ogv``; sorted by take name."""
    out: list[Path] = []
    for plain in sorted((clips_root / subject).glob("*_fast.ogv")):
        loop = plain.with_name(plain.name.removesuffix(".ogv") + ".loop.ogv")
        out.append(loop if loop.exists() else plain)
    return out


def probe_size(path: Path) -> tuple[int, int]:
    raw = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "csv=p=0",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    w, h = raw.split(",")[:2]
    return int(w), int(h)


def tile_height(sizes: list[tuple[int, int]], width: int = TILE_WIDTH) -> int:
    """Tallest scaled clip height (rounded down to even) so every tile is the same size."""
    if not sizes:
        raise ValueError("no clips")
    return max(int(h * width / w) // 2 * 2 for w, h in sizes)


def tile_positions(
    count: int, tile_w: int, tile_h: int, cols: int = COLUMNS
) -> list[tuple[int, int]]:
    return [((i % cols) * tile_w, (i // cols) * tile_h) for i in range(count)]


def grid_size(count: int, tile_w: int, tile_h: int, cols: int = COLUMNS) -> tuple[int, int]:
    rows = -(-count // cols)
    return min(count, cols) * tile_w, rows * tile_h


def find_font() -> str | None:
    """Path of the default sans font via fc-match, or None when unavailable."""
    if not shutil.which("fc-match"):
        return None
    try:
        raw = subprocess.run(
            ["fc-match", "-f", "%{file}", "sans"], check=True, capture_output=True, text=True
        ).stdout.strip()
    except (subprocess.CalledProcessError, OSError):
        return None
    return raw if raw and Path(raw).is_file() else None


def _escape(text: str) -> str:
    for ch in ("\\", ":", "'", "%"):
        text = text.replace(ch, "\\" + ch)
    return text


def build_filter(labels: list[str], tile_h: int, font: str | None, cols: int = COLUMNS) -> str:
    parts: list[str] = []
    for i, label in enumerate(labels):
        chain = (
            f"[{i}:v]scale={TILE_WIDTH}:{tile_h}:force_original_aspect_ratio=decrease,"
            f"pad={TILE_WIDTH}:{tile_h}:(ow-iw)/2:(oh-ih)/2,setsar=1"
        )
        if font:
            chain += (
                f",drawtext=fontfile='{_escape(font)}':text='{_escape(label)}':"
                f"fontcolor=white:fontsize={FONT_SIZE}:x={LABEL_X}:y={LABEL_Y}"
            )
        parts.append(f"{chain}[t{i}]")
    if len(labels) == 1:  # xstack needs two or more inputs
        return ";".join(parts).replace("[t0]", "[v]")
    layout = "|".join(f"{x}_{y}" for x, y in tile_positions(len(labels), TILE_WIDTH, tile_h, cols))
    inputs = "".join(f"[t{i}]" for i in range(len(labels)))
    parts.append(f"{inputs}xstack=inputs={len(labels)}:layout={layout}[v]")
    return ";".join(parts)


def build_montage(clips: list[Path], out: Path, fps: float = 16.0) -> Path:
    if not clips:
        raise ValueError("no clips to montage")
    tile_h = tile_height([probe_size(c) for c in clips])
    flt = build_filter([label_for(c) for c in clips], tile_h, find_font())
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for c in clips:
        cmd += ["-i", str(c)]
    cmd += [
        "-filter_complex",
        flt,
        "-map",
        "[v]",
        "-r",
        f"{fps:g}",
        "-c:v",
        "libtheora",
        "-q:v",
        str(QUALITY),
        "-an",
        str(out),
    ]
    subprocess.run(cmd, check=True)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clips_root", type=Path)
    ap.add_argument("subject", choices=(*SUBJECTS, "all"))
    ap.add_argument("--out-dir", type=Path, default=None, help="default: clips_root")
    ap.add_argument("--fps", type=float, default=16.0)
    args = ap.parse_args()
    out_dir = args.out_dir or args.clips_root
    out_dir.mkdir(parents=True, exist_ok=True)
    for subject in SUBJECTS if args.subject == "all" else (args.subject,):
        clips = pick_clips(args.clips_root, subject)
        if not clips:
            print(f"skip {subject}: no clips")
            continue
        out = build_montage(clips, out_dir / f"roster-{subject}-montage.ogv", args.fps)
        print(f"{out.name}: {len(clips)} tile(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
