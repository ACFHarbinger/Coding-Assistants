#!/usr/bin/env python3
"""Write zoom crops of one image as separate files, for full-size, one-by-one review.

Usage:
    python3 zoom_crops.py IMAGE OUT_DIR [--boxes BOXES.json] [--grid 3]
                          [--tile 0.45] [--scale 2] [--max-edge 4096]

IMAGE       The generated image (any format Pillow reads).
OUT_DIR     Receives one PNG per crop: <stem>--<name>.png, plus <stem>--crops.json.
--boxes     Optional JSON of named regions in source pixels, e.g.
            {"face_thal": [410, 120, 620, 330], "contact_kiss": [300, 250, 700, 520]}.
            Draw these once per composition: faces, hands, chest, hips, legs, and
            every point where two characters touch.
--grid N    Also write an N x N set of overlapping tiles so no part of the image is
            skipped (default 3; 0 turns tiles off).
--tile F    Tile width and height as a fraction of the image (default 0.45).
--scale S   Enlargement applied to every crop with Lanczos (default 2).
--max-edge  Cap on the long edge of an enlarged crop (default 4096).

It never assembles crops into a grid or contact sheet. Review order: the full
image at 100 %, then the named crops, then the tiles. The JSON manifest records
the source sha256, each crop box, and each output file, so a note can cite them.
Requires Pillow. It does not call any model or service.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from PIL import Image


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clamp_box(box: list[int], width: int, height: int) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = (int(v) for v in box)
    x0, x1 = sorted((max(0, min(x0, width)), max(0, min(x1, width))))
    y0, y1 = sorted((max(0, min(y0, height)), max(0, min(y1, height))))
    if x1 - x0 < 8 or y1 - y0 < 8:
        raise ValueError(f"box {box} is empty or smaller than 8 px after clamping")
    return x0, y0, x1, y1


def tile_boxes(width: int, height: int, grid: int, frac: float) -> dict[str, tuple[int, int, int, int]]:
    if grid <= 0:
        return {}
    tw, th = max(8, int(width * frac)), max(8, int(height * frac))
    boxes = {}
    for r in range(grid):
        for c in range(grid):
            x0 = 0 if grid == 1 else round(c * (width - tw) / (grid - 1))
            y0 = 0 if grid == 1 else round(r * (height - th) / (grid - 1))
            boxes[f"tile-r{r}c{c}"] = (x0, y0, x0 + tw, y0 + th)
    return boxes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("image", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--boxes", type=Path)
    parser.add_argument("--grid", type=int, default=3)
    parser.add_argument("--tile", type=float, default=0.45)
    parser.add_argument("--scale", type=float, default=2.0)
    parser.add_argument("--max-edge", type=int, default=4096)
    args = parser.parse_args(argv)

    if not 0.05 <= args.tile <= 1.0:
        parser.error("--tile must be between 0.05 and 1.0")
    if args.scale <= 0:
        parser.error("--scale must be positive")

    image = Image.open(args.image)
    image.load()
    image = image.convert("RGB")
    width, height = image.size

    named: dict[str, tuple[int, int, int, int]] = {}
    if args.boxes:
        for name, box in json.loads(args.boxes.read_text(encoding="utf-8")).items():
            safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)
            named[safe] = clamp_box(box, width, height)
    crops = {**named, **tile_boxes(width, height, args.grid, args.tile)}
    if not crops:
        print("zoom_crops: nothing to do (no --boxes and --grid 0)", file=sys.stderr)
        return 1

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.image.stem
    manifest = {"source": str(args.image), "source_sha256": sha256_of(args.image),
                "source_size": [width, height], "scale": args.scale, "crops": []}
    for name, box in crops.items():
        crop = image.crop(box)
        factor = min(args.scale, args.max_edge / max(crop.size))
        size = (max(1, round(crop.width * factor)), max(1, round(crop.height * factor)))
        if size != crop.size:
            crop = crop.resize(size, Image.Resampling.LANCZOS)
        out = args.out_dir / f"{stem}--{name}.png"
        crop.save(out)
        manifest["crops"].append({"name": name, "box": list(box), "file": str(out),
                                  "size": list(crop.size)})
    (args.out_dir / f"{stem}--crops.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"zoom_crops: {len(crops)} crops of {args.image.name} ({width}x{height}) -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
