"""Stitcher v0 pipeline runner and ``harness/`` benchmark integration (#143)."""

from __future__ import annotations

import dataclasses
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image as PilImage

from .composite import composite_anchor_view, composite_full_panorama
from .fft_align import PairAlignment, align_pair, build_auto_masks, rgb_to_luma
from .pose_graph import PoseGraphResult, solve_pose_graph


# Registration runs on frames whose long side is at most this many pixels. The
# masked-FFT + Gauss-Newton aligner is O(pixels * log) per pair and 7 zoom
# probes; at 1080p one pair costs ~50 s, a 23-frame skip graph over an hour.
REGISTRATION_MAX_DIM = 640

# Pair alignments are independent pure functions of read-only planes and are FFT
# bound (numpy releases the GIL), so they run on a small thread pool. Results
# keep the sequential (i, j) order, so output is identical to a serial run.
ALIGN_MAX_WORKERS = 8


def _resize_plane(arr: np.ndarray, size: tuple[int, int], *, nearest: bool) -> np.ndarray:
    """Resize a 2D float/bool plane to ``(w, h)`` (box filter, or nearest for masks)."""
    if arr.dtype == bool:
        img = PilImage.fromarray(arr.astype(np.uint8) * 255, mode="L")
        out = img.resize(size, PilImage.Resampling.NEAREST if nearest else PilImage.Resampling.BOX)
        return np.asarray(out) >= 128
    img = PilImage.fromarray(arr.astype(np.float32), mode="F")
    return np.asarray(img.resize(size, PilImage.Resampling.BOX), dtype=np.float64)


@dataclasses.dataclass
class StitchOutput:
    method: str
    mode: str
    poses: PoseGraphResult
    alignments: list[PairAlignment]
    anchor_rgb: np.ndarray
    panorama_rgb: np.ndarray
    panorama_origin: tuple[float, float]
    auto_foreground_pixels: int
    blending_mode: str = "median"
    animation_cluster_count: int = 0
    animation_cluster_pixels: int = 0
    animation_cluster_pct: float = 0.0


def _harness_image_to_numpy(img: Any) -> np.ndarray:
    arr = np.frombuffer(img.rgb, dtype=np.uint8)
    return arr.reshape((img.height, img.width, 3)).copy()


def _numpy_to_harness_image(arr: np.ndarray) -> Any:
    from stitch_harness.image import from_buffer

    h, w, _ = arr.shape
    return from_buffer(w, h, np.ascontiguousarray(arr, dtype=np.uint8).tobytes())


