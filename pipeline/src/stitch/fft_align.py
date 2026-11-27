"""Clean-room Padfield (2012) masked Fourier NCC + robust direct Gauss-Newton refinement.

Implements pairwise 2D translation + frame-centered isotropic zoom registration
matching the Project Rogue Play stitch harness sampling convention:

    src = center + (frame - center) / scale + (tx, ty)
    center = ((W - 1) / 2, (H - 1) / 2)

For a pair of frames ``(i, j)``, frame ``i`` sampled at:

    x_i = cx + (x_j - cx) / rel_scale + ux
    y_i = cy + (y_j - cy) / rel_scale + uy

matches frame ``j`` at ``(x_j, y_j)``, where ``rel_scale = s_j / s_i`` and
``(ux, uy) = s_i * (t_j - t_i)``.
"""

from __future__ import annotations

import dataclasses
import math

import numpy as np


@dataclasses.dataclass(frozen=True)
class PairAlignment:
    src_index: int
    dst_index: int
    ux: float
    uy: float
    rel_scale: float
    ncc_peak: float
    psr: float
    overlap_pixels: int
    huber_loss: float
    used_zoom: bool
    valid: bool


def rgb_to_luma(rgb: np.ndarray) -> np.ndarray:
    """Convert ``(H, W, 3)`` uint8/float RGB to float64 luma matching ``image.luma_at``."""
    arr = np.asarray(rgb, dtype=np.float64)
    return (3.0 * arr[..., 0] + 4.0 * arr[..., 1] + arr[..., 2]) / 8.0


