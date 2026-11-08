#!/usr/bin/env python3
"""Posterise skin tones inside a mask so a soft gradient becomes flat tone steps (RP-36).

Deterministic Pillow/numpy post-process. Skin-coloured pixels inside the mask (R > G > B with a
warm gap, bright enough) get their brightness snapped to N levels; hue and saturation are kept.
Everything outside the mask, and non-skin pixels (stockings, straps), are untouched.

  uv run --no-project --with pillow --with numpy python posterize_skin.py \\
      --base IN.png --mask MASK.png --levels 3 --out OUT.png
Run from the repo root. Output must be under game/build/art_samples/.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SAMPLES = (Path(__file__).resolve().parents[4] / "game" / "build" / "art_samples").resolve()


def posterize(rgb, mask, levels, vmin=0.30):
    f = rgb.astype(np.float32) / 255.0
    r, g, b = f[..., 0], f[..., 1], f[..., 2]
    skin = (r > g) & (g > b) & ((r - b) > 0.08) & (r > vmin)
    v = f.max(axis=2)
    lo, hi = vmin, max(v[skin].max(), vmin + 1e-3) if skin.any() else 1.0
    t = np.clip((v - lo) / (hi - lo), 0, 1)
    q = (np.floor(t * levels - 1e-6).clip(0, levels - 1) + 0.5) / levels   # centre of each band
    new_v = lo + q * (hi - lo)
    scale = np.where(v > 1e-4, new_v / np.maximum(v, 1e-4), 1.0)
    post = np.clip(f * scale[..., None], 0, 1)
    a = (mask.astype(np.float32) / 255.0) * skin.astype(np.float32)
    return (f * (1 - a[..., None]) + post * a[..., None]) * 255.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--mask", required=True)
    ap.add_argument("--levels", type=int, default=3)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out).resolve()
    if SAMPLES not in out.parents:
        sys.exit("posterize_skin: --out must be under game/build/art_samples/")
    base = Image.open(args.base).convert("RGB")
    mask = np.asarray(Image.open(args.mask).convert("L").resize(base.size, Image.LANCZOS))
    res = posterize(np.asarray(base), mask, args.levels)
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(res, 0, 255).astype(np.uint8)).save(out)
    print(out.name)


if __name__ == "__main__":
    main()
