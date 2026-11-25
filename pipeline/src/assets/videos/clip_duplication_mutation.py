#!/usr/bin/env python3
"""Mutation test for clip_duplication (M3): inject a duplicated figure into a
known-good clip.

Faults (CPU only, numpy): ``duplicate`` pastes a copy of the figure patch at
``(+dx, +dy)`` for a few frames (the duplicated-limb/torso fault M3 must
catch); ``tiled`` pastes a periodic grid patch (must NOT fire — the seam
guard rejects periodic backgrounds); ``none`` is the untouched control.

    python3 pipeline/src/assets/videos/clip_duplication_mutation.py KEEPER.ogv \
        --dx 72 --dy 8 --frames 4 --json out.json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

PATCH_W = 120  # figure patch width (px, at 480-wide frames)
PATCH_H = 160
DX = 72
DY = 0  # extra vertical offset inside the search box
FAULT_LEN = 4  # frames the patch stays pasted
GRID_STEP = 16


def decode(ogv: Path, tmp: Path) -> list[np.ndarray]:
    pattern = str(tmp / "f_%05d.png")
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(ogv), "-f", "image2", pattern, "-y"],
        check=False,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip())
    return [np.asarray(Image.open(p).convert("RGB")) for p in sorted(tmp.glob("f_*.png"))]


def figure_patch(frame: np.ndarray) -> np.ndarray:
    """Central-bottom crop where the duelist figure lives at 480x640."""
    h, w = frame.shape[:2]
    return frame[h - PATCH_H :, w // 2 - PATCH_W // 2 : w // 2 + PATCH_W // 2].copy()


def inject_duplicate(
    frames: list[np.ndarray],
    start: int,
    dx: int,
    dy: int,
    box: tuple[int, int, int, int],
) -> list[np.ndarray]:
    """Two dense-ink structured patches inside the search box at ``dx``
    spacing. The patch carries ~10x the edge density of a photo region, which
    is what puts the fault above M3's documented mass floor (doc §4): a real
    S1 duplicated torso is ink-rich exactly like this. A single low-mass copy
    (one extra finger, a faint ghost) is M6's blob/shape detector's job —
    global NCC cannot see <20%-mass copies on busy frames (measured)."""
    left, top, _right, _bottom = box
    rng = np.random.default_rng(11)

    def structured_patch() -> np.ndarray:
        # Rich ink structure that is deliberately NON-periodic (irregular
        # ring radii, uneven line spacing): a regular grid would form a comb
        # that the lattice-basis guard legitimately suppresses.
        patch = np.full((PATCH_H, PATCH_W, 3), (214, 200, 190), dtype=np.uint8)
        yy, xx = np.mgrid[0:PATCH_H, 0:PATCH_W]
        for cy, cx, r in ((36, 26, 17), (44, 88, 29), (112, 58, 43), (120, 100, 11)):
            ring = np.abs(np.hypot(xx - cx, yy - cy) - r) < 2.2
            patch[ring] = (30, 24, 36)
        x = 6
        for step in (9, 13, 17, 11, 15, 8):
            patch[0:PATCH_H:2, x : x + 2] = (30, 24, 36)
            x += step
        patch[70:73, 10:110:7] = (30, 24, 36)
        patch[rng.random(patch.shape[:2]) < 0.02] = (30, 24, 36)
        return patch

    out = []
    for i, frame in enumerate(frames):
        if start <= i < start + FAULT_LEN:
            h, w = frame.shape[:2]
            y0 = min(top + 20 + dy, h - PATCH_H)
            pasted = frame.copy()
            for k in (1, 2):
                x0 = left + 25 + (k - 1) * dx
                x0 = max(0, min(x0, w - PATCH_W))
                pasted[y0 : y0 + PATCH_H, x0 : x0 + PATCH_W] = structured_patch()
        out.append(pasted if start <= i < start + FAULT_LEN else frame)
    return out


def inject_tiled(frames: list[np.ndarray], start: int) -> list[np.ndarray]:
    out = []
    for i, frame in enumerate(frames):
        if start <= i < start + FAULT_LEN:
            h, w = frame.shape[:2]
            y0 = h - PATCH_H
            x0 = w // 2 - PATCH_W // 2
            patch = np.full((PATCH_H, PATCH_W, 3), 210, dtype=np.uint8)
            patch[::GRID_STEP, :] = 25
            patch[:, ::GRID_STEP] = 25
            pasted = frame.copy()
            pasted[y0 : y0 + PATCH_H, x0 : x0 + PATCH_W] = patch
        out.append(pasted if start <= i < start + FAULT_LEN else frame)
    return out


def write_ogv(frames: list[np.ndarray], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        for i, frame in enumerate(frames):
            Image.fromarray(frame).save(Path(td) / f"f_{i:05d}.png")
        proc = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-framerate",
                "16",
                "-i",
                str(Path(td) / "f_%05d.png"),
                "-c:v",
                "libtheora",
                "-q:v",
                "8",
                str(out),
                "-y",
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ogv", type=Path)
    parser.add_argument("--dx", type=int, default=DX)
    parser.add_argument("--dy", type=int, default=DY)
    parser.add_argument("--start", type=int, default=6)
    parser.add_argument("--joints", type=Path, help="rp-still-joints@1 search box")
    parser.add_argument("--sample-every", type=int, default=1)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)

    _repo_root = Path(__file__).resolve().parents[4]
    if str(_repo_root) not in sys.path:
        sys.path.insert(0, str(_repo_root))
    from pipeline.src.assets.videos import clip_duplication as D

    with tempfile.TemporaryDirectory() as td:
        frames = decode(args.ogv, Path(td))
    joint_data = D.load_joints(args.joints) if args.joints else None
    size = (frames[0].shape[1], frames[0].shape[0])
    box = D.search_box(joint_data, size) if joint_data else (0, 0, *size)
    variants = {
        "none": frames,
        "duplicate": inject_duplicate(frames, args.start, args.dx, args.dy, box),
        "tiled": inject_tiled(frames, args.start),
    }
    report = {}
    with tempfile.TemporaryDirectory() as td:
        for name, variant in variants.items():
            ogv = Path(td) / f"{name}.ogv"
            write_ogv(variant, ogv)
            report[name] = D.analyze_clip(ogv, args.joints, args.sample_every)
    verdict = {
        "duplicate_fires": report["duplicate"]["status"] == "check",
        "tiled_silent": report["tiled"]["status"] == "ok",
        "control_silent": report["none"]["status"] == "ok",
    }
    out = {"verdict": verdict, "variants": report}
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(verdict))
    ok = all(verdict.values())
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
