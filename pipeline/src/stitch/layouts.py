"""Clean-room Merge-tab layout modes and dual-engine panorama stitcher (#199).

Implements all seven Image-Toolkit Merge-tab modes in pure Python stdlib +
NumPy + Pillow, plus optional lazy-imported OpenCV ``cv2.Stitcher`` for
``mode="panorama", pan_engine="opencv"``:

  - ``canvas``     : free-placement RGBA composite (explicit ``canvas_layout``
                     or auto-placed horizontal strip from ``inputs``)
  - ``horizontal`` : side-by-side strip with ``spacing`` and 6 alignment modes
  - ``vertical``   : top-to-bottom strip with ``spacing`` and 6 alignment modes
  - ``grid``       : rows x cols grid (auto ``ceil(sqrt(n))`` when omitted)
  - ``sequential`` : pure-NumPy vertical overlap-detecting sequential stitcher
  - ``gif``        : animated Pillow GIF with ``gif_ms`` frame duration
  - ``panorama``   : exactly two engines per owner decision (2026-11-25):
                     ``"asp"`` (our Stitcher v0 lineage, ``skip`` default or
                     ``adjacent`` compare, writing Match-Graph-ready
                     ``poses.json``) and ``"opencv"`` (lazy ``cv2.Stitcher``
                     locked in ``pipeline/configs/pipeline.lock.json``).
"""

from __future__ import annotations

import contextlib
import dataclasses
import importlib
import math
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image as PilImage
from pipeline.src import config as pipeline_config

from .asp_sidecars import build_adjustments_payload, build_match_graph_payload
from .fft_align import rgb_to_luma
from .naming import adjustments_sidecar_path, match_graph_sidecar_path, poses_sidecar_path
from .runner import StitchOutput, stitch_frames

STITCH_MODES: tuple[str, ...] = (
    "canvas",
    "horizontal",
    "vertical",
    "grid",
    "panorama",
    "sequential",
    "gif",
)

ALIGNMENT_MODES: tuple[str, ...] = (
    "default",
    "top_left",
    "bottom_right",
    "center",
    "scaled_grow",
    "squish_shrink",
)

PAN_ENGINES: tuple[str, ...] = ("asp", "opencv")
PAN_MODES: tuple[str, ...] = ("skip", "adjacent")
OPENCV_LOCK_KEY = "opencv-python-headless"
_RESAMPLE = PilImage.Resampling.LANCZOS
_OPENCV_MAX_CANVAS_PX = 160_000_000  # 160 MP safety cap (~6 GB RGBA peak)


@dataclasses.dataclass(frozen=True)
class LayoutRenderResult:
    """Result returned by a Merge-tab layout or panorama render."""

    mode: str
    width: int
    height: int
    engine_used: str | None = None
    poses_payload: dict[str, Any] | None = None
    match_graph_payload: dict[str, Any] | None = None
    adjustments_payload: dict[str, Any] | None = None


def _emit(emit: Callable[[float, str], None] | None, progress: float, status: str) -> None:
    if emit is not None:
        emit(max(0.0, min(1.0, float(progress))), status)


def _open_rgb(path: Path) -> PilImage.Image:
    """Open an image and flatten alpha onto white for opaque RGB layouts."""
    with PilImage.open(path) as img:
        if img.mode == "RGB":
            return img.copy()
        if "A" in img.getbands() or img.mode in ("P", "LA", "PA"):
            rgba = img.convert("RGBA")
            bg = PilImage.new("RGBA", rgba.size, (255, 255, 255, 255))
            bg.alpha_composite(rgba)
            return bg.convert("RGB")
        return img.convert("RGB")


def _open_rgba(path: Path) -> PilImage.Image:
    with PilImage.open(path) as img:
        return img.convert("RGBA")


def _scale_to_height(img: PilImage.Image, target_h: int) -> PilImage.Image:
    if img.height == target_h:
        return img
    new_w = max(1, round(img.width * target_h / max(1, img.height)))
    return img.resize((new_w, max(1, target_h)), _RESAMPLE)


def _scale_to_width(img: PilImage.Image, target_w: int) -> PilImage.Image:
    if img.width == target_w:
        return img
    new_h = max(1, round(img.height * target_w / max(1, img.width)))
    return img.resize((max(1, target_w), new_h), _RESAMPLE)


def _scale_to_box(img: PilImage.Image, target_w: int, target_h: int) -> PilImage.Image:
    if img.width == target_w and img.height == target_h:
        return img
    scale = min(target_w / max(1, img.width), target_h / max(1, img.height))
    new_w = max(1, round(img.width * scale))
    new_h = max(1, round(img.height * scale))
    return img.resize((new_w, new_h), _RESAMPLE)


