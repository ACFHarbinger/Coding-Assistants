#!/usr/bin/env python3
"""A contact sheet for one generation round.

Cells are letterboxed on the near-black ground. The sheet has no filenames.
The CSV next to it maps the cell index to path and sha256, so a reviewer can
pick "3" and the log still has the file.

Blind owner packs stay on pipeline/src/assets/images/contact_sheet.py. This
helper is the round sheet for a HITL pass, not a replacement.

    python3 pipeline/src/assets/images/hitl/contact_sheet.py \\
        --images a.png b.png c.png --out sheet.png --csv sheet.csv \\
        --cols 5 --cell 240x384
"""

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from frame_norm import resize_bilinear
from pngutil import decode_png, encode_png, paste, solid
from provenance import sha256_of

# 3:4 cells match card art. 240x384 is 3:4. A 5:8 round can pass --cell 225x360.
DEFAULT_CELL = (240, 384)


def parse_cell(text):
    width, height = text.lower().split("x")
    return int(width), int(height)


def build_sheet(paths, cols, cell_w, cell_h):
    if cols < 1:
        raise ValueError("cols must be >= 1")
    rows = (len(paths) + cols - 1) // cols
    sheet_w = cols * cell_w
    sheet_h = rows * cell_h
    canvas = solid(sheet_w, sheet_h)
    mapping = []
    for index, path in enumerate(paths):
        src_w, src_h, src = decode_png(path)
        scale = min(cell_w / src_w, cell_h / src_h)
        fitted_w = max(1, min(cell_w, int(round(src_w * scale))))
        fitted_h = max(1, min(cell_h, int(round(src_h * scale))))
        fitted = src if (fitted_w, fitted_h) == (src_w, src_h) else resize_bilinear(
            src_w, src_h, src, fitted_w, fitted_h
        )
        left = (index % cols) * cell_w + (cell_w - fitted_w) // 2
        top = (index // cols) * cell_h + (cell_h - fitted_h) // 2
        canvas = paste(sheet_w, sheet_h, canvas, fitted_w, fitted_h, fitted, left, top)
        mapping.append({
            "index": index,
            "path": str(path),
            "sha256": sha256_of(path),
            "width": src_w,
            "height": src_h,
        })
    return sheet_w, sheet_h, canvas, mapping


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--csv", required=True)
    parser.add_argument("--cols", type=int, default=5)
    parser.add_argument("--cell", default="240x384")
    args = parser.parse_args(argv)
    cell_w, cell_h = parse_cell(args.cell)
    paths = [Path(item) for item in args.images]
    sheet_w, sheet_h, canvas, mapping = build_sheet(paths, args.cols, cell_w, cell_h)
    encode_png(args.out, sheet_w, sheet_h, canvas)
    with Path(args.csv).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["index", "path", "sha256", "width", "height"])
        writer.writeheader()
        writer.writerows(mapping)
    print(f"{args.out}: {sheet_w}x{sheet_h} ({len(paths)} cells)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
