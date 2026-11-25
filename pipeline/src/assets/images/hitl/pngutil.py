#!/usr/bin/env python3
"""Tiny RGB PNG read/write for the HITL art helpers.

Standard library only. 8-bit RGB and RGBA (alpha dropped). This matches the
codec in pipeline/src/assets/images/contact_sheet.py so a sheet built here can be
opened by the rest of the art tools.
"""

import struct
import zlib
from pathlib import Path

GROUND = (11, 11, 16)  # near-black used by the repo contact sheets


def decode_png(path):
    """Return (width, height, rgb_bytes) for an 8-bit RGB or RGBA PNG."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path}: not a PNG")
    pos, idat, width, height, depth, ctype = 8, b"", 0, 0, 0, 0
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        if pos + 12 + length > len(data):
            raise ValueError(f"{path}: truncated PNG")
        if tag == b"IHDR":
            width, height, depth, ctype = struct.unpack(">IIBB", chunk[:10])
        elif tag == b"IDAT":
            idat += chunk
        pos += 12 + length
    if depth != 8 or ctype not in (2, 6):
        raise ValueError(
            f"{path}: only 8-bit RGB/RGBA PNG is supported "
            f"(depth={depth} ctype={ctype})"
        )
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(idat)
    stride = width * bpp
    out = bytearray(height * stride)
    prev = bytearray(stride)
    cursor = 0
    for y in range(height):
        filt = raw[cursor]
        cursor += 1
        line = bytearray(raw[cursor:cursor + stride])
        cursor += stride
        if filt == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 0xFF
        elif filt == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                up = prev[i]
                diag = prev[i - bpp] if i >= bpp else 0
                pa, pb, pc = abs(up - diag), abs(left - diag), abs(left + up - 2 * diag)
                pred = left if (pa <= pb and pa <= pc) else (up if pb <= pc else diag)
                line[i] = (line[i] + pred) & 0xFF
        elif filt != 0:
            raise ValueError(f"{path}: unknown PNG filter {filt}")
        out[y * stride:(y + 1) * stride] = line
        prev = line
    if bpp == 3:
        return width, height, bytes(out)
    rgb = bytearray(width * height * 3)
    for i in range(width * height):
        rgb[i * 3:i * 3 + 3] = out[i * 4:i * 4 + 3]
    return width, height, bytes(rgb)


def encode_png(path, width, height, rgb):
    """Write an 8-bit RGB PNG. rgb is row-major, 3 bytes per pixel."""
    if len(rgb) != width * height * 3:
        raise ValueError("rgb length does not match width*height*3")

    def chunk(tag, payload):
        return (
            struct.pack(">I", len(payload))
            + tag
            + payload
            + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)
        )

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + chunk(b"IEND", b"")
    )


def solid(width, height, color=GROUND):
    pixel = bytes(color)
    return pixel * (width * height)


def paste(canvas_w, canvas_h, canvas, src_w, src_h, src, left, top):
    """Copy src into canvas. Both are RGB bytes. Clips to the canvas."""
    out = bytearray(canvas)
    for y in range(src_h):
        dy = top + y
        if dy < 0 or dy >= canvas_h:
            continue
        for x in range(src_w):
            dx = left + x
            if dx < 0 or dx >= canvas_w:
                continue
            si = (y * src_w + x) * 3
            di = (dy * canvas_w + dx) * 3
            out[di:di + 3] = src[si:si + 3]
    return bytes(out)
