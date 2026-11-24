"""Cheap CPU visual/clip features + offline-only frozen DINOv2 hook.

Pure NumPy + Pillow (optional system ``ffmpeg`` for decoding ``.ogv``/``.mp4``).
Zero network access and zero automatic model downloads.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image

FEATURE_NAMES: tuple[str, ...] = (
    "luma_mean",
    "luma_std",
    "edge_density",
    "laplacian_edge_energy",
    "blur_deficit",
    "hf_stipple_ratio",
    "border_dark_frac",
    "col_seam_max",
    "row_seam_max",
    "ghost_autocorr_x",
    "ghost_autocorr_y",
    "patch_self_sim_max",
    "color_sat_mean",
    "motion_mad_mean",
    "loop_seam_mad",
)


def _to_rgb_array(image: Image.Image | np.ndarray) -> np.ndarray:
    if isinstance(image, np.ndarray):
        arr = image
    else:
        arr = np.asarray(image.convert("RGB"), dtype=np.float32)
    if arr.ndim == 2:
        arr = np.stack([arr, arr, arr], axis=-1)
    if arr.shape[-1] == 4:
        arr = arr[..., :3]
    return arr.astype(np.float32, copy=False)


def _rgb_to_luma(rgb: np.ndarray) -> np.ndarray:
    return (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]).astype(np.float32)


def _edge_autocorr(profile: np.ndarray, min_lag: int, max_lag: int) -> float:
    n = int(profile.shape[0])
    if n < min_lag + 8:
        return 0.0
    hi = min(max_lag, n - 8)
    best = 0.0
    for lag in range(min_lag, hi + 1):
        a = profile[:-lag]
        b = profile[lag:]
        a0 = a - a.mean()
        b0 = b - b.mean()
        denom = float(np.sqrt(np.dot(a0, a0) * np.dot(b0, b0)))
        if denom < 1e-6:
            continue
        corr = float(np.dot(a0, b0) / denom)
        if corr > best:
            best = corr
    return best


def _seam_step_axis(luma: np.ndarray, reach: int = 8) -> float:
    """Strongest full-span one-sided step along columns (transposed for rows)."""
    h, w = luma.shape
    if w < reach * 2 + 2:
        return 0.0
    left_near = luma[:, reach - 1 : w - reach - 1]
    right_near = luma[:, reach : w - reach]
    left_far = luma[:, 0 : w - 2 * reach]
    right_far = luma[:, 2 * reach - 1 : w - 1]
    step = np.abs(right_near - left_near)
    stable = (np.abs(left_far - left_near) <= 12.0) & (np.abs(right_far - right_near) <= 12.0)
    strong = stable & (step >= 12.0)
    support = strong.mean(axis=0)
    valid = support >= 0.45
    if not np.any(valid):
        return 0.0
    # Mean step magnitude on columns passing support threshold.
    means = np.where(strong, step, 0.0).sum(axis=0) / np.maximum(strong.sum(axis=0), 1)
    return float(np.max(means[valid]))


def _patch_self_similarity(rgb: np.ndarray, luma: np.ndarray, grid: int = 4) -> float:
    """Box-free max off-origin RGB NCC via 2D FFT (1-px search stride).

    Selects the highest-2D-gradient anchor tiles (rejecting flat fills and 1D
    horizon lines) and searches every pixel offset outside the self-exclusion
    box so duplicated torsos/limbs at arbitrary gaps are caught cleanly.
    """
    h, w = luma.shape
    th = max(12, min(16, h // grid))
    tw = max(12, min(16, w // grid))
    if h < th + 4 or w < tw + 4:
        return 0.0

    # Find top-6 non-overlapping 2D-textured anchor tiles.
    candidates: list[tuple[float, int, int]] = []
    for gy in range(0, h - th + 1, 4):
        for gx in range(0, w - tw + 1, 4):
            ltile = luma[gy : gy + th, gx : gx + tw]
            gx_m = float(np.abs(np.diff(ltile, axis=1)).mean())
            gy_m = float(np.abs(np.diff(ltile, axis=0)).mean())
            if gx_m < 2.5 or gy_m < 2.5:
                continue
            candidates.append((min(gx_m, gy_m), gy, gx))
    if not candidates:
        return 0.0
    candidates.sort(reverse=True)
    anchors: list[tuple[int, int]] = []
    for _, gy, gx in candidates:
        if all(abs(gy - ay) >= th // 2 or abs(gx - ax) >= tw // 2 for ay, ax in anchors):
            anchors.append((gy, gx))
        if len(anchors) >= 6:
            break

    # Precompute integral sums for local RGB mean/variance over (th, tw) windows.
    n_pix = float(th * tw * 3)
    rgb64 = rgb.astype(np.float64)
    img_sum = rgb64.sum(axis=2)  # sum over RGB at each pixel
    img_sq = (rgb64 * rgb64).sum(axis=2)

    def _window_sum(arr2d: np.ndarray) -> np.ndarray:
        cs = np.pad(arr2d, ((1, 0), (1, 0)), mode="constant").cumsum(axis=0).cumsum(axis=1)
        return cs[th:, tw:] - cs[:-th, tw:] - cs[th:, :-tw] + cs[:-th, :-tw]

    win_sum = _window_sum(img_sum)
    win_sq = _window_sum(img_sq)
    win_var = np.maximum(win_sq - (win_sum * win_sum) / n_pix, 0.0)
    win_norm = np.sqrt(win_var)
    min_norm = float(np.sqrt(n_pix)) * 8.0

    # FFT cross-correlation summed over RGB channels.
    fh = int(1 << (h - 1).bit_length())
    fw = int(1 << (w - 1).bit_length())
    img_f = np.fft.rfft2(rgb64, s=(fh, fw), axes=(0, 1))  # (fh, fw//2+1, 3)

    best = 0.0
    out_h = h - th + 1
    out_w = w - tw + 1
    yy, xx = np.indices((out_h, out_w))
    for ay, ax in anchors:
        patch = rgb64[ay : ay + th, ax : ax + tw, :]
        p0 = patch - float(patch.mean())
        p_norm = float(np.linalg.norm(p0))
        if p_norm < min_norm:
            continue
        # Correlate p0 with rgb64 by flipping spatial axes of p0.
        ker_f = np.fft.rfft2(p0[::-1, ::-1, :], s=(fh, fw), axes=(0, 1))
        conv = np.fft.irfft2((img_f * ker_f).sum(axis=2), s=(fh, fw))
        # Valid cross-correlation starts at (th - 1, tw - 1).
        corr = conv[th - 1 : th - 1 + out_h, tw - 1 : tw - 1 + out_w]
        valid = ((np.abs(yy - ay) >= th) | (np.abs(xx - ax) >= tw)) & (win_norm >= min_norm)
        if not np.any(valid):
            continue
        ncc = np.where(valid, corr / (p_norm * np.maximum(win_norm, 1e-9)), 0.0)
        peak = float(np.max(ncc))
        if peak > best:
            best = peak
    return min(1.0, max(0.0, best))


def extract_frame_features(image: Image.Image | np.ndarray) -> dict[str, float]:
    """Compute cheap structural and artefact features for one RGB frame."""
    rgb = _to_rgb_array(image)
    luma = _rgb_to_luma(rgb)
    h, w = luma.shape

    gx = np.abs(np.diff(luma, axis=1))
    gy = np.abs(np.diff(luma, axis=0))
    edge_density = float(0.5 * (gx.mean() + gy.mean())) if gx.size and gy.size else 0.0

    # Edge-gated Laplacian sharpness (avoids penalizing clean flat anime skies).
    if h >= 3 and w >= 3:
        center = luma[1:-1, 1:-1]
        lap = np.abs(
            -4.0 * center
            + luma[:-2, 1:-1]
            + luma[2:, 1:-1]
            + luma[1:-1, :-2]
            + luma[1:-1, 2:]
        )
        grad_mag = np.hypot(luma[1:-1, 2:] - luma[1:-1, :-2], luma[2:, 1:-1] - luma[:-2, 1:-1])
        edge_mask = grad_mag >= 12.0
        lap_edge = float(lap[edge_mask].mean()) if np.any(edge_mask) else 0.0

        # 2-axis local extrema stipple/point-cloud energy (delta >= 6 grey levels).
        dx_pos = (center - luma[1:-1, :-2] >= 6.0) & (center - luma[1:-1, 2:] >= 6.0)
        dx_neg = (luma[1:-1, :-2] - center >= 6.0) & (luma[1:-1, 2:] - center >= 6.0)
        dy_pos = (center - luma[:-2, 1:-1] >= 6.0) & (center - luma[2:, 1:-1] >= 6.0)
        dy_neg = (luma[:-2, 1:-1] - center >= 6.0) & (luma[2:, 1:-1] - center >= 6.0)
        hf_stipple = float(((dx_pos | dx_neg) & (dy_pos | dy_neg)).mean())
    else:
        lap_edge = 0.0
        hf_stipple = 0.0

    # Black letterbox / pillarbox border fraction.
    row_dark = (luma.mean(axis=1) < 12.0).mean()
    col_dark = (luma.mean(axis=0) < 12.0).mean()
    border_dark = float(max(row_dark, col_dark))

    col_seam = _seam_step_axis(luma, reach=min(8, max(2, w // 10)))
    row_seam = _seam_step_axis(luma.T, reach=min(8, max(2, h // 10)))

    col_profile = gx.mean(axis=0) if gx.size else np.zeros(1, dtype=np.float32)
    row_profile = gy.mean(axis=1) if gy.size else np.zeros(1, dtype=np.float32)
    min_lag_x = max(8, w // 6)
    max_lag_x = max(min_lag_x + 4, w // 2)
    min_lag_y = max(8, h // 6)
    max_lag_y = max(min_lag_y + 4, h // 2)
    ghost_x = _edge_autocorr(col_profile, min_lag_x, max_lag_x)
    ghost_y = _edge_autocorr(row_profile, min_lag_y, max_lag_y)

    self_sim = _patch_self_similarity(rgb, luma, grid=4)

    cmax = rgb.max(axis=-1)
    cmin = rgb.min(axis=-1)
    sat = np.where(cmax > 1.0, (cmax - cmin) / np.maximum(cmax, 1.0), 0.0)

    return {
        "luma_mean": float(luma.mean()),
        "luma_std": float(luma.std()),
        "edge_density": edge_density,
        "laplacian_edge_energy": lap_edge,
        "blur_deficit": float(max(0.0, 55.0 - lap_edge) / 55.0),
        "hf_stipple_ratio": hf_stipple,
        "border_dark_frac": border_dark,
        "col_seam_max": col_seam,
        "row_seam_max": row_seam,
        "ghost_autocorr_x": ghost_x,
        "ghost_autocorr_y": ghost_y,
        "patch_self_sim_max": self_sim,
        "color_sat_mean": float(sat.mean()),
        "motion_mad_mean": 0.0,
        "loop_seam_mad": 0.0,
    }


def extract_sequence_features(frames: Sequence[Image.Image | np.ndarray]) -> dict[str, float]:
    """Aggregate spatial features over frames plus temporal motion & loop-seam MAD."""
    if not frames:
        raise ValueError("frames must be non-empty")
    arrays = [_to_rgb_array(f) for f in frames]
    per_frame = [extract_frame_features(arr) for arr in arrays]
    out: dict[str, float] = {}
    for key in FEATURE_NAMES:
        if key in ("motion_mad_mean", "loop_seam_mad"):
            continue
        vals = [row[key] for row in per_frame]
        if key in ("col_seam_max", "row_seam_max", "ghost_autocorr_x", "ghost_autocorr_y", "patch_self_sim_max"):
            out[key] = float(max(vals))
        else:
            out[key] = float(sum(vals) / len(vals))
    if len(arrays) >= 2:
        step_mads = [
            float(np.abs(arrays[i + 1] - arrays[i]).mean()) for i in range(len(arrays) - 1)
        ]
        out["motion_mad_mean"] = float(sum(step_mads) / len(step_mads))
        out["loop_seam_mad"] = float(np.abs(arrays[-1] - arrays[0]).mean())
    else:
        out["motion_mad_mean"] = 0.0
        out["loop_seam_mad"] = 0.0
    return out


def feature_vector(feature_map: dict[str, float], names: Sequence[str] = FEATURE_NAMES) -> np.ndarray:
    return np.asarray([float(feature_map[name]) for name in names], dtype=np.float64)


def decode_video_frames(path: Path, *, max_frames: int = 12, fps: float = 4.0) -> list[Image.Image]:
    """Sample RGB frames from a local clip using system ``ffmpeg`` (CPU-only)."""
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None or not path.is_file():
        return []
    with tempfile.TemporaryDirectory(prefix="rp_judge_") as tmp:
        out_pattern = str(Path(tmp) / "f_%04d.png")
        cmd = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(path),
            "-vf",
            f"fps={fps}",
            "-frames:v",
            str(max_frames),
            out_pattern,
        ]
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if proc.returncode != 0:
            return []
        images: list[Image.Image] = []
        for frame_path in sorted(Path(tmp).glob("f_*.png")):
            with Image.open(frame_path) as im:
                images.append(im.convert("RGB"))
        return images


def extract_dinov2_features(
    frames: Sequence[Image.Image | np.ndarray],
    *,
    local_weights_dir: Path | None = None,
) -> tuple[np.ndarray | None, str]:
    """Offline-only frozen DINOv2 hook.

    Never downloads weights. Returns ``(None, status_note)`` whenever ``torch`` or
    a verified local weights directory is unavailable.
    """
    if local_weights_dir is None or not local_weights_dir.exists():
        return None, "dinov2_skipped: no local_weights_dir supplied (offline/no-download policy)"
    try:
        import torch  # type: ignore[import-not-found]
    except ImportError:
        return None, "dinov2_skipped: torch not installed in this Python environment"
    # Reserved for local-cache execution once owner approves DINOv2 weights path.
    _ = (frames, torch)
    return None, f"dinov2_skipped: local loader awaits owner-approved weight format in {local_weights_dir}"
