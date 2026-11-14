"""Grid layout planning, stdlib-only PNG assembly, and renderer protocol (§6.8)."""

from __future__ import annotations

import hashlib
import math
import struct
import zlib
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from rogue_play_pipeline.eval.suite import EvalError

GROUND: tuple[int, int, int] = (11, 11, 16)
_PNG_SIG = b"\x89PNG\r\n\x1a\n"


class GridError(EvalError, ValueError):
    """Invalid grid layout configuration or unreadable PNG input."""


class EvalRendererUnavailableError(EvalError, NotImplementedError):
    """Raised by the real renderer until a ComfyUI eval generation job exists."""


@dataclass(frozen=True)
class RenderRequest:
    """Input passed to an injectable :class:`EvalRenderer` implementation."""

    prompt_id: str
    section: str
    prompt: str
    negative_prompt: str
    seed: int
    checkpoint: str
    output_path: Path
    width: int = 512
    height: int = 512
    adapter_tier: str = "T0"


@runtime_checkable
class EvalRenderer(Protocol):
    """Protocol for generating a sample PNG from a prompt and seed."""

    def render(self, request: RenderRequest) -> Path: ...


class ComfyEvalRenderer:
    """Real Eval v0 renderer stub; raises until a ComfyUI eval job is wired."""

    def render(self, request: RenderRequest) -> Path:
        raise EvalRendererUnavailableError(
            "Real image generation is disabled in Eval v0 (no ComfyUI eval job yet); "
            "provide existing PNGs or inject a test EvalRenderer."
        )


@dataclass(frozen=True)
class GridEntry:
    """One prompt-and-seed PNG placement input for :func:`plan_grid`."""

    prompt_id: str
    section: str
    seed: int
    image_path: Path


@dataclass(frozen=True)
class GridCell:
    """Resolved cell coordinates for one entry on a contact sheet."""

    index: int
    row: int
    col: int
    x: int
    y: int
    width: int
    height: int
    prompt_id: str
    section: str
    seed: int
    image_path: Path

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "row": self.row,
            "col": self.col,
            "x": self.x,
            "y": self.y,
            "width": self.width,
            "height": self.height,
            "prompt_id": self.prompt_id,
            "section": self.section,
            "seed": self.seed,
            "image_path": str(self.image_path),
        }


@dataclass(frozen=True)
class GridPlan:
    """Complete deterministic contact-sheet geometry."""

    cols: int
    rows: int
    cell_width: int
    cell_height: int
    gap: int
    margin: int
    sheet_width: int
    sheet_height: int
    background: tuple[int, int, int]
    cells: tuple[GridCell, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "cols": self.cols,
            "rows": self.rows,
            "cell_width": self.cell_width,
            "cell_height": self.cell_height,
            "gap": self.gap,
            "margin": self.margin,
            "sheet_width": self.sheet_width,
            "sheet_height": self.sheet_height,
            "background": list(self.background),
            "cells": [cell.to_dict() for cell in self.cells],
        }


def _validate_rgb_color(color: tuple[int, int, int], name: str) -> tuple[int, int, int]:
    if len(color) != 3 or any(
        isinstance(c, bool) or not isinstance(c, int) or not 0 <= c <= 255 for c in color
    ):
        raise GridError(f"{name} must be an (R, G, B) tuple of ints in 0..255")
    return (color[0], color[1], color[2])


