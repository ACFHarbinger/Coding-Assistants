"""Pure-Python RGB/luma raster helpers shared across the extractor modules."""

from __future__ import annotations

import itertools
import struct
import zlib
from array import array
from collections.abc import Sequence
from dataclasses import dataclass, field

try:  # optional accelerator; the stdlib scalar paths below are the fallback
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None


@dataclass
class RgbFrame:
    """8-bit packed RGB raster with lazily cached BT.601 integer luma.

    The luma cache is an ``array('B')`` (1 byte/pixel; indexes, slices, sums and
    ``numpy.asarray`` like a list) so a long clip's cached lumas stay ~20 KB per
    analysis frame instead of ~166 KB for a list of Python ints.
    """

    width: int
    height: int
    rgb: bytes
    _luma: array | None = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.width < 1 or self.height < 1:
            raise ValueError("frame dimensions must be positive")
        expected = self.width * self.height * 3
        if len(self.rgb) != expected:
            raise ValueError(f"expected {expected} rgb bytes, got {len(self.rgb)}")

    @property
    def luma(self) -> Sequence[int]:
        if self._luma is None and _np is not None:
            px = _np.frombuffer(self.rgb, dtype=_np.uint8).reshape(-1, 3).astype(_np.int64)
            luma = (px[:, 0] * 299 + px[:, 1] * 587 + px[:, 2] * 114) // 1000
            self._luma = array("B", luma.astype(_np.uint8).tobytes())
        if self._luma is None:
            rgb = self.rgb
            n = self.width * self.height
            out = [0] * n
            j = 0
            for i in range(n):
                out[i] = (rgb[j] * 299 + rgb[j + 1] * 587 + rgb[j + 2] * 114) // 1000
                j += 3
            self._luma = array("B", out)
        return self._luma

    def luma_at(self, x: int, y: int) -> int:
        cx = 0 if x < 0 else (self.width - 1 if x >= self.width else x)
        cy = 0 if y < 0 else (self.height - 1 if y >= self.height else y)
        return self.luma[cy * self.width + cx]

    def pixel_at(self, x: int, y: int) -> tuple[int, int, int]:
        cx = 0 if x < 0 else (self.width - 1 if x >= self.width else x)
        cy = 0 if y < 0 else (self.height - 1 if y >= self.height else y)
        off = (cy * self.width + cx) * 3
        return self.rgb[off], self.rgb[off + 1], self.rgb[off + 2]


def from_stitch_image(image: object) -> RgbFrame:
    """Convert a ``stitch_harness.image.Image`` (or duck-typed RGB object) to RgbFrame."""
    width = int(getattr(image, "width"))
    height = int(getattr(image, "height"))
    rgb = bytes(getattr(image, "rgb"))
    return RgbFrame(width=width, height=height, rgb=rgb)


def png_dimensions(data: bytes) -> tuple[int, int, int, int] | None:
    """Fast O(1) PNG IHDR parse returning ``(width, height, bit_depth, colour_type)``."""
    if len(data) < 33 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    if data[12:16] != b"IHDR":
        return None
    width, height, depth, colour, _comp, _filt, _interlace = struct.unpack(
        ">IIBBBBB", data[16:29]
    )
    return width, height, depth, colour


