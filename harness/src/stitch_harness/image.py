"""Small RGB images and a PNG round-trip. Standard library only."""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass

_PNG_SIG = b"\x89PNG\r\n\x1a\n"


class ImageError(ValueError):
    """A buffer or PNG is not a plain 8-bit RGB image."""


@dataclass(frozen=True)
class Image:
    """Row-major 8-bit RGB. Immutable."""

    width: int
    height: int
    rgb: bytes

    def __post_init__(self) -> None:
        if self.width < 1 or self.height < 1:
            raise ImageError("image dimensions must be positive")
        if len(self.rgb) != self.width * self.height * 3:
            raise ImageError(
                f"rgb length {len(self.rgb)} != {self.width}*{self.height}*3"
            )

    def get(self, x: int, y: int) -> tuple[int, int, int]:
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ImageError(f"pixel {(x, y)} outside {self.width}x{self.height}")
        i = (y * self.width + x) * 3
        return self.rgb[i], self.rgb[i + 1], self.rgb[i + 2]

    def luma_at(self, x: int, y: int) -> int:
        r, g, b = self.get(x, y)
        return (r * 3 + g * 4 + b) // 8


def blank(width: int, height: int, color: tuple[int, int, int]) -> Image:
    pixel = bytes(int(c) & 255 for c in color)
    return Image(width, height, pixel * (width * height))


def from_buffer(width: int, height: int, buf: bytearray | bytes) -> Image:
    return Image(width, height, bytes(buf))


def _index(width: int, x: int, y: int) -> int:
    return (y * width + x) * 3


def put(buf: bytearray, width: int, x: int, y: int, color: tuple[int, int, int]) -> None:
    i = _index(width, x, y)
    buf[i] = color[0] & 255
    buf[i + 1] = color[1] & 255
    buf[i + 2] = color[2] & 255


def fill_rect(
    buf: bytearray,
    width: int,
    height: int,
    x: int,
    y: int,
    w: int,
    h: int,
    color: tuple[int, int, int],
) -> None:
    x0 = max(0, x)
    y0 = max(0, y)
    x1 = min(width, x + w)
    y1 = min(height, y + h)
    for yy in range(y0, y1):
        for xx in range(x0, x1):
            put(buf, width, xx, yy, color)


def clone_buffer(image: Image) -> bytearray:
    return bytearray(image.rgb)


def paste_rect(
    image: Image,
    sx: int,
    sy: int,
    sw: int,
    sh: int,
    dx: int,
    dy: int,
) -> Image:
    """Copy a rectangle of ``image`` onto a new image at ``(dx, dy)``."""
    buf = clone_buffer(image)
    for row in range(sh):
        src_y = sy + row
        dst_y = dy + row
        if not (0 <= src_y < image.height and 0 <= dst_y < image.height):
            continue
        for col in range(sw):
            src_x = sx + col
            dst_x = dx + col
            if not (0 <= src_x < image.width and 0 <= dst_x < image.width):
                continue
            put(buf, image.width, dst_x, dst_y, image.get(src_x, src_y))
    return from_buffer(image.width, image.height, buf)


def shift_rows(
    image: Image,
    x: int,
    y: int,
    w: int,
    h: int,
    row0: int,
    shift: int,
    fill: tuple[int, int, int],
) -> Image:
    """Shift rows ``[row0, y+h)`` inside the box right by ``shift`` pixels."""
    buf = clone_buffer(image)
    for yy in range(row0, y + h):
        if not (0 <= yy < image.height):
            continue
        row = [image.get(x + col, yy) if 0 <= x + col < image.width else fill for col in range(w)]
        for col in range(w):
            xx = x + col
            if not (0 <= xx < image.width):
                continue
            src = col - shift
            color = row[src] if 0 <= src < w else fill
            put(buf, image.width, xx, yy, color)
    return from_buffer(image.width, image.height, buf)


def blend_shifted(image: Image, dx: int, dy: int, alpha: float) -> Image:
    """Blend a copy of ``image`` shifted by ``(dx, dy)`` over itself."""
    if not 0.0 <= alpha <= 1.0:
        raise ImageError("alpha must be in [0, 1]")
    buf = clone_buffer(image)
    inv = 1.0 - alpha
    for y in range(image.height):
        sy = y - dy
        if not (0 <= sy < image.height):
            continue
        for x in range(image.width):
            sx = x - dx
            if not (0 <= sx < image.width):
                continue
            dr, dg, db = image.get(x, y)
            sr, sg, sb = image.get(sx, sy)
            put(
                buf,
                image.width,
                x,
                y,
                (
                    int(inv * dr + alpha * sr + 0.5),
                    int(inv * dg + alpha * sg + 0.5),
                    int(inv * db + alpha * sb + 0.5),
                ),
            )
    return from_buffer(image.width, image.height, buf)