def plan_grid(
    entries: Sequence[GridEntry],
    *,
    cols: int | None = None,
    cell_size: tuple[int, int] = (256, 256),
    gap: int = 8,
    margin: int = 8,
    background: tuple[int, int, int] = GROUND,
) -> GridPlan:
    """Compute a deterministic contact-sheet layout for ``entries``."""
    if not entries:
        raise GridError("cannot plan a grid with zero entries")
    cell_w, cell_h = cell_size
    if cell_w < 1 or cell_h < 1:
        raise GridError(f"cell_size must be positive, got {cell_size}")
    if gap < 0 or margin < 0:
        raise GridError(f"gap and margin must be non-negative, got gap={gap}, margin={margin}")
    bg = _validate_rgb_color(background, "background")

    resolved_cols = min(len(entries), 4) if cols is None else cols
    if resolved_cols < 1:
        raise GridError(f"cols must be >= 1, got {resolved_cols}")

    rows = (len(entries) + resolved_cols - 1) // resolved_cols
    sheet_w = 2 * margin + resolved_cols * cell_w + (resolved_cols - 1) * gap
    sheet_h = 2 * margin + rows * cell_h + (rows - 1) * gap

    cells: list[GridCell] = []
    for index, entry in enumerate(entries):
        row = index // resolved_cols
        col = index % resolved_cols
        x = margin + col * (cell_w + gap)
        y = margin + row * (cell_h + gap)
        cells.append(
            GridCell(
                index=index,
                row=row,
                col=col,
                x=x,
                y=y,
                width=cell_w,
                height=cell_h,
                prompt_id=entry.prompt_id,
                section=entry.section,
                seed=entry.seed,
                image_path=Path(entry.image_path),
            )
        )

    return GridPlan(
        cols=resolved_cols,
        rows=rows,
        cell_width=cell_w,
        cell_height=cell_h,
        gap=gap,
        margin=margin,
        sheet_width=sheet_w,
        sheet_height=sheet_h,
        background=bg,
        cells=tuple(cells),
    )


def decode_png(path: Path | str) -> tuple[int, int, bytes]:
    """Decode an 8-bit non-interlaced RGB or RGBA PNG using stdlib only."""
    target = Path(path)
    try:
        data = target.read_bytes()
    except OSError as exc:
        raise GridError(f"{target}: cannot read PNG: {exc}") from None

    if len(data) < 33 or data[:8] != _PNG_SIG:
        raise GridError(f"{target}: not a PNG")

    pos = 8
    idat_parts: list[bytes] = []
    width = 0
    height = 0
    depth = 0
    ctype = -1
    interlace = 0
    saw_ihdr = False
    saw_iend = False

    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        tag = data[pos + 4 : pos + 8]
        chunk_end = pos + 8 + length
        if chunk_end + 4 > len(data):
            raise GridError(f"{target}: truncated PNG chunk {tag!r}")
        chunk = data[pos + 8 : chunk_end]
        if tag == b"IHDR":
            if length < 13:
                raise GridError(f"{target}: malformed IHDR")
            width, height, depth, ctype, comp, filt_method, interlace = struct.unpack(
                ">IIBBBBB", chunk[:13]
            )
            if comp != 0 or filt_method != 0 or interlace != 0:
                raise GridError(f"{target}: unsupported PNG compression/filter/interlace mode")
            saw_ihdr = True
        elif tag == b"IDAT":
            idat_parts.append(chunk)
        elif tag == b"IEND":
            saw_iend = True
            break
        pos = chunk_end + 4

    if not saw_ihdr or not saw_iend or width < 1 or height < 1:
        raise GridError(f"{target}: missing valid IHDR or IEND")
    if depth != 8 or ctype not in (2, 6):
        raise GridError(
            f"{target}: only 8-bit RGB/RGBA PNG is supported (depth={depth}, ctype={ctype})"
        )
    if not idat_parts:
        raise GridError(f"{target}: PNG has no IDAT image data")

    try:
        raw = zlib.decompress(b"".join(idat_parts))
    except zlib.error as exc:
        raise GridError(f"{target}: corrupt PNG zlib stream: {exc}") from None

    bpp = 4 if ctype == 6 else 3
    stride = width * bpp
    expected_len = height * (stride + 1)
    if len(raw) != expected_len:
        raise GridError(f"{target}: decompressed length {len(raw)} != expected {expected_len}")

    out = bytearray(height * stride)
    prev = bytearray(stride)
    cursor = 0
    for y in range(height):
        filt = raw[cursor]
        cursor += 1
        line = bytearray(raw[cursor : cursor + stride])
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
            raise GridError(f"{target}: unknown PNG filter {filt}")
        out[y * stride : (y + 1) * stride] = line
        prev = line

    if bpp == 3:
        return width, height, bytes(out)

    rgb = bytearray(width * height * 3)
    for i in range(width * height):
        rgb[i * 3 : i * 3 + 3] = out[i * 4 : i * 4 + 3]
    return width, height, bytes(rgb)


