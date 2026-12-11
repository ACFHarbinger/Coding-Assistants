"""Crop and rotate 8-bit RGB or RGBA PNGs. Stdlib only.

``edit_png`` keeps the source's ComfyUI ``prompt`` and ``workflow`` text chunks.
"""

from __future__ import annotations

import struct
import zlib

_SIG = b"\x89PNG\r\n\x1a\n"
_TEXT_TAGS = (b"tEXt", b"iTXt")
_KEPT_KEYWORDS = (b"prompt", b"workflow")


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def _chunk(tag: bytes, data: bytes) -> bytes:
    body = tag + data
    return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def decode_png(data: bytes) -> tuple[int, int, int, list[bytearray]]:
    """Return width, height, bytes per pixel, and unfiltered rows."""
    if not data.startswith(_SIG):
        raise ValueError("not a PNG")
    pos = len(_SIG)
    width = height = color = depth = interlace = None
    idat = bytearray()
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        tag = data[pos + 4 : pos + 8]
        start = pos + 8
        end = start + length
        if end + 4 > len(data):
            raise ValueError("truncated PNG")
        chunk = data[start:end]
        if tag == b"IHDR":
            width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
        elif tag == b"IDAT":
            idat += chunk
        elif tag == b"IEND":
            break
        pos = end + 4
    if width is None or height is None or color is None or depth is None or interlace is None:
        raise ValueError("PNG is missing IHDR")
    if depth != 8 or color not in (2, 6) or interlace != 0:
        raise ValueError("only non-interlaced 8-bit RGB or RGBA PNGs can be edited")
    bpp = 3 if color == 2 else 4
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error as exc:
        raise ValueError("PNG pixels could not be read") from exc
    stride = width * bpp
    need = height * (1 + stride)
    if len(raw) < need:
        raise ValueError("truncated PNG")
    rows: list[bytearray] = []
    prev = bytearray(stride)
    offset = 0
    for _ in range(height):
        filter_type = raw[offset]
        row = bytearray(raw[offset + 1 : offset + 1 + stride])
        offset += 1 + stride
        out = bytearray(stride)
        for i, value in enumerate(row):
            left = out[i - bpp] if i >= bpp else 0
            up = prev[i]
            ul = prev[i - bpp] if i >= bpp else 0
            if filter_type == 0:
                out[i] = value
            elif filter_type == 1:
                out[i] = (value + left) & 255
            elif filter_type == 2:
                out[i] = (value + up) & 255
            elif filter_type == 3:
                out[i] = (value + ((left + up) // 2)) & 255
            elif filter_type == 4:
                out[i] = (value + _paeth(left, up, ul)) & 255
            else:
                raise ValueError(f"unknown PNG filter {filter_type}")
        rows.append(out)
        prev = out
    return width, height, bpp, rows


def _iter_chunks(data: bytes):
    """Yield ``(tag, body)`` for each chunk. Stops at IEND or a truncated chunk."""
    pos = len(_SIG)
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        tag = data[pos + 4 : pos + 8]
        end = pos + 8 + length
        if end + 4 > len(data):
            return
        yield tag, data[pos + 8 : end]
        if tag == b"IEND":
            return
        pos = end + 4


# Ported from Project-Dark-Star control/src/datasets/adjust.py (_pnginfo) at 7d720ab:
# the ComfyUI "prompt" and "workflow" chunks survive a crop or rotate.
def text_chunks(data: bytes) -> list[tuple[bytes, bytes]]:
    """Raw ``tEXt``/``iTXt`` chunks whose keyword is ``prompt`` or ``workflow``.

    Bodies are kept byte for byte. A file that is not a PNG has none.
    """
    if not data.startswith(_SIG):
        return []
    kept = []
    for tag, body in _iter_chunks(data):
        if tag in _TEXT_TAGS and body.split(b"\x00", 1)[0] in _KEPT_KEYWORDS:
            kept.append((tag, bytes(body)))
    return kept


def encode_png(
    width: int,
    height: int,
    bpp: int,
    rows: list[bytearray],
    *,
    text: list[tuple[bytes, bytes]] | tuple = (),
) -> bytes:
    """Encode rows. ``text`` chunks (``tEXt``/``iTXt`` only) go between IHDR and IDAT."""
    if bpp not in (3, 4):
        raise ValueError("bpp must be 3 or 4")
    color = 2 if bpp == 3 else 6
    ihdr = struct.pack(">IIBBBBB", width, height, 8, color, 0, 0, 0)
    raw = bytearray()
    for row in rows:
        raw.append(0)
        raw += row
    extra = []
    for tag, body in text:
        if tag not in _TEXT_TAGS:
            raise ValueError("only tEXt and iTXt chunks can be kept")
        extra.append(_chunk(tag, body))
    return b"".join(
        (
            _SIG,
            _chunk(b"IHDR", ihdr),
            *extra,
            _chunk(b"IDAT", zlib.compress(bytes(raw), 9)),
            _chunk(b"IEND", b""),
        )
    )


# Ported from Project-Dark-Star control/src/datasets/adjust.py (crop/rotate with pnginfo) at 7d720ab.
def edit_png(
    data: bytes,
    *,
    box: tuple[int, int, int, int] | None = None,
    degrees: int | None = None,
) -> tuple[bytes, int, int]:
    """Crop (``box`` is x, y, w, h) then rotate. Returns new bytes, width, height.

    The source's ``prompt`` and ``workflow`` text chunks are written into the result.
    """
    width, height, bpp, rows = decode_png(data)
    if box is not None:
        width, height, rows = crop(width, height, bpp, rows, *box)
    if degrees is not None:
        width, height, rows = rotate(width, height, bpp, rows, degrees)
    return encode_png(width, height, bpp, rows, text=text_chunks(data)), width, height


def crop(
    width: int,
    height: int,
    bpp: int,
    rows: list[bytearray],
    x: int,
    y: int,
    crop_w: int,
    crop_h: int,
) -> tuple[int, int, list[bytearray]]:
    if crop_w < 1 or crop_h < 1:
        raise ValueError("crop is empty")
    if x < 0 or y < 0 or x + crop_w > width or y + crop_h > height:
        raise ValueError("crop is outside the image")
    cropped = [row[x * bpp : (x + crop_w) * bpp] for row in rows[y : y + crop_h]]
    return crop_w, crop_h, cropped


def rotate(
    width: int,
    height: int,
    bpp: int,
    rows: list[bytearray],
    degrees: int,
) -> tuple[int, int, list[bytearray]]:
    if degrees not in (0, 90, 180, 270):
        raise ValueError("rotate must be 0, 90, 180, or 270")
    if degrees == 0:
        return width, height, [bytearray(row) for row in rows]
    if degrees == 180:
        turned = []
        for row in reversed(rows):
            pixels = [row[i : i + bpp] for i in range(0, width * bpp, bpp)]
            turned.append(bytearray(b"".join(reversed(pixels))))
        return width, height, turned
    # 90 and 270. Build pixels then write rows.
    pixels = [
        [row[x * bpp : (x + 1) * bpp] for x in range(width)]
        for row in rows
    ]
    if degrees == 90:
        turned = [
            b"".join(pixels[height - 1 - y][x] for y in range(height))
            for x in range(width)
        ]
        return height, width, [bytearray(row) for row in turned]
    turned = [
        b"".join(pixels[y][width - 1 - x] for y in range(height))
        for x in range(width)
    ]
    return height, width, [bytearray(row) for row in turned]
