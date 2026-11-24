"""Unit tests for Stage 0-1 advisory learned judge (#138). CPU-only, zero downloads."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from pipeline.src.judge.features import (
    FEATURE_NAMES,
    extract_dinov2_features,
    extract_frame_features,
    extract_sequence_features,
)
from pipeline.src.judge.labels import (
    audit_coverage,
    infer_source_group,
    load_stitch_ratings_json,
    load_verdicts_jsonl,
)
from pipeline.src.judge.model import (
    ConformalAbstainer,
    OrdinalJudge,
    group_kfold_splits,
    pairwise_concordance,
    run_grouped_cv,
    spearman_corr,
)
from pipeline.src.judge.probes import build_synthetic_grouped_dataset, evaluate_hard_negatives
from pipeline.src.judge.report import render_markdown_report


class TestLabelsStage0(unittest.TestCase):
    def test_infer_source_group_clusters_variants_together(self) -> None:
        g1 = infer_source_group("clips", "measured-cut/measured-cut_attack-skin2_idle-alert_seed7.ogv")
        g2 = infer_source_group("clips", "measured-cut/measured-cut_attack-skin3_idle-alert_seed7.ogv")
        g3 = infer_source_group("clips", "roster-strike-montage.ogv")
        g4 = infer_source_group("clips", "strike/strike_blade-guard_idle-alert_seed5_fast.ogv")
        self.assertEqual(g1, "clips:measured-cut")
        self.assertEqual(g1, g2)
        self.assertEqual(g3, "clips:strike")
        self.assertEqual(g3, g4)

    def test_verdicts_newest_wins_and_readiness_gate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "verdicts.jsonl"
            lines = [
                json.dumps({"ts": 100, "root": "clips", "path": "a/take1.ogv", "verdict": "reject", "score": 0}),
                json.dumps({"ts": 200, "root": "clips", "path": "a/take1.ogv", "verdict": "keep", "score": 4}),
                json.dumps({"ts": 150, "root": "clips", "path": "b/take1.ogv", "verdict": "maybe"}),
            ]
            log.write_text("\n".join(lines) + "\n", encoding="utf-8")
            rows, raw_count = load_verdicts_jsonl(log)
            self.assertEqual(raw_count, 3)
            self.assertEqual(len(rows), 2)
            by_path = {r.path: r for r in rows}
            self.assertEqual(by_path["a/take1.ogv"].score, 4)
            self.assertEqual(by_path["a/take1.ogv"].verdict, "keep")
            self.assertIsNone(by_path["b/take1.ogv"].score)

            audit = audit_coverage(rows, source_path=str(log), raw_row_count=raw_count)
            self.assertFalse(audit.ready_to_fit)
            self.assertEqual(audit.scored_item_count, 1)
            self.assertEqual(audit.scored_source_groups, 1)
            self.assertGreaterEqual(len(audit.blocking_reasons), 3)
            self.assertEqual(len(audit.priority_queue), 1)
            self.assertEqual(audit.priority_queue[0]["source_group"], "clips:b")

    def test_load_stitch_ratings_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "ratings.json"
            p.write_text(
                json.dumps(
                    {
                        "schema": "rp-stitch-ratings@1",
                        "ratings": [
                            {"case_id": "flat_pan", "side": "candidate", "score": 3, "verdict": "keep", "ts": 10},
                            {"case_id": "flat_pan", "side": "candidate", "score": 4, "verdict": "keep", "ts": 20},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            rows = load_stitch_ratings_json(p)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0].score, 4)
            self.assertEqual(rows[0].source_group, "stitch:flat_pan")


class TestFeaturesAndModelStage1(unittest.TestCase):
    def test_extract_features_and_offline_dinov2_hook(self) -> None:
        img = np.full((64, 96, 3), 120, dtype=np.uint8)
        img[:, 48:] = 180
        feats = extract_frame_features(img)
        self.assertEqual(set(feats.keys()), set(FEATURE_NAMES))
        self.assertGreater(feats["col_seam_max"], 40.0)
        seq = extract_sequence_features([img, img])
        self.assertEqual(seq["motion_mad_mean"], 0.0)
        self.assertEqual(seq["loop_seam_mad"], 0.0)
        vec, status = extract_dinov2_features([img], local_weights_dir=None)
        self.assertIsNone(vec)
        self.assertIn("dinov2_skipped", status)

    def test_group_kfold_has_zero_leakage(self) -> None:
        groups = ["g1", "g1", "g2", "g2", "g3", "g3", "g4", "g4"]
        splits = group_kfold_splits(groups, n_splits=4)
        self.assertEqual(len(splits), 4)
        for tr, va in splits:
            self.assertTrue({groups[i] for i in tr}.isdisjoint({groups[i] for i in va}))

    def test_ordinal_conformal_and_rank_metrics(self) -> None:
        rng = np.random.default_rng(7)
        x = rng.normal(size=(50, 3))
        y = np.clip(np.round(2.0 + x[:, 0] * 1.3).astype(np.int64), 0, 4)
        groups = [f"g{i // 5}" for i in range(50)]
        res = run_grouped_cv(x, y, groups, n_splits=5, l2=1.0, alpha=0.15)
        self.assertGreater(res.spearman, 0.7)
        self.assertGreater(res.concordance, 0.8)
        self.assertGreaterEqual(res.conformal_coverage, 0.75)

        # OOD sample must abstain cleanly
        model = OrdinalJudge(l2=1.0).fit(x, y)
        cal = ConformalAbstainer(alpha=0.15, ood_z_limit=5.0).calibrate(model.predict_proba(x), y)
        ood_x = np.array([[50.0, -50.0, 50.0]])
        pred = cal.predict_one(model.predict_proba(ood_x)[0], max_abs_z=float(model.max_abs_z(ood_x)[0]))
        self.assertTrue(pred.abstain)
        self.assertEqual(pred.advisory_flag, "ABSTAIN_OWNER_EYES")
        self.assertAlmostEqual(spearman_corr(np.array([0, 1, 2, 3]), np.array([0.1, 0.2, 0.3, 0.4])), 1.0)
        self.assertAlmostEqual(pairwise_concordance(np.array([0, 1, 2, 3]), np.array([0.1, 0.2, 0.3, 0.4])), 1.0)

    def test_synthetic_hard_negatives_and_shortcut_probes(self) -> None:
        samples = build_synthetic_grouped_dataset(n_groups=12)
        bench = evaluate_hard_negatives(samples, n_splits=6)
        self.assertGreater(bench["grouped_cv"]["spearman"], 0.70)
        self.assertGreater(bench["grouped_cv"]["concordance"], 0.80)
        self.assertGreaterEqual(bench["hard_negatives"]["recall"], 0.85)
        self.assertGreater(bench["hard_negatives"]["rank_gap"], 1.5)
        self.assertLessEqual(bench["hard_negatives"]["clean_false_flag_low"], 4)
        for name, probe in bench["shortcut_probes"].items():
            self.assertTrue(probe["passed"], f"shortcut probe {name} failed: {probe}")

        audit = audit_coverage([], source_path="empty.jsonl", raw_row_count=0)
        md = render_markdown_report(audit, bench, dinov2_status="dinov2_skipped: test")
        self.assertIn("NO — BLOCKED", md)
        self.assertIn("Shortcut Probes", md)


if __name__ == "__main__":
    unittest.main()