def _png_chunk(tag: bytes, payload: bytes) -> bytes:
    crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
    return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)


def encode_png(path: Path | str, width: int, height: int, rgb: bytes) -> Path:
    """Write an 8-bit RGB PNG from packed row-major ``rgb`` bytes."""
    if width < 1 or height < 1:
        raise GridError(f"PNG dimensions must be positive, got {width}x{height}")
    if len(rgb) != width * height * 3:
        raise GridError(f"rgb length {len(rgb)} does not match {width}*{height}*3")

    stride = width * 3
    raw = bytearray((stride + 1) * height)
    for y in range(height):
        dst_off = y * (stride + 1)
        raw[dst_off] = 0
        raw[dst_off + 1 : dst_off + 1 + stride] = rgb[y * stride : (y + 1) * stride]

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    payload = (
        _PNG_SIG
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", zlib.compress(bytes(raw), 6))
        + _png_chunk(b"IEND", b"")
    )
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def solid_rgb(width: int, height: int, color: tuple[int, int, int] = GROUND) -> bytearray:
    """Allocate a solid RGB buffer."""
    r, g, b = _validate_rgb_color(color, "color")
    return bytearray(bytes((r, g, b)) * (width * height))


def paste_rgb(
    canvas_w: int,
    canvas_h: int,
    canvas: bytearray,
    src_w: int,
    src_h: int,
    src: bytes,
    left: int,
    top: int,
) -> None:
    """Copy ``src`` RGB bytes onto ``canvas`` in-place, clipping to bounds."""
    if left >= canvas_w or top >= canvas_h or left + src_w <= 0 or top + src_h <= 0:
        return
    copy_x0 = max(0, -left)
    copy_x1 = min(src_w, canvas_w - left)
    span_bytes = (copy_x1 - copy_x0) * 3
    if span_bytes <= 0:
        return
    for sy in range(max(0, -top), min(src_h, canvas_h - top)):
        dy = top + sy
        si = (sy * src_w + copy_x0) * 3
        di = (dy * canvas_w + (left + copy_x0)) * 3
        canvas[di : di + span_bytes] = src[si : si + span_bytes]


def resize_rgb_bilinear(src_w: int, src_h: int, src: bytes, dst_w: int, dst_h: int) -> bytes:
    """Bilinearly resize an 8-bit RGB image buffer using stdlib math only."""
    if dst_w == src_w and dst_h == src_h:
        return src
    if dst_w < 1 or dst_h < 1 or src_w < 1 or src_h < 1:
        raise GridError("resize dimensions must be positive")
    out = bytearray(dst_w * dst_h * 3)
    for y in range(dst_h):
        fy = (y + 0.5) * src_h / dst_h - 0.5
        if fy <= 0.0:
            y0, wy = 0, 0.0
        else:
            y0 = math.floor(fy)
            wy = fy - y0
            if y0 >= src_h - 1:
                y0, wy = src_h - 1, 0.0
        y1 = min(y0 + 1, src_h - 1)
        for x in range(dst_w):
            fx = (x + 0.5) * src_w / dst_w - 0.5
            if fx <= 0.0:
                x0, wx = 0, 0.0
            else:
                x0 = math.floor(fx)
                wx = fx - x0
                if x0 >= src_w - 1:
                    x0, wx = src_w - 1, 0.0
            x1 = min(x0 + 1, src_w - 1)
            di = (y * dst_w + x) * 3
            for c in range(3):
                p00 = src[(y0 * src_w + x0) * 3 + c]
                p10 = src[(y0 * src_w + x1) * 3 + c]
                p01 = src[(y1 * src_w + x0) * 3 + c]
                p11 = src[(y1 * src_w + x1) * 3 + c]
                top = p00 * (1.0 - wx) + p10 * wx
                bot = p01 * (1.0 - wx) + p11 * wx
                out[di + c] = max(0, min(255, round(top * (1.0 - wy) + bot * wy)))
    return bytes(out)


