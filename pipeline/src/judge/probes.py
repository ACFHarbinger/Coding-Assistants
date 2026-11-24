"""Hard-negative benchmark builder and shortcut probes for Stage 1 validation.

Builds a multi-group synthetic cel dataset where each ``source_group`` owns one
distinct scene + its clean and defective variants (duplicated torso, torn face,
seam step, periodic ghost, blur, stipple noise, letterbox/subtitle). Also runs
explicit shortcut probes (brightness shift, crop jitter, mirror flip, and
label-permutation null check) to expose spurious cues.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

from .features import FEATURE_NAMES, extract_frame_features, feature_vector
from .model import ConformalAbstainer, OrdinalJudge, run_grouped_cv

# Directional, shortcut-hardened cheap feature subset (excludes raw luma_mean
# exposure shortcut, scene-horizon row_seam_max, and non-monotonic raw edge/sat).
JUDGE_FEATURES: tuple[str, ...] = (
    "blur_deficit",
    "hf_stipple_ratio",
    "border_dark_frac",
    "col_seam_max",
    "ghost_autocorr_x",
    "patch_self_sim_max",
)


@dataclass(frozen=True)
class SyntheticSample:
    sample_id: str
    source_group: str
    variant: str
    score: int
    is_hard_negative: bool
    image: np.ndarray


def _make_scene(seed: int, width: int = 96, height: int = 64) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """Create a varied cel-shaded synthetic scene with a character torso box."""
    rng = np.random.default_rng(seed)
    sky = rng.integers(120, 215, size=3, dtype=np.int32)
    ground = rng.integers(55, 135, size=3, dtype=np.int32)
    arr = np.empty((height, width, 3), dtype=np.uint8)
    horizon = int(rng.integers(height // 2, height - 14))
    arr[:horizon, :] = sky.astype(np.uint8)
    arr[horizon:, :] = ground.astype(np.uint8)

    # Background props (non-periodic positions & colors per group).
    for _ in range(3):
        bw = int(rng.integers(8, 22))
        bh = int(rng.integers(10, 26))
        bx = int(rng.integers(2, width - bw - 2))
        by = int(rng.integers(4, height - bh - 4))
        color = rng.integers(45, 220, size=3, dtype=np.uint8)
        arr[by : by + bh, bx : bx + bw] = color

    # Character figure with crisp cel ink strokes (torso + face).
    fx = int(rng.integers(16, 36))
    fy = int(rng.integers(8, 16))
    skin = np.array([232, 196, 170], dtype=np.uint8)
    jacket = rng.integers(40, 150, size=3, dtype=np.uint8)
    stripe = rng.integers(180, 240, size=3, dtype=np.uint8)
    ink = np.array([26, 24, 32], dtype=np.uint8)

    # Face
    arr[fy : fy + 12, fx + 4 : fx + 16] = skin
    arr[fy + 4, fx + 7] = ink
    arr[fy + 4, fx + 13] = ink
    arr[fy + 3 : fy + 10, fx + 10] = ink
    # Torso (16x20)
    tx, ty, tw, th = fx + 2, fy + 12, 16, 20
    arr[ty : ty + th, tx : tx + tw] = jacket
    arr[ty : ty + th, tx + 6 : tx + 9] = stripe
    arr[ty + 5, tx + 3] = ink
    arr[ty + 11, tx + 3] = ink
    return arr, (tx, ty, tw, th)


def _box_blur(arr: np.ndarray, radius: int = 1) -> np.ndarray:
    padded = np.pad(arr.astype(np.float32), ((radius, radius), (radius, radius), (0, 0)), mode="edge")
    acc = np.zeros_like(arr, dtype=np.float32)
    h, w, _ = arr.shape
    count = 0
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            acc += padded[radius + dy : radius + dy + h, radius + dx : radius + dx + w]
            count += 1
    return np.clip(acc / count + 0.5, 0, 255).astype(np.uint8)


def _apply_stipple(arr: np.ndarray, amp: int = 24) -> np.ndarray:
    out = arr.astype(np.int32).copy()
    h, w, _ = out.shape
    yy, xx = np.indices((h, w))
    grid = np.where((yy + xx) % 2 == 0, amp, -amp)
    out += grid[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


def _apply_seam_step(arr: np.ndarray, delta: int = 44) -> np.ndarray:
    out = arr.astype(np.int32).copy()
    cut = arr.shape[1] // 2
    out[:, cut:] += delta
    return np.clip(out, 0, 255).astype(np.uint8)


def _apply_periodic_ghost(arr: np.ndarray, shift: int = 24, alpha: float = 0.50) -> np.ndarray:
    out = arr.astype(np.float32).copy()
    out[:, shift:] = (1.0 - alpha) * out[:, shift:] + alpha * arr[:, :-shift].astype(np.float32)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def _apply_duplicate_torso(arr: np.ndarray, torso: tuple[int, int, int, int], gap: int = 8) -> np.ndarray:
    out = arr.copy()
    tx, ty, tw, th = torso
    dx = min(arr.shape[1] - tw - 1, tx + tw + gap)
    out[ty : ty + th, dx : dx + tw] = arr[ty : ty + th, tx : tx + tw]
    return out


def _apply_letterbox(arr: np.ndarray, bars: int = 8) -> np.ndarray:
    out = arr.copy()
    out[:bars, :] = 0
    out[-bars:, :] = 0
    return out


def build_synthetic_grouped_dataset(*, n_groups: int = 12, base_seed: int = 138) -> list[SyntheticSample]:
    """Generate ``n_groups`` independent scenes with 0-4 clean & defective variants."""
    samples: list[SyntheticSample] = []
    for g in range(n_groups):
        group_id = f"synth_scene_{g:02d}"
        clean, torso = _make_scene(base_seed + g * 17)
        # Clean keeper (4) + clean mild brightness variation (4) to prevent luma shortcuts.
        bright = np.clip(clean.astype(np.int32) + (14 if g % 2 == 0 else -14), 0, 255).astype(np.uint8)
        # Mild acceptable softening / light noise (3 & 2)
        mild_soft = np.clip(0.65 * clean.astype(np.float32) + 0.35 * _box_blur(clean, 1).astype(np.float32), 0, 255).astype(np.uint8)
        mild_blur = _box_blur(clean, 1)
        mild_letterbox = _apply_letterbox(clean, bars=6)
        # Hard negatives (0 & 1): duplicated torso, seam step, periodic ghost, stipple point-cloud
        dup = _apply_duplicate_torso(clean, torso, gap=6 + (g % 5))
        seam = _apply_seam_step(clean, delta=42 + (g % 3) * 8)
        ghost = _apply_periodic_ghost(clean, shift=22 + (g % 4) * 3, alpha=0.52)
        stipple = _apply_stipple(clean, amp=22 + (g % 3) * 4)

        variants = [
            ("clean", 4, False, clean),
            ("clean_exposure", 4, False, bright),
            ("mild_soft", 3, False, mild_soft),
            ("mild_blur", 2, False, mild_blur),
            ("letterbox", 2, False, mild_letterbox),
            ("duplicated_torso", 0, True, dup),
            ("seam_step", 1, True, seam),
            ("periodic_ghost", 0, True, ghost),
            ("stipple_point_cloud", 1, True, stipple),
        ]
        for vname, score, is_hn, img in variants:
            samples.append(
                SyntheticSample(
                    sample_id=f"{group_id}:{vname}",
                    source_group=group_id,
                    variant=vname,
                    score=score,
                    is_hard_negative=is_hn,
                    image=img,
                )
            )
    return samples


def evaluate_hard_negatives(
    samples: list[SyntheticSample],
    *,
    feature_names: tuple[str, ...] = JUDGE_FEATURES,
    n_splits: int = 6,
    l2: float = 0.25,
    alpha: float = 0.15,
) -> dict[str, Any]:
    """Run grouped CV, hard-negative detection checks, and 4 shortcut probes."""
    feats = np.vstack([feature_vector(extract_frame_features(s.image), feature_names) for s in samples])
    y = np.asarray([s.score for s in samples], dtype=np.int64)
    groups = [s.source_group for s in samples]

    cv = run_grouped_cv(feats, y, groups, n_splits=n_splits, l2=l2, alpha=alpha)

    # Hard-negative metrics from OOF predictions (strictly unseen scenes).
    hn_idx = [i for i, s in enumerate(samples) if s.is_hard_negative]
    clean_idx = [i for i, s in enumerate(samples) if s.score == 4]
    hn_ranks = [cv.oof_ranks[i] for i in hn_idx]
    clean_ranks = [cv.oof_ranks[i] for i in clean_idx]
    hn_flagged = sum(
        1 for i in hn_idx if cv.oof_predictions[i]["advisory_flag"] in ("FLAG_LOW", "REVIEW_BORDERLINE", "ABSTAIN_OWNER_EYES")
    )
    clean_false_low = sum(1 for i in clean_idx if cv.oof_predictions[i]["advisory_flag"] == "FLAG_LOW")

    # Fit on first 8 groups, probe shortcuts on the held-out last 4 groups.
    unique_groups = sorted(set(groups))
    split_at = max(2, (2 * len(unique_groups)) // 3)
    train_groups = set(unique_groups[:split_at])
    train_mask = np.asarray([g in train_groups for g in groups], dtype=bool)
    test_clean = [s for s in samples if s.source_group not in train_groups and s.variant == "clean"]
    test_hn = [s for s in samples if s.source_group not in train_groups and s.is_hard_negative]

    model = OrdinalJudge(l2=l2).fit(feats[train_mask], y[train_mask])
    # Calibrate on held-out fold OOF probabilities for shortcut probe flags.
    cal = ConformalAbstainer(alpha=alpha).calibrate(
        model.predict_proba(feats[~train_mask]), y[~train_mask]
    )

    def _score_images(imgs: list[np.ndarray]) -> tuple[np.ndarray, list[str]]:
        mat = np.vstack([feature_vector(extract_frame_features(im), feature_names) for im in imgs])
        probs = model.predict_proba(mat)
        zs = model.max_abs_z(mat)
        ranks = model.predict_rank(mat)
        flags = [cal.predict_one(probs[i], max_abs_z=float(zs[i])).advisory_flag for i in range(len(imgs))]
        return ranks, flags

    base_clean_ranks, _ = _score_images([s.image for s in test_clean])
    bright_imgs = [np.clip(s.image.astype(np.int32) + 18, 0, 255).astype(np.uint8) for s in test_clean]
    dark_imgs = [np.clip(s.image.astype(np.int32) - 18, 0, 255).astype(np.uint8) for s in test_clean]
    bright_ranks, bright_flags = _score_images(bright_imgs)
    dark_ranks, dark_flags = _score_images(dark_imgs)

    # Probe 2: 4-px crop/resize jitter (simulated via roll/crop pad)
    crop_imgs = [np.pad(s.image[2:-2, 2:-2], ((2, 2), (2, 2), (0, 0)), mode="edge") for s in test_clean]
    crop_ranks, crop_flags = _score_images(crop_imgs)

    # Probe 3: horizontal mirror invariance on clean + hard negatives
    mirror_pool = test_clean + test_hn
    mirror_base, _ = _score_images([s.image for s in mirror_pool])
    mirror_flip, _ = _score_images([s.image[:, ::-1, :].copy() for s in mirror_pool])

    # Probe 4: label-permutation null check (shuffle scores across groups -> expect chance Spearman ~0)
    rng = np.random.default_rng(13800)
    perm_y = rng.permutation(y)
    perm_cv = run_grouped_cv(feats, perm_y, groups, n_splits=n_splits, l2=l2, alpha=alpha)

    probes = {
        "brightness_shift_pm18": {
            "max_abs_rank_drift": round(
                float(max(np.max(np.abs(bright_ranks - base_clean_ranks)), np.max(np.abs(dark_ranks - base_clean_ranks)))),
                4,
            ),
            "false_flag_low_count": int(
                sum(1 for f in bright_flags + dark_flags if f == "FLAG_LOW")
            ),
            "passed": float(max(np.max(np.abs(bright_ranks - base_clean_ranks)), np.max(np.abs(dark_ranks - base_clean_ranks)))) < 0.6
            and all(f != "FLAG_LOW" for f in bright_flags + dark_flags),
        },
        "border_crop_jitter_2px": {
            "max_abs_rank_drift": round(float(np.max(np.abs(crop_ranks - base_clean_ranks))), 4),
            "false_flag_low_count": int(sum(1 for f in crop_flags if f == "FLAG_LOW")),
            "passed": float(np.max(np.abs(crop_ranks - base_clean_ranks))) < 0.6
            and all(f != "FLAG_LOW" for f in crop_flags),
        },
        "horizontal_mirror_invariance": {
            "max_abs_rank_drift": round(float(np.max(np.abs(mirror_flip - mirror_base))), 4),
            "mean_abs_rank_drift": round(float(np.mean(np.abs(mirror_flip - mirror_base))), 4),
            "passed": float(np.mean(np.abs(mirror_flip - mirror_base))) < 0.35,
        },
        "label_permutation_null": {
            "permuted_spearman": round(perm_cv.spearman, 4),
            "permuted_mae": round(perm_cv.mae, 4),
            "passed": abs(perm_cv.spearman) < 0.25 and perm_cv.mae > cv.mae + 0.3,
        },
    }

    return {
        "feature_names": list(feature_names),
        "grouped_cv": cv.to_dict(),
        "hard_negatives": {
            "count": len(hn_idx),
            "flagged_or_abstained": hn_flagged,
            "recall": round(hn_flagged / max(1, len(hn_idx)), 4),
            "mean_rank_hard_neg": round(float(np.mean(hn_ranks)), 4),
            "mean_rank_clean": round(float(np.mean(clean_ranks)), 4),
            "rank_gap": round(float(np.mean(clean_ranks) - np.mean(hn_ranks)), 4),
            "clean_false_flag_low": clean_false_low,
        },
        "shortcut_probes": probes,
    }
