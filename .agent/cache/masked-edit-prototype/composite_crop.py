#!/usr/bin/env python3
"""Composite a generated crop onto its source with a full-size grayscale mask.

The crop box uses Pillow's left, top, right, bottom coordinates. A white mask
pixel accepts the edit, a black one preserves the source, and grey blends them.
The mask is applied after the crop is resized, so pixels outside it stay exact.
"""
import argparse
from pathlib import Path

from PIL import Image


def composite_crop(source, generated, mask, box):
    source = source.convert('RGB')
    generated = generated.convert('RGB')
    mask = mask.convert('L')
    if mask.size != source.size:
        raise ValueError(f'mask size {mask.size} does not match source {source.size}')
    left, top, right, bottom = box
    if not (0 <= left < right <= source.width and 0 <= top < bottom <= source.height):
        raise ValueError(f'crop box {box} lies outside source {source.size}')
    bounds = mask.getbbox()
    if bounds is None:
        raise ValueError('mask is empty')
    if bounds[0] < left or bounds[1] < top or bounds[2] > right or bounds[3] > bottom:
        raise ValueError(f'mask bounds {bounds} extend outside crop box {box}')
    candidate = source.copy()
    candidate.paste(generated.resize((right - left, bottom - top), Image.Resampling.LANCZOS), (left, top))
    return Image.composite(candidate, source, mask)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--crop', type=Path, required=True)
    parser.add_argument('--mask', type=Path, required=True, help='full-size image; white means edit')
    parser.add_argument('--box', type=int, nargs=4, required=True, metavar=('LEFT', 'TOP', 'RIGHT', 'BOTTOM'))
    parser.add_argument('--output', type=Path, required=True, help='new PNG file, never overwritten')
    args = parser.parse_args()
    if args.output.suffix.lower() != '.png':
        parser.error('output must be PNG to preserve unchanged pixels')
    with Image.open(args.source) as source, Image.open(args.crop) as crop, Image.open(args.mask) as mask:
        result = composite_crop(source, crop, mask, tuple(args.box))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('xb') as output:
        result.save(output, format='PNG')


if __name__ == '__main__':
    main()
