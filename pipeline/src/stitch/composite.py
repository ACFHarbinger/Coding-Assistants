"""Single-pose foreground + warped background temporal-median compositor (#143).

Guarantees:
- Foreground pixels (when detected or provided) come exclusively from the single
  anchor frame: zero multi-frame ghosting, zero duplicated bodies, zero torn faces.
- Background pixels are warped into the anchor coordinate frame (or full expanded
  canvas) using the solved camera poses and fused via per-pixel temporal median
  over valid non-occluded samples, rejecting transient overlays/subtitles/borders
  and de-blocking quantized frames.

Memory: the fused canvas is built in horizontal strips. Only an ``(n, rows, W, 3)``
float32 stack for the current strip is alive (bounded by ``STRIP_BUDGET_BYTES``),
frames stay uint8, and each frame is only sampled over the sub-rectangle of the
strip its footprint actually covers. The old path stacked ``n`` full-canvas
float64 canvases (plus the nanmedian copy): ~6 GB for 20 frames at 1080p.
"""

from __future__ import annotations

import math
import warnings

import numpy as np

from .fft_align import bilinear_sample
from .pose_graph import SolvedPose

# Upper bound for the per-strip float32 sample stack (nanmedian roughly doubles it).
STRIP_BUDGET_BYTES = 64 * 1024 * 1024


def _strip_height(n_frames: int, out_w: int, out_h: int) -> int:
    rows = STRIP_BUDGET_BYTES // max(1, n_frames * out_w * 3 * 4)
    return int(max(4, min(out_h, rows)))


def _fuse_median(
    frames_rgb: list[np.ndarray],
    poses: tuple[SolvedPose, ...],
    valid_masks: list[np.ndarray],
    *,
    x_origin: int,
    y_origin: int,
    out_w: int,
    out_h: int,
    cx: float,
    cy: float,
    fallback: np.ndarray | None = None,
) -> np.ndarray:
    """Temporal median of all frames warped onto a canvas, built strip by strip.

    Canvas pixel ``(X, Y)`` (anchor-canvas coords ``x_origin + col``, ``y_origin + row``)
    samples frame ``t`` at ``fx = cx + s_t (X - cx - tx_t)``, ``fy = cy + s_t (Y - cy - ty_t)``.
    ``fx`` depends only on ``X`` and ``fy`` only on ``Y``, so a frame's in-bounds
    region is an axis-aligned rectangle found from two 1-D tests and only that
    rectangle is sampled. Pixels with no valid sample take ``fallback`` (an
    ``(out_h, out_w, 3)`` uint8 canvas) or 0. Returns the uint8 canvas.
    """
    n = len(frames_rgb)
    out = np.empty((out_h, out_w, 3), dtype=np.uint8)
    rows = _strip_height(n, out_w, out_h)
    xs_all = np.arange(x_origin, x_origin + out_w, dtype=np.float64)
    masks = [np.asarray(m).astype(np.uint8) for m in valid_masks]
    for r0 in range(0, out_h, rows):
        r1 = min(out_h, r0 + rows)
        ys = np.arange(y_origin + r0, y_origin + r1, dtype=np.float64)
        stack = np.full((n, r1 - r0, out_w, 3), np.nan, dtype=np.float32)
        for idx in range(n):
            pose = poses[idx]
            frame = frames_rgb[idx]
            fh, fw = frame.shape[:2]
            fx1 = cx + pose.scale * (xs_all - cx - pose.tx)
            fy1 = cy + pose.scale * (ys - cy - pose.ty)
            cols = np.nonzero((fx1 >= 0.0) & (fx1 <= fw - 1.0))[0]
            rws = np.nonzero((fy1 >= 0.0) & (fy1 <= fh - 1.0))[0]
            if cols.size == 0 or rws.size == 0:
                continue
            c0, c1 = int(cols[0]), int(cols[-1]) + 1
            q0, q1 = int(rws[0]), int(rws[-1]) + 1
            fx = np.broadcast_to(fx1[c0:c1][None, :], (q1 - q0, c1 - c0))
            fy = np.broadcast_to(fy1[q0:q1][:, None], (q1 - q0, c1 - c0))
            sampled, _ = bilinear_sample(frame, fx, fy)
            m_s, _ = bilinear_sample(masks[idx], fx, fy)
            ok = m_s > 0.75
            stack[idx, q0:q1, c0:c1][ok] = sampled[ok]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            med = np.nanmedian(stack, axis=0)
        del stack
        missing = np.isnan(med[..., 0])
        if missing.any():
            med[missing] = 0.0 if fallback is None else fallback[r0:r1][missing]
        out[r0:r1] = np.clip(np.rint(med), 0, 255).astype(np.uint8)
    return out


