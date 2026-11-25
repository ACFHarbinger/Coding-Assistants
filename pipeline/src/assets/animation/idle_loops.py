#!/usr/bin/env python3
"""Write ``<take>.loop.ogv`` beside each idle take using its recommended crossfade (T211).

CPU only. Reads the loop_seam recommendation per take (smallest crossfade passing
the tail-step and exposure rules). A take with no qualifying crossfade is reported
REJECT and gets no loop file. Judgments stay with the owner.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from PIL import Image  # noqa: E402
from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.animation import loop_seam  # noqa: E402

if str(_paths.COMFY_DATA_DIR) not in sys.path:
    sys.path.insert(0, str(_paths.COMFY_DATA_DIR))

import ogv_encode  # noqa: E402


def make_loop(ogv: Path, n: int, fps: float = 16.0) -> Path:
    out = ogv.with_name(ogv.stem + ".loop.ogv")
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
                str(ogv),
                str(tmp / "f%04d.png"),
            ],
            check=True,
        )
        paths = sorted(tmp.glob("f*.png"))
        frames = [Image.open(p).convert("RGB") for p in paths]
        for p, img in zip(paths, ogv_encode.crossfade_frames(frames, n), strict=True):
            img.save(p)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-framerate",
                f"{fps:g}",
                "-i",
                str(tmp / "f%04d.png"),
                "-c:v",
                "libtheora",
                "-q:v",
                str(ogv_encode.DEFAULT_QUALITY),
                "-an",
                str(out),
            ],
            check=True,
        )
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("clips_root", type=Path, help="temp/renders/clips root with <subject>/ dirs")
    ap.add_argument("--fps", type=float, default=16.0)
    args = ap.parse_args()
    made = rejected = 0
    for take in loop_seam.roster_ogvs(args.clips_root):
        r = loop_seam.evaluate_take(take)
        n = r["recommended"]
        if not n:
            print(f"REJECT {r['take']}: no crossfade passes the gate")
            rejected += 1
            continue
        out = make_loop(take, n, args.fps)
        print(f"loop n={n:<2} {out.name}")
        made += 1
    print(f"{made} loop file(s), {rejected} rejected")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
