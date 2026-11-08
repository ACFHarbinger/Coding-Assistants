#!/usr/bin/env python3
"""Hard-composite an inpainted render back onto its source (RP-36).

The inpaint workflow (character_clean.v1-inpaint) still runs refine and face passes over the
whole frame, so pixels outside the mask drift. This pastes only the masked area of the inpaint
result onto the original, so everything outside the mask is the original's pixels.

  uv run --no-project --with pillow --with numpy python composite_masked.py \\
      --base ORIGINAL.png --inpainted RESULT.png --mask MASK.png --out OUT.png
Run from the repo root. Output must be under game/build/art_samples/.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SAMPLES = (Path(__file__).resolve().parents[4] / "game" / "build" / "art_samples").resolve()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--inpainted", required=True)
    ap.add_argument("--mask", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out).resolve()
    if SAMPLES not in out.parents:
        sys.exit("composite_masked: --out must be under game/build/art_samples/")
    base = Image.open(args.base).convert("RGB")
    inp = Image.open(args.inpainted).convert("RGB").resize(base.size, Image.LANCZOS)
    mask = Image.open(args.mask).convert("L").resize(base.size, Image.LANCZOS)
    a = np.asarray(mask).astype(np.float32)[..., None] / 255.0
    res = np.asarray(base).astype(np.float32) * (1 - a) + np.asarray(inp).astype(np.float32) * a
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(res, 0, 255).astype(np.uint8)).save(out)
    print(out.relative_to(SAMPLES.parents[2]))


if __name__ == "__main__":
    main()