def stitch_frames(
    frames_rgb: list[np.ndarray],
    *,
    anchor: int = 0,
    mode: str = "skip",
    max_skip: int = 4,
    foreground_masks: list[np.ndarray] | None = None,
    method_name: str | None = None,
) -> StitchOutput:
    """Run clean-room Stitcher v0 over a sequence of ``(H, W, 3)`` uint8 RGB frames.

    ``mode``:
      - ``"skip"`` (default): adjacent + overlap-gated short skip edges ``|j - i| <= max_skip``.
      - ``"adjacent"``: adjacent-only chain ``(i, i + 1)`` for controlled ablation.
    """
    if not frames_rgb:
        raise ValueError("frames_rgb must be non-empty")
    if mode not in ("skip", "adjacent"):
        raise ValueError(f"unknown stitch mode {mode!r}; expected 'skip' or 'adjacent'")

    full_h, full_w = frames_rgb[0].shape[:2]
    long_side = max(full_h, full_w)
    reg_w, reg_h = full_w, full_h
    if long_side > REGISTRATION_MAX_DIM:
        f = REGISTRATION_MAX_DIM / float(long_side)
        reg_w, reg_h = max(16, round(full_w * f)), max(16, round(full_h * f))
    downscaled = (reg_w, reg_h) != (full_w, full_h)

    # One frame's full-resolution float64 luma is alive at a time (20 x 1080p of
    # them is 330 MB); registration only ever sees the downscaled planes.
    reg_lumas = []
    for frame in frames_rgb:
        luma = rgb_to_luma(frame)
        reg_lumas.append(_resize_plane(luma, (reg_w, reg_h), nearest=False) if downscaled else luma)
        del luma

    if downscaled:
        reg_fg = (
            [
                None if m is None else _resize_plane(np.asarray(m, dtype=bool), (reg_w, reg_h), nearest=False)
                for m in foreground_masks
            ]
            if foreground_masks is not None
            else None
        )
        reg_valid, reg_auto_fg = build_auto_masks(reg_lumas, foreground_masks=reg_fg)
        # Composite at full resolution: lift the masks with nearest-neighbour.
        valid_masks = [_resize_plane(m, (full_w, full_h), nearest=True) for m in reg_valid]
        auto_fg = _resize_plane(reg_auto_fg, (full_w, full_h), nearest=True)
    else:
        reg_valid, auto_fg = build_auto_masks(reg_lumas, foreground_masks=foreground_masks)
        valid_masks = reg_valid
    kx, ky = full_w / float(reg_w), full_h / float(reg_h)

    n = len(frames_rgb)
    step_limit = 1 if mode == "adjacent" else max(1, min(max_skip, n - 1))
    pairs = [(i, j) for i in range(n) for j in range(i + 1, min(n, i + step_limit + 1))]

    def _align(ij: tuple[int, int]) -> PairAlignment:
        i, j = ij
        pair = align_pair(
            reg_lumas[i],
            reg_lumas[j],
            reg_valid[i],
            reg_valid[j],
            src_index=i,
            dst_index=j,
        )
        if downscaled:
            # Shifts back to full-resolution pixels; zoom is scale-free.
            pair = dataclasses.replace(
                pair,
                ux=pair.ux * kx,
                uy=pair.uy * ky,
                overlap_pixels=int(pair.overlap_pixels * kx * ky),
            )
        return pair

    workers = max(1, min(ALIGN_MAX_WORKERS, os.cpu_count() or 1, len(pairs)))
    if workers > 1:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            alignments: list[PairAlignment] = list(pool.map(_align, pairs))
    else:
        alignments = [_align(ij) for ij in pairs]

    pose_res = solve_pose_graph(n, alignments, anchor=anchor)
    anchor_fg = auto_fg
    if foreground_masks is not None and anchor < len(foreground_masks) and foreground_masks[anchor] is not None:
        anchor_fg = anchor_fg | np.asarray(foreground_masks[anchor], dtype=bool)

    anchor_rgb = composite_anchor_view(
        frames_rgb,
        pose_res.poses,
        valid_masks,
        anchor=anchor,
        foreground_mask=anchor_fg,
    )
    comp_diag: dict[str, Any] = {}
    pano_rgb, origin = composite_full_panorama(
        frames_rgb,
        pose_res.poses,
        valid_masks,
        anchor=anchor,
        foreground_mask=anchor_fg,
        diagnostics=comp_diag,
    )
    name = method_name or f"stitcher_v0_{mode}"
    return StitchOutput(
        method=name,
        mode=mode,
        poses=pose_res,
        alignments=alignments,
        anchor_rgb=anchor_rgb,
        panorama_rgb=pano_rgb,
        panorama_origin=origin,
        auto_foreground_pixels=int(np.count_nonzero(auto_fg)),
        blending_mode=str(comp_diag.get("blending_mode", "median")),
        animation_cluster_count=int(comp_diag.get("animation_cluster_count", 0)),
        animation_cluster_pixels=int(comp_diag.get("animation_cluster_pixels", 0)),
        animation_cluster_pct=float(comp_diag.get("animation_cluster_pct", 0.0)),
    )


def stitch_case(
    case: Any,
    *,
    mode: str = "skip",
    max_skip: int = 4,
    method_name: str | None = None,
) -> tuple[Any, StitchOutput]:
    """Run Stitcher v0 blindly (pixels only!) on one ``stitch_harness.SyntheticCase``."""
    from stitch_harness.cases import Pose, StitchReport

    frames_rgb = [_harness_image_to_numpy(frame.image) for frame in case.frames]
    out = stitch_frames(
        frames_rgb,
        anchor=case.anchor,
        mode=mode,
        max_skip=max_skip,
        method_name=method_name,
    )
    report = StitchReport(
        case_id=case.case_id,
        method=out.method,
        anchor=case.anchor,
        poses=tuple(Pose(tx=p.tx, ty=p.ty, scale=p.scale) for p in out.poses.poses),
    )
    return report, out


def load_frame_dir(directory: Path) -> list[np.ndarray]:
    """Load sorted PNG/JPG frames from a directory (for local frozen clips)."""
    paths = sorted(
        p for p in directory.iterdir()
        if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp")
    )
    if not paths:
        raise FileNotFoundError(f"no image frames found in {directory}")
    return [np.asarray(PilImage.open(p).convert("RGB"), dtype=np.uint8) for p in paths]


