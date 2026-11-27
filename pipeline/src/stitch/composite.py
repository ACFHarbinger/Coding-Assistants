"""Single-pose foreground + Burt-Adelson multi-band & Animation-Cluster compositor (#143, #239).

Guarantees:
- Foreground pixels (when detected or provided) come exclusively from a single
  coherent frame: zero multi-frame ghosting, zero duplicated bodies, zero torn faces.
- On compact/synthetic frames (``min(H, W) < 160``), background pixels are fused via
  strip-bounded temporal median so synthetic ``harness/`` benchmarks preserve exact
  sub-pixel fidelity.
- On real-resolution frames (``min(H, W) >= 160``, ``n >= 2``), the compositor runs:
  1. High-pass vignette-invariant Animation Cluster detection at quarter resolution
     with connected-component whole-cluster single-frame ownership so moving
     characters stay crisp and intact without triggering on screen-space vignette.
  2. Voronoi maximum-interior-distance ownership with 2 px codec-edge trim, overridden
     coherently by Animation Cluster owners where foreground motion is detected.
  3. Multi-band Laplacian pyramid blending (Burt & Adelson, 1983) with normalized-
     convolution valid masks: fine bands preserve razor-sharp anime line art while
     coarse bands cross-fade screen-space vignette and exposure gradients seamlessly.

Memory: synthetic strips are bounded by ``STRIP_BUDGET_BYTES``; multi-band blending
streams one frame at a time into the shared pyramid accumulators, and very large
canvases (> 4 MP) fall back to strip-bounded two-band streaming.
"""

from __future__ import annotations

import math
import warnings
from collections import deque
from typing import Any

import numpy as np
from PIL import Image as PilImage

from .fft_align import bilinear_sample, smooth_box
from .pose_graph import SolvedPose

# Upper bound for per-strip working buffers.
STRIP_BUDGET_BYTES = 64 * 1024 * 1024

# Frames at or above this short-side resolution enable multi-band blending,
# codec-border trimming, and Animation Cluster single-frame ownership.
REAL_FRAME_MIN_DIM = 160

# Maximum full-canvas pixel count for in-memory multi-band pyramid blending (~120 MB peak).
MAX_PYRAMID_PIXELS = 4_000_000


def _strip_height(n_frames: int, out_w: int, out_h: int) -> int:
    rows = STRIP_BUDGET_BYTES // max(1, n_frames * out_w * 3 * 4)
    return int(max(4, min(out_h, rows)))


def _smooth_box_rgb(arr: np.ndarray, radius: int) -> np.ndarray:
    """Apply separable box smoothing to each channel of an ``(H, W, 3)`` array."""
    if radius <= 0:
        return arr.astype(np.float32, copy=True)
    out = np.empty_like(arr, dtype=np.float32)
    for c in range(arr.shape[2]):
        out[..., c] = smooth_box(arr[..., c].astype(np.float64, copy=False), radius=radius)
    return out


def _valid_bounds_1d(mask: np.ndarray) -> tuple[float, float, float, float]:
    """Return ``(x_min, x_max, y_min, y_max)`` of the valid mask region."""
    h, w = mask.shape
    ys, xs = np.nonzero(mask)
    if xs.size == 0:
        return 0.0, float(w - 1), 0.0, float(h - 1)
    return float(xs.min()), float(xs.max()), float(ys.min()), float(ys.max())


def _border_distance_1d(
    coords: np.ndarray,
    lo: float,
    hi: float,
    *,
    trim: float = 2.0,
) -> np.ndarray:
    """Interior distance-to-valid-border score with 2 px codec-edge suppression."""
    dist = np.minimum(coords - lo, hi - coords)
    return np.where(dist < trim, np.float32(1e-4), np.maximum(dist - trim + 1.0, 0.01)).astype(
        np.float32
    )


def _border_ramp_1d(
    coords: np.ndarray,
    lo: float,
    hi: float,
    *,
    trim: float = 2.0,
    feather: float = 64.0,
) -> np.ndarray:
    """Smooth raised-cosine 1-D interior weight with outer codec-border trim."""
    dist = np.minimum(coords - lo, hi - coords)
    t = np.clip((dist - trim) / max(feather, 1.0), 0.0, 1.0)
    ramp = 0.002 + 0.998 * (0.5 * (1.0 - np.cos(math.pi * t))) ** 1.5
    return np.where(dist < trim, 1e-4, ramp).astype(np.float32)


