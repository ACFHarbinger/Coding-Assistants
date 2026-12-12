"""Pure functions of harness/src/style_lab/score_extra.py: edge F1 / chamfer, rank
statistics, journal rows -> (run, base) pairs, and pair deltas.

No metrics venv, GPU or run folders needed. The edge tests skip when numpy is absent.
"""

from __future__ import annotations

import sys
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from rp_host import require_host

require_host("harness/src/style_lab/score_extra.py")

from harness.src.style_lab import score_extra as sx

try:
    import numpy as np
except ImportError:  # pragma: no cover - depends on the interpreter
    np = None


@unittest.skipIf(np is None, "numpy not installed")
class EdgeTests(unittest.TestCase):
    def line(self, col, shape=(20, 20)):
        m = np.zeros(shape, dtype=bool)
        m[2:18, col] = True
        return m

    def test_identical_maps_score_one(self):
        a = self.line(5)
        self.assertEqual(sx.edge_prf(a, a, tol=0), (1.0, 1.0, 1.0))
        self.assertEqual(sx.edge_chamfer(a, a), 0.0)

    def test_tolerance_absorbs_small_shift(self):
        a, b = self.line(5), self.line(7)
        self.assertEqual(sx.edge_f1(a, b, tol=1), 0.0)
        self.assertEqual(sx.edge_f1(a, b, tol=2), 1.0)
        self.assertAlmostEqual(sx.edge_chamfer(a, b, clip=10), 2.0)

    def test_chamfer_is_clipped(self):
        a, b = self.line(0, (20, 40)), self.line(39, (20, 40))
        self.assertEqual(sx.edge_chamfer(a, b, clip=5), 5.0)

    def test_partial_recall(self):
        ref = self.line(5) | self.line(15)
        p, r, f1 = sx.edge_prf(self.line(5), ref, tol=1)
        self.assertEqual(p, 1.0)
        self.assertAlmostEqual(r, 0.5)
        self.assertAlmostEqual(f1, 2 / 3)

    def test_empty_maps(self):
        z = np.zeros((8, 8), dtype=bool)
        self.assertEqual(sx.edge_f1(z, z), 1.0)
        self.assertEqual(sx.edge_f1(np.eye(8) > 0, z), 0.0)
        self.assertEqual(sx.edge_chamfer(z, np.eye(8) > 0, clip=7), 7.0)

    def test_shape_mismatch_raises(self):
        with self.assertRaises(ValueError):
            sx.edge_prf(np.zeros((4, 4), bool), np.zeros((4, 5), bool))

    def test_dilate_disk(self):
        m = np.zeros((7, 7), dtype=bool)
        m[3, 3] = True
        d = sx.dilate(m, 1)
        self.assertEqual(int(d.sum()), 5)  # the centre plus its 4-neighbours
        self.assertEqual(int(sx.dilate(m, 2).sum()), 13)