def _cross_offset(container: int, item: int, alignment: str) -> int:
    if alignment == "top_left":
        return 0
    if alignment == "bottom_right":
        return max(0, container - item)
    # "default", "center", "scaled_grow", "squish_shrink" center any residual slack.
    return max(0, (container - item) // 2)


def _prepare_strip_images(
    images: list[PilImage.Image],
    *,
    axis: str,
    alignment: str,
) -> tuple[list[PilImage.Image], int]:
    """Apply scaled_grow / squish_shrink along the cross-axis and return (images, cross_dim)."""
    if axis == "horizontal":
        heights = [im.height for im in images]
        if alignment == "scaled_grow":
            target_h = max(heights)
            return [_scale_to_height(im, target_h) for im in images], target_h
        if alignment == "squish_shrink":
            target_h = min(heights)
            return [_scale_to_height(im, target_h) for im in images], target_h
        return images, max(heights)

    widths = [im.width for im in images]
    if alignment == "scaled_grow":
        target_w = max(widths)
        return [_scale_to_width(im, target_w) for im in images], target_w
    if alignment == "squish_shrink":
        target_w = min(widths)
        return [_scale_to_width(im, target_w) for im in images], target_w
    return images, max(widths)


def render_horizontal(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    spacing: int = 0,
    alignment: str = "default",
) -> LayoutRenderResult:
    """Merge images side-by-side onto a white RGB canvas."""
    images = [_open_rgb(p) for p in image_paths]
    prepared, canvas_h = _prepare_strip_images(images, axis="horizontal", alignment=alignment)
    total_w = sum(im.width for im in prepared) + spacing * max(0, len(prepared) - 1)
    canvas = PilImage.new("RGB", (max(1, total_w), max(1, canvas_h)), (255, 255, 255))
    cur_x = 0
    for im in prepared:
        y = _cross_offset(canvas_h, im.height, alignment)
        canvas.paste(im, (cur_x, y))
        cur_x += im.width + spacing
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return LayoutRenderResult(mode="horizontal", width=canvas.width, height=canvas.height)


def render_vertical(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    spacing: int = 0,
    alignment: str = "default",
) -> LayoutRenderResult:
    """Merge images top-to-bottom onto a white RGB canvas."""
    images = [_open_rgb(p) for p in image_paths]
    prepared, canvas_w = _prepare_strip_images(images, axis="vertical", alignment=alignment)
    total_h = sum(im.height for im in prepared) + spacing * max(0, len(prepared) - 1)
    canvas = PilImage.new("RGB", (max(1, canvas_w), max(1, total_h)), (255, 255, 255))
    cur_y = 0
    for im in prepared:
        x = _cross_offset(canvas_w, im.width, alignment)
        canvas.paste(im, (x, cur_y))
        cur_y += im.height + spacing
    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return LayoutRenderResult(mode="vertical", width=canvas.width, height=canvas.height)


def render_grid(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    spacing: int = 0,
    alignment: str = "default",
    rows: int | None = None,
    cols: int | None = None,
) -> LayoutRenderResult:
    """Arrange images in a ``rows x cols`` grid with spacing and alignment."""
    images = [_open_rgb(p) for p in image_paths]
    count = len(images)
    r = rows or 0
    c = cols or 0
    if r <= 0 and c <= 0:
        c = max(1, math.ceil(math.sqrt(count)))
        r = max(1, math.ceil(count / c))
    elif r <= 0:
        r = max(1, math.ceil(count / c))
    elif c <= 0:
        c = max(1, math.ceil(count / r))
    if count > r * c:
        raise ValueError(f"grid {r}x{c} holds at most {r * c} images, got {count}")

    if alignment == "squish_shrink":
        cell_w = min(im.width for im in images)
        cell_h = min(im.height for im in images)
        prepared = [_scale_to_box(im, cell_w, cell_h) for im in images]
    elif alignment == "scaled_grow":
        cell_w = max(im.width for im in images)
        cell_h = max(im.height for im in images)
        prepared = [_scale_to_box(im, cell_w, cell_h) for im in images]
    else:
        cell_w = max(im.width for im in images)
        cell_h = max(im.height for im in images)
        prepared = images

    total_w = c * cell_w + spacing * max(0, c - 1)
    total_h = r * cell_h + spacing * max(0, r - 1)
    canvas = PilImage.new("RGB", (max(1, total_w), max(1, total_h)), (255, 255, 255))

    for idx, im in enumerate(prepared):
        row_idx = idx // c
        col_idx = idx % c
        ox = col_idx * (cell_w + spacing) + _cross_offset(cell_w, im.width, alignment)
        oy = row_idx * (cell_h + spacing) + _cross_offset(cell_h, im.height, alignment)
        canvas.paste(im, (ox, oy))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(output_path, format="PNG")
    return LayoutRenderResult(mode="grid", width=canvas.width, height=canvas.height)


def render_canvas(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    spacing: int = 0,
    alignment: str = "default",
    canvas_layout: Sequence[Mapping[str, Any]] | None = None,
    canvas_width: int | None = None,
    canvas_height: int | None = None,
    canvas_background: str = "transparent",
) -> LayoutRenderResult:
    """Composite free-placed RGBA layers onto a canvas.

    When ``canvas_layout`` is provided, each item specifies ``{path, x, y}``
    with optional ``w``, ``h``, and ``z`` ordering. When omitted, arranges
    ``image_paths`` automatically using ``spacing`` and ``alignment`` onto an
    RGBA canvas so minimal contract calls work out of the box.
    """
    bg_map = {
        "transparent": (0, 0, 0, 0),
        "white": (255, 255, 255, 255),
        "black": (0, 0, 0, 255),
    }
    if canvas_background not in bg_map:
        raise ValueError(
            f"unknown canvas_background {canvas_background!r}; expected one of {sorted(bg_map)}"
        )
    bg_rgba = bg_map[canvas_background]

    if canvas_layout:
        indexed = list(enumerate(canvas_layout))
        indexed.sort(key=lambda pair: (int(pair[1].get("z", 0)), pair[0]))
        loaded: list[tuple[PilImage.Image, int, int]] = []
        max_x = 1
        max_y = 1
        for _, item in indexed:
            p = Path(str(item["path"]))
            if not p.is_file():
                raise FileNotFoundError(f"canvas layout image not found: {p}")
            im = _open_rgba(p)
            w = int(item.get("w", im.width))
            h = int(item.get("h", im.height))
            if w <= 0 or h <= 0:
                raise ValueError(f"canvas layout dimensions must be positive, got {w}x{h}")
            if (w, h) != im.size:
                im = im.resize((w, h), _RESAMPLE)
            x = int(item.get("x", 0))
            y = int(item.get("y", 0))
            loaded.append((im, x, y))
            max_x = max(max_x, x + w)
            max_y = max(max_y, y + h)
        cw = int(canvas_width) if canvas_width else max_x
        ch = int(canvas_height) if canvas_height else max_y
        if cw <= 0 or ch <= 0:
            raise ValueError(f"canvas size must be positive, got {cw}x{ch}")
        result = PilImage.new("RGBA", (cw, ch), bg_rgba)
        for im, x, y in loaded:
            result.alpha_composite(im, dest=(x, y))
    else:
        images = [_open_rgba(p) for p in image_paths]
        prepared, auto_h = _prepare_strip_images(images, axis="horizontal", alignment=alignment)
        auto_w = sum(im.width for im in prepared) + spacing * max(0, len(prepared) - 1)
        cw = int(canvas_width) if canvas_width else max(1, auto_w)
        ch = int(canvas_height) if canvas_height else max(1, auto_h)
        if cw <= 0 or ch <= 0:
            raise ValueError(f"canvas size must be positive, got {cw}x{ch}")
        result = PilImage.new("RGBA", (cw, ch), bg_rgba)
        cur_x = 0
        for im in prepared:
            y = _cross_offset(ch, im.height, alignment)
            result.alpha_composite(im, dest=(cur_x, y))
            cur_x += im.width + spacing

    output_path.parent.mkdir(parents=True, exist_ok=True)
    result.save(output_path, format="PNG")
    return LayoutRenderResult(mode="canvas", width=result.width, height=result.height)


# Per-block complex working set for the vertical NCC FFTs (~32 MB per array).
_NCC_BLOCK_BYTES = 32 * 1024 * 1024


def _ncc_vertical_strip(roi_luma: np.ndarray, tmpl_luma: np.ndarray) -> tuple[float, float]:
    """Normalized cross-correlation of ``tmpl_luma`` sliding vertically over ``roi_luma``.

    Both arrays share width ``W``. Returns ``(best_corr, best_y_subpixel)``.
    Pure NumPy (zero OpenCV dependency).
    """
    th, tw = tmpl_luma.shape
    rh, rw = roi_luma.shape
    if rw != tw or rh < th or th < 4:
        return -1.0, 0.0

    t = tmpl_luma.astype(np.float64)
    t_zero = t - t.mean()
    t_norm = float(np.sqrt(np.sum(t_zero * t_zero)))
    if t_norm < 1e-6:
        return -1.0, 0.0

    r = roi_luma.astype(np.float64)
    # Vectorised vertical sliding window via 1D FFT along rows summed across columns.
    # The per-column spectra are accumulated in column blocks (irfft is linear, so the
    # sum of block spectra equals the full-width one): a 5000 x 1920 ROI no longer
    # materialises three ~250 MB complex arrays at once.
    out_len = rh - th + 1
    fft_n = 1 << (rh + th - 1).bit_length()
    block = max(1, min(tw, _NCC_BLOCK_BYTES // (16 * (fft_n // 2 + 1))))
    spec = np.zeros(fft_n // 2 + 1, dtype=np.complex128)
    t_rev = t_zero[::-1, :]
    for c0 in range(0, tw, block):
        r_fft = np.fft.rfft(r[:, c0 : c0 + block], n=fft_n, axis=0)
        t_fft = np.fft.rfft(t_rev[:, c0 : c0 + block], n=fft_n, axis=0)
        spec += np.sum(r_fft * t_fft, axis=1)
    num = np.fft.irfft(spec, n=fft_n)[th - 1 : th - 1 + out_len]

    # Exact local energy sum(r^2) - (sum(r)^2)/(th*tw) via cumulative row sums.
    row_sum = np.sum(r, axis=1)
    row_sq = np.sum(r * r, axis=1)
    csum = np.concatenate(([0.0], np.cumsum(row_sum)))
    csq = np.concatenate(([0.0], np.cumsum(row_sq)))
    win_sum = csum[th : th + out_len] - csum[:out_len]
    win_sq = csq[th : th + out_len] - csq[:out_len]
    n_pix = float(th * tw)
    var = np.maximum(win_sq - (win_sum * win_sum) / n_pix, 0.0)
    denom = np.sqrt(var) * t_norm
    scores = np.where(denom > 1e-6, num / np.maximum(denom, 1e-6), -1.0)

    best_y = int(np.argmax(scores))
    best_val = float(scores[best_y])
    sub_y = float(best_y)
    if 0 < best_y < out_len - 1:
        y_m, y_0, y_p = float(scores[best_y - 1]), best_val, float(scores[best_y + 1])
        d = 2.0 * y_m - 4.0 * y_0 + 2.0 * y_p
        if abs(d) > 1e-6:
            delta = max(-0.5, min(0.5, (y_m - y_p) / d))
            sub_y = best_y + delta
    return best_val, sub_y


def render_sequential(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    spacing: int = 0,
) -> LayoutRenderResult:
    """Sequentially stitch images vertically by detecting bottom-to-top overlap.

    Pure NumPy + Pillow clean-room port of Image-Toolkit's sequential merge:
    width-normalises to the first image, detects overlap via normalized
    cross-correlation, blends with a cosine smoothstep ramp and bounded
    same-scene brightness match, and falls back to direct stacking when no
    overlap is detected (or when ``spacing > 0``).
    """
    first = _open_rgb(image_paths[0])
    target_w = first.width

    def _load(i: int) -> np.ndarray:
        """One width-normalised image as float32 (only one source image alive at a time)."""
        im = first if i == 0 else _open_rgb(image_paths[i])
        arr = np.asarray(_scale_to_width(im, target_w), dtype=np.float32)
        return arr

    # The canvas is ONE growable float32 buffer that new images are pasted into,
    # instead of re-stacking (and re-copying) the whole float64 canvas per image.
    canvas_buf = np.empty((0, target_w, 3), dtype=np.float32)
    h_canvas = 0

    def _reserve(rows: int) -> None:
        nonlocal canvas_buf
        if rows > canvas_buf.shape[0]:
            grown = np.empty((max(rows, int(canvas_buf.shape[0] * 1.5)), target_w, 3), dtype=np.float32)
            grown[:h_canvas] = canvas_buf[:h_canvas]
            canvas_buf = grown

    arr0 = _load(0)
    _reserve(arr0.shape[0])
    canvas_buf[: arr0.shape[0]] = arr0
    h_canvas = arr0.shape[0]
    prev_h = arr0.shape[0]
    del arr0

    for k in range(1, len(image_paths)):
        next_img = _load(k)
        canvas = canvas_buf[:h_canvas]  # view; no copy
        h_next = next_img.shape[0]

        if spacing > 0:
            _reserve(h_canvas + spacing + h_next)
            canvas_buf[h_canvas : h_canvas + spacing] = 255.0
            canvas_buf[h_canvas + spacing : h_canvas + spacing + h_next] = next_img
            h_canvas += spacing + h_next
            prev_h = h_next
            continue

        slice_h = min(64, max(8, prev_h // 3), max(8, h_next // 3))
        max_search = min(int(h_next * 0.90), 5000)
        ovlp_search = min(h_canvas, max_search)
        min_valid_cut = max(h_canvas - prev_h, int(h_canvas * 0.05))

        best_val = 0.0
        best_cut: int | None = None

        if ovlp_search > slice_h:
            c_luma = rgb_to_luma(canvas[-ovlp_search:])
            n_luma = rgb_to_luma(next_img[:ovlp_search])

            # Method A: bottom strip of canvas inside top of next_img
            tmpl_a = c_luma[-slice_h:]
            if float(tmpl_a.std()) > 3.0 and n_luma.shape[0] >= slice_h:
                val_a, spy_a = _ncc_vertical_strip(n_luma, tmpl_a)
                cut_a = (h_canvas - slice_h) - round(spy_a)
                if val_a > 0.35 and min_valid_cut <= cut_a < h_canvas and val_a > best_val:
                    best_val, best_cut = val_a, cut_a

            # Method B: top strip of next_img inside bottom of canvas
            tmpl_b = n_luma[:slice_h]
            if float(tmpl_b.std()) > 3.0 and c_luma.shape[0] >= slice_h:
                val_b, spy_b = _ncc_vertical_strip(c_luma, tmpl_b)
                rs = h_canvas - ovlp_search
                cut_b = rs + round(spy_b)
                if val_b > 0.35 and min_valid_cut <= cut_b < h_canvas and val_b > best_val:
                    best_val, best_cut = val_b, cut_b
            del c_luma, n_luma

        if best_cut is not None:
            final_cut = max(min_valid_cut, min(best_cut, h_canvas - 1))
            overlap_h = h_canvas - final_cut
            blend_h = max(1, min(overlap_h, h_next, 96))

            # Only the blend strip and the (<= 300 row) exposure taper are modified;
            # everything above final_cut stays in place in the buffer.
            strip_a = canvas[final_cut : final_cut + blend_h].astype(np.float64)
            strip_b = next_img[:blend_h].astype(np.float64)
            tail_img = next_img[blend_h:]  # view; copied into the buffer below

            # Bounded same-scene exposure compensation (only when delta < 30/channel).
            skip_rows = min(4, max(0, final_cut - 1))
            win = min(48, max(0, final_cut - skip_rows), max(0, h_next - skip_rows))
            tail_delta: tuple[np.ndarray, int] | None = None
            if win >= 4:
                ref_a = canvas[final_cut - skip_rows - win : final_cut - skip_rows]
                ref_b = next_img[skip_rows : skip_rows + win]
                delta = ref_a.mean(axis=(0, 1), dtype=np.float64) - ref_b.mean(axis=(0, 1), dtype=np.float64)
                if float(np.abs(delta).max()) < 30.0:
                    ramp = np.linspace(1.0, 0.0, blend_h, dtype=np.float64).reshape(-1, 1, 1)
                    strip_b = strip_b + delta * ramp
                    tail_n = min(tail_img.shape[0], 300)
                    if tail_n > 0:
                        taper = np.linspace(1.0, 0.0, tail_n, dtype=np.float64).reshape(-1, 1, 1)
                        tail_delta = (delta * taper, tail_n)

            t = np.linspace(0.0, 1.0, blend_h, dtype=np.float64)
            alpha = ((1.0 + np.cos(np.pi * t)) / 2.0).reshape(-1, 1, 1)
            blended = strip_a * alpha + np.clip(strip_b, 0.0, 255.0) * (1.0 - alpha)

            new_h = final_cut + h_next
            _reserve(new_h)
            canvas_buf[final_cut : final_cut + blend_h] = blended
            tail_dst = canvas_buf[final_cut + blend_h : new_h]
            tail_dst[:] = tail_img
            if tail_delta is not None:
                add, tail_n = tail_delta
                tail_dst[:tail_n] += add.astype(np.float32)
            h_canvas = new_h
            del blended, strip_a, strip_b
        else:
            _reserve(h_canvas + h_next)
            canvas_buf[h_canvas : h_canvas + h_next] = next_img
            h_canvas += h_next

        prev_h = h_next
        del next_img

    canvas = canvas_buf[:h_canvas]
    out_u8 = np.empty(canvas.shape, dtype=np.uint8)
    for r0 in range(0, h_canvas, 512):  # row blocks: no second full-size float temp
        out_u8[r0 : r0 + 512] = np.clip(np.rint(canvas[r0 : r0 + 512]), 0, 255)
    merged = PilImage.fromarray(out_u8, mode="RGB")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    merged.save(output_path, format="PNG")
    return LayoutRenderResult(mode="sequential", width=merged.width, height=merged.height)


def render_gif(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    gif_ms: int = 100,
    alignment: str = "default",
) -> LayoutRenderResult:
    """Create an animated Pillow GIF with ``gif_ms`` duration per frame."""
    if gif_ms <= 0:
        raise ValueError(f"gif_ms must be positive, got {gif_ms}")
    images = [_open_rgb(p) for p in image_paths]
    all_same = all(im.size == images[0].size for im in images[1:])

    if all_same:
        frames = images
        w, h = images[0].size
    elif alignment == "squish_shrink":
        w = min(im.width for im in images)
        h = min(im.height for im in images)
        frames = []
        for im in images:
            scaled = _scale_to_box(im, w, h)
            frame = PilImage.new("RGB", (w, h), (255, 255, 255))
            frame.paste(scaled, ((w - scaled.width) // 2, (h - scaled.height) // 2))
            frames.append(frame)
    elif alignment == "scaled_grow":
        w = max(im.width for im in images)
        h = max(im.height for im in images)
        frames = []
        for im in images:
            scaled = _scale_to_box(im, w, h)
            frame = PilImage.new("RGB", (w, h), (255, 255, 255))
            frame.paste(scaled, ((w - scaled.width) // 2, (h - scaled.height) // 2))
            frames.append(frame)
    else:
        w = max(im.width for im in images)
        h = max(im.height for im in images)
        frames = []
        for im in images:
            frame = PilImage.new("RGB", (w, h), (255, 255, 255))
            ox = _cross_offset(w, im.width, alignment)
            oy = _cross_offset(h, im.height, alignment)
            frame.paste(im, (ox, oy))
            frames.append(frame)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(
        output_path,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=int(gif_ms),
        loop=0,
        optimize=True,
    )
    return LayoutRenderResult(mode="gif", width=w, height=h)


def build_asp_poses_payload(
    out: StitchOutput,
    *,
    input_paths: Sequence[Path],
    output_path: Path,
) -> dict[str, Any]:
    """Serialize Stitcher v0 poses and pairwise match graph data into ``rp-stitch-poses@1``.

    Keeps full pose and pairwise alignment metadata so future ASP views
    (Match Graph, Adjustments, Hybrid HITL, Animation Clusters, blind A/B)
    can read the sidecar without schema changes.
    """
    return {
        "schema": "rp-stitch-poses@1",
        "engine": "asp",
        "method": out.method,
        "mode": out.mode,
        "pan_mode": out.mode,
        "inputs": [str(p) for p in input_paths],
        "output_path": str(output_path),
        "anchor": out.poses.anchor,
        "used_edges": out.poses.used_edges,
        "inlier_edges": out.poses.inlier_edges,
        "mean_residual_px": out.poses.mean_residual_px,
        "auto_foreground_pixels": out.auto_foreground_pixels,
        "blending_mode": out.blending_mode,
        "animation_cluster_count": out.animation_cluster_count,
        "animation_cluster_pixels": out.animation_cluster_pixels,
        "animation_cluster_pct": out.animation_cluster_pct,
        "panorama_origin": [float(out.panorama_origin[0]), float(out.panorama_origin[1])],
        "poses": [
            {
                "index": idx,
                "path": str(input_paths[idx]) if idx < len(input_paths) else None,
                "tx": float(p.tx),
                "ty": float(p.ty),
                "scale": float(p.scale),
            }
            for idx, p in enumerate(out.poses.poses)
        ],
        "matches": [
            {
                "src_index": int(a.src_index),
                "dst_index": int(a.dst_index),
                "ux": float(a.ux),
                "uy": float(a.uy),
                "rel_scale": float(a.rel_scale),
                "ncc_peak": float(a.ncc_peak),
                "psr": float(a.psr),
                "overlap_pixels": int(a.overlap_pixels),
                "huber_loss": float(a.huber_loss),
                "used_zoom": bool(a.used_zoom),
                "valid": bool(a.valid),
            }
            for a in out.alignments
        ],
    }


def _import_cv2_lazy() -> Any:
    """Verify the pipeline lock entry and lazily import ``cv2``."""
    lock = pipeline_config.load_pipeline_lock()
    entries = lock.get("entries") or {}
    if OPENCV_LOCK_KEY not in entries:
        raise RuntimeError(
            f"OpenCV pan engine requires {OPENCV_LOCK_KEY!r} in pipeline/configs/pipeline.lock.json"
        )
    try:
        return importlib.import_module("cv2")
    except ImportError as exc:
        raise RuntimeError(
            f"OpenCV pan engine requested (pan_engine='opencv'), but 'cv2' is not installed "
            f"(locked as {OPENCV_LOCK_KEY} in pipeline/configs/pipeline.lock.json). "
            f"Install it with owner approval or use pan_engine='asp'."
        ) from exc


def _render_panorama_asp(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    pan_mode: str = "skip",
    max_skip: int = 4,
    stem: str | None = None,
    emit: Callable[[float, str], None] | None = None,
) -> LayoutRenderResult:
    if pan_mode not in PAN_MODES:
        raise ValueError(f"unknown pan_mode {pan_mode!r}; expected one of {PAN_MODES}")

    _emit(emit, 0.25, f"Loading {len(image_paths)} frames for ASP ({pan_mode})")
    # Stitcher v0 expects uniform frame dimensions; harmonise if mixed sizes are passed.
    # Frames are decoded one at a time straight into uint8 arrays (no PIL list kept).
    frames_rgb: list[np.ndarray] = []
    base_size: tuple[int, int] | None = None
    for p in image_paths:
        im = _open_rgb(p)
        if base_size is None:
            base_size = im.size
        frames_rgb.append(
            np.array(im if im.size == base_size else im.resize(base_size, _RESAMPLE), dtype=np.uint8)
        )
        im.close()

    _emit(emit, 0.50, f"Running ASP stitcher v0 ({pan_mode})")
    out = stitch_frames(frames_rgb, mode=pan_mode, max_skip=max_skip)

    _emit(emit, 0.80, "Saving ASP panorama and sidecars")
    pano_img = PilImage.fromarray(out.panorama_rgb, mode="RGB")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pano_img.save(output_path, format="PNG")

    p_path = poses_sidecar_path(output_path)
    mg_path = match_graph_sidecar_path(output_path)
    adj_path = adjustments_sidecar_path(output_path)
    eff_stem = stem or output_path.stem.rsplit("_stitch", 1)[0] or output_path.stem

    poses_payload = build_asp_poses_payload(
        out,
        input_paths=image_paths,
        output_path=output_path,
    )
    poses_payload["match_graph_path"] = str(mg_path)
    poses_payload["adjustments_path"] = str(adj_path)

    match_graph_payload = build_match_graph_payload(
        out,
        input_paths=image_paths,
        output_path=output_path,
        poses_path=p_path,
    )
    adjustments_payload = build_adjustments_payload(
        out,
        input_paths=image_paths,
        output_path=output_path,
        stem=eff_stem,
        poses_path=p_path,
        match_graph_path=mg_path,
        adjustments_path=adj_path,
    )
    return LayoutRenderResult(
        mode="panorama",
        width=pano_img.width,
        height=pano_img.height,
        engine_used="asp",
        poses_payload=poses_payload,
        match_graph_payload=match_graph_payload,
        adjustments_payload=adjustments_payload,
    )


def _render_panorama_opencv(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    opencv_mode: int = 1,
    registration_resol: float = 0.6,
    emit: Callable[[float, str], None] | None = None,
) -> LayoutRenderResult:
    """Run OpenCV's ``cv2.Stitcher`` (lazy import, lock-gated)."""
    cv2 = _import_cv2_lazy()

    if hasattr(cv2, "ocl") and hasattr(cv2.ocl, "setUseOpenCL"):
        with contextlib.suppress(Exception):
            cv2.ocl.setUseOpenCL(False)

    _emit(emit, 0.25, f"Loading {len(image_paths)} frames for OpenCV Stitcher")
    cv_images: list[np.ndarray] = []
    for p in image_paths:
        # Load via Pillow and convert RGB -> BGR so non-ASCII paths work identically across platforms.
        rgb = np.asarray(_open_rgb(p), dtype=np.uint8)
        cv_images.append(rgb[:, :, ::-1].copy())

    if len(cv_images) < 2:
        raise ValueError("panorama mode requires at least 2 input images")

    if hasattr(cv2, "Stitcher_create"):
        stitcher = cv2.Stitcher_create(mode=int(opencv_mode))
    elif hasattr(cv2, "createStitcher"):
        stitcher = cv2.createStitcher(bool(opencv_mode == 1))
    else:
        raise RuntimeError("installed cv2 module does not expose Stitcher_create")

    if hasattr(stitcher, "setRegistrationResol"):
        stitcher.setRegistrationResol(float(registration_resol))

    _emit(emit, 0.50, "Running OpenCV Stitcher")
    ok_code = getattr(cv2, "Stitcher_OK", 0)
    pano_bgr: np.ndarray | None = None
    if hasattr(stitcher, "estimateTransform") and hasattr(stitcher, "composePanorama"):
        status = stitcher.estimateTransform(cv_images)
        if status == ok_code:
            status, pano_bgr = stitcher.composePanorama()
    else:
        status, pano_bgr = stitcher.stitch(cv_images)

    if status != ok_code or pano_bgr is None or getattr(pano_bgr, "size", 0) == 0:
        err_names = {
            getattr(cv2, "Stitcher_ERR_NEED_MORE_IMGS", 1): "need more images / insufficient overlap",
            getattr(cv2, "Stitcher_ERR_HOMOGRAPHY_EST_FAIL", 2): "homography estimation failed",
            getattr(cv2, "Stitcher_ERR_CAMERA_PARAMS_ADJUST_FAIL", 3): "camera parameter adjustment failed",
        }
        detail = err_names.get(status, f"status code {status}")
        raise RuntimeError(f"OpenCV Stitcher failed: {detail}")

    h, w = int(pano_bgr.shape[0]), int(pano_bgr.shape[1])
    if w * h > _OPENCV_MAX_CANVAS_PX:
        raise RuntimeError(
            f"OpenCV Stitcher produced oversized canvas {w}x{h} (limit {_OPENCV_MAX_CANVAS_PX} px)"
        )

    _emit(emit, 0.80, "Saving OpenCV panorama and poses sidecar")
    pano_rgb = np.ascontiguousarray(pano_bgr[:, :, ::-1], dtype=np.uint8)
    pano_img = PilImage.fromarray(pano_rgb, mode="RGB")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pano_img.save(output_path, format="PNG")

    poses_payload: dict[str, Any] = {
        "schema": "rp-stitch-poses@1",
        "engine": "opencv",
        "method": "opencv_stitcher",
        "opencv_mode": "scans" if int(opencv_mode) == 1 else "panorama",
        "registration_resol": float(registration_resol),
        "inputs": [str(p) for p in image_paths],
        "output_path": str(output_path),
        "canvas_size": [pano_img.width, pano_img.height],
        "poses": [],
        "matches": [],
    }
    return LayoutRenderResult(
        mode="panorama",
        width=pano_img.width,
        height=pano_img.height,
        engine_used="opencv",
        poses_payload=poses_payload,
    )


def render_panorama(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    pan_engine: str = "asp",
    pan_mode: str = "skip",
    max_skip: int = 4,
    opencv_mode: int = 1,
    registration_resol: float = 0.6,
    stem: str | None = None,
    emit: Callable[[float, str], None] | None = None,
) -> LayoutRenderResult:
    """Dispatch panorama stitching to the owner-approved engine: ``'asp'`` or ``'opencv'``."""
    if len(image_paths) < 2:
        raise ValueError("panorama mode requires at least 2 input images")
    if pan_engine not in PAN_ENGINES:
        raise ValueError(
            f"unknown pan_engine {pan_engine!r}; supported engines are {PAN_ENGINES}"
        )
    if pan_engine == "asp":
        return _render_panorama_asp(
            image_paths,
            output_path,
            pan_mode=pan_mode,
            max_skip=max_skip,
            stem=stem,
            emit=emit,
        )
    # pan_mode is ASP-only and ignored for opencv per contract.
    return _render_panorama_opencv(
        image_paths,
        output_path,
        opencv_mode=opencv_mode,
        registration_resol=registration_resol,
        emit=emit,
    )


def render_stitch(
    image_paths: Sequence[Path],
    output_path: Path,
    *,
    mode: str,
    spacing: int = 0,
    alignment: str = "default",
    gif_ms: int = 100,
    pan_engine: str = "asp",
    pan_mode: str = "skip",
    max_skip: int = 4,
    grid_rows: int | None = None,
    grid_cols: int | None = None,
    canvas_layout: Sequence[Mapping[str, Any]] | None = None,
    canvas_width: int | None = None,
    canvas_height: int | None = None,
    canvas_background: str = "transparent",
    opencv_mode: int = 1,
    registration_resol: float = 0.6,
    stem: str | None = None,
    emit: Callable[[float, str], None] | None = None,
) -> LayoutRenderResult:
    """Validate arguments and dispatch one of the seven Merge-tab modes."""
    if mode not in STITCH_MODES:
        raise ValueError(f"unknown stitch mode {mode!r}; expected one of {STITCH_MODES}")
    if alignment not in ALIGNMENT_MODES:
        raise ValueError(
            f"unknown alignment {alignment!r}; expected one of {ALIGNMENT_MODES}"
        )
    if not isinstance(spacing, int) or isinstance(spacing, bool) or spacing < 0:
        raise ValueError(f"spacing must be a non-negative integer, got {spacing!r}")
    if not image_paths and not (mode == "canvas" and canvas_layout):
        raise ValueError("inputs must contain at least 1 image path")

    if mode == "horizontal":
        return render_horizontal(image_paths, output_path, spacing=spacing, alignment=alignment)
    if mode == "vertical":
        return render_vertical(image_paths, output_path, spacing=spacing, alignment=alignment)
    if mode == "grid":
        return render_grid(
            image_paths,
            output_path,
            spacing=spacing,
            alignment=alignment,
            rows=grid_rows,
            cols=grid_cols,
        )
    if mode == "canvas":
        return render_canvas(
            image_paths,
            output_path,
            spacing=spacing,
            alignment=alignment,
            canvas_layout=canvas_layout,
            canvas_width=canvas_width,
            canvas_height=canvas_height,
            canvas_background=canvas_background,
        )
    if mode == "sequential":
        return render_sequential(image_paths, output_path, spacing=spacing)
    if mode == "gif":
        return render_gif(image_paths, output_path, gif_ms=gif_ms, alignment=alignment)
    return render_panorama(
        image_paths,
        output_path,
        pan_engine=pan_engine,
        pan_mode=pan_mode,
        max_skip=max_skip,
        opencv_mode=opencv_mode,
        registration_resol=registration_resol,
        stem=stem,
        emit=emit,
    )


__all__ = [
    "ALIGNMENT_MODES",
    "OPENCV_LOCK_KEY",
    "PAN_ENGINES",
    "PAN_MODES",
    "STITCH_MODES",
    "LayoutRenderResult",
    "build_asp_poses_payload",
    "render_canvas",
    "render_gif",
    "render_grid",
    "render_horizontal",
    "render_panorama",
    "render_sequential",
    "render_stitch",
    "render_vertical",
]
