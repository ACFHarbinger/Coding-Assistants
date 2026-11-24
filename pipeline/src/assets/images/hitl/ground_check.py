#!/usr/bin/env python3
"""Check that the frame border is near-black.

Character drafts and card art on this project sit on a near-black ground.
A letterbox that came out grey, or a figure cropped so the border is costume,
fails this check. It does not judge the drawing.

    python3 pipeline/src/assets/images/hitl/ground_check.py --image draft.png --min 0.85
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pngutil import decode_png

DEFAULT_THRESHOLD = 24
DEFAULT_BAND = 0.04
DEFAULT_MIN = 0.85


def border_fraction(width, height, rgb, band_ratio=DEFAULT_BAND, threshold=DEFAULT_THRESHOLD):
    band = max(1, int(round(min(width, height) * band_ratio)))
    near = 0
    total = 0
    for y in range(height):
        for x in range(width):
            on_border = x < band or y < band or x >= width - band or y >= height - band
            if not on_border:
                continue
            index = (y * width + x) * 3
            total += 1
            if (
                rgb[index] <= threshold
                and rgb[index + 1] <= threshold
                and rgb[index + 2] <= threshold
            ):
                near += 1
    if total == 0:
        return 0.0
    return near / total


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--min", type=float, default=DEFAULT_MIN)
    parser.add_argument("--band", type=float, default=DEFAULT_BAND)
    parser.add_argument("--threshold", type=int, default=DEFAULT_THRESHOLD)
    args = parser.parse_args(argv)
    width, height, rgb = decode_png(args.image)
    fraction = border_fraction(width, height, rgb, args.band, args.threshold)
    print(f"{args.image}: border near-black {fraction:.3f} (min {args.min})")
    return 0 if fraction >= args.min else 1


if __name__ == "__main__":
    sys.exit(main())