def decode_png_rgb(data: bytes) -> RgbFrame:
    """Decode an 8-bit non-interlaced grayscale/RGB/RGBA PNG into an :class:`RgbFrame`."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not a PNG signature")
    pos = 8
    idat = bytearray()
    width = height = colour = depth = interlace = None
    while pos + 8 <= len(data):
        length = int.from_bytes(data[pos : pos + 4], "big")
        name = data[pos + 4 : pos + 8]
        if pos + 12 + length > len(data):
            raise ValueError("truncated PNG chunk")
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if name == b"IHDR":
            if length != 13:
                raise ValueError("invalid IHDR length")
            width, height, depth, colour, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", chunk
            )
        elif name == b"IDAT":
            idat += chunk
        elif name == b"IEND":
            break
    if (
        width is None
        or height is None
        or depth != 8
        or colour not in (0, 2, 6)
        or interlace != 0
        or not idat
    ):
        raise ValueError(
            f"unsupported PNG format (depth={depth}, colour={colour}, interlace={interlace})"
        )
    channels = {0: 1, 2: 3, 6: 4}[colour]
    stride = width * channels
    raw = zlib.decompress(bytes(idat))
    if len(raw) < (stride + 1) * height:
        raise ValueError("truncated PNG scanline data")
    rgb = bytearray(width * height * 3)
    prev = bytearray(stride)
    offset = 0
    out_pos = 0
    for _y in range(height):
        filt = raw[offset]
        offset += 1
        line = bytearray(raw[offset : offset + stride])
        offset += stride
        if filt == 0:
            pass
        elif filt == 1:
            for i in range(channels, stride):
                line[i] = (line[i] + line[i - channels]) & 0xFF
        elif filt == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 0xFF
        elif filt == 3:
            for i in range(stride):
                left = line[i - channels] if i >= channels else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif filt == 4:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = prev[i]
                c = prev[i - channels] if i >= channels else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 0xFF
        else:
            raise ValueError(f"unsupported PNG filter {filt}")
        prev = line
        if channels == 3:
            rgb[out_pos : out_pos + stride] = line
            out_pos += stride
        elif channels == 4:
            for x in range(width):
                s = x * 4
                rgb[out_pos] = line[s]
                rgb[out_pos + 1] = line[s + 1]
                rgb[out_pos + 2] = line[s + 2]
                out_pos += 3
        else:
            for x in range(width):
                v = line[x]
                rgb[out_pos] = v
                rgb[out_pos + 1] = v
                rgb[out_pos + 2] = v
                out_pos += 3
    return RgbFrame(width=width, height=height, rgb=bytes(rgb))


def decode_png_analysis(data: bytes, max_width: int = 480) -> RgbFrame:
    """Decode a PNG of any depth to an 8-bit RGB raster at most ``max_width`` wide.

    Used for catalog dHash analysis only. Prefers Pillow (fast, handles 16-bit
    PNGs and any filter type) with a box-filter downscale, because the pure
    Python :func:`decode_png_rgb` costs ~2 s per 1080p frame and rejects 16-bit
    PNGs. Falls back to the pure decoder when Pillow is unavailable.
    """
    try:
        import io

        from PIL import Image  # type: ignore[import-not-found]
    except ImportError:
        return decode_png_rgb(data)
    with Image.open(io.BytesIO(data)) as im:
        if im.mode in ("I;16", "I;16B", "I;16L", "I"):
            im = im.point(lambda v: v / 257.0).convert("L") if im.mode != "I" else im.convert("L")
        im = im.convert("RGB")
        if im.width > max_width:
            h = max(1, round(im.height * max_width / im.width))
            im = im.resize((max_width, h), Image.BOX)
        return RgbFrame(width=im.width, height=im.height, rgb=im.tobytes())


def compute_dhash_from_luma(luma: Sequence[int], width: int, height: int) -> str:
    """64-bit difference hash matching ``pipeline.src.datasets.import_folder._dhash``."""
    grid: list[list[int]] = []
    for cy in range(8):
        y0 = cy * height // 8
        y1 = max((cy + 1) * height // 8, y0 + 1)
        row: list[int] = []
        for cx in range(9):
            x0 = cx * width // 9
            x1 = max((cx + 1) * width // 9, x0 + 1)
            total = count = 0
            for y in range(y0, min(y1, height)):
                base = y * width
                for x in range(x0, min(x1, width)):
                    total += luma[base + x]
                    count += 1
            row.append(total // count if count else 0)
        grid.append(row)
    value = 0
    for row in grid:
        for left, right in itertools.pairwise(row):
            value = (value << 1) | int(left > right)
    return f"{value:016x}"


def _window_sums(a: "_np.ndarray", radius: int, axis: int) -> "_np.ndarray":
    """Edge-clipped sliding-window sums of ``a`` along ``axis`` (exact int64)."""
    n = a.shape[axis]
    c = _np.concatenate(
        [_np.zeros_like(_np.take(a, [0], axis=axis)), _np.cumsum(a, axis=axis)], axis=axis
    )
    idx = _np.arange(n)
    hi = _np.minimum(idx + radius, n - 1) + 1
    lo = _np.maximum(idx - radius, 0)
    return _np.take(c, hi, axis=axis) - _np.take(c, lo, axis=axis)


def _box_blur_np(luma: Sequence[int], width: int, height: int, radius: int) -> "_np.ndarray":
    a = _np.asarray(luma, dtype=_np.int64).reshape(height, width)
    total = _window_sums(_window_sums(a, radius, 0), radius, 1)
    ones = _np.ones((height, width), dtype=_np.int64)
    count = _window_sums(_window_sums(ones, radius, 0), radius, 1)
    return (total + count // 2) // count


def box_blur_luma(luma: Sequence[int], width: int, height: int, radius: int = 1) -> list[int]:
    """Separable 2D box blur on a luma raster (matches 3x3 box_blur for radius=1)."""
    if radius <= 0:
        return list(luma)
    if _np is not None:
        return _box_blur_np(luma, width, height, radius).ravel().tolist()
    out = [0] * (width * height)
    for y in range(height):
        y0 = max(0, y - radius)
        y1 = min(height - 1, y + radius)
        for x in range(width):
            x0 = max(0, x - radius)
            x1 = min(width - 1, x + radius)
            total = 0
            count = 0
            for yy in range(y0, y1 + 1):
                base = yy * width
                for xx in range(x0, x1 + 1):
                    total += luma[base + xx]
                    count += 1
            out[y * width + x] = (total + count // 2) // count
    return out


def bilinear_sample_luma(
    luma: Sequence[int], width: int, height: int, fx: float, fy: float
) -> float:
    """Bilinear sample on a flat luma array with edge clamping."""
    if fx <= 0.0:
        x0 = x1 = 0
        wx = 0.0
    elif fx >= width - 1:
        x0 = x1 = width - 1
        wx = 0.0
    else:
        x0 = int(fx)
        x1 = x0 + 1
        wx = fx - x0
    if fy <= 0.0:
        y0 = y1 = 0
        wy = 0.0
    elif fy >= height - 1:
        y0 = y1 = height - 1
        wy = 0.0
    else:
        y0 = int(fy)
        y1 = y0 + 1
        wy = fy - y0
    r0 = y0 * width
    r1 = y1 * width
    v00 = luma[r0 + x0]
    v10 = luma[r0 + x1]
    v01 = luma[r1 + x0]
    v11 = luma[r1 + x1]
    top = v00 + (v10 - v00) * wx
    bot = v01 + (v11 - v01) * wx
    return top + (bot - top) * wy