def sample(image: Image, x: float, y: float) -> tuple[int, int, int]:
    """Bilinear sample. Coordinates clamp to the image."""
    x = min(max(x, 0.0), image.width - 1)
    y = min(max(y, 0.0), image.height - 1)
    x0 = int(x)
    y0 = int(y)
    x1 = min(x0 + 1, image.width - 1)
    y1 = min(y0 + 1, image.height - 1)
    fx = x - x0
    fy = y - y0
    c00 = image.get(x0, y0)
    c10 = image.get(x1, y0)
    c01 = image.get(x0, y1)
    c11 = image.get(x1, y1)
    out = []
    for channel in range(3):
        top = c00[channel] * (1.0 - fx) + c10[channel] * fx
        bot = c01[channel] * (1.0 - fx) + c11[channel] * fx
        out.append(int(top * (1.0 - fy) + bot * fy + 0.5))
    return out[0], out[1], out[2]


def box_blur(image: Image, radius: int = 1) -> Image:
    if radius < 1:
        return image
    buf = bytearray(len(image.rgb))
    for y in range(image.height):
        for x in range(image.width):
            acc = [0, 0, 0]
            count = 0
            for yy in range(y - radius, y + radius + 1):
                if not 0 <= yy < image.height:
                    continue
                for xx in range(x - radius, x + radius + 1):
                    if not 0 <= xx < image.width:
                        continue
                    pixel = image.get(xx, yy)
                    acc[0] += pixel[0]
                    acc[1] += pixel[1]
                    acc[2] += pixel[2]
                    count += 1
            put(buf, image.width, x, y, (acc[0] // count, acc[1] // count, acc[2] // count))
    return from_buffer(image.width, image.height, buf)


def quantize_blocks(image: Image, block: int = 8) -> Image:
    """Replace each block with its mean colour. A codec-shaped stand-in, not H.264."""
    if block < 1:
        raise ImageError("block must be positive")
    buf = clone_buffer(image)
    for by in range(0, image.height, block):
        for bx in range(0, image.width, block):
            acc = [0, 0, 0]
            count = 0
            y1 = min(image.height, by + block)
            x1 = min(image.width, bx + block)
            for y in range(by, y1):
                for x in range(bx, x1):
                    pixel = image.get(x, y)
                    acc[0] += pixel[0]
                    acc[1] += pixel[1]
                    acc[2] += pixel[2]
                    count += 1
            mean = (acc[0] // count, acc[1] // count, acc[2] // count)
            for y in range(by, y1):
                for x in range(bx, x1):
                    put(buf, image.width, x, y, mean)
    return from_buffer(image.width, image.height, buf)


def _chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def write_png(image: Image) -> bytes:
    """Encode an 8-bit RGB PNG (filter None, no interlace)."""
    raw = bytearray()
    row_bytes = image.width * 3
    for y in range(image.height):
        raw.append(0)
        start = y * row_bytes
        raw.extend(image.rgb[start : start + row_bytes])
    ihdr = struct.pack(">IIBBBBB", image.width, image.height, 8, 2, 0, 0, 0)
    return _PNG_SIG + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _chunk(b"IEND", b"")


def read_png(data: bytes) -> Image:
    """Decode an 8-bit non-interlaced RGB PNG written by :func:`write_png`."""
    if not data.startswith(_PNG_SIG):
        raise ImageError("not a png")
    pos = len(_PNG_SIG)
    width = height = None
    idat = bytearray()
    while pos < len(data):
        if pos + 8 > len(data):
            raise ImageError("truncated png chunk")
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        tag = data[pos + 4 : pos + 8]
        start = pos + 8
        end = start + length
        if end + 4 > len(data):
            raise ImageError("truncated png chunk data")
        chunk = data[start:end]
        expect = struct.unpack(">I", data[end : end + 4])[0]
        actual = zlib.crc32(tag + chunk) & 0xFFFFFFFF
        if expect != actual:
            raise ImageError(f"bad crc for {tag!r}")
        if tag == b"IHDR":
            width, height, depth, color, comp, filt, inter = struct.unpack(">IIBBBBB", chunk)
            if (depth, color, comp, filt, inter) != (8, 2, 0, 0, 0):
                raise ImageError("only 8-bit RGB non-interlaced png is supported")
        elif tag == b"IDAT":
            idat.extend(chunk)
        elif tag == b"IEND":
            break
        pos = end + 4
    if width is None or height is None or not idat:
        raise ImageError("png missing IHDR or IDAT")
    raw = zlib.decompress(bytes(idat))
    row_bytes = width * 3
    expect_len = (row_bytes + 1) * height
    if len(raw) != expect_len:
        raise ImageError("png raw size mismatch")
    rgb = bytearray()
    for y in range(height):
        row = raw[y * (row_bytes + 1) : (y + 1) * (row_bytes + 1)]
        if row[0] != 0:
            raise ImageError("only png filter 0 is supported")
        rgb.extend(row[1:])
    return Image(width, height, bytes(rgb))
