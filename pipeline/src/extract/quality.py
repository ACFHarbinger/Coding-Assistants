"""Cheap quality pre-filters emitting the harness ``QUALITY_FLAGS`` (blur, border, subtitle).

Notes:
- ``QUALITY_FLAGS = ("blur", "border", "subtitle")`` is the exact vocabulary
  enforced by ``harness/src/stitch_harness/cases.py``.
- Auxiliary diagnostics such as ``fade`` (solid black/white frames) are stored
  in ``aux_flags`` so ``ExtractorReport.flags`` never emits unknown flag names.
- Blur detection uses an **edge-gated Laplacian** (mean |Laplacian| over strong
  gradient pixels only) so flat cel skies do not false-positive as blurry.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

from .image_ops import RgbFrame

try:  # optional accelerator; the stdlib scalar paths are the fallback
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None

QUALITY_FLAGS = ("blur", "border", "subtitle")


@dataclass(frozen=True)
class QualityAssessment:
    flags: tuple[str, ...]
    aux_flags: tuple[str, ...]
    sharpness: float
    edge_count: int
    border_px: tuple[int, int, int, int]  # (top, bottom, left, right)
    subtitle_band: tuple[int, int] | None  # (y0, y1) if subtitle detected


def detect_fade(frame: RgbFrame) -> bool:
    """True when the frame is a near-solid black or near-solid white fade."""
    luma = frame.luma
    n = len(luma)
    if n == 0:
        return False
    if _np is not None:
        arr = _np.asarray(luma, dtype=_np.int64)
        mean = int(arr.sum()) / n
        std = math.sqrt(float(((arr - mean) ** 2).sum()) / n)
        return std <= 6.0 and (mean <= 14.0 or mean >= 242.0)
    mean = sum(luma) / n
    var = sum((v - mean) ** 2 for v in luma) / n
    std = math.sqrt(var)
    return std <= 6.0 and (mean <= 14.0 or mean >= 242.0)


def detect_border(frame: RgbFrame) -> tuple[bool, tuple[int, int, int, int]]:
    """Detect symmetric letterbox (top+bottom) or pillarbox (left+right) black bars.

    Returns ``(has_border, (top_px, bottom_px, left_px, right_px))``.
    """
    w, h = frame.width, frame.height
    luma = frame.luma
    if w < 16 or h < 16:
        return False, (0, 0, 0, 0)

    def _row_is_bar(y: int) -> bool:
        base = y * w
        row = luma[base : base + w]
        mean = sum(row) / w
        if mean > 12.0:
            return False
        bright = sum(1 for v in row if v > 24)
        return (bright / w) <= 0.03

    def _col_is_bar(x: int) -> bool:
        col = [luma[y * w + x] for y in range(h)]
        mean = sum(col) / h
        if mean > 12.0:
            return False
        bright = sum(1 for v in col if v > 24)
        return (bright / h) <= 0.03

    max_tb = max(4, int(h * 0.30))
    max_lr = max(4, int(w * 0.30))
    min_tb = max(4, int(h * 0.06))
    min_lr = max(4, int(w * 0.06))

    top = 0
    while top < max_tb and _row_is_bar(top):
        top += 1
    bottom = 0
    while bottom < max_tb and _row_is_bar(h - 1 - bottom):
        bottom += 1
    left = 0
    while left < max_lr and _col_is_bar(left):
        left += 1
    right = 0
    while right < max_lr and _col_is_bar(w - 1 - right):
        right += 1

    has_tb = top >= min_tb and bottom >= min_tb
    has_lr = left >= min_lr and right >= min_lr
    if not (has_tb or has_lr):
        return False, (0, 0, 0, 0)

    # Confirm the interior is non-black so solid black fade frames are not tagged as border.
    y0 = top if has_tb else 0
    y1 = (h - bottom) if has_tb else h
    x0 = left if has_lr else 0
    x1 = (w - right) if has_lr else w
    if y1 <= y0 or x1 <= x0:
        return False, (0, 0, 0, 0)
    interior_sum = 0
    interior_n = 0
    step_y = max(1, (y1 - y0) // 16)
    step_x = max(1, (x1 - x0) // 16)
    for y in range(y0, y1, step_y):
        base = y * w
        for x in range(x0, x1, step_x):
            interior_sum += luma[base + x]
            interior_n += 1
    if interior_n == 0 or (interior_sum / interior_n) < 22.0:
        return False, (0, 0, 0, 0)

    return True, (
        top if has_tb else 0,
        bottom if has_tb else 0,
        left if has_lr else 0,
        right if has_lr else 0,
    )


def detect_subtitle(
    frame: RgbFrame, *, border_px: tuple[int, int, int, int] = (0, 0, 0, 0)
) -> tuple[bool, tuple[int, int] | None]:
    """Detect burned-in subtitle / caption bars in the bottom 30% of the active frame.

    Looks for bright horizontal glyph strokes (luma >= 195) bracketed directly
    above and below within a few pixels by dark backing/outline pixels
    (luma <= 55), spanning a localized horizontal band. Works on both boxed
    captions and outlined white/yellow anime hardsubs.
    """
    w, h = frame.width, frame.height
    luma = frame.luma
    top_b, bot_b, left_b, right_b = border_px
    active_y0 = top_b
    active_y1 = h - bot_b
    active_h = active_y1 - active_y0
    active_x0 = left_b
    active_x1 = w - right_b
    active_w = active_x1 - active_x0
    if active_h < 24 or active_w < 24:
        return False, None

    band_y0 = active_y0 + int(active_h * 0.68)
    band_y1 = active_y1 - max(1, int(active_h * 0.03))
    x0 = active_x0 + max(2, int(active_w * 0.06))
    x1 = active_x1 - max(2, int(active_w * 0.06))
    reach = max(3, min(8, int(round(active_h * 0.06))))

    # Count bright glyph columns enclosed both above and below by dark outline/box.
    hit_cols: set[int] = set()
    hit_rows: list[int] = []
    for y in range(band_y0, band_y1):
        row_hits = 0
        base = y * w
        for x in range(x0, x1):
            v = luma[base + x]
            if v < 195:
                continue
            dark_above = False
            for dy in range(1, reach + 1):
                yy = y - dy
                if yy >= active_y0 and luma[yy * w + x] <= 55:
                    dark_above = True
                    break
            if not dark_above:
                continue
            dark_below = False
            for dy in range(1, reach + 1):
                yy = y + dy
                if yy < active_y1 and luma[yy * w + x] <= 55:
                    dark_below = True
                    break
            if dark_below:
                row_hits += 1
                hit_cols.add(x)
        if row_hits >= max(6, int(active_w * 0.08)):
            hit_rows.append(y)

    if not hit_rows:
        return False, None
    col_span = len(hit_cols) / float(max(x1 - x0, 1))
    row_span = (max(hit_rows) - min(hit_rows) + 1) / float(max(active_h, 1))
    # Subtitles form a compact horizontal text band (wide enough, not tall full-screen scene).
    if col_span >= 0.16 and row_span <= 0.24:
        sub_y0 = max(active_y0, min(hit_rows) - reach)
        sub_y1 = min(active_y1, max(hit_rows) + reach + 1)
        return True, (sub_y0, sub_y1)
    return False, None


def edge_sharpness(
    frame: RgbFrame, *, border_px: tuple[int, int, int, int] = (0, 0, 0, 0)
) -> tuple[float, int]:
    """Edge-gated Laplacian sharpness score (immune to flat cel skies).

    Computes ``mean(|Laplacian|)`` over strong-gradient edge pixels only.
    Returns ``(sharpness, edge_count)``.
    """
    w, h = frame.width, frame.height
    luma = frame.luma
    top_b, bot_b, left_b, right_b = border_px
    y0 = max(1, top_b + 1)
    y1 = min(h - 1, h - bot_b - 1)
    x0 = max(1, left_b + 1)
    x1 = min(w - 1, w - right_b - 1)
    if y1 <= y0 or x1 <= x0:
        return 0.0, 0

    if _np is not None:
        a = _np.asarray(luma, dtype=_np.int64).reshape(h, w)
        c = a[y0:y1, x0:x1]
        l_ = a[y0:y1, x0 - 1 : x1 - 1]
        r_ = a[y0:y1, x0 + 1 : x1 + 1]
        u_ = a[y0 - 1 : y1 - 1, x0:x1]
        d_ = a[y0 + 1 : y1 + 1, x0:x1]
        grad = _np.abs(r_ - l_) + _np.abs(d_ - u_)
        edge = grad >= 24
        count = int(edge.sum())
        if count == 0:
            return 0.0, 0
        lap = _np.abs(4 * c - l_ - r_ - u_ - d_)
        mean_lap = int(lap[edge].sum()) / float(count)
        mean_grad = int(grad[edge].sum()) / float(count)
        ratio = mean_lap / max(mean_grad, 1.0)
        return mean_lap * (0.5 + 0.5 * min(ratio, 2.0)), count

    lap_values: list[int] = []
    grad_values: list[int] = []
    for y in range(y0, y1):
        row = y * w
        up = (y - 1) * w
        dn = (y + 1) * w
        for x in range(x0, x1):
            c = luma[row + x]
            l = luma[row + x - 1]
            r = luma[row + x + 1]
            u = luma[up + x]
            d = luma[dn + x]
            grad = abs(r - l) + abs(d - u)
            if grad >= 24:
                lap = abs(4 * c - l - r - u - d)
                lap_values.append(lap)
                grad_values.append(grad)

    if not lap_values:
        return 0.0, 0
    # Use top-half sharpness / ratio blend so crisp line-art edges dominate.
    mean_lap = sum(lap_values) / float(len(lap_values))
    mean_grad = sum(grad_values) / float(len(grad_values))
    ratio = mean_lap / max(mean_grad, 1.0)
    # Combined score: scales with both absolute Laplacian energy and edge-acuity ratio.
    return mean_lap * (0.5 + 0.5 * min(ratio, 2.0)), len(lap_values)


def assess_shot_quality(frames: Sequence[RgbFrame]) -> list[QualityAssessment]:
    """Run cheap quality pre-filters across all frames of one shot.

    Relative blur detection compares each frame's edge-gated Laplacian against
    the shot median (computed over non-fade frames with real edges), plus an
    absolute acuity floor for single-frame or all-blur shots.
    """
    n = len(frames)
    if n == 0:
        return []

    borders: list[tuple[bool, tuple[int, int, int, int]]] = []
    fades: list[bool] = []
    subtitles: list[tuple[bool, tuple[int, int] | None]] = []
    sharpnesses: list[tuple[float, int]] = []

    for frame in frames:
        is_fade = detect_fade(frame)
        has_border, bpx = detect_border(frame)
        has_sub, sband = detect_subtitle(frame, border_px=bpx)
        sharp, ecount = edge_sharpness(frame, border_px=bpx)
        fades.append(is_fade)
        borders.append((has_border, bpx))
        subtitles.append((has_sub, sband))
        sharpnesses.append((sharp, ecount))

    # Compute shot median sharpness over non-fade frames that have edges.
    ref_scores = sorted(
        sharp
        for (sharp, ecount), is_fade in zip(sharpnesses, fades, strict=True)
        if not is_fade and ecount >= 12 and sharp > 0.0
    )
    shot_median = ref_scores[len(ref_scores) // 2] if ref_scores else 0.0

    out: list[QualityAssessment] = []
    for i in range(n):
        flags: list[str] = []
        aux_flags: list[str] = []
        is_fade = fades[i]
        has_border, bpx = borders[i]
        has_sub, sband = subtitles[i]
        sharp, ecount = sharpnesses[i]

        if is_fade:
            aux_flags.append("fade")

        # Blur: relative drop vs shot median (well below half-pixel bilinear softening ~0.42-0.59)
        # OR severe absolute edge softening on single-frame / all-blur shots.
        is_blur = False
        if not is_fade and ecount >= 8:
            if shot_median > 0.0 and len(ref_scores) >= 3:
                if sharp < shot_median * 0.35 and sharp < 28.0:
                    is_blur = True
            elif sharp < 16.0:
                is_blur = True
        if is_blur:
            flags.append("blur")
        if has_border:
            flags.append("border")
        if has_sub:
            flags.append("subtitle")

        out.append(
            QualityAssessment(
                flags=tuple(flags),
                aux_flags=tuple(aux_flags),
                sharpness=sharp,
                edge_count=ecount,
                border_px=bpx,
                subtitle_band=sband,
            )
        )
    return out
