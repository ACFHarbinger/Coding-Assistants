#!/usr/bin/env python3
"""Normalise a concept image to this project's frames.

5:8 is the full-figure standing draft. 3:4 is the card and CG frame used by
the conversation concepts (864×1152 is exactly 3:4). Pad mode letterboxes onto
the near-black ground (11, 11, 16) so the whole figure stays. Crop mode keeps
the centre at the exact aspect.

    python3 pipeline/src/assets/images/hitl/frame_norm.py --in draft.png --out card.png --aspect 3:4
    python3 pipeline/src/assets/images/hitl/frame_norm.py --in draft.png --out stand.png --aspect 5:8 --long 1152

PNG in and out, standard library. JPEG: convert first
(`magick in.jpg in.png`) or install Pillow and pass the JPEG path; Pillow is
optional and used only when the suffix is not .png.

No resampling unless --long is set. Without it, pixels are copied.
"""

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from pngutil import GROUND, decode_png, encode_png, paste, solid

ASPECTS = {"5:8": (5, 8), "3:4": (3, 4)}


def fit_k(src_w, src_h, aw, ah, mode):
    """Largest integer k such that k*aw by k*ah matches the mode."""
    if mode == "pad":
        return max(math.ceil(src_w / aw), math.ceil(src_h / ah))
    if mode == "crop":
        k = min(src_w // aw, src_h // ah)
        if k < 1:
            raise ValueError(
                f"image {src_w}x{src_h} is smaller than one {aw}:{ah} cell"
            )
        return k
    raise ValueError(f"unknown mode {mode}")


def canvas_size(src_w, src_h, aspect, mode, long_edge=None):
    aw, ah = ASPECTS[aspect]
    if long_edge is None:
        k = fit_k(src_w, src_h, aw, ah, mode)
    else:
        if long_edge < max(aw, ah):
            raise ValueError(f"--long {long_edge} is shorter than the aspect cell")
        # The long side of both project frames is the height.
        k = max(1, int(round(long_edge / ah)))
        if mode == "crop" and (k * aw > src_w or k * ah > src_h):
            k = fit_k(src_w, src_h, aw, ah, "crop")
    return k * aw, k * ah


def _sample(src_w, src_h, src, fx, fy):
    """Bilinear sample. Coordinates are in source pixel space."""
    if fx < 0:
        x0, wx = 0, 0.0
    else:
        x0 = int(math.floor(fx))
        wx = fx - x0
        if x0 >= src_w - 1:
            x0, wx = src_w - 1, 0.0
    if fy < 0:
        y0, wy = 0, 0.0
    else:
        y0 = int(math.floor(fy))
        wy = fy - y0
        if y0 >= src_h - 1:
            y0, wy = src_h - 1, 0.0
    x1 = min(x0 + 1, src_w - 1)
    y1 = min(y0 + 1, src_h - 1)
    pixel = []
    for channel in range(3):
        p00 = src[(y0 * src_w + x0) * 3 + channel]
        p10 = src[(y0 * src_w + x1) * 3 + channel]
        p01 = src[(y1 * src_w + x0) * 3 + channel]
        p11 = src[(y1 * src_w + x1) * 3 + channel]
        top = p00 * (1 - wx) + p10 * wx
        bot = p01 * (1 - wx) + p11 * wx
        pixel.append(max(0, min(255, int(round(top * (1 - wy) + bot * wy)))))
    return bytes(pixel)


def resize_bilinear(src_w, src_h, src, dst_w, dst_h):
    if dst_w == src_w and dst_h == src_h:
        return src
    out = bytearray(dst_w * dst_h * 3)
    for y in range(dst_h):
        fy = (y + 0.5) * src_h / dst_h - 0.5
        for x in range(dst_w):
            fx = (x + 0.5) * src_w / dst_w - 0.5
            di = (y * dst_w + x) * 3
            out[di:di + 3] = _sample(src_w, src_h, src, fx, fy)
    return bytes(out)


def normalise(src_w, src_h, src, aspect, mode="pad", long_edge=None, ground=GROUND):
    """Return (width, height, rgb) at an exact 5:8 or 3:4 frame."""
    dst_w, dst_h = canvas_size(src_w, src_h, aspect, mode, long_edge)
    if mode == "pad":
        scale = min(dst_w / src_w, dst_h / src_h)
        placed_w = max(1, int(round(src_w * scale)))
        placed_h = max(1, int(round(src_h * scale)))
        placed_w = min(placed_w, dst_w)
        placed_h = min(placed_h, dst_h)
        placed = src if (placed_w, placed_h) == (src_w, src_h) else resize_bilinear(
            src_w, src_h, src, placed_w, placed_h
        )
        left = (dst_w - placed_w) // 2
        top = (dst_h - placed_h) // 2
        canvas = solid(dst_w, dst_h, ground)
        return dst_w, dst_h, paste(dst_w, dst_h, canvas, placed_w, placed_h, placed, left, top)
    # crop: take the centre window. If --long asked for a different size and
    # the source is larger, crop the exact aspect first at source scale, then
    # scale. canvas_size already clamped k so the crop fits.
    aw, ah = ASPECTS[aspect]
    if long_edge is None:
        crop_w, crop_h = dst_w, dst_h
    else:
        k = fit_k(src_w, src_h, aw, ah, "crop")
        crop_w, crop_h = k * aw, k * ah
    left = (src_w - crop_w) // 2
    top = (src_h - crop_h) // 2
    cropped = bytearray(crop_w * crop_h * 3)
    for y in range(crop_h):
        src_row = ((top + y) * src_w + left) * 3
        dst_row = y * crop_w * 3
        cropped[dst_row:dst_row + crop_w * 3] = src[src_row:src_row + crop_w * 3]
    if (crop_w, crop_h) == (dst_w, dst_h):
        return dst_w, dst_h, bytes(cropped)
    return dst_w, dst_h, resize_bilinear(crop_w, crop_h, bytes(cropped), dst_w, dst_h)


def load_image(path):
    path = Path(path)
    if path.suffix.lower() == ".png":
        return decode_png(path)
    try:
        from PIL import Image
    except ImportError as exc:
        raise SystemExit(
            f"{path}: JPEG and other formats need Pillow, or convert with "
            f"`magick {path} {path.with_suffix('.png')}`"
        ) from exc
    image = Image.open(path).convert("RGB")
    return image.width, image.height, image.tobytes()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in", dest="source", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--aspect", required=True, choices=sorted(ASPECTS))
    parser.add_argument("--mode", choices=("pad", "crop"), default="pad")
    parser.add_argument("--long", type=int, default=None, help="long-edge pixels")
    args = parser.parse_args(argv)
    src_w, src_h, src = load_image(args.source)
    dst_w, dst_h, rgb = normalise(src_w, src_h, src, args.aspect, args.mode, args.long)
    encode_png(args.out, dst_w, dst_h, rgb)
    print(f"{args.out}: {dst_w}x{dst_h} {args.aspect} {args.mode}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