class StatsTests(unittest.TestCase):
    def test_rankdata_ties(self):
        self.assertEqual(sx.rankdata([3, 1, 3, 2]), [3.5, 1.0, 3.5, 2.0])

    def test_spearman(self):
        self.assertAlmostEqual(sx.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(sx.spearman([1, 2, 3, 4], [4, 3, 2, 1]), -1.0)
        self.assertIsNone(sx.spearman([1, 1, 1], [1, 2, 3]))

    def test_sign_agreement_and_orientation(self):
        deltas, labels = [0.1, -0.2, 0.0, -0.1], [1, 0, 1, 1]
        self.assertAlmostEqual(sx.sign_agreement(deltas, labels), (1 + 1 + 0.5 + 0) / 4)
        self.assertAlmostEqual(sx.sign_agreement(deltas, labels, orientation=-1), (0 + 0 + 0.5 + 1) / 4)

    def test_auc(self):
        self.assertEqual(sx.auc([0.3, 0.2, -0.1, -0.5], [1, 1, 0, 0]), 1.0)
        self.assertEqual(sx.auc([0.3, 0.2, -0.1, -0.5], [0, 0, 1, 1]), 0.0)
        self.assertEqual(sx.auc([0.1, 0.1], [1, 0]), 0.5)
        self.assertIsNone(sx.auc([0.1], [1]))


JOURNAL_SNIPPET = textwrap.dedent("""\
    ---
    journal: demo
    title: Demo
    pipeline: comfyui
    status: active
    updated: 2026-11-30
    ---

    # Demo

    ## Goal

    x

    ## Setup

    x

    ## Current state

    x

    ## Log

    ### 2026-11-30 · Round b

    | ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | k1 | c3 | dev5 | face | 0.75 (+0.002) | 0.66 (+0.003) | keep | `_agent_a_k1` |
    | k2 | c3 | dev5 | other | 0.74 (−0.002) | 0.66 (−0.001) | drop (looks off) | `_agent_a_k2` |
    | k3 | c3 | dev3 | others | — | — | drop | `_agent_b_fd_*` |
    | k4 | c3 | dev3 | best | 0.75 | 0.66 | candidate | `_agent_b_fd_d48` |
    | k5 | c3 | dev7 | seed | 0.75 | 0.66 | pending | `_agent_c_k5` |
    | k6 | zz | dev1 | unknown base | 0.75 | 0.66 | drop | `_agent_c_k6` |
    | k7 | k1 | dev5 | stacked | 0.75 | 0.66 | candidate | `_agent_a_k7` |

    ### 2026-11-29 · Round a

    | ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | c3 | v1 | dev4 | combo | 0.75 | 0.66 | candidate | `_agent_x_c3` |

    ## What worked

    x

    ## Dead ends

    x

    ## Open questions and future work

    x
    """)


class JournalPairTests(unittest.TestCase):
    def rows(self):
        control = REPO / "control"
        if str(control) not in sys.path:
            sys.path.insert(0, str(control))
        from src.dashboard.research import journals as rj

        parsed = rj.parse_text(JOURNAL_SNIPPET)
        self.assertEqual(parsed["errors"], [])
        return [r for s in parsed["sessions"] for r in s["rows"]]

    def test_pairs_from_rows(self):
        avail = ["_agent_b_fd_d35", "_agent_b_fd_d48", "_agent_b_fd_d55", "_agent_a_k1"]
        pairs = {p.id: p for p in sx.journal_pairs(self.rows(), avail, aliases={"v1": "_v1_base"})}
        self.assertEqual(pairs["k1"].base_run, "_agent_x_c3")
        self.assertEqual((pairs["k1"].label, pairs["k1"].binary), (2, 1))
        self.assertEqual((pairs["k2"].verdict, pairs["k2"].binary), ("drop", 0))
        self.assertEqual(pairs["k4"].label, 1)
        self.assertIsNone(pairs["k5"].label)
        self.assertNotIn("k6", pairs)  # base cannot be resolved
        self.assertEqual(pairs["k7"].base_run, "_agent_a_k1")
        self.assertEqual(pairs["c3"].base_run, "_v1_base")

    def test_glob_rows_expand_and_skip_explicit_runs(self):
        avail = ["_agent_b_fd_d35", "_agent_b_fd_d48", "_agent_b_fd_d55"]
        pairs = [p for p in sx.journal_pairs(self.rows(), avail) if p.id.startswith("k3")]
        self.assertEqual(sorted(p.run for p in pairs), ["_agent_b_fd_d35", "_agent_b_fd_d55"])
        self.assertTrue(all(p.verdict == "drop" and p.base_run == "_agent_x_c3" for p in pairs))
        self.assertEqual(sorted(p.id for p in pairs), ["k3:d35", "k3:d55"])

    def test_known_disagreements_are_flagged(self):
        rows = [{"id": "m_d8_faceframe", "base": "c3", "shots": "dev8", "verdict": "drop", "run": "_r"},
                {"id": "c3", "base": "v1", "shots": "", "verdict": "candidate", "run": "_c3"}]
        p = {x.id: x for x in sx.journal_pairs(rows)}
        self.assertEqual(p["m_d8_faceframe"].expected, 1)
        self.assertIsNone(p["c3"].expected)


class PairDeltaTests(unittest.TestCase):
    def test_shot_local_delta_is_diluted_over_base_set(self):
        base = {f"dev{i}_x_s101.png": {"m": 0.5} for i in range(1, 9)}
        run = {"dev3_x_s101.png": {"m": 0.9}}
        self.assertAlmostEqual(sx.pair_delta(run, base, "m"), 0.4 / 8)

    def test_missing_and_none_values(self):
        base = {"a.png": {"m": 1.0, "f": None}, "b.png": {"m": 1.0, "f": 0.2}}
        run = {"a.png": {"m": 2.0, "f": 0.5}, "c.png": {"m": 9.0}}
        self.assertAlmostEqual(sx.pair_delta(run, base, "m"), 0.5)
        self.assertIsNone(sx.pair_delta(run, base, "f"))
        self.assertIsNone(sx.pair_delta(run, {}, "m"))

    def test_shot_index(self):
        names = [f"dev_t1_{i:02d}.png" for i in range(1, 16)]
        og = {"dev5_cheer_stand": "dev_t1_08.png", "dev1_cap": "dev_t1_04.png"}
        self.assertEqual(sx.shot_index("dev5_cheer_stand_s101.png", names, og), 7)
        self.assertEqual(sx.shot_index("dev1_cap_s303.png", names, og), 3)
        self.assertIsNone(sx.shot_index("dev2_bucket_s101.png", names, og))
        self.assertIsNone(sx.shot_index("eval_x.png", names, og))

    def test_og_refs_suite(self):
        og = sx.og_refs()
        self.assertEqual(og["dev5_cheer_stand"], "dev_t1_08.png")
        self.assertEqual(og["dev1_cap"], "dev_t1_04.png")
        self.assertEqual(len(og), 8)


class SlotPoolTests(unittest.TestCase):
    def test_slot_device(self):
        self.assertEqual(sx.slot_device({"cuda": "1"}, {}), "cuda:1")
        self.assertEqual(sx.slot_device({"cuda": "1"}, {"CUDA_VISIBLE_DEVICES": ""}), "cuda:1")
        self.assertEqual(sx.slot_device({"cuda": "1"}, {"CUDA_VISIBLE_DEVICES": "1"}), "cuda")
        self.assertEqual(sx.slot_device({"cuda": "1"}, {"ROGUE_PLAY_METRICS_DEVICE": "cpu"}), "cpu")
        self.assertIsNone(sx.slot_device({"cuda": None}, {}))
        self.assertIsNone(sx.slot_device(None, {}))

    def test_hold_takes_a_pool_slot_then_keeps_it_and_drops_models_on_release(self):
        import os
        import tempfile
        from unittest.mock import patch

        from common import gpu_lock

        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
                "ROGUE_PLAY_HOT": tmp + "/hot", "ROGUE_PLAY_RESEARCH_RUNS": tmp,
                "ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:8189=1"}):
            for name in ("ROGUE_PLAY_GPU_LOCK_HELD", "ROGUE_PLAY_GPU_SLOT", "CUDA_VISIBLE_DEVICES",
                         "ROGUE_PLAY_METRICS_DEVICE"):
                os.environ.pop(name, None)
            hold = sx.GpuHold()
            built = []
            scorer = sx.LazyScorer(hold, factory=lambda device: built.append(device) or _FakeScorer())
            self.assertEqual(scorer.settings, sx.cpu_settings())
            self.assertEqual(built, [])  # nothing loaded or locked until a feature is needed
            self.assertEqual((hold.held, gpu_lock.is_held(1)), (False, False))
            scorer.features(Path("a.png"))
            self.assertEqual(built, [sx.slot_device(hold.slot)])
            self.assertTrue(gpu_lock.is_held(1))
            hold.release()
            self.assertIsNone(scorer._real)  # models dropped with the slot
            self.assertFalse(gpu_lock.is_held(1))
            hold.ensure()  # a later hold waits for the same slot, not the pool
            self.assertEqual(hold.slot["index"], 0)
            self.assertTrue(gpu_lock.is_held(1))
            hold.release()


class _FakeScorer:
    def refs(self, split):
        return {}

    def features(self, path):
        return {}

    def metrics(self, feat, split, filename):
        return {}


if __name__ == "__main__":
    unittest.main()
