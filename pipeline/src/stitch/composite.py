"""Single-pose foreground + warped background temporal-median compositor (#143).

Guarantees:
- Foreground pixels (when detected or provided) come exclusively from the single
  anchor frame: zero multi-frame ghosting, zero duplicated bodies, zero torn faces.
- Background pixels are warped into the anchor coordinate frame (or full expanded
  canvas) using the solved camera poses and fused via per-pixel temporal median
  over valid non-occluded samples, rejecting transient overlays/subtitles/borders
  and de-blocking quantized frames.
"""

from __future__ import annotations

import math
import warnings

import numpy as np

from .fft_align import bilinear_sample
from .pose_graph import SolvedPose


def composite_anchor_view(
    frames_rgb: list[np.ndarray],
    poses: tuple[SolvedPose, ...],
    valid_masks: list[np.ndarray],
    *,
    anchor: int = 0,
    foreground_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Compose a single-pose image aligned to ``anchor`` frame dimensions ``(H, W, 3)``."""
    anchor_rgb = np.asarray(frames_rgb[anchor], dtype=np.float64)
    h, w = anchor_rgb.shape[:2]
    cx = (w - 1.0) * 0.5
    cy = (h - 1.0) * 0.5
    yy, xx = np.meshgrid(np.arange(h, dtype=np.float64), np.arange(w, dtype=np.float64), indexing="ij")

    # Forward map from anchor canvas (x, y) into frame t:
    # anchor canvas P = C + (x_t - C) / s_t + t_t
    # => x_t = C + s_t * (x - C - tx_t), y_t = C + s_t * (y - C - ty_t).
    n = len(frames_rgb)
    warped_stack = np.full((n, h, w, 3), np.nan, dtype=np.float64)

    for idx in range(n):
        pose = poses[idx]
        frame = np.asarray(frames_rgb[idx], dtype=np.float64)
        mask_f = valid_masks[idx].astype(np.float64)
        fx = cx + pose.scale * (xx - cx - pose.tx)
        fy = cy + pose.scale * (yy - cy - pose.ty)
        sampled, in_b = bilinear_sample(frame, fx, fy)
        m_s, _ = bilinear_sample(mask_f, fx, fy)
        ok = in_b & (m_s > 0.75)
        warped_stack[idx, ok] = sampled[ok]

    # Temporal median across valid warped samples suppresses transient subtitles,
    # single-frame blur, and moving occluders while de-blocking 8x8 quantization.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        bg_med = np.nanmedian(warped_stack, axis=0)
    missing = np.isnan(bg_med[..., 0])
    bg_med[missing] = anchor_rgb[missing]

    # Single-pose foreground ownership: anchor owns all detected foreground pixels.
    out = bg_med.copy()
    if foreground_mask is not None and np.any(foreground_mask):
        fg = np.asarray(foreground_mask, dtype=bool)
        out[fg] = anchor_rgb[fg]

    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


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
    yy, xx = np.meshgrid(
        np.arange(min_y, max_y + 1, dtype=np.float64),
        np.arange(min_x, max_x + 1, dtype=np.float64),
        indexing="ij",
    )

    n = len(frames_rgb)
    warped_stack = np.full((n, out_h, out_w, 3), np.nan, dtype=np.float64)
    for idx in range(n):
        pose = poses[idx]
        frame = np.asarray(frames_rgb[idx], dtype=np.float64)
        mask_f = valid_masks[idx].astype(np.float64)
        fx = cx + pose.scale * (xx - cx - pose.tx)
        fy = cy + pose.scale * (yy - cy - pose.ty)
        sampled, in_b = bilinear_sample(frame, fx, fy)
        m_s, _ = bilinear_sample(mask_f, fx, fy)
        ok = in_b & (m_s > 0.75)
        warped_stack[idx, ok] = sampled[ok]

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        pano = np.nanmedian(warped_stack, axis=0)
    missing = np.isnan(pano[..., 0])
    pano[missing] = 0.0

    # Paste anchor's single-pose foreground cleanly onto its exact anchor footprint.
    if foreground_mask is not None and np.any(foreground_mask):
        fg = np.asarray(foreground_mask, dtype=bool)
        anchor_rgb = np.asarray(frames_rgb[anchor], dtype=np.float64)
        oy = -min_y
        ox = -min_x
        sub = pano[oy : oy + h, ox : ox + w]
        sub[fg] = anchor_rgb[fg]
        pano[oy : oy + h, ox : ox + w] = sub

    return np.clip(np.rint(pano), 0, 255).astype(np.uint8), (float(min_x), float(min_y))
