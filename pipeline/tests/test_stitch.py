"""Unit tests for clean-room Stitcher v0 (#143).

Runs CPU-only with stdlib + NumPy + Pillow against ``tools/stitch_harness``.
Zero GPU use, zero downloads, zero GPL/AGPL dependencies.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

_REPO_ROOT = Path(__file__).resolve().parents[2]
_HARNESS_SRC = _REPO_ROOT / "tools" / "stitch_harness" / "src"
if str(_HARNESS_SRC) not in sys.path:
    sys.path.insert(0, str(_HARNESS_SRC))

from stitch_harness.gates import beats_baseline, score_stitch
from stitch_harness.generator import generate
from stitch_harness.reference import adjacent_sad

from pipeline.src.stitch.blind_ab import (
    create_blind_ab_session,
    record_blind_rating,
    reveal_blind_ab_session,
)
from pipeline.src.stitch.fft_align import (
    align_pair,
    build_auto_masks,
    masked_ncc_fft,
    rgb_to_luma,
)
from pipeline.src.stitch.pose_graph import PairAlignment, solve_pose_graph
from pipeline.src.stitch.runner import (
    _harness_image_to_numpy,
    _numpy_to_harness_image,
    run_benchmark,
    stitch_case,
)


class MaskedFftAndPoseGraphTests(unittest.TestCase):
    def test_masked_ncc_fft_recovers_exact_shift_with_occluded_hole(self) -> None:
        rng = np.random.default_rng(7)
        canvas = rng.uniform(0.0, 255.0, size=(80, 100))
        src = canvas[:64, :80].copy()
        dst = canvas[4:68, 7:87].copy()  # true shift ux=+7, uy=+4
        # Stamp an unrelated screen-fixed bright box into both frames and mask it out.
        mask = np.ones((64, 80), dtype=bool)
        mask[12:34, 20:42] = False
        src[~mask] = 250.0
        dst[~mask] = 250.0

        ux, uy, peak, psr, overlap = masked_ncc_fft(
            src,
            dst,
            mask,
            mask,
            max_shift_x=16,
            max_shift_y=12,
        )
        self.assertAlmostEqual(ux, 7.0, delta=0.2)
        self.assertAlmostEqual(uy, 4.0, delta=0.2)
        self.assertGreater(peak, 0.95)
        self.assertGreater(psr, 4.0)
        self.assertGreater(overlap, 2000)

    def test_pose_graph_gnc_gm_rejects_corrupted_edge(self) -> None:
        # 5 frames with true pan tx = 2.0 * i, ty = -0.5 * i, scale = 1.0,
        # plus one badly corrupted skip edge (0 -> 3) that GNC-GM must reject.
        edges: list[PairAlignment] = []
        for i in range(5):
            for j in range(i + 1, min(5, i + 4)):
                ux = 2.0 * (j - i)
                uy = -0.5 * (j - i)
                if (i, j) == (0, 3):
                    ux = -25.0  # gross outlier
                    uy = 14.0
                edges.append(
                    PairAlignment(
                        src_index=i,
                        dst_index=j,
                        ux=ux,
                        uy=uy,
                        rel_scale=1.0,
                        ncc_peak=0.95,
                        psr=8.0,
                        overlap_pixels=4000,
                        huber_loss=0.1,
                        used_zoom=False,
                        valid=True,
                    )
                )
        res = solve_pose_graph(5, edges, anchor=0)
        self.assertEqual(res.poses[0].tx, 0.0)
        self.assertEqual(res.poses[0].ty, 0.0)
        self.assertEqual(res.poses[0].scale, 1.0)
        for i, pose in enumerate(res.poses):
            self.assertAlmostEqual(pose.tx, 2.0 * i, delta=0.05)
            self.assertAlmostEqual(pose.ty, -0.5 * i, delta=0.05)
            self.assertAlmostEqual(pose.scale, 1.0, delta=1e-4)

    def test_auto_mask_ignores_slow_pan_pole_and_catches_static_figure(self) -> None:
        flat = generate("flat_pan")
        flat_lumas = [rgb_to_luma(_harness_image_to_numpy(f.image)) for f in flat.frames]
        _, flat_fg = build_auto_masks(flat_lumas)
        self.assertEqual(int(np.count_nonzero(flat_fg)), 0)

        mov = generate("moving_foreground")
        mov_lumas = [rgb_to_luma(_harness_image_to_numpy(f.image)) for f in mov.frames]
        _, mov_fg = build_auto_masks(mov_lumas)
        self.assertGreater(int(np.count_nonzero(mov_fg)), 200)


class StitcherHarnessIntegrationTests(unittest.TestCase):
    def test_core_synthetic_cases_pass_and_beat_baseline_with_zero_vetoes(self) -> None:
        for case_id in ("flat_pan", "zoom", "moving_foreground", "subpixel_pan", "extractor_quality"):
            case = generate(case_id)
            base_score = score_stitch(case, adjacent_sad(case), case.frames[0].image)
            cand_rep, cand_out = stitch_case(case, mode="skip")
            cand_score = score_stitch(case, cand_rep, _numpy_to_harness_image(cand_out.anchor_rgb))
            self.assertTrue(
                cand_score.passed,
                f"{case_id} failed: rmse={cand_score.translation_rmse}, scale={cand_score.scale_error}, vetoes={cand_score.failed_vetoes}",
            )
            self.assertEqual(cand_score.failed_vetoes, [], f"{case_id} had vetoes: {cand_score.failed_vetoes}")
            self.assertTrue(
                beats_baseline(cand_score, base_score),
                f"{case_id} did not beat adjacent_sad: cand=({cand_score.translation_rmse}, {cand_score.scale_error}) vs base=({base_score.translation_rmse}, {base_score.scale_error})",
            )

    def test_compression_noise_beats_baseline_and_improves_with_skip_edges(self) -> None:
        case = generate("compression_noise")
        base_score = score_stitch(case, adjacent_sad(case))
        adj_rep, _ = stitch_case(case, mode="adjacent")
        adj_score = score_stitch(case, adj_rep)
        skip_rep, skip_out = stitch_case(case, mode="skip")
        skip_score = score_stitch(case, skip_rep)
        self.assertTrue(beats_baseline(skip_score, base_score))
        self.assertLess(skip_score.translation_rmse or 99.0, adj_score.translation_rmse or 99.0)
        self.assertLess(skip_score.translation_rmse or 99.0, 0.75)
        self.assertEqual(skip_out.anchor_rgb.shape, (case.height, case.width, 3))

    def test_blind_ab_randomized_order_and_separate_veto_recording(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "ab"
            bench = run_benchmark(cases=("flat_pan", "moving_foreground"), blind_ab_dir=out_dir, ab_seed=143)
            self.assertIsNotNone(bench["blind_ab"])
            review_doc = json.loads((out_dir / "ab_review.json").read_text(encoding="utf-8"))
            key_doc = json.loads((out_dir / "ab_key.json").read_text(encoding="utf-8"))

            # Review manifest must NOT leak method names.
            review_text = json.dumps(review_doc)
            self.assertNotIn("stitcher_v0_skip", review_text)
            self.assertNotIn("adjacent_sad", review_text)
            self.assertEqual(len(review_doc["cases"]), 2)

            # Record owner ratings choosing whichever side is stitcher_v0_skip, and flag
            # torn_face and duplicated_body separately on the baseline side.
            for case_id in ("flat_pan", "moving_foreground"):
                cmap = key_doc["mapping"][case_id]
                cand_side = "A" if cmap["A"] == "stitcher_v0_skip" else "B"
                record_blind_rating(
                    out_dir,
                    case_id=case_id,
                    preference=cand_side,
                    score_a=4 if cand_side == "A" else 1,
                    score_b=4 if cand_side == "B" else 1,
                    torn_face_a=(cand_side == "B" and case_id == "moving_foreground"),
                    duplicated_body_b=(cand_side == "A" and case_id == "moving_foreground"),
                    note="clean background, no ghosting",
                )

            summary = reveal_blind_ab_session(out_dir)
            self.assertTrue(summary["candidate_passed"])
            self.assertEqual(summary["wins"]["stitcher_v0_skip"], 2)
            self.assertEqual(summary["vetoes"]["stitcher_v0_skip"], {"torn_face": 0, "duplicated_body": 0})
            self.assertEqual(
                summary["vetoes"]["adjacent_sad"]["torn_face"]
                + summary["vetoes"]["adjacent_sad"]["duplicated_body"],
                1,
            )
            # Confirm rp-stitch-ratings@1 JSONL was emitted too.
            ratings_lines = (out_dir / "ratings.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(ratings_lines), 4)
            self.assertEqual(json.loads(ratings_lines[0])["schema"], "rp-stitch-ratings@1")

            # Verify invalid score raises ValueError.
            with self.assertRaises(ValueError):
                record_blind_rating(out_dir, case_id="flat_pan", preference="A", score_a=5, score_b=2)


if __name__ == "__main__":
    unittest.main()