def run_benchmark(
    *,
    cases: tuple[str, ...] | None = None,
    blind_ab_dir: Path | None = None,
    ab_seed: int = 143,
) -> dict[str, Any]:
    """Run Stitcher v0 (skip + adjacent ablation) vs ``adjacent_sad`` across ``harness/``."""
    from stitch_harness.frozen import load_frozen
    from stitch_harness.gates import beats_baseline, score_stitch
    from stitch_harness.generator import CASE_IDS, generate
    from stitch_harness.reference import adjacent_sad

    from .blind_ab import create_blind_ab_session

    selected = cases or CASE_IDS
    rows: list[dict[str, Any]] = []
    ab_artifacts: list[dict[str, Any]] = []

    for case_id in selected:
        case = generate(case_id)

        # Baseline: harness adjacent_sad (plus its composite for blind A/B comparison).
        base_report = adjacent_sad(case)
        base_frames = [_harness_image_to_numpy(f.image) for f in case.frames]
        base_poses = tuple(
            # convert harness Pose to SolvedPose
            type("P", (), {"tx": p.tx, "ty": p.ty, "scale": p.scale})()
            for p in base_report.poses
        )
        base_masks = [np.ones((case.height, case.width), dtype=bool) for _ in case.frames]
        base_comp_rgb = composite_anchor_view(base_frames, base_poses, base_masks, anchor=case.anchor)  # type: ignore[arg-type]
        base_score = score_stitch(case, base_report, _numpy_to_harness_image(base_comp_rgb))

        # Adjacent-only ablation of Stitcher v0.
        adj_report, adj_out = stitch_case(case, mode="adjacent")
        adj_score = score_stitch(case, adj_report, _numpy_to_harness_image(adj_out.anchor_rgb))

        # Full Stitcher v0 (overlap-gated skip-edge pose graph).
        skip_report, skip_out = stitch_case(case, mode="skip")
        skip_score = score_stitch(case, skip_report, _numpy_to_harness_image(skip_out.anchor_rgb))

        beats_sad = beats_baseline(skip_score, base_score)
        beats_adj = beats_baseline(skip_score, adj_score)

        rows.append(
            {
                "case_id": case_id,
                "baseline_adjacent_sad": {
                    "passed": base_score.passed,
                    "translation_rmse": base_score.translation_rmse,
                    "scale_error": base_score.scale_error,
                    "failed_vetoes": list(base_score.failed_vetoes),
                },
                "stitcher_v0_adjacent": {
                    "passed": adj_score.passed,
                    "translation_rmse": adj_score.translation_rmse,
                    "scale_error": adj_score.scale_error,
                    "failed_vetoes": list(adj_score.failed_vetoes),
                    "used_edges": adj_out.poses.used_edges,
                    "inlier_edges": adj_out.poses.inlier_edges,
                },
                "stitcher_v0_skip": {
                    "passed": skip_score.passed,
                    "translation_rmse": skip_score.translation_rmse,
                    "scale_error": skip_score.scale_error,
                    "failed_vetoes": list(skip_score.failed_vetoes),
                    "used_edges": skip_out.poses.used_edges,
                    "inlier_edges": skip_out.poses.inlier_edges,
                    "auto_foreground_pixels": skip_out.auto_foreground_pixels,
                },
                "beats_adjacent_sad": beats_sad,
                "beats_v0_adjacent": beats_adj,
            }
        )
        ab_artifacts.append(
            {
                "case_id": case_id,
                "candidate_rgb": skip_out.anchor_rgb,
                "baseline_rgb": base_comp_rgb,
                "candidate_metrics": rows[-1]["stitcher_v0_skip"],
                "baseline_metrics": rows[-1]["baseline_adjacent_sad"],
            }
        )

    ab_info: dict[str, Any] | None = None
    if blind_ab_dir is not None:
        session = create_blind_ab_session(
            session_id="stitcher-v0-synthetic",
            candidate_method="stitcher_v0_skip",
            baseline_method="adjacent_sad",
            case_artifacts=ab_artifacts,
            out_dir=blind_ab_dir,
            seed=ab_seed,
        )
        ab_info = {
            "session_id": session.session_id,
            "review_manifest": str(session.review_manifest_path),
            "key_path": str(session.key_path),
            "pair_count": len(session.pairs),
        }

    frozen = load_frozen()
    all_passed = all(row["stitcher_v0_skip"]["passed"] for row in rows)
    all_beat_baseline = all(row["beats_adjacent_sad"] for row in rows)
    zero_vetoes = all(not row["stitcher_v0_skip"]["failed_vetoes"] for row in rows)

    return {
        "all_passed": all_passed,
        "all_beat_baseline": all_beat_baseline,
        "zero_vetoes": zero_vetoes,
        "cases": rows,
        "blind_ab": ab_info,
        "frozen_eval": frozen.to_dict(),
    }
