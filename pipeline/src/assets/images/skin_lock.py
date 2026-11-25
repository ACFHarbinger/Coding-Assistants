"""Make a lock image with only the skin recoloured (the owner's call on a character's skin tone).

Skin is found by hue and saturation, the mask is cleaned and feathered, and the skin colours move
so the median skin colour of the source lands on `--target`; `--shading` is the share of the
original light/dark variation that is kept (1.0 all of it). Needs numpy and Pillow:

    uv run --with numpy --with pillow python skin_lock.py SRC DST
    # character_3-concept-peach.jpg: --target 224,166,151 --shading 0.9

The source image is never changed. Look at the result next to the source before using it as a
lock, and point the sheet's `lock` at it.
"""

import argparse

import numpy as np
from PIL import Image, ImageFilter


def skin_mask(image: Image.Image) -> np.ndarray:
    """A 0..1 mask, H x W x 1, of warm mid-bright low-saturation pixels (skin) in `image`."""
    hsv = np.asarray(image.convert("HSV")).astype(np.float32)
    hue, sat, val = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255
    skin = (hue > 5) & (hue < 28) & (sat > 0.28) & (sat < 0.62) & (val > 0.48)
    mask = Image.fromarray(skin.astype(np.uint8) * 255)
    mask = mask.filter(ImageFilter.MedianFilter(7)).filter(ImageFilter.MaxFilter(5))
    mask = mask.filter(ImageFilter.GaussianBlur(2.5))
    return np.asarray(mask).astype(np.float32)[..., None] / 255


def recolour(image: Image.Image, target, shading: float) -> Image.Image:
    """`image` with the skin moved to the `target` median colour, keeping `shading` of its shape."""
    pixels = np.asarray(image).astype(np.float32)
    mask = skin_mask(image)
    chosen = pixels[mask[..., 0] > 0.5]
    if not len(chosen):
        raise SystemExit("no skin found in the image")
    median = np.median(chosen, axis=0)
    moved = np.minimum(np.array(target, dtype=np.float32) + (pixels - median) * shading, 255.0)
    out = pixels * (1 - mask) + np.clip(moved, 0, 255) * mask
    return Image.fromarray(out.astype(np.uint8))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("src")
    parser.add_argument("dst")
    parser.add_argument("--target", default="224,166,151", help="median skin colour R,G,B")
    parser.add_argument("--shading", type=float, default=0.9)
    args = parser.parse_args()
    try:
        target = [float(part) for part in args.target.split(",")]
    except ValueError:
        parser.error("--target must be three numbers, R,G,B")
    if len(target) != 3 or not all(0 <= part <= 255 for part in target):
        parser.error("--target must be R,G,B with each value 0..255")
    if not 0.0 <= args.shading <= 1.0:
        parser.error("--shading must be between 0 and 1")
    recolour(Image.open(args.src).convert("RGB"), target, args.shading).save(args.dst, quality=95)
    print(args.dst)


if __name__ == "__main__":
    main()