def _fit_into_box(
    src_w: int, src_h: int, src: bytes, box_w: int, box_h: int
) -> tuple[int, int, bytes]:
    scale = min(box_w / src_w, box_h / src_h)
    fitted_w = max(1, min(box_w, round(src_w * scale)))
    fitted_h = max(1, min(box_h, round(src_h * scale)))
    fitted = (
        src
        if (fitted_w, fitted_h) == (src_w, src_h)
        else resize_rgb_bilinear(src_w, src_h, src, fitted_w, fitted_h)
    )
    return fitted_w, fitted_h, fitted


def assemble_contact_sheet(plan: GridPlan, output_path: Path | str) -> dict[str, Any]:
    """Assemble existing PNGs into a contact sheet matching ``plan``."""
    canvas = solid_rgb(plan.sheet_width, plan.sheet_height, plan.background)
    manifest_cells: list[dict[str, Any]] = []

    for cell in plan.cells:
        src_w, src_h, src_rgb = decode_png(cell.image_path)
        fitted_w, fitted_h, fitted = _fit_into_box(src_w, src_h, src_rgb, cell.width, cell.height)
        offset_x = cell.x + (cell.width - fitted_w) // 2
        offset_y = cell.y + (cell.height - fitted_h) // 2
        paste_rgb(
            plan.sheet_width,
            plan.sheet_height,
            canvas,
            fitted_w,
            fitted_h,
            fitted,
            offset_x,
            offset_y,
        )
        sha = hashlib.sha256(cell.image_path.read_bytes()).hexdigest()
        manifest_cells.append(
            {
                **cell.to_dict(),
                "source_width": src_w,
                "source_height": src_h,
                "fitted_width": fitted_w,
                "fitted_height": fitted_h,
                "sha256": sha,
            }
        )

    out = encode_png(output_path, plan.sheet_width, plan.sheet_height, bytes(canvas))
    return {
        "output_path": str(out),
        "width": plan.sheet_width,
        "height": plan.sheet_height,
        "cols": plan.cols,
        "rows": plan.rows,
        "cell_count": len(manifest_cells),
        "cells": manifest_cells,
    }


def assemble_side_by_side(
    left_path: Path | str,
    right_path: Path | str,
    output_path: Path | str,
    *,
    cell_size: tuple[int, int] | None = None,
    gap: int = 8,
    background: tuple[int, int, int] = GROUND,
) -> tuple[int, int]:
    """Compose two PNGs left-and-right with zero text labels (blind-pack safe)."""
    if gap < 0:
        raise GridError(f"gap must be >= 0, got {gap}")
    lw, lh, lrgb = decode_png(left_path)
    rw, rh, rrgb = decode_png(right_path)
    box_w, box_h = (max(lw, rw), max(lh, rh)) if cell_size is None else cell_size
    if box_w < 1 or box_h < 1:
        raise GridError(f"cell_size must be positive, got {(box_w, box_h)}")

    flw, flh, fl = _fit_into_box(lw, lh, lrgb, box_w, box_h)
    frw, frh, fr = _fit_into_box(rw, rh, rrgb, box_w, box_h)

    total_w = 2 * box_w + gap
    total_h = box_h
    canvas = solid_rgb(total_w, total_h, background)
    paste_rgb(total_w, total_h, canvas, flw, flh, fl, (box_w - flw) // 2, (box_h - flh) // 2)
    paste_rgb(
        total_w,
        total_h,
        canvas,
        frw,
        frh,
        fr,
        box_w + gap + (box_w - frw) // 2,
        (box_h - frh) // 2,
    )
    encode_png(output_path, total_w, total_h, bytes(canvas))
    return total_w, total_h
