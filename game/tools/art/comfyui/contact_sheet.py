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
    contact_sheet.py pack --pairs "a.png,b.png;c.png,d.png" \
        --out-dir game/build/art_samples/owner-pack --cell 416x672 [--crops crops.json]

Pack mode (owner review): writes public/sheet.png with neutral "Pair NN"
labels on cells and native-size crop panels under each pair row, plus
public/pack.json (geometry only), and PRIVATE/mapping.csv (mode 0600) with
the random IDs, sources, shas and crop boxes. Do not open PRIVATE/ before
recording picks. In legacy single-sheet mode crop insets get a random side
per image/kind; the mapping stays private.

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
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        tag = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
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
        line = bytearray(raw[p : p + stride])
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
        out[y * stride : (y + 1) * stride] = line
        prev = line
    return w, h, bpp, bytes(out)


def encode_png(path, w, h, rgb):
    """rgb: bytes, 3 per pixel, row-major."""

    def chunk(tag, payload):
        return (
            struct.pack(">I", len(payload))
            + tag
            + payload
            + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        )

    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride : (y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )


def to_rgb(w, h, bpp, px):
    if bpp == 3:
        return px
    out = bytearray(w * h * 3)
    for i in range(w * h):
        out[i * 3 : i * 3 + 3] = px[i * 4 : i * 4 + 3]
    return bytes(out)


# --- tiny 5x7 bitmap font for neutral public labels ("PAIR 01") --------------

FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    " ": ["00000"] * 7,
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11111", "00010", "00100", "00010", "00001", "10001", "01110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
}
LABEL_COLOR = (200, 200, 210)


def draw_text(canvas, sheet_w, x, y, text, color=LABEL_COLOR, scale=1):
    cx = x
    for ch in text.upper():
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    for sy in range(scale):
                        for sx in range(scale):
                            o = ((y + gy * scale + sy) * sheet_w + cx + gx * scale + sx) * 3
                            if 0 <= o + 2 < len(canvas):
                                canvas[o : o + 3] = bytes(color)
        cx += 6 * scale
    return cx - x


def text_width(text, scale=1):
    return len(text) * 6 * scale - scale