def composite_anchor_view(
    frames_rgb: list[np.ndarray],
    poses: tuple[SolvedPose, ...],
    valid_masks: list[np.ndarray],
    *,
    anchor: int = 0,
    foreground_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Compose a single-pose image aligned to ``anchor`` frame dimensions ``(H, W, 3)``."""
    anchor_rgb = np.asarray(frames_rgb[anchor])
    h, w = anchor_rgb.shape[:2]
    cx = (w - 1.0) * 0.5
    cy = (h - 1.0) * 0.5

    # Forward map from anchor canvas (x, y) into frame t:
    # anchor canvas P = C + (x_t - C) / s_t + t_t
    # => x_t = C + s_t * (x - C - tx_t), y_t = C + s_t * (y - C - ty_t).
    # Pixels no frame covers fall back to the anchor pixel.
    out = _fuse_median(
        frames_rgb, poses, valid_masks, x_origin=0, y_origin=0, out_w=w, out_h=h,
        cx=cx, cy=cy, fallback=anchor_rgb.astype(np.uint8, copy=False),
    )

    # Single-pose foreground ownership: anchor owns all detected foreground pixels.
    if foreground_mask is not None and np.any(foreground_mask):
        fg = np.asarray(foreground_mask, dtype=bool)
        out[fg] = anchor_rgb[fg]
    return out


def composite_full_panorama(
    frames_rgb: list[np.ndarray],
    poses: tuple[SolvedPose, ...],
    valid_masks: list[np.ndarray],
    *,
    anchor: int = 0,
    foreground_mask: np.ndarray | None = None,
) -> tuple[np.ndarray, tuple[float, float]]:
    """Compose a full-extent panorama canvas covering all frames' camera footprints.

    Returns ``(panorama_uint8, (origin_x, origin_y))`` where ``origin`` is the
    anchor-canvas coordinate of pixel ``(0, 0)`` in the panorama.
    """
    h, w = frames_rgb[0].shape[:2]
    cx = (w - 1.0) * 0.5
    cy = (h - 1.0) * 0.5

    xs: list[float] = []
    ys: list[float] = []
    corners = [(0.0, 0.0), (w - 1.0, 0.0), (0.0, h - 1.0), (w - 1.0, h - 1.0)]
    for pose in poses:
        for px, py in corners:
            xs.append(cx + (px - cx) / pose.scale + pose.tx)
            ys.append(cy + (py - cy) / pose.scale + pose.ty)

    min_x = int(math.floor(min(xs)))
    max_x = int(math.ceil(max(xs)))
    min_y = int(math.floor(min(ys)))
    max_y = int(math.ceil(max(ys)))

    out_w = max_x - min_x + 1
    out_h = max_y - min_y + 1
    pano = _fuse_median(
        frames_rgb, poses, valid_masks,
        x_origin=min_x, y_origin=min_y, out_w=out_w, out_h=out_h, cx=cx, cy=cy,
    )

    # Paste anchor's single-pose foreground cleanly onto its exact anchor footprint.
    if foreground_mask is not None and np.any(foreground_mask):
        fg = np.asarray(foreground_mask, dtype=bool)
        anchor_rgb = np.asarray(frames_rgb[anchor])
        oy = -min_y
        ox = -min_x
        sub = pano[oy : oy + h, ox : ox + w]
        sub[fg] = anchor_rgb[fg]

    return pano, (float(min_x), float(min_y))
