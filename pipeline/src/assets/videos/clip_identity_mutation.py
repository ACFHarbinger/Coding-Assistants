#!/usr/bin/env python3
"""Mutation test for clip_identity (M6): inject second-figure and recolour
faults into a known-good clip.

Faults (CPU only, numpy): ``second_figure`` pastes a scaled copy of the
still's figure region into the frame for a few frames (person-blob count
must exceed the expected count); ``recolour`` hue-shifts the figure region
(identity similarity must drop below the drift floor); ``none`` is the
untouched control.

    python3 pipeline/src/assets/videos/clip_identity_mutation.py KEEPER.ogv \
        --still game/art/concepts/cards/measured_cut-locked.jpg \
        --joints game/tools/art/comfyui/clips/motions/measured_cut-locked.joints.json \
        --json out.json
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

FAULT_LEN = 4
COPY_SCALE = 0.55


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


def inject_second_figure(frames, start, box):
    left, top, right, bottom = box
    w = right - left
    h = bottom - top
    cw, ch = int(w * COPY_SCALE), int(h * COPY_SCALE)
    # top-right corner, clear of the figure's silhouette so the dilated
    # foreground blobs stay separate (merging is the under-detection trap)
    x0 = frames[0].shape[1] - cw - 8
    y0 = 8
    out = []
    for i, frame in enumerate(frames):
        if start <= i < start + FAULT_LEN:
            src = frame[top : top + ch, left : left + cw]
            pasted = frame.copy()
            pasted[y0 : y0 + ch, x0 : x0 + cw] = src
            out.append(pasted)
            continue
        out.append(frame)
    return out


def inject_recolour(frames, start, box):
    left, top, right, bottom = box
    out = []
    for i, frame in enumerate(frames):
        if start <= i < start + FAULT_LEN:
            f = frame.astype(np.float64)
            region = f[top:bottom, left:right]
            # full channel inversion + rotation (identity-swap class)
            r, g, b = region[..., 0], region[..., 1], region[..., 2]
            region[..., 0], region[..., 1], region[..., 2] = 255.0 - g, 255.0 - b, 255.0 - r
            f[top:bottom, left:right] = region
            out.append(np.clip(f, 0, 255).astype(np.uint8))
            continue
        out.append(frame)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("ogv", type=Path)
    parser.add_argument("--still", type=Path, required=True)
    parser.add_argument("--joints", type=Path, required=True)
    parser.add_argument("--start", type=int, default=6)
    parser.add_argument("--sample-every", type=int, default=4)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args(argv)

    _repo_root = Path(__file__).resolve().parents[4]
    if str(_repo_root) not in sys.path:
        sys.path.insert(0, str(_repo_root))
    from pipeline.src.assets.videos import clip_identity as M

    joint_data = M.load_joints(args.joints)
    with tempfile.TemporaryDirectory() as td:
        frames = decode(args.ogv, Path(td))
    box = M.body_box(joint_data, (frames[0].shape[1], frames[0].shape[0]))
    variants = {
        "none": frames,
        "second_figure": inject_second_figure(frames, args.start, box),
        "recolour": inject_recolour(frames, args.start, box),
    }
    report = {}
    with tempfile.TemporaryDirectory() as td:
        for name, variant in variants.items():
            ogv = Path(td) / f"{name}.ogv"
            write_ogv(variant, ogv)
            report[name] = M.analyze_clip(ogv, args.still, args.joints, args.sample_every)
    verdict = {
        "second_figure_fires": any("second_figure" in f for f in report["second_figure"]["flags"]),
        "recolour_fires": any("identity" in f for f in report["recolour"]["flags"]),
        "control_silent": report["none"]["status"] == "ok",
    }
    out = {"verdict": verdict, "variants": report}
    if args.json is not None:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(verdict))
    return 0 if all(verdict.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