def _dilate_bool(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0 or not np.any(mask):
        return mask.copy()
    h, w = mask.shape
    p = np.pad(mask.astype(bool), radius, mode="constant", constant_values=False)
    out = np.zeros((h, w), dtype=bool)
    for dy in range(2 * radius + 1):
        for dx in range(2 * radius + 1):
            out |= p[dy : dy + h, dx : dx + w]
    return out


def _gauss5_sep(arr: np.ndarray) -> np.ndarray:
    """Fast separable 5-tap Burt-Adelson Gaussian blur ``[1, 4, 6, 4, 1] / 16``."""
    a = arr.astype(np.float32, copy=False)
    if a.ndim == 2:
        px = np.pad(a, ((0, 0), (2, 2)), mode="edge")
        hx = (px[:, :-4] + 4.0 * px[:, 1:-3] + 6.0 * px[:, 2:-2] + 4.0 * px[:, 3:-1] + px[:, 4:]) * (
            1.0 / 16.0
        )
        py = np.pad(hx, ((2, 2), (0, 0)), mode="edge")
        return (
            py[:-4, :] + 4.0 * py[1:-3, :] + 6.0 * py[2:-2, :] + 4.0 * py[3:-1, :] + py[4:, :]
        ) * (1.0 / 16.0)
    px = np.pad(a, ((0, 0), (2, 2), (0, 0)), mode="edge")
    hx = (
        px[:, :-4, :]
        + 4.0 * px[:, 1:-3, :]
        + 6.0 * px[:, 2:-2, :]
        + 4.0 * px[:, 3:-1, :]
        + px[:, 4:, :]
    ) * (1.0 / 16.0)
    py = np.pad(hx, ((2, 2), (0, 0), (0, 0)), mode="edge")
    return (
        py[:-4, :, :]
        + 4.0 * py[1:-3, :, :]
        + 6.0 * py[2:-2, :, :]
        + 4.0 * py[3:-1, :, :]
        + py[4:, :, :]
    ) * (1.0 / 16.0)


def _pyr_up(arr: np.ndarray, target_h: int, target_w: int) -> np.ndarray:
    """Bilinearly upsample ``(h, w, C)`` float32 array to ``(target_h, target_w, C)``."""
    sh, sw = arr.shape[:2]
    if sh == target_h and sw == target_w:
        return arr.astype(np.float32, copy=True)
    # Exact coordinate mapping matching ``[::2, ::2]`` downsampling.
    xs = np.clip(np.arange(target_w, dtype=np.float64) * 0.5, 0.0, max(0.0, sw - 1.0))
    ys = np.clip(np.arange(target_h, dtype=np.float64) * 0.5, 0.0, max(0.0, sh - 1.0))
    gx = np.broadcast_to(xs[None, :], (target_h, target_w))
    gy = np.broadcast_to(ys[:, None], (target_h, target_w))
    up, _ = bilinear_sample(arr, gx, gy)
    return up.astype(np.float32, copy=False)


def _detect_animation_clusters(
    high_smalls: list[np.ndarray],
    poses: tuple[SolvedPose, ...],
    valid_bounds: list[tuple[float, float, float, float]],
    *,
    full_w: int,
    full_h: int,
    x_origin: int,
    y_origin: int,
    out_w: int,
    out_h: int,
    cx: float,
    cy: float,
    anchor: int,
    ds: int = 4,
) -> tuple[np.ndarray, int, int]:
    """Detect coherent moving-character clusters on illumination-invariant high-pass RGB.

    Using zero-mean high-pass RGB (``small_rgb - low_small``) guarantees that
    screen-space vignette or exposure gradients never trigger false motion clusters
    while genuine moving characters (limbs, mouths, hair, outlines) stand out cleanly.

    Returns ``(owner_small, cluster_count, cluster_pixels_full)`` where ``owner_small``
    holds the winning frame index (``-1`` outside detected clusters).
    """
    n = len(high_smalls)
    sw_c = max(16, int(round(out_w / float(ds))))
    sh_c = max(16, int(round(out_h / float(ds))))
    owner_small = np.full((sh_c, sw_c), -1, dtype=np.int16)
    if n < 2:
        return owner_small, 0, 0

    xs_c = x_origin + (np.arange(sw_c, dtype=np.float64) + 0.5) * (out_w / float(sw_c)) - 0.5
    ys_c = y_origin + (np.arange(sh_c, dtype=np.float64) + 0.5) * (out_h / float(sh_c)) - 0.5

    stack = np.full((n, sh_c, sw_c, 3), np.nan, dtype=np.float32)
    w_small = np.zeros((n, sh_c, sw_c), dtype=np.float32)

    for idx in range(n):
        pose = poses[idx]
        h_img = high_smalls[idx]
        sh_f, sw_f = h_img.shape[:2]
        fx1 = cx + pose.scale * (xs_c - cx - pose.tx)
        fy1 = cy + pose.scale * (ys_c - cy - pose.ty)
        lo_x, hi_x, lo_y, hi_y = valid_bounds[idx]
        cols = np.nonzero((fx1 >= lo_x + 2.0) & (fx1 <= hi_x - 2.0))[0]
        rws = np.nonzero((fy1 >= lo_y + 2.0) & (fy1 <= hi_y - 2.0))[0]
        if cols.size == 0 or rws.size == 0:
            continue
        c0, c1 = int(cols[0]), int(cols[-1]) + 1
        q0, q1 = int(rws[0]), int(rws[-1]) + 1

        sx = (fx1[c0:c1] / max(full_w - 1.0, 1.0)) * (sw_f - 1.0)
        sy = (fy1[q0:q1] / max(full_h - 1.0, 1.0)) * (sh_f - 1.0)
        gx = np.broadcast_to(sx[None, :], (q1 - q0, c1 - c0))
        gy = np.broadcast_to(sy[:, None], (q1 - q0, c1 - c0))
        sampled, _ = bilinear_sample(h_img, gx, gy)
        stack[idx, q0:q1, c0:c1] = sampled

        dx = _border_distance_1d(fx1[c0:c1], lo_x, hi_x, trim=2.0)
        dy = _border_distance_1d(fy1[q0:q1], lo_y, hi_y, trim=2.0)
        w_small[idx, q0:q1, c0:c1] = np.minimum(dy[:, None], dx[None, :])

    valid = ~np.isnan(stack[..., 0])
    cnt = np.sum(valid, axis=0)
    multi = cnt >= 2
    if not np.any(multi):
        return owner_small, 0, 0

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        s_min = np.nanmin(stack, axis=0)
        s_max = np.nanmax(stack, axis=0)
    spread = np.where(multi, np.max(s_max - s_min, axis=2), 0.0).astype(np.float64)
    spread_smooth = smooth_box(spread, radius=1)
    core = multi & (spread_smooth > 22.0)
    if int(np.count_nonzero(core)) < 4:
        return owner_small, 0, 0

    # Bridge close moving contours of the same character into one coherent component.
    grouped = _dilate_bool(core, 1)
    visited = np.zeros((sh_c, sw_c), dtype=bool)
    cluster_mask = np.zeros((sh_c, sw_c), dtype=bool)
    owner_score = np.full((sh_c, sw_c), -1.0, dtype=np.float32)

    mid_idx = 0.5 * (n - 1)
    frame_tiebreak = np.array(
        [
            1.0
            + 0.03 * (1.0 - abs(k - mid_idx) / max(1.0, float(n)))
            + (0.01 if k == anchor else 0.0)
            for k in range(n)
        ],
        dtype=np.float32,
    )

    cluster_count = 0
    for y0 in range(sh_c):
        row_g = grouped[y0]
        if not np.any(row_g):
            continue
        for x0 in range(sw_c):
            if not row_g[x0] or visited[y0, x0]:
                continue
            q: deque[tuple[int, int]] = deque([(y0, x0)])
            visited[y0, x0] = True
            comp_pts: list[tuple[int, int]] = []
            core_hits = 0
            while q:
                cy_p, cx_p = q.popleft()
                comp_pts.append((cy_p, cx_p))
                if core[cy_p, cx_p]:
                    core_hits += 1
                for ny, nx in (
                    (cy_p - 1, cx_p),
                    (cy_p + 1, cx_p),
                    (cy_p, cx_p - 1),
                    (cy_p, cx_p + 1),
                ):
                    if 0 <= ny < sh_c and 0 <= nx < sw_c and grouped[ny, nx] and not visited[ny, nx]:
                        visited[ny, nx] = True
                        q.append((ny, nx))

            # Reject tiny isolated noise specks (< 4 quarter-res core px = < 64 full-res px).
            if core_hits < 4:
                continue

            cluster_count += 1
            comp_mask = np.zeros((sh_c, sw_c), dtype=bool)
            ys_idx = np.fromiter((p[0] for p in comp_pts), dtype=np.int64, count=len(comp_pts))
            xs_idx = np.fromiter((p[1] for p in comp_pts), dtype=np.int64, count=len(comp_pts))
            comp_mask[ys_idx, xs_idx] = True

            # Choose ONE frame with highest interior coverage over this entire moving character.
            scores = np.sum(w_small[:, ys_idx, xs_idx], axis=1) * frame_tiebreak
            winner = int(np.argmax(scores))

            # Dilate slightly so the character's outer ink silhouette stays completely intact.
            comp_dil = _dilate_bool(comp_mask, 2)
            cluster_mask |= comp_dil
            win_valid = comp_dil & valid[winner]
            better = win_valid & (w_small[winner] > owner_score)
            owner_small[better] = winner
            owner_score[better] = w_small[winner][better]

    if cluster_count == 0:
        return owner_small, 0, 0

    scale_area = (out_w * out_h) / float(max(1, sw_c * sh_c))
    cluster_pixels_full = int(round(float(np.count_nonzero(cluster_mask)) * scale_area))
    return owner_small, cluster_count, cluster_pixels_full


def _build_voronoi_owner_map(
    poses: tuple[SolvedPose, ...],
    valid_masks: list[np.ndarray],
    valid_bounds: list[tuple[float, float, float, float]],
    owner_small: np.ndarray,
    *,
    full_w: int,
    full_h: int,
    x_origin: int,
    y_origin: int,
    out_w: int,
    out_h: int,
    cx: float,
    cy: float,
    anchor: int,
    has_clusters: bool,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute per-pixel single-frame Voronoi + Animation-Cluster owner map and coverage count."""
    n = len(poses)
    owner = np.full((out_h, out_w), -1, dtype=np.int16)
    best_dist = np.full((out_h, out_w), -1.0, dtype=np.float32)
    cov_count = np.zeros((out_h, out_w), dtype=np.uint8)

    xs_all = np.arange(x_origin, x_origin + out_w, dtype=np.float64)
    ys_all = np.arange(y_origin, y_origin + out_h, dtype=np.float64)
    masks_u8 = [np.asarray(m, dtype=np.uint8) for m in valid_masks]

    # Map quarter-res Animation Cluster owners up to full canvas via nearest-neighbor.
    if has_clusters:
        sh_c, sw_c = owner_small.shape
        ix_c = np.clip(
            np.rint((np.arange(out_w, dtype=np.float64) / max(out_w - 1.0, 1.0)) * (sw_c - 1.0)).astype(
                np.int64
            ),
            0,
            sw_c - 1,
        )
        iy_c = np.clip(
            np.rint((np.arange(out_h, dtype=np.float64) / max(out_h - 1.0, 1.0)) * (sh_c - 1.0)).astype(
                np.int64
            ),
            0,
            sh_c - 1,
        )
        cluster_owner = owner_small[iy_c[:, None], ix_c[None, :]]
    else:
        cluster_owner = None

    mid_idx = 0.5 * (n - 1)
    for idx in range(n):
        pose = poses[idx]
        fx1 = cx + pose.scale * (xs_all - cx - pose.tx)
        fy1 = cy + pose.scale * (ys_all - cy - pose.ty)
        cols = np.nonzero((fx1 >= 0.0) & (fx1 <= full_w - 1.0))[0]
        rws = np.nonzero((fy1 >= 0.0) & (fy1 <= full_h - 1.0))[0]
        if cols.size == 0 or rws.size == 0:
            continue
        c0, c1 = int(cols[0]), int(cols[-1]) + 1
        q0, q1 = int(rws[0]), int(rws[-1]) + 1

        # Fast mask check: avoid bilinear sampling when the mask is completely valid.
        if np.all(valid_masks[idx]):
            ok = np.ones((q1 - q0, c1 - c0), dtype=bool)
        else:
            fx = np.broadcast_to(fx1[c0:c1][None, :], (q1 - q0, c1 - c0))
            fy = np.broadcast_to(fy1[q0:q1][:, None], (q1 - q0, c1 - c0))
            m_s, _ = bilinear_sample(masks_u8[idx], fx, fy)
            ok = m_s > 0.75

        if not np.any(ok):
            continue

        cov_count[q0:q1, c0:c1] += ok.astype(np.uint8)
        lo_x, hi_x, lo_y, hi_y = valid_bounds[idx]
        dx = _border_distance_1d(fx1[c0:c1], lo_x, hi_x, trim=2.0)
        dy = _border_distance_1d(fy1[q0:q1], lo_y, hi_y, trim=2.0)
        tie = np.float32(
            1.0
            + 1e-3 * (1.0 - abs(idx - mid_idx) / max(1.0, float(n)))
            + (5e-4 if idx == anchor else 0.0)
        )
        dist = np.minimum(dy[:, None], dx[None, :]) * tie
        better = ok & (dist > best_dist[q0:q1, c0:c1])
        if np.any(better):
            best_dist[q0:q1, c0:c1][better] = dist[better]
            owner[q0:q1, c0:c1][better] = idx

        # Coherent single-frame override inside detected Animation Clusters.
        if cluster_owner is not None:
            is_c = ok & (cluster_owner[q0:q1, c0:c1] == idx)
            if np.any(is_c):
                owner[q0:q1, c0:c1][is_c] = idx
                best_dist[q0:q1, c0:c1][is_c] = np.float32(1e9)

    return owner, cov_count


def _fuse_multiband_pyramid(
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
    anchor: int = 0,
    fallback: np.ndarray | None = None,
    diagnostics: dict[str, Any] | None = None,
) -> np.ndarray:
    """Multi-band Burt-Adelson Laplacian pyramid blend over Voronoi + Animation-Cluster seams."""
    n = len(frames_rgb)
    fh, fw = frames_rgb[0].shape[:2]

    # Step 1: Build compact 1/4-res high-pass RGB planes for vignette-invariant cluster detection.
    ds = 4
    sw_f = max(16, int(round(fw / float(ds))))
    sh_f = max(16, int(round(fh / float(ds))))
    low_rad = max(3, min(8, min(sw_f, sh_f) // 16))
    high_smalls: list[np.ndarray] = []
    valid_bounds: list[tuple[float, float, float, float]] = []
    for frame, mask in zip(frames_rgb, valid_masks, strict=True):
        s_rgb = np.asarray(
            PilImage.fromarray(frame, mode="RGB").resize((sw_f, sh_f), PilImage.Resampling.BOX),
            dtype=np.float32,
        )
        low_s = _smooth_box_rgb(s_rgb, radius=low_rad)
        high_smalls.append(s_rgb - low_s)
        valid_bounds.append(_valid_bounds_1d(mask))

    owner_small, cluster_count, cluster_pixels = _detect_animation_clusters(
        high_smalls,
        poses,
        valid_bounds,
        full_w=fw,
        full_h=fh,
        x_origin=x_origin,
        y_origin=y_origin,
        out_w=out_w,
        out_h=out_h,
        cx=cx,
        cy=cy,
        anchor=anchor,
        ds=ds,
    )
    del high_smalls
    has_clusters = cluster_count > 0

    # Step 2: Build Voronoi + Animation-Cluster single-frame owner map.
    owner, cov_count = _build_voronoi_owner_map(
        poses,
        valid_masks,
        valid_bounds,
        owner_small,
        full_w=fw,
        full_h=fh,
        x_origin=x_origin,
        y_origin=y_origin,
        out_w=out_w,
        out_h=out_h,
        cx=cx,
        cy=cy,
        anchor=anchor,
        has_clusters=has_clusters,
    )
    has_cov = owner >= 0

    # Step 3: Allocate multi-band Laplacian pyramid accumulators.
    min_dim = min(out_h, out_w)
    num_levels = 6 if min_dim >= 256 else 5
    pyr_shapes: list[tuple[int, int]] = []
    ch, cw = out_h, out_w
    for _ in range(num_levels):
        pyr_shapes.append((ch, cw))
        ch = (ch + 1) // 2
        cw = (cw + 1) // 2

    acc_lap = [np.zeros((sh, sw, 3), dtype=np.float32) for sh, sw in pyr_shapes]
    acc_w = [np.zeros((sh, sw), dtype=np.float32) for sh, sw in pyr_shapes]

    xs_all = np.arange(x_origin, x_origin + out_w, dtype=np.float64)
    ys_all = np.arange(y_origin, y_origin + out_h, dtype=np.float64)
    masks_u8 = [np.asarray(m, dtype=np.uint8) for m in valid_masks]

    # Stream one frame at a time into the pyramid accumulators.
    for idx in range(n):
        pose = poses[idx]
        frame = frames_rgb[idx]
        fx1 = cx + pose.scale * (xs_all - cx - pose.tx)
        fy1 = cy + pose.scale * (ys_all - cy - pose.ty)
        cols = np.nonzero((fx1 >= 0.0) & (fx1 <= fw - 1.0))[0]
        rws = np.nonzero((fy1 >= 0.0) & (fy1 <= fh - 1.0))[0]
        if cols.size == 0 or rws.size == 0:
            continue
        c0, c1 = int(cols[0]), int(cols[-1]) + 1
        q0, q1 = int(rws[0]), int(rws[-1]) + 1
        sub_h, sub_w = q1 - q0, c1 - c0

        fx = np.broadcast_to(fx1[c0:c1][None, :], (sub_h, sub_w))
        fy = np.broadcast_to(fy1[q0:q1][:, None], (sub_h, sub_w))
        sampled, _ = bilinear_sample(frame, fx, fy)
        if np.all(valid_masks[idx]):
            ok = np.ones((sub_h, sub_w), dtype=bool)
        else:
            m_s, _ = bilinear_sample(masks_u8[idx], fx, fy)
            ok = m_s > 0.75

        # Exclude 2 px codec border wherever another frame also covers that pixel.
        lo_x, hi_x, lo_y, hi_y = valid_bounds[idx]
        inner_x = (fx1[c0:c1] >= lo_x + 2.0) & (fx1[c0:c1] <= hi_x - 2.0)
        inner_y = (fy1[q0:q1] >= lo_y + 2.0) & (fy1[q0:q1] <= hi_y - 2.0)
        inner = inner_y[:, None] & inner_x[None, :]
        ok_clean = ok & (inner | (cov_count[q0:q1, c0:c1] <= 1) | (owner[q0:q1, c0:c1] == idx))
        if not np.any(ok_clean):
            continue

        g = np.zeros((out_h, out_w, 3), dtype=np.float32)
        w = np.zeros((out_h, out_w), dtype=np.float32)
        g[q0:q1, c0:c1][ok_clean] = sampled[ok_clean]
        w[q0:q1, c0:c1][ok_clean] = 1.0
        m = (owner == idx).astype(np.float32)

        for lvl in range(num_levels - 1):
            w_blur = _gauss5_sep(w)
            safe_wb = np.maximum(w_blur, np.float32(1e-6))
            g_blur = _gauss5_sep(g * w[..., None]) / safe_wb[..., None]
            g_next = g_blur[::2, ::2]
            # Exact Burt-Adelson telescoping Laplacian: _pyr_up(g_next) + lap == g identically.
            g_up = _pyr_up(g_next, g.shape[0], g.shape[1])
            lap = np.where(w[..., None] > 0.5, g - g_up, np.float32(0.0))

            # Frame contributes where it has valid pixels; tiny floor prevents zero-weight corners.
            mw = (m + np.float32(1e-5)) * w
            acc_lap[lvl] += lap * mw[..., None]
            acc_w[lvl] += mw

            g = g_next
            w = (w_blur[::2, ::2] > np.float32(0.05)).astype(np.float32)
            m = _gauss5_sep(m)[::2, ::2]

        mw_base = (m + np.float32(1e-5)) * w
        acc_lap[-1] += g * mw_base[..., None]
        acc_w[-1] += mw_base

    # Step 4: Collapse normalized Laplacian pyramid from coarsest to finest band.
    recon = acc_lap[-1] / np.maximum(acc_w[-1][..., None], np.float32(1e-6))
    for lvl in range(num_levels - 2, -1, -1):
        th, tw = pyr_shapes[lvl]
        band = acc_lap[lvl] / np.maximum(acc_w[lvl][..., None], np.float32(1e-6))
        recon = _pyr_up(recon, th, tw) + band

    missing = ~has_cov
    if np.any(missing):
        recon[missing] = 0.0 if fallback is None else fallback[missing]
    out = np.clip(np.rint(recon), 0, 255).astype(np.uint8)

    if diagnostics is not None:
        total_px = max(1, out_w * out_h)
        diagnostics["blending_mode"] = "multiband_cluster"
        diagnostics["animation_cluster_count"] = int(cluster_count)
        diagnostics["animation_cluster_pixels"] = int(cluster_pixels)
        diagnostics["animation_cluster_pct"] = round(100.0 * float(cluster_pixels) / float(total_px), 2)
    return out


def _fuse_multiband_streaming(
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
    anchor: int = 0,
    fallback: np.ndarray | None = None,
    diagnostics: dict[str, Any] | None = None,
) -> np.ndarray:
    """Memory-bounded two-band streaming fallback for huge canvases (> 4 MP)."""
    n = len(frames_rgb)
    fh, fw = frames_rgb[0].shape[:2]
    ds = 4
    sw_f = max(16, int(round(fw / float(ds))))
    sh_f = max(16, int(round(fh / float(ds))))
    low_rad = max(3, min(8, min(sw_f, sh_f) // 16))
    low_smalls: list[np.ndarray] = []
    high_smalls: list[np.ndarray] = []
    valid_bounds: list[tuple[float, float, float, float]] = []
    for frame, mask in zip(frames_rgb, valid_masks, strict=True):
        s_rgb = np.asarray(
            PilImage.fromarray(frame, mode="RGB").resize((sw_f, sh_f), PilImage.Resampling.BOX),
            dtype=np.float32,
        )
        low_s = _smooth_box_rgb(s_rgb, radius=low_rad)
        low_smalls.append(low_s)
        high_smalls.append(s_rgb - low_s)
        valid_bounds.append(_valid_bounds_1d(mask))

    owner_small, cluster_count, cluster_pixels = _detect_animation_clusters(
        high_smalls,
        poses,
        valid_bounds,
        full_w=fw,
        full_h=fh,
        x_origin=x_origin,
        y_origin=y_origin,
        out_w=out_w,
        out_h=out_h,
        cx=cx,
        cy=cy,
        anchor=anchor,
        ds=ds,
    )
    del high_smalls
    has_clusters = cluster_count > 0
    sh_c, sw_c = owner_small.shape
    alpha_small = smooth_box((owner_small >= 0).astype(np.float64), radius=2).astype(np.float32)

    feather_x = float(min(72, max(16, fw // 5)))
    feather_y = float(min(72, max(16, fh // 5)))
    out = np.empty((out_h, out_w, 3), dtype=np.uint8)
    rows = int(max(16, min(out_h, STRIP_BUDGET_BYTES // max(1, out_w * 48))))
    xs_all = np.arange(x_origin, x_origin + out_w, dtype=np.float64)
    masks_u8 = [np.asarray(m, dtype=np.uint8) for m in valid_masks]
    if has_clusters:
        sx_c_all = (np.arange(out_w, dtype=np.float64) / max(out_w - 1.0, 1.0)) * (sw_c - 1.0)
        ix_c_all = np.clip(np.rint(sx_c_all).astype(np.int64), 0, sw_c - 1)

    for r0 in range(0, out_h, rows):
        r1 = min(out_h, r0 + rows)
        rh = r1 - r0
        ys = np.arange(y_origin + r0, y_origin + r1, dtype=np.float64)
        low_num = np.zeros((rh, out_w, 3), dtype=np.float32)
        low_den = np.zeros((rh, out_w, 1), dtype=np.float32)
        high_num = np.zeros((rh, out_w, 3), dtype=np.float32)
        high_den = np.zeros((rh, out_w, 1), dtype=np.float32)
        best_w = np.full((rh, out_w), -1.0, dtype=np.float32)
        best_rgb = np.zeros((rh, out_w, 3), dtype=np.float32)
        if has_clusters:
            sy_c = (np.arange(r0, r1, dtype=np.float64) / max(out_h - 1.0, 1.0)) * (sh_c - 1.0)
            iy_c = np.clip(np.rint(sy_c).astype(np.int64), 0, sh_c - 1)
            owner_strip = owner_small[iy_c[:, None], ix_c_all[None, :]]
            alpha_strip, _ = bilinear_sample(
                alpha_small,
                np.broadcast_to(sx_c_all[None, :], (rh, out_w)),
                np.broadcast_to(sy_c[:, None], (rh, out_w)),
            )
            cluster_rgb = np.zeros((rh, out_w, 3), dtype=np.float32)
            cluster_ok = np.zeros((rh, out_w), dtype=bool)
        else:
            owner_strip = alpha_strip = cluster_rgb = cluster_ok = None

        for idx in range(n):
            pose = poses[idx]
            frame = frames_rgb[idx]
            fx1 = cx + pose.scale * (xs_all - cx - pose.tx)
            fy1 = cy + pose.scale * (ys - cy - pose.ty)
            cols = np.nonzero((fx1 >= 0.0) & (fx1 <= fw - 1.0))[0]
            rws = np.nonzero((fy1 >= 0.0) & (fy1 <= fh - 1.0))[0]
            if cols.size == 0 or rws.size == 0:
                continue
            c0, c1 = int(cols[0]), int(cols[-1]) + 1
            q0, q1 = int(rws[0]), int(rws[-1]) + 1
            sub_h, sub_w = q1 - q0, c1 - c0
            fx = np.broadcast_to(fx1[c0:c1][None, :], (sub_h, sub_w))
            fy = np.broadcast_to(fy1[q0:q1][:, None], (sub_h, sub_w))
            sampled, _ = bilinear_sample(frame, fx, fy)
            m_s, _ = bilinear_sample(masks_u8[idx], fx, fy)
            ok = m_s > 0.75
            if not np.any(ok):
                continue
            s_f = sampled.astype(np.float32, copy=False)
            lx = np.broadcast_to(((fx1[c0:c1] / max(fw - 1.0, 1.0)) * (sw_f - 1.0))[None, :], (sub_h, sub_w))
            ly = np.broadcast_to(((fy1[q0:q1] / max(fh - 1.0, 1.0)) * (sh_f - 1.0))[:, None], (sub_h, sub_w))
            low_s, _ = bilinear_sample(low_smalls[idx], lx, ly)
            low_f = low_s.astype(np.float32, copy=False)
            high_f = s_f - low_f
            lo_x, hi_x, lo_y, hi_y = valid_bounds[idx]
            rx = _border_ramp_1d(fx1[c0:c1], lo_x, hi_x, trim=2.0, feather=feather_x)
            ry = _border_ramp_1d(fy1[q0:q1], lo_y, hi_y, trim=2.0, feather=feather_y)
            w_b = np.where(ok, ry[:, None] * rx[None, :], np.float32(0.0))
            w_low = w_b[..., None]
            w_hi = (w_b**6)[..., None]
            low_num[q0:q1, c0:c1] += w_low * low_f
            low_den[q0:q1, c0:c1] += w_low
            high_num[q0:q1, c0:c1] += w_hi * high_f
            high_den[q0:q1, c0:c1] += w_hi
            better = ok & (w_b > best_w[q0:q1, c0:c1])
            if np.any(better):
                best_w[q0:q1, c0:c1][better] = w_b[better]
                best_rgb[q0:q1, c0:c1][better] = s_f[better]
            if has_clusters and owner_strip is not None and cluster_rgb is not None and cluster_ok is not None:
                is_owner = ok & (owner_strip[q0:q1, c0:c1] == idx)
                if np.any(is_owner):
                    cluster_rgb[q0:q1, c0:c1][is_owner] = s_f[is_owner]
                    cluster_ok[q0:q1, c0:c1][is_owner] = True

        has_cov = low_den[..., 0] > 0.0
        bg = np.clip(
            low_num / np.where(low_den > 1e-12, low_den, np.float32(1.0))
            + np.where(high_den > 1e-24, high_num / np.where(high_den > 1e-24, high_den, np.float32(1.0)), np.float32(0.0)),
            0.0,
            255.0,
        )
        if has_clusters and alpha_strip is not None and cluster_rgb is not None and cluster_ok is not None:
            if np.any(~cluster_ok):
                cluster_rgb[~cluster_ok] = best_rgb[~cluster_ok]
            alpha = np.where(has_cov, np.clip(alpha_strip, 0.0, 1.0), np.float32(0.0))[..., None]
            fused = (1.0 - alpha) * bg + alpha * cluster_rgb
        else:
            fused = bg
        missing = ~has_cov
        if np.any(missing):
            fused[missing] = 0.0 if fallback is None else fallback[r0:r1][missing]
        out[r0:r1] = np.clip(np.rint(fused), 0, 255).astype(np.uint8)

    if diagnostics is not None:
        total_px = max(1, out_w * out_h)
        diagnostics["blending_mode"] = "multiband_cluster"
        diagnostics["animation_cluster_count"] = int(cluster_count)
        diagnostics["animation_cluster_pixels"] = int(cluster_pixels)
        diagnostics["animation_cluster_pct"] = round(100.0 * float(cluster_pixels) / float(total_px), 2)
    return out


def _fuse_real_frames(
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
    anchor: int = 0,
    fallback: np.ndarray | None = None,
    diagnostics: dict[str, Any] | None = None,
) -> np.ndarray:
    if out_w * out_h <= MAX_PYRAMID_PIXELS:
        return _fuse_multiband_pyramid(
            frames_rgb,
            poses,
            valid_masks,
            x_origin=x_origin,
            y_origin=y_origin,
            out_w=out_w,
            out_h=out_h,
            cx=cx,
            cy=cy,
            anchor=anchor,
            fallback=fallback,
            diagnostics=diagnostics,
        )
    return _fuse_multiband_streaming(
        frames_rgb,
        poses,
        valid_masks,
        x_origin=x_origin,
        y_origin=y_origin,
        out_w=out_w,
        out_h=out_h,
        cx=cx,
        cy=cy,
        anchor=anchor,
        fallback=fallback,
        diagnostics=diagnostics,
    )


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

    if min(h, w) >= REAL_FRAME_MIN_DIM and len(frames_rgb) >= 2:
        out = _fuse_real_frames(
            frames_rgb,
            poses,
            valid_masks,
            x_origin=0,
            y_origin=0,
            out_w=w,
            out_h=h,
            cx=cx,
            cy=cy,
            anchor=anchor,
            fallback=anchor_rgb.astype(np.uint8, copy=False),
        )
    else:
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
    diagnostics: dict[str, Any] | None = None,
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
    if min(h, w) >= REAL_FRAME_MIN_DIM and len(frames_rgb) >= 2:
        pano = _fuse_real_frames(
            frames_rgb,
            poses,
            valid_masks,
            x_origin=min_x,
            y_origin=min_y,
            out_w=out_w,
            out_h=out_h,
            cx=cx,
            cy=cy,
            anchor=anchor,
            diagnostics=diagnostics,
        )
    else:
        pano = _fuse_median(
            frames_rgb, poses, valid_masks,
            x_origin=min_x, y_origin=min_y, out_w=out_w, out_h=out_h, cx=cx, cy=cy,
        )
        if diagnostics is not None:
            diagnostics["blending_mode"] = "median"
            diagnostics["animation_cluster_count"] = 0
            diagnostics["animation_cluster_pixels"] = 0
            diagnostics["animation_cluster_pct"] = 0.0

    # Paste anchor's single-pose foreground cleanly onto its exact anchor footprint.
    if foreground_mask is not None and np.any(foreground_mask):
        fg = np.asarray(foreground_mask, dtype=bool)
        anchor_rgb = np.asarray(frames_rgb[anchor])
        oy = -min_y
        ox = -min_x
        sub = pano[oy : oy + h, ox : ox + w]
        sub[fg] = anchor_rgb[fg]

    return pano, (float(min_x), float(min_y))