def draw_label_chip(canvas, sheet_w, x, y, text, scale=1):
    """Neutral public label on an opaque chip (top-left of a cell or panel)."""
    w = text_width(text, scale) + 4 * scale
    h = 7 * scale + 4 * scale
    for yy in range(y, min(y + h, (len(canvas) // (sheet_w * 3)))):
        base = yy * sheet_w * 3
        for xx in range(x, min(x + w, sheet_w)):
            canvas[base + xx * 3 : base + xx * 3 + 3] = bytes(BG)
    draw_text(canvas, sheet_w, x + 2 * scale, y + 2 * scale, text, scale=scale)
    return w, h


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
                    r += rgb[o]
                    g += rgb[o + 1]
                    b += rgb[o + 2]
                    n += 1
            o = (y * nw + x) * 3
            out[o : o + 3] = bytes((r // n, g // n, b // n))
    return nw, nh, bytes(out)


def paste(canvas, cw_total, ox, oy, w, h, rgb):
    for y in range(h):
        row = (oy + y) * cw_total * 3 + ox * 3
        canvas[row : row + w * 3] = rgb[y * w * 3 : (y + 1) * w * 3]


def crop_rgb(w, h, rgb, box):
    x, y, bw, bh = box
    x, y = max(0, x), max(0, y)
    bw, bh = min(bw, w - x), min(bh, h - y)
    if bw <= 0 or bh <= 0:
        raise ValueError(f"crop box {box} outside {w}x{h}")
    out = bytearray(bw * bh * 3)
    for row in range(bh):
        src = ((y + row) * w + x) * 3
        out[row * bw * 3 : (row + 1) * bw * 3] = rgb[src : src + bw * 3]
    return bw, bh, bytes(out)


def border(canvas, cw_total, ox, oy, w, h, color, t=2):
    for i in range(t):
        for x in range(w):
            for yy in (oy + i, oy + h - 1 - i):
                o = (yy * cw_total + ox + x) * 3
                canvas[o : o + 3] = bytes(color)
        for y in range(h):
            for xx in (ox + i, ox + w - 1 - i):
                o = ((oy + y) * cw_total + xx) * 3
                canvas[o : o + 3] = bytes(color)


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
        canvas[i : i + 3] = bytes(BG)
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
        entry = {
            "id": rid,
            "row": row,
            "col": col,
            "source": str(path),
            "source_sha256_16": sha,
            "face_crop": "",
            "hand_crop": "",
        }
        for kind in ("face", "hand"):
            boxes = (crops.get(Path(path).name) or {}).get(kind) or []
            if boxes and not isinstance(boxes[0], list):
                boxes = [boxes]
            rendered = []
            for box in boxes:
                cw, ch, cpx = crop_rgb(w, h, rgb, box)
                factor = 1
                while cw // factor > cell_w // 3 or ch // factor > cell_h // 3:
                    factor += 1
                if factor > 1:
                    cw, ch, cpx = scale_fit(cw, ch, cpx, cw // factor, ch // factor)
                # builder fix: the inset side is random per image and crop kind
                side = secrets.choice(("left", "right"))
                cx = ox + 4 if side == "left" else ox + cell_w - cw - 4
                cy = oy + 4 if kind == "face" else oy + cell_h - ch - 4
                paste(canvas, sheet_w, cx, cy, cw, ch, cpx)
                border(canvas, sheet_w, cx, cy, cw, ch, CROP_BORDER)
                rendered.append([box[0], box[1], box[2], box[3], factor, side])
            entry[f"{kind}_crop"] = json.dumps(rendered)
        mapping.append(entry)
    encode_png(out_path, sheet_w, sheet_h, bytes(canvas))
    with Path(mapping_path).open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=["id", "row", "col", "source", "source_sha256_16", "face_crop", "hand_crop"],
        )
        writer.writeheader()
        writer.writerows(mapping)
    return {
        "images": len(images),
        "cols": cols,
        "rows": rows,
        "cell": [cell_w, cell_h],
        "sheet": [sheet_w, sheet_h],
        "out": str(out_path),
        "mapping": str(mapping_path),
        "ids": [m["id"] for m in mapping],
    }


def _as_box_list(value):
    if not value:
        return []
    if isinstance(value[0], list):
        return value
    return [value]


def build_pack(pairs, out_dir, cell_w, cell_h, crops=None, start_index=1):
    """Blind owner pack: public sheet + PRIVATE mapping.

    pairs: list of lists of image paths (each inner list is one pair; the sheet
    lays each pair out as one row of cells). Cells carry only the neutral
    public label "Pair NN" — never a source name, variant or seed. Face/hand
    crops go to native-size panels in a strip under the pair row (no
    downscaling), each panel labeled with the same public pair label. Crop
    inset side in legacy mode is random; panel placement is deterministic
    left-to-right. The PRIVATE mapping (id -> source sha, crop boxes) is
    written with mode 0600 and must not be opened before picks are recorded.
    """
    out_dir = Path(out_dir)
    public = out_dir / "public"
    private = out_dir / "PRIVATE"
    public.mkdir(parents=True, exist_ok=True)
    private.mkdir(parents=True, exist_ok=True)
    if not pairs or any(len(p) != 2 for p in pairs):
        raise ValueError("each pair must have exactly 2 images")
    crops = crops or {}
    # blind fix (audit P1): which image lands left/right is random per pair and
    # recorded only in the private mapping (cell L/R), never a function of the
    # --pairs argument order.
    pairs = [list(secrets.SystemRandom().sample(list(p), 2)) for p in pairs]
    sheet_w = 2 * cell_w
    label_h = 7 + 4  # label chip height at scale 1
    rows = []
    strip_h = 0
    prepared = []
    for pair in pairs:
        panels = []
        for path in pair:
            w, h, bpp, px = decode_png(path)
            rgb = to_rgb(w, h, bpp, px)
            entry_crops: dict[str, list[list[int | str]]] = {}
            for kind in ("face", "hand"):
                for box in _as_box_list((crops.get(Path(path).name) or {}).get(kind)):
                    cw, ch, cpx = crop_rgb(w, h, rgb, box)  # native size, no resample
                    side = secrets.choice(("left", "right"))
                    panels.append(
                        {
                            "source": str(path),
                            "kind": kind,
                            "box": box,
                            "w": cw,
                            "h": ch,
                            "px": cpx,
                            "side": side,
                        }
                    )
                    entry_crops.setdefault(kind, []).append(
                        [box[0], box[1], box[2], box[3], cw, ch, side]
                    )
            prepared.append(
                {
                    "path": str(path),
                    "w": w,
                    "h": h,
                    "rgb": rgb,
                    "sha": hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16],
                    "crops": entry_crops,
                }
            )
        rows.append({"images": prepared[-2:], "panels": panels})
        if panels:
            strip_h = max(strip_h, max(p["h"] for p in panels) + label_h + 6)
    row_h = cell_h + (strip_h if strip_h else 0)
    sheet_h = row_h * len(rows)
    canvas = bytearray(sheet_w * sheet_h * 3)
    for i in range(0, len(canvas), 3):
        canvas[i : i + 3] = bytes(BG)
    mapping = []
    panels_out = []
    for pi, row in enumerate(rows):
        label = f"Pair {start_index + pi:02d}"
        oy = pi * row_h
        for ci, img in enumerate(row["images"]):
            ox = ci * cell_w
            nw, nh, scaled = scale_fit(img["w"], img["h"], img["rgb"], cell_w, cell_h)
            paste(canvas, sheet_w, ox + (cell_w - nw) // 2, oy + (cell_h - nh) // 2, nw, nh, scaled)
            draw_label_chip(canvas, sheet_w, ox + 4, oy + 4, label)
            mapping.append(
                {
                    "id": secrets.token_hex(4),
                    "pair": label,
                    "cell": "L" if ci == 0 else "R",
                    "source": img["path"],
                    "source_sha256_16": img["sha"],
                    "crops": json.dumps(img["crops"]),
                }
            )
        # native-size crop panels in the strip under the pair row
        if row["panels"]:
            py = oy + cell_h + 2
            px_cursor = 4
            for panel in row["panels"]:
                draw_label_chip(canvas, sheet_w, px_cursor, py, label)
                py_panel = py + label_h + 2
                paste(canvas, sheet_w, px_cursor, py_panel, panel["w"], panel["h"], panel["px"])
                border(canvas, sheet_w, px_cursor, py_panel, panel["w"], panel["h"], CROP_BORDER)
                panels_out.append(
                    {
                        "pair": label,
                        "kind": panel["kind"],
                        "rect": [px_cursor, py_panel, panel["w"], panel["h"]],
                        "side": panel["side"],
                    }
                )
                px_cursor += panel["w"] + 8
    sheet_path = public / "sheet.png"
    encode_png(sheet_path, sheet_w, sheet_h, bytes(canvas))
    (public / "pack.json").write_text(
        json.dumps(
            {
                "pairs": len(rows),
                "cell": [cell_w, cell_h],
                "sheet": [sheet_w, sheet_h],
                "label_format": "Pair NN (public, neutral)",
                "note": "sources and crop boxes are in PRIVATE/mapping.csv — "
                "do not open before recording picks",
            },
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    mapping_path = private / "mapping.csv"
    with mapping_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["id", "pair", "cell", "source", "source_sha256_16", "crops"]
        )
        writer.writeheader()
        writer.writerows(mapping)
    mapping_path.chmod(0o600)
    return {
        "public_sheet": str(sheet_path),
        "public_meta": str(public / "pack.json"),
        "private_mapping": str(mapping_path),
        "sheet": [sheet_w, sheet_h],
        "pairs": len(rows),
        "panels": panels_out,
    }


def _parse_cell(text):
    m = re.fullmatch(r"(\d+)x(\d+)", text.strip())
    if not m:
        raise ValueError(f"--cell must be WxH, got {text!r}")
    return int(m.group(1)), int(m.group(2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument(
        "command",
        nargs="?",
        choices=["pack"],
        default=None,
        help="'pack' selects pack mode (with --pairs/--out-dir)",
    )
    parser.add_argument("--images", nargs="+", default=[])
    parser.add_argument("--dir", help="directory of PNGs (sorted by name)")
    parser.add_argument("--out", default=None, help="legacy mode: sheet PNG path")
    parser.add_argument("--mapping", default=None, help="legacy mode: private mapping CSV path")
    parser.add_argument("--cell", default="480x760")
    parser.add_argument("--cols", type=int, default=4)
    parser.add_argument("--crops", help="JSON sidecar {filename: {face: [x,y,w,h], hand: [...]}}")
    parser.add_argument(
        "--pairs", help="pack mode: semicolon-separated pairs of images 'a.png,b.png;c.png,d.png'"
    )
    parser.add_argument("--out-dir", help="pack mode: owner-pack root (public/ + PRIVATE/)")
    args = parser.parse_args(argv)
    cell_w, cell_h = _parse_cell(args.cell)
    crops = json.loads(Path(args.crops).read_text(encoding="utf-8")) if args.crops else None
    if args.pairs or args.command == "pack":
        if not args.pairs:
            parser.error("pack mode needs --pairs 'a.png,b.png;c.png,d.png'")
        if not args.out_dir:
            parser.error("pack mode needs --out-dir")
        pairs = [[p.strip() for p in pair.split(",")] for pair in args.pairs.split(";")]
        summary = build_pack(pairs, args.out_dir, cell_w, cell_h, crops)
        print(json.dumps({k: v for k, v in summary.items() if k != "panels"}))
        print("public pack written; PRIVATE mapping NOT printed — record picks first.")
        return 0
    images = list(args.images)
    if args.dir:
        images += sorted(str(p) for p in Path(args.dir).glob("*.png"))
    if not images:
        parser.error("no images: pass --images and/or --dir")
    if not args.out or not args.mapping:
        parser.error("legacy mode needs --out and --mapping")
    summary = build_sheet(images, args.out, args.mapping, cell_w, cell_h, args.cols, crops)
    print(json.dumps({k: v for k, v in summary.items() if k != "ids"}))
    print(f"mapping (private): {summary['mapping']} — IDs are random; keep it out of the sheet.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