def sobel_gradients(luma: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute Sobel ``(gx, gy, mag)`` on a 2D float64 image using edge padding."""
    p = np.pad(luma, 1, mode="edge")
    gx = (
        (p[:-2, 2:] + 2.0 * p[1:-1, 2:] + p[2:, 2:])
        - (p[:-2, :-2] + 2.0 * p[1:-1, :-2] + p[2:, :-2])
    ) * 0.125
    gy = (
        (p[2:, :-2] + 2.0 * p[2:, 1:-1] + p[2:, 2:])
        - (p[:-2, :-2] + 2.0 * p[:-2, 1:-1] + p[:-2, 2:])
    ) * 0.125
    mag = np.hypot(gx, gy)
    return gx, gy, mag


def smooth_box(luma: np.ndarray, radius: int = 2) -> np.ndarray:
    """Separable box smoothing with edge padding (pure NumPy)."""
    if radius <= 0:
        return luma.copy()
    k = 2 * radius + 1
    p = np.pad(luma, ((0, 0), (radius, radius)), mode="edge")
    cs = np.cumsum(np.pad(p, ((0, 0), (1, 0)), mode="constant"), axis=1)
    horiz = (cs[:, k:] - cs[:, :-k]) / float(k)
    p2 = np.pad(horiz, ((radius, radius), (0, 0)), mode="edge")
    cs2 = np.cumsum(np.pad(p2, ((1, 0), (0, 0)), mode="constant"), axis=0)
    return (cs2[k:, :] - cs2[:-k, :]) / float(k)


def detect_block_grid(luma: np.ndarray, block: int = 8) -> bool:
    """Detect strong screen-fixed ``block x block`` quantization (e.g. heavy codec blocking)."""
    h, w = luma.shape
    if h < block * 3 or w < block * 3:
        return False
    dx = np.abs(np.diff(luma, axis=1))
    dy = np.abs(np.diff(luma, axis=0))
    all_grad = float(np.mean(dx) + np.mean(dy))
    if all_grad < 1e-4:
        return False
    bx = dx[:, (block - 1) :: block]
    by = dy[(block - 1) :: block, :]
    block_grad = float(np.mean(bx) + np.mean(by))
    return (block_grad / all_grad) > 2.5


def highpass_luma(luma: np.ndarray) -> np.ndarray:
    """Zero-mean local high-pass luma via 5x5 box subtraction (pure NumPy)."""
    return luma - smooth_box(luma, radius=2)


def _dilate_mask(mask: np.ndarray, radius: int) -> np.ndarray:
    if radius <= 0 or not np.any(mask):
        return mask.copy()
    p = np.pad(mask.astype(bool), radius, mode="constant", constant_values=False)
    h, w = mask.shape
    out = np.zeros((h, w), dtype=bool)
    for dy in range(2 * radius + 1):
        for dx in range(2 * radius + 1):
            out |= p[dy : dy + h, dx : dx + w]
    return out


def detect_letterbox_mask(luma: np.ndarray) -> np.ndarray:
    """Return boolean mask (True = valid content, False = black letterbox/pillarbox border)."""
    h, w = luma.shape
    valid = np.ones((h, w), dtype=bool)
    row_max = luma.max(axis=1)
    row_std = luma.std(axis=1)
    dark_rows = (row_max < 6.0) & (row_std < 2.0)

    top = 0
    while top < h // 3 and dark_rows[top]:
        top += 1
    bot = h - 1
    while bot >= h - h // 3 and dark_rows[bot]:
        bot -= 1
    if top > 0:
        valid[:top, :] = False
    if bot < h - 1:
        valid[bot + 1 :, :] = False

    col_max = luma.max(axis=0)
    col_std = luma.std(axis=0)
    dark_cols = (col_max < 6.0) & (col_std < 2.0)
    left = 0
    while left < w // 3 and dark_cols[left]:
        left += 1
    right = w - 1
    while right >= w - w // 3 and dark_cols[right]:
        right -= 1
    if left > 0:
        valid[:, :left] = False
    if right < w - 1:
        valid[:, right + 1 :] = False
    return valid


def build_auto_masks(
    lumas: list[np.ndarray],
    *,
    foreground_masks: list[np.ndarray] | None = None,
) -> tuple[list[np.ndarray], np.ndarray]:
    """Build per-frame background validity masks and an unsupervised screen-fixed mask.

    Purely pixel-driven (no ground-truth peeking):
    - Excludes solid black letterbox / pillarbox bars per frame.
    - Detects localized screen-fixed foreground/OSD structures that carry strong
      vertical/2D edges while staying temporally invariant across frames when
      the rest of the scene is moving.
    - Incorporates any caller-supplied ``foreground_masks`` (True = foreground).
    """
    n = len(lumas)
    h, w = lumas[0].shape
    border_masks = [detect_letterbox_mask(img) for img in lumas]

    static_fg = np.zeros((h, w), dtype=bool)
    if n >= 3:
        stack = np.stack(lumas, axis=0)
        border_all = np.all(np.stack(border_masks, axis=0), axis=0)
        ptp = np.ptp(stack, axis=0)
        med = np.median(stack, axis=0)
        gx, _, _ = sobel_gradients(med)
        moving_edges = border_all & (ptp > 6.0)
        # Strict screen-fixed textured vertical edges (ptp < 1.5 across the whole clip
        # ensures slowly panning background edges like flat_pan's pole are never flagged).
        static_x_edges = border_all & (ptp < 1.5) & (np.abs(gx) > 6.0)
        if np.count_nonzero(moving_edges) >= max(24, int(0.01 * h * w)):
            # Keep only dense clusters of static vertical edges (rejects isolated coincidental
            # pixels on panning rectangles or 8x8 block boundaries).
            density = smooth_box(static_x_edges.astype(np.float64), radius=4) * 81.0
            core = density >= 12.0
            if np.count_nonzero(core) >= 24:
                # Dilate the dense core to cover the figure body and any adjacent animated limbs,
                # while keeping the mask localized (<45% of frame).
                grown = _dilate_mask(core, 5)
                if np.count_nonzero(grown) <= int(0.45 * h * w):
                    static_fg = grown

    masks: list[np.ndarray] = []
    for idx in range(n):
        m = border_masks[idx] & (~static_fg)
        if foreground_masks is not None and idx < len(foreground_masks) and foreground_masks[idx] is not None:
            m = m & (~np.asarray(foreground_masks[idx], dtype=bool))
        # Safety floor: never mask away the entire frame.
        if np.count_nonzero(m) < max(32, int(0.15 * h * w)):
            m = border_masks[idx].copy()
        masks.append(m)
    return masks, static_fg


def bilinear_sample(image: np.ndarray, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Bilinear sample a 2D or 3D image at floating-point grids ``(x, y)``.

    Returns ``(sampled, in_bounds)`` where ``in_bounds`` is True strictly inside
    ``[0, W-1] x [0, H-1]``.
    """
    h, w = image.shape[:2]
    in_bounds = (x >= 0.0) & (x <= (w - 1.0)) & (y >= 0.0) & (y <= (h - 1.0))
    xc = np.clip(x, 0.0, w - 1.0)
    yc = np.clip(y, 0.0, h - 1.0)
    x0 = np.floor(xc).astype(np.int64)
    y0 = np.floor(yc).astype(np.int64)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    fx = xc - x0
    fy = yc - y0
    if image.ndim == 3:
        fx = fx[..., None]
        fy = fy[..., None]
    c00 = image[y0, x0]
    c10 = image[y0, x1]
    c01 = image[y1, x0]
    c11 = image[y1, x1]
    top = c00 * (1.0 - fx) + c10 * fx
    bot = c01 * (1.0 - fx) + c11 * fx
    return top * (1.0 - fy) + bot * fy, in_bounds


def warp_frame_centered(
    image: np.ndarray,
    ux: float,
    uy: float,
    rel_scale: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Warp ``image`` using ``src = C + (dst - C) / rel_scale + (ux, uy)``."""
    h, w = image.shape[:2]
    cx = (w - 1.0) * 0.5
    cy = (h - 1.0) * 0.5
    yy, xx = np.meshgrid(np.arange(h, dtype=np.float64), np.arange(w, dtype=np.float64), indexing="ij")
    inv_s = 1.0 / rel_scale
    src_x = cx + (xx - cx) * inv_s + ux
    src_y = cy + (yy - cy) * inv_s + uy
    return bilinear_sample(image, src_x, src_y)


def _next_pow2(n: int) -> int:
    p = 1
    while p < n:
        p <<= 1
    return p


def masked_ncc_fft(
    src: np.ndarray,
    dst: np.ndarray,
    mask_src: np.ndarray,
    mask_dst: np.ndarray,
    *,
    max_shift_x: int,
    max_shift_y: int,
    min_overlap_ratio: float = 0.25,
) -> tuple[float, float, float, float, int]:
    """Padfield (2012) masked normalized cross-correlation in the Fourier domain.

    Finds ``(ux, uy)`` maximizing masked NCC between ``src(x + ux, y + uy)`` and
    ``dst(x, y)``. Returns ``(ux, uy, peak_ncc, psr, overlap_pixels)``.
    """
    h, w = src.shape
    fh = _next_pow2(2 * h - 1)
    fw = _next_pow2(2 * w - 1)

    m1 = mask_src.astype(np.float64)
    m2 = mask_dst.astype(np.float64)
    f1 = src * m1
    f2 = dst * m2

    def _xcorr(a: np.ndarray, b: np.ndarray) -> np.ndarray:
        return np.fft.irfft2(np.fft.rfft2(a, s=(fh, fw)) * np.conj(np.fft.rfft2(b, s=(fh, fw))), s=(fh, fw))

    # For linear shift u = (ux, uy) where src(x + ux, y + uy) aligns with dst(x, y):
    # corr[uy, ux] = sum_{x, y} src[y + uy, x + ux] * dst[y, x]
    # which equals irfft2(rfft2(src) * conj(rfft2(dst))) evaluated at index (uy mod fh, ux mod fw)!
    n_ov = _xcorr(m1, m2)
    s1 = _xcorr(f1, m2)
    s2 = _xcorr(m1, f2)
    s11 = _xcorr(f1 * f1, m2)
    s22 = _xcorr(m1, f2 * f2)
    s12 = _xcorr(f1, f2)

    # Extract window [-max_shift_y .. +max_shift_y] x [-max_shift_x .. +max_shift_x].
    sy = np.arange(-max_shift_y, max_shift_y + 1)
    sx = np.arange(-max_shift_x, max_shift_x + 1)
    iy = sy % fh
    ix = sx % fw

    n_win = n_ov[np.ix_(iy, ix)]
    s1_win = s1[np.ix_(iy, ix)]
    s2_win = s2[np.ix_(iy, ix)]
    s11_win = s11[np.ix_(iy, ix)]
    s22_win = s22[np.ix_(iy, ix)]
    s12_win = s12[np.ix_(iy, ix)]

    min_px = max(32.0, min_overlap_ratio * float(h * w))
    safe_n = np.maximum(n_win, 1.0)
    num = s12_win - (s1_win * s2_win) / safe_n
    var1 = np.maximum(s11_win - (s1_win * s1_win) / safe_n, 0.0)
    var2 = np.maximum(s22_win - (s2_win * s2_win) / safe_n, 0.0)
    den = np.sqrt(var1 * var2)

    valid = (n_win >= min_px) & (var1 > 1e-3 * safe_n) & (var2 > 1e-3 * safe_n) & (den > 1e-9)
    ncc = np.full_like(num, -2.0)
    ncc[valid] = np.clip(num[valid] / den[valid], -1.0, 1.0)

    if not np.any(valid):
        return 0.0, 0.0, -1.0, 0.0, 0

    best_flat = int(np.argmax(ncc))
    by, bx = divmod(best_flat, ncc.shape[1])
    peak = float(ncc[by, bx])
    overlap = int(round(float(n_win[by, bx])))

    # Sub-pixel 3x3 separable quadratic peak interpolation.
    sub_x = 0.0
    sub_y = 0.0
    if 0 < bx < ncc.shape[1] - 1 and valid[by, bx - 1] and valid[by, bx + 1]:
        denom_x = ncc[by, bx - 1] - 2.0 * ncc[by, bx] + ncc[by, bx + 1]
        if denom_x < -1e-9:
            sub_x = float(np.clip(0.5 * (ncc[by, bx - 1] - ncc[by, bx + 1]) / denom_x, -0.5, 0.5))
    if 0 < by < ncc.shape[0] - 1 and valid[by - 1, bx] and valid[by + 1, bx]:
        denom_y = ncc[by - 1, bx] - 2.0 * ncc[by, bx] + ncc[by + 1, bx]
        if denom_y < -1e-9:
            sub_y = float(np.clip(0.5 * (ncc[by - 1, bx] - ncc[by + 1, bx]) / denom_y, -0.5, 0.5))

    # Peak-to-sidelobe ratio (PSR) excluding a 5x5 core around the peak.
    sidelobe = valid.copy()
    sidelobe[max(0, by - 2) : min(ncc.shape[0], by + 3), max(0, bx - 2) : min(ncc.shape[1], bx + 3)] = False
    if np.count_nonzero(sidelobe) >= 8:
        side_vals = ncc[sidelobe]
        std = float(np.std(side_vals))
        psr = (peak - float(np.mean(side_vals))) / max(std, 1e-4)
    else:
        psr = 10.0 if peak > 0.5 else 0.0

    ux = float(sx[bx]) + sub_x
    uy = float(sy[by]) + sub_y
    return ux, uy, peak, float(psr), overlap


def _huber_loss_and_weights(resid: np.ndarray, delta: float) -> tuple[float, np.ndarray]:
    abs_r = np.abs(resid)
    quad = abs_r <= delta
    loss = np.where(quad, 0.5 * resid * resid, delta * (abs_r - 0.5 * delta))
    weights = np.where(quad, 1.0, delta / np.maximum(abs_r, 1e-9))
    return float(np.mean(loss)), weights


def _refine_gauss_newton(
    src_luma: np.ndarray,
    dst_luma: np.ndarray,
    src_mask: np.ndarray,
    dst_mask: np.ndarray,
    init_ux: float,
    init_uy: float,
    init_scale: float,
    *,
    allow_scale: bool,
    allow_translation: bool = True,
    max_iters: int = 18,
    huber_delta: float = 8.0,
) -> tuple[float, float, float, float, int]:
    """Direct IRLS Gauss-Newton sub-pixel refinement on luma."""
    h, w = src_luma.shape
    cx = (w - 1.0) * 0.5
    cy = (h - 1.0) * 0.5
    gx_src, gy_src, _ = sobel_gradients(src_luma)
    yy, xx = np.meshgrid(np.arange(h, dtype=np.float64), np.arange(w, dtype=np.float64), indexing="ij")
    dx_c = xx - cx
    dy_c = yy - cy
    src_mask_f = src_mask.astype(np.float64)

    ux = float(init_ux) if allow_translation else 0.0
    uy = float(init_uy) if allow_translation else 0.0
    log_s = math.log(max(init_scale, 0.25))
    best_loss = float("inf")
    best_params = (ux, uy, math.exp(log_s))
    best_overlap = 0

    for _ in range(max_iters):
        scale = math.exp(log_s)
        inv_s = 1.0 / scale
        sx = cx + dx_c * inv_s + ux
        sy = cy + dy_c * inv_s + uy
        warped, in_b = bilinear_sample(src_luma, sx, sy)
        m_warped, _ = bilinear_sample(src_mask_f, sx, sy)
        valid = in_b & dst_mask & (m_warped > 0.75)
        n_val = int(np.count_nonzero(valid))
        if n_val < 32:
            break

        resid = warped[valid] - dst_luma[valid]
        loss, weights = _huber_loss_and_weights(resid, huber_delta)
        if loss < best_loss:
            best_loss = loss
            best_params = (ux, uy, scale)
            best_overlap = n_val

        gx_w, _ = bilinear_sample(gx_src, sx, sy)
        gy_w, _ = bilinear_sample(gy_src, sx, sy)
        jx = gx_w[valid]
        jy = gy_w[valid]

        cols: list[np.ndarray] = []
        if allow_translation:
            cols.extend([jx, jy])
        if allow_scale:
            # d(sx)/d(log_s) = -(x - cx) / scale, d(sy)/d(log_s) = -(y - cy) / scale
            js = -(jx * dx_c[valid] + jy * dy_c[valid]) * inv_s
            cols.append(js)
        if not cols:
            break
        J = np.stack(cols, axis=1)

        Jw = J * weights[:, None]
        H = Jw.T @ J
        g = Jw.T @ resid

        # Damped normal equations (Levenberg-Marquardt style) with condition guard.
        diag_scale = np.maximum(np.diag(H), 1.0)
        H_reg = H + 1e-3 * np.diag(diag_scale)
        try:
            step = -np.linalg.solve(H_reg, g)
        except np.linalg.LinAlgError:
            break

        idx_s = 2 if allow_translation else 0
        step_ux = float(np.clip(step[0], -2.0, 2.0)) if allow_translation else 0.0
        step_uy = float(np.clip(step[1], -2.0, 2.0)) if allow_translation else 0.0
        step_ls = float(np.clip(step[idx_s], -0.05, 0.05)) if allow_scale else 0.0

        # Simple backtracking line search on Huber loss.
        accepted = False
        for alpha in (1.0, 0.5, 0.25):
            cand_ux = ux + alpha * step_ux
            cand_uy = uy + alpha * step_uy
            cand_ls = float(np.clip(log_s + alpha * step_ls, -0.45, 0.45))
            cand_inv_s = 1.0 / math.exp(cand_ls)
            csx = cx + dx_c * cand_inv_s + cand_ux
            csy = cy + dy_c * cand_inv_s + cand_uy
            cw, cin = bilinear_sample(src_luma, csx, csy)
            cmw, _ = bilinear_sample(src_mask_f, csx, csy)
            cval = cin & dst_mask & (cmw > 0.75)
            if int(np.count_nonzero(cval)) < 32:
                continue
            closs, _ = _huber_loss_and_weights(cw[cval] - dst_luma[cval], huber_delta)
            if closs <= loss + 1e-6:
                ux, uy, log_s = cand_ux, cand_uy, cand_ls
                if closs < best_loss:
                    best_loss = closs
                    best_params = (ux, uy, math.exp(log_s))
                    best_overlap = int(np.count_nonzero(cval))
                accepted = True
                break

        if not accepted or (abs(step_ux) < 1e-4 and abs(step_uy) < 1e-4 and abs(step_ls) < 1e-5):
            break

    return best_params[0], best_params[1], best_params[2], best_loss, best_overlap


def align_pair(
    src_luma: np.ndarray,
    dst_luma: np.ndarray,
    src_mask: np.ndarray,
    dst_mask: np.ndarray,
    *,
    src_index: int = 0,
    dst_index: int = 1,
    max_shift_px: int | None = None,
    scale_candidates: tuple[float, ...] = (0.92, 0.96, 1.0, 1.04, 1.08, 1.12, 1.16),
) -> PairAlignment:
    """Align frame ``src`` to frame ``dst`` using Padfield masked FFT + direct Gauss-Newton."""
    h, w = src_luma.shape
    span = max(1, abs(dst_index - src_index))
    if max_shift_px is None:
        rel_x = int(w * min(0.33, 0.15 * span))
        rel_y = int(h * min(0.33, 0.15 * span))
        max_shift_x = min(w // 3, max(12, 4 * span + 8, rel_x))
        max_shift_y = min(h // 3, max(10, 4 * span + 6, rel_y))
    else:
        max_shift_x = min(w // 2, max_shift_px)
        max_shift_y = min(h // 2, max_shift_px)

    blocky = detect_block_grid(src_luma) or detect_block_grid(dst_luma)
    real_res = min(h, w) >= 160
    if blocky:
        # Two-pass de-blocking filter (radius=4 + radius=2) strongly attenuates
        # period-8 block boundaries while preserving underlying object edges.
        src_feat = smooth_box(smooth_box(src_luma, radius=4), radius=2)
        dst_feat = smooth_box(smooth_box(dst_luma, radius=4), radius=2)
        src_gn = src_feat
        dst_gn = dst_feat
        gn_huber_delta = 8.0
    elif real_res:
        # Real video frames carry screen-space vignette / bloom / lighting gradients
        # that move with the camera; zero-mean high-pass luma cancels illumination
        # drift during Gauss-Newton refinement while preserving sub-pixel ink edges.
        src_feat = highpass_luma(src_luma)
        dst_feat = highpass_luma(dst_luma)
        src_gn = src_feat
        dst_gn = dst_feat
        gn_huber_delta = 4.0
    else:
        src_feat = highpass_luma(src_luma)
        dst_feat = highpass_luma(dst_luma)
        src_gn = src_luma
        dst_gn = dst_luma
        gn_huber_delta = 8.0
    src_mask_f = src_mask.astype(np.float64)

    # Stage 1: Translation-only masked Padfield NCC at scale=1.0.
    t_ux, t_uy, t_peak, t_psr, t_ov = masked_ncc_fft(
        src_feat,
        dst_feat,
        src_mask,
        dst_mask,
        max_shift_x=max_shift_x,
        max_shift_y=max_shift_y,
    )
    best_coarse = (t_ux, t_uy, 1.0, t_peak, t_psr, t_ov)

    # Multi-scale masked Padfield probe for isotropic zoom. On real-resolution
    # frames where scale=1.0 already produces a sharp, unambiguous translation
    # peak, skip the 6 redundant full-frame zoom FFT probes (Stage 2 zoom GN
    # still checks local isotropic scale around 1.0).
    skip_zoom_probes = real_res and t_peak >= 0.68 and t_psr >= 45.0
    if not skip_zoom_probes:
        for cand_s in scale_candidates:
            if abs(cand_s - 1.0) < 1e-6:
                continue
            warped_hp, in_b = warp_frame_centered(src_feat, 0.0, 0.0, cand_s)
            warped_m, _ = warp_frame_centered(src_mask_f, 0.0, 0.0, cand_s)
            wmask = in_b & (warped_m > 0.75)
            if np.count_nonzero(wmask) < max(32, int(0.2 * h * w)):
                continue
            ux, uy, peak, psr, ov = masked_ncc_fft(
                warped_hp,
                dst_feat,
                wmask,
                dst_mask,
                max_shift_x=max_shift_x,
                max_shift_y=max_shift_y,
            )
            # Convert shift measured on pre-scaled image back to src coordinates:
            # src_x = cx + (x + ux - cx) / cand_s = cx + (x - cx) / cand_s + ux / cand_s.
            if peak > best_coarse[3] + 0.03:
                best_coarse = (ux / cand_s, uy / cand_s, cand_s, peak, psr, ov)

    # Stage 2: Sub-pixel IRLS Gauss-Newton (translation-only vs translation+zoom).
    gn_tx, gn_ty, _, trans_loss, trans_ov = _refine_gauss_newton(
        src_gn,
        dst_gn,
        src_mask,
        dst_mask,
        t_ux,
        t_uy,
        1.0,
        allow_scale=False,
        huber_delta=gn_huber_delta,
    )
    # Trust-region guard: if Stage 1 produced a strong, sharp FFT peak on real
    # video, do not allow GN to drift far away due to large foreground motion.
    if real_res and t_peak >= 0.45 and t_psr >= 25.0:
        if math.hypot(gn_tx - t_ux, gn_ty - t_uy) > 6.0:
            gn_tx, gn_ty = t_ux, t_uy
    gn_zx, gn_zy, gn_zs, zoom_loss, zoom_ov = _refine_gauss_newton(
        src_gn,
        dst_gn,
        src_mask,
        dst_mask,
        best_coarse[0],
        best_coarse[1],
        best_coarse[2],
        allow_scale=True,
        huber_delta=gn_huber_delta,
    )

    # Model-selection guard (BIC-like): accept non-unit zoom only if it meaningfully
    # beats pure translation on Huber loss (prevents scale drift on rank-deficient flat pans).
    use_zoom = (
        abs(gn_zs - 1.0) >= 0.004
        and zoom_ov >= 32
        and zoom_loss < trans_loss * 0.85
        and (trans_loss - zoom_loss) > 0.05
    )

    if use_zoom:
        # Parsimony (BIC-style) check for pure centered zoom: only pay for 2 extra
        # translation degrees of freedom if they reduce Huber loss by >5% over pure zoom.
        _, _, pz_s, pz_loss, pz_ov = _refine_gauss_newton(
            src_gn,
            dst_gn,
            src_mask,
            dst_mask,
            0.0,
            0.0,
            gn_zs,
            allow_scale=True,
            allow_translation=False,
            huber_delta=gn_huber_delta,
        )
        if pz_ov >= 32 and pz_loss <= zoom_loss * 1.05 + 0.05:
            gn_zx, gn_zy, gn_zs, zoom_loss, zoom_ov = 0.0, 0.0, pz_s, pz_loss, pz_ov
        ux, uy, rel_s, loss, ov = gn_zx, gn_zy, gn_zs, zoom_loss, zoom_ov
    else:
        ux, uy, rel_s, loss, ov = gn_tx, gn_ty, 1.0, trans_loss, trans_ov

    peak = best_coarse[3] if use_zoom else t_peak
    psr = best_coarse[4] if use_zoom else t_psr
    valid = ov >= max(32, int(0.15 * h * w)) and peak > 0.15 and math.isfinite(loss)

    return PairAlignment(
        src_index=src_index,
        dst_index=dst_index,
        ux=float(ux),
        uy=float(uy),
        rel_scale=float(rel_s),
        ncc_peak=float(peak),
        psr=float(psr),
        overlap_pixels=int(ov),
        huber_loss=float(loss),
        used_zoom=bool(use_zoom),
        valid=bool(valid),
    )
