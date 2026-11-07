#!/usr/bin/env python3
"""RP-32 B0 (mistral-5): blind contact-sheet builder.

Builds one PNG sheet from a set of PNG images for human blind review:
- every image gets a random 8-hex-char ID; the sheet cells carry NO text and
  NO identity information — only equal-size letterboxed cells on a near-black
  ground;
- the private mapping (ID -> source path + sha256 + crop boxes) goes to a
  separate CSV that stays with the reviewer and is never drawn into the sheet;
- optional native face/hand crops: boxes come from a sidecar JSON
  {"<filename>": {"face": [x,y,w,h], "hand": [x,y,w,h]}} and are pasted into
  the cell at 1:1 pixel scale (integer-downscaled only if larger than the
  cell), so detail is judged at native resolution, never upscaled.

Usage:
    contact_sheet.py --images a.png b.png ... --out sheet.png --mapping map.csv \
        --cell 480x760 --cols 4 [--crops crops.json]
    contact_sheet.py --dir game/build/art_samples/mistral/rp32-b0 --out ... ...

PNG only (8-bit RGB/RGBA, non-interlaced). Standard library only; no server
needed, no image libraries. Deterministic layout: inputs are sorted by
filename, cells filled row-major.
"""

import argparse
import csv
import hashlib
import json
import re
import secrets
import struct
import sys
import zlib
from pathlib import Path

BG = (11, 11, 16)
CROP_BORDER = (200, 60, 90)


# --- minimal PNG codec (8-bit RGB/RGBA, non-interlaced) ----------------------

def decode_png(path):
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    pos, idat, w, h, depth, ctype = 8, b"", 0, 0, 0, 0
    while pos < len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        if tag == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", chunk[:10])
        elif tag == b"IDAT":
            idat += chunk
        pos += 12 + length
    if depth != 8 or ctype not in (2, 6):
        raise ValueError(f"{path}: only 8-bit RGB/RGBA PNG supported (depth={depth} ctype={ctype})")
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * bpp
    out = bytearray(h * stride)
    prev = bytearray(stride)
    p = 0
    for y in range(h):
        f = raw[p]
        p += 1
        line = bytearray(raw[p:p + stride])
        p += stride
        if f == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif f == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif f == 3:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif f == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 0xFF
        out[y * stride:(y + 1) * stride] = line
        prev = line
    return w, h, bpp, bytes(out)


def encode_png(path, w, h, rgb):
    """rgb: bytes, 3 per pixel, row-major."""
    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload +
                struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
        chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))


def to_rgb(w, h, bpp, px):
    if bpp == 3:
        return px
    out = bytearray(w * h * 3)
    for i in range(w * h):
        out[i * 3:i * 3 + 3] = px[i * 4:i * 4 + 3]
    return bytes(out)


# --- scaling / compositing ----------------------------------------------------

def scale_fit(w, h, rgb, cw, ch):
    """Box-average downscale / nearest upscale to fit (cw, ch) preserving aspect."""
    s = min(cw / w, ch / h)
    nw, nh = max(1, round(w * s)), max(1, round(h * s))
    if nw == w and nh == h:
        return nw, nh, rgb
    out = bytearray(nw * nh * 3)
    for y in range(nh):
        for x in range(nw):
            # box average over the source rectangle
            x0, x1 = int(x * w / nw), max(int(x * w / nw) + 1, int((x + 1) * w / nw))
            y0, y1 = int(y * h / nh), max(int(y * h / nh) + 1, int((y + 1) * h / nh))
            r = g = b = n = 0
            for sy in range(y0, min(y1, h)):
                for sx in range(x0, min(x1, w)):
                    o = (sy * w + sx) * 3
                    r += rgb[o]; g += rgb[o + 1]; b += rgb[o + 2]; n += 1
            o = (y * nw + x) * 3
            out[o:o + 3] = bytes((r // n, g // n, b // n))
    return nw, nh, bytes(out)


def paste(canvas, cw_total, ox, oy, w, h, rgb):
    for y in range(h):
        row = (oy + y) * cw_total * 3 + ox * 3
        canvas[row:row + w * 3] = rgb[y * w * 3:(y + 1) * w * 3]


def crop_rgb(w, h, rgb, box):
    x, y, bw, bh = box
    x, y = max(0, x), max(0, y)
    bw, bh = min(bw, w - x), min(bh, h - y)
    if bw <= 0 or bh <= 0:
        raise ValueError(f"crop box {box} outside {w}x{h}")
    out = bytearray(bw * bh * 3)
    for row in range(bh):
        src = ((y + row) * w + x) * 3
        out[row * bw * 3:(row + 1) * bw * 3] = rgb[src:src + bw * 3]
    return bw, bh, bytes(out)


def border(canvas, cw_total, ox, oy, w, h, color, t=2):
    for i in range(t):
        for x in range(w):
            for yy in (oy + i, oy + h - 1 - i):
                o = (yy * cw_total + ox + x) * 3
                canvas[o:o + 3] = bytes(color)
        for y in range(h):
            for xx in (ox + i, ox + w - 1 - i):
                o = ((oy + y) * cw_total + xx) * 3
                canvas[o:o + 3] = bytes(color)


# --- sheet --------------------------------------------------------------------

def build_sheet(image_paths, out_path, mapping_path, cell_w, cell_h, cols, crops=None):
    """Build the blind sheet. Returns a summary dict (no quality judgment)."""
    images = sorted(image_paths, key=lambda p: Path(p).name)
    if not images:
        raise ValueError("no images")
    cols = max(1, cols)
    rows = (len(images) + cols - 1) // cols
    sheet_w, sheet_h = cols * cell_w, rows * cell_h
    canvas = bytearray(sheet_w * sheet_h * 3)
    for i in range(0, len(canvas), 3):
        canvas[i:i + 3] = bytes(BG)
    crops = crops or {}
    mapping = []
    for idx, path in enumerate(images):
        w, h, bpp, px = decode_png(path)
        rgb = to_rgb(w, h, bpp, px)
        sha = hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]
        rid = secrets.token_hex(4)
        row, col = divmod(idx, cols)
        ox, oy = col * cell_w, row * cell_h
        nw, nh, scaled = scale_fit(w, h, rgb, cell_w, cell_h)
        paste(canvas, sheet_w, ox + (cell_w - nw) // 2, oy + (cell_h - nh) // 2, nw, nh, scaled)
        entry = {"id": rid, "row": row, "col": col, "source": str(path),
                 "source_sha256_16": sha, "face_crop": "", "hand_crop": ""}
        for kind in ("face", "hand"):
            box = (crops.get(Path(path).name) or {}).get(kind)
            if not box:
                continue
            cw, ch, cpx = crop_rgb(w, h, rgb, box)
            factor = 1
            while cw // factor > cell_w // 3 or ch // factor > cell_h // 3:
                factor += 1
            if factor > 1:
                cw, ch, cpx = scale_fit(cw, ch, cpx, cw // factor, ch // factor)
            cx = ox + cell_w - cw - 4
            cy = oy + 4 if kind == "face" else oy + cell_h - ch - 4
            paste(canvas, sheet_w, cx, cy, cw, ch, cpx)
            border(canvas, sheet_w, cx, cy, cw, ch, CROP_BORDER)
            entry[f"{kind}_crop"] = json.dumps([box[0], box[1], box[2], box[3], factor])
        mapping.append(entry)
    encode_png(out_path, sheet_w, sheet_h, bytes(canvas))
    with Path(mapping_path).open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["id", "row", "col", "source",
                                                "source_sha256_16", "face_crop", "hand_crop"])
        writer.writeheader()
        writer.writerows(mapping)
    return {"images": len(images), "cols": cols, "rows": rows,
            "cell": [cell_w, cell_h], "sheet": [sheet_w, sheet_h],
            "out": str(out_path), "mapping": str(mapping_path),
            "ids": [m["id"] for m in mapping]}


def _parse_cell(text):
    m = re.fullmatch(r"(\d+)x(\d+)", text.strip())
    if not m:
        raise ValueError(f"--cell must be WxH, got {text!r}")
    return int(m.group(1)), int(m.group(2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--images", nargs="+", default=[])
    parser.add_argument("--dir", help="directory of PNGs (sorted by name)")
    parser.add_argument("--out", required=True)
    parser.add_argument("--mapping", required=True)
    parser.add_argument("--cell", default="480x760")
    parser.add_argument("--cols", type=int, default=4)
    parser.add_argument("--crops", help="JSON sidecar {filename: {face: [x,y,w,h], hand: [...]}}")
    args = parser.parse_args(argv)
    images = list(args.images)
    if args.dir:
        images += sorted(str(p) for p in Path(args.dir).glob("*.png"))
    if not images:
        parser.error("no images: pass --images and/or --dir")
    cell_w, cell_h = _parse_cell(args.cell)
    crops = json.loads(Path(args.crops).read_text(encoding="utf-8")) if args.crops else None
    summary = build_sheet(images, args.out, args.mapping, cell_w, cell_h, args.cols, crops)
    print(json.dumps({k: v for k, v in summary.items() if k != "ids"}))
    print(f"mapping (private): {summary['mapping']} — IDs are random; keep it out of the sheet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
