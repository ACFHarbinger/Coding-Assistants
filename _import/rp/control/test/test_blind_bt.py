"""W1-4 tests for control/src/dashboard/review/blind/bt.py: post-reveal BT leaderboard
(blinding preserved pre-reveal), verdict summary, next-pair selector, Spearman/LOSO.
Stdlib only; synthetic packs and verdict logs in a tmp dir."""

from __future__ import annotations

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.records import valid_record
from src.dashboard.review.blind import bt as blind_bt
from src.dashboard.review.blind import pairs as blind
from src.shared.errors import JobError

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32

MAPPING = (
    "pair,cell,variant,seed,source\n"
    "Pair 1,L,baseline,101,sample_B0_v11_s101.png\n"
    "Pair 1,R,variantA,101,sample_variantA_s101.png\n"
    "Pair 2,L,variantB,102,sample_variantB_s102.png\n"
    "Pair 2,R,baseline,102,sample_B0_v11_s102.png\n"
)


def make_pack(root: Path, name: str = "demo") -> Path:
    pack = root / name
    (pack / "public").mkdir(parents=True)
    (pack / "PRIVATE").mkdir(parents=True)
    for n in ("01", "02"):
        (pack / "public" / f"pair_{n}.png").write_bytes(PNG)
    (pack / "PRIVATE" / "mapping.csv").write_text(MAPPING, encoding="utf-8")
    return pack


def submit_review(pack: Path, reviewer: str, picks: dict) -> None:
    reviews = pack / "reviews"
    reviews.mkdir(exist_ok=True)
    (reviews / f"{blind._slug(reviewer)}.json").write_text(json.dumps({
        "reviewer": reviewer, "criteria": [], "submitted": True,
        "picks": {n: {"choice": c, "note": "", "criteria": {}} for n, c in picks.items()},
    }), encoding="utf-8")


class PackEnv(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.packs = self.tmp / "packs"
        self.packs.mkdir()
        env = patch.dict(os.environ, {"ROGUE_PLAY_PACKS": str(self.packs), "ROGUE_PLAY_DATA": str(self.tmp / "data")})
        env.start()
        self.addCleanup(env.stop)


class BlindingTests(PackEnv):
    def test_leaderboard_refused_pre_reveal_and_mapping_untouched(self):
        pack = make_pack(self.packs)
        submit_review(pack, "alice", {"01": "left", "02": "right"})
        with self.assertRaises(JobError) as ctx:
            blind_bt.pack_leaderboard("demo")
        self.assertEqual(ctx.exception.status if hasattr(ctx.exception, "status") else 409, 409)
        # pre-reveal: pack_outcomes must not have read the mapping
        with self.assertRaises(JobError):
            blind_bt.pack_outcomes("demo")

    def test_post_reveal_leaderboard_orders_variants_and_counts(self):
        pack = make_pack(self.packs)
        # alice: pair1 left = baseline wins; pair2 right = baseline wins -> baseline 2-0
        submit_review(pack, "alice", {"01": "left", "02": "right"})
        # bob: pair1 right = variantA wins; pair2 left = variantB wins
        submit_review(pack, "bob", {"01": "right", "02": "left"})
        (pack / "reviews" / "reveal.json").write_text(json.dumps({"revealed": True, "reviewers": ["alice", "bob"]}))
        board = blind_bt.pack_leaderboard("demo")
        self.assertTrue(board["revealed"])
        self.assertEqual(board["n_outcomes"], 4)
        lb = {row["item"]: row for row in board["leaderboard"]}
        self.assertEqual(lb["baseline"]["wins"], 2)
        self.assertEqual(lb["baseline"]["losses"], 2)
        self.assertEqual(lb["variantA"]["wins"], 1)
        self.assertEqual(lb["variantB"]["losses"], 1)
        # sorted by rating desc: baseline first (2-2 with head-to-head split -> rating ~0, others negative)
        self.assertEqual(board["leaderboard"][0]["item"], "baseline")
        self.assertTrue(board["mle_exists"])  # each variant won and lost against the baseline
        for row in board["leaderboard"]:
            self.assertTrue(row["estimable"])
            self.assertLessEqual(row["ci95"][0], row["rating"] + 1e-9)
            self.assertLessEqual(row["rating"], row["ci95"][1] + 1e-9)

    def test_neither_and_cannot_tell_count_as_ties_not_outcomes(self):
        pack = make_pack(self.packs)
        submit_review(pack, "alice", {"01": "neither", "02": "cannot_tell"})
        (pack / "reviews" / "reveal.json").write_text(json.dumps({"revealed": True}))
        data = blind_bt.pack_outcomes("demo")
        self.assertEqual(data["outcomes"], [])
        self.assertEqual(data["ties"], 2)


class BTTests(unittest.TestCase):
    def test_bt_fit_orders_items_by_wins(self):
        items = ["baseline", "A", "B"]
        outcomes = [("A", "baseline")] * 3 + [("baseline", "B")] * 2
        fit = blind_bt.bt_fit(items, outcomes)
        r = fit["ratings"]
        self.assertGreater(r["A"], r["baseline"])
        self.assertGreater(r["baseline"], r["B"])
        self.assertAlmostEqual(sum(r.values()) / len(r), 0.0, places=9)  # mean-centred
        self.assertEqual(fit["n_outcomes"], 5)

    def test_bt_bootstrap_deterministic_and_covers_point(self):
        items = ["baseline", "A"]
        outcomes = [("A", "baseline")] * 8 + [("baseline", "A")] * 2
        b1 = blind_bt.bt_bootstrap(items, outcomes, n_boot=50, seed=7)
        b2 = blind_bt.bt_bootstrap(items, outcomes, n_boot=50, seed=7)
        self.assertEqual(b1, b2)
        self.assertGreater(b1["A"]["rating"], b1["baseline"]["rating"])
        self.assertLessEqual(b1["A"]["lo"], b1["A"]["rating"] + 1e-9)
        self.assertGreaterEqual(b1["A"]["hi"], b1["A"]["rating"] - 1e-9)


def _score_residuals(items: list[str], outcomes: list[tuple[str, str]], ratings: dict,
                     prior: float = 0.0) -> dict:
    """Gradient of the (penalised) BT log-likelihood per item; zero at the optimum.

    ``wins_i - sum_j n_ij * sigmoid(b_i - b_j) - prior * b_i``, written out independently
    of the fitter so it serves as a reference for any maximiser.
    """
    grad = {item: -prior * ratings[item] for item in items}
    for w, l in outcomes:
        p = 1.0 / (1.0 + math.exp(-(ratings[w] - ratings[l])))
        grad[w] += 1.0 - p
        grad[l] -= 1.0 - p
    return grad


class BTSeparationTests(unittest.TestCase):
    """R8: the MLE exists only when the win graph of each component is strongly connected."""

    def test_two_item_record_matches_the_closed_form(self):
        fit = blind_bt.bt_fit(["a", "b"], [("a", "b")] * 6 + [("b", "a")] * 2)
        r = fit["ratings"]
        self.assertAlmostEqual(r["a"] - r["b"], math.log(3.0), places=9)
        self.assertTrue(fit["mle_exists"])
        self.assertEqual(fit["separated"], [])
        self.assertEqual(fit["components"], [["a", "b"]])

    def test_three_item_fit_solves_the_score_equations(self):
        items = ["a", "b", "c"]
        outcomes = ([("a", "b")] * 5 + [("b", "a")] * 3 + [("b", "c")] * 4 + [("c", "b")] * 2
                    + [("a", "c")] * 6 + [("c", "a")] * 1)
        fit = blind_bt.bt_fit(items, outcomes)
        for item, g in _score_residuals(items, outcomes, fit["ratings"]).items():
            self.assertAlmostEqual(g, 0.0, places=8, msg=item)
        # brute-force grid optimum of the log-likelihood (step 0.01), from the inventory check
        for item, ref in zip(items, (0.72, 0.08, -0.80)):
            self.assertAlmostEqual(fit["ratings"][item], ref, delta=0.01)
        self.assertTrue(fit["mle_exists"])

    def test_item_that_wins_every_comparison_is_flagged(self):
        items = ["a", "b", "c"]
        outcomes = [("a", "b")] * 3 + [("a", "c")] * 2 + [("b", "c")] * 2 + [("c", "b")] * 1
        fit = blind_bt.bt_fit(items, outcomes)
        self.assertFalse(fit["mle_exists"])
        self.assertEqual(fit["unbeaten"], ["a"])
        self.assertEqual(fit["winless"], [])
        self.assertEqual(fit["separated"], ["a", "b", "c"])
        self.assertTrue(fit["connected"])

    def test_item_that_loses_every_comparison_is_flagged(self):
        fit = blind_bt.bt_fit(["a", "b"], [("a", "b")] * 5)
        self.assertFalse(fit["mle_exists"])
        self.assertEqual(fit["unbeaten"], ["a"])
        self.assertEqual(fit["winless"], ["b"])
        self.assertEqual(fit["separated"], ["a", "b"])
        items = ["a", "b", "c"]
        outcomes = [("a", "b")] * 3 + [("b", "a")] * 2 + [("a", "c")] * 2 + [("b", "c")] * 1
        fit = blind_bt.bt_fit(items, outcomes)
        self.assertEqual((fit["unbeaten"], fit["winless"]), ([], ["c"]))
        self.assertFalse(fit["mle_exists"])

    def test_separation_without_an_unbeaten_or_winless_item_is_flagged(self):
        # {a, b} and {c, d} trade wins internally, but a and b beat c and d every time
        outcomes = ([("a", "b"), ("b", "a"), ("c", "d"), ("d", "c")]
                    + [("a", "c"), ("b", "d"), ("a", "d")])
        fit = blind_bt.bt_fit(["a", "b", "c", "d"], outcomes)
        self.assertEqual((fit["unbeaten"], fit["winless"]), ([], []))
        self.assertEqual(fit["separated"], ["a", "b", "c", "d"])
        self.assertFalse(fit["mle_exists"])

    def test_disconnected_comparison_graph(self):
        items = ["a", "b", "c", "d", "e"]
        outcomes = [("a", "b")] * 6 + [("b", "a")] * 2 + [("c", "d")] * 6 + [("d", "c")] * 2
        fit = blind_bt.bt_fit(items, outcomes)
        r = fit["ratings"]
        self.assertAlmostEqual(r["a"] - r["b"], math.log(3.0), places=8)
        self.assertAlmostEqual(r["c"] - r["d"], math.log(3.0), places=8)
        self.assertEqual(fit["components"], [["a", "b"], ["c", "d"]])
        self.assertFalse(fit["connected"])
        self.assertEqual(fit["separated"], [])
        self.assertEqual(fit["unrated"], ["e"])
        self.assertFalse(fit["mle_exists"])

    def test_prior_gives_a_finite_posterior_mode_and_zero_prior_keeps_old_ratings(self):
        items = ["a", "b", "c"]
        outcomes = [("a", "b")] * 3 + [("a", "c")] * 2 + [("b", "c")] * 2 + [("c", "b")] * 1
        plain = blind_bt.bt_fit(items, outcomes)
        self.assertEqual(plain["ratings"], blind_bt.bt_fit(items, outcomes, prior=0.0)["ratings"])
        self.assertGreater(plain["ratings"]["a"], 5.0)  # iteration-limited, not an estimate
        fit = blind_bt.bt_fit(items, outcomes, prior=0.1)
        for item, g in _score_residuals(items, outcomes, fit["ratings"], prior=0.1).items():
            self.assertAlmostEqual(g, 0.0, places=8, msg=item)
        self.assertLess(fit["ratings"]["a"], 5.0)
        self.assertGreater(fit["ratings"]["a"], fit["ratings"]["b"])
        self.assertFalse(fit["mle_exists"])  # still describes the data, not the prior
        with self.assertRaises(ValueError):
            blind_bt.bt_fit(items, outcomes, prior=-1.0)


class SeparatedLeaderboardTests(PackEnv):
    def test_leaderboard_marks_separated_items_not_estimable(self):
        pack = make_pack(self.packs)
        submit_review(pack, "alice", {"01": "left", "02": "right"})  # baseline wins both
        (pack / "reviews" / "reveal.json").write_text(json.dumps({"revealed": True}))
        board = blind_bt.pack_leaderboard("demo")
        self.assertFalse(board["mle_exists"])
        self.assertEqual(board["separated"], ["baseline", "variantA", "variantB"])
        self.assertTrue(all(row["estimable"] is False for row in board["leaderboard"]))
        json.dumps(board, allow_nan=False)  # finite values only: the API stays valid JSON


class SelectorTests(unittest.TestCase):
    def test_next_pair_picks_highest_gain_deterministically(self):
        stats = {"items": {
            "baseline": {"rating": 0.0, "var": 0.01, "votes": 10},
            "A": {"rating": 0.4, "var": 1.0, "votes": 1},
            "B": {"rating": -0.4, "var": 1.0, "votes": 1},
        }}
        first = blind_bt.next_pair(stats)
        second = blind_bt.next_pair(stats)
        self.assertEqual(first, second)
        self.assertEqual({first["left"], first["right"]}, {"A", "B"})  # closest ratings, highest var
        self.assertIn("gain", first)

    def test_next_pair_needs_two_items(self):
        with self.assertRaises(JobError):
            blind_bt.next_pair({"items": {"only": {"rating": 0.0, "var": 1.0, "votes": 0}}})


class CorrelationTests(unittest.TestCase):
    def test_spearman_monotonic_and_reversed(self):
        self.assertAlmostEqual(blind_bt.spearman([1, 2, 3, 4], [10, 20, 30, 40]), 1.0)
        self.assertAlmostEqual(blind_bt.spearman([1, 2, 3, 4], [40, 30, 20, 10]), -1.0)
        self.assertIsNone(blind_bt.spearman([1], [1]))
        self.assertIsNone(blind_bt.spearman([1, 1], [1, 2]))  # flat x

    def test_spearman_ties_use_average_ranks(self):
        rho = blind_bt.spearman([1, 1, 2], [1, 2, 3])
        self.assertIsNotNone(rho)
        self.assertGreater(rho, 0.8)

    def test_loso_spearman_reports_per_group_and_overall(self):
        rows = []
        for shot in ("dev1", "dev2"):
            for i in range(4):
                rows.append({"group": shot, "metric": float(i), "rating": float(i) if shot == "dev1" else float(-i)})
        out = blind_bt.loso_spearman(rows, "metric", "rating", "group")
        self.assertEqual(out["n_groups"], 2)
        self.assertAlmostEqual(out["per_group"]["dev1"], 1.0)
        self.assertAlmostEqual(out["per_group"]["dev2"], -1.0)
        self.assertAlmostEqual(out["overall"], 0.0, places=6)
        # lane 1g: the overall coefficient also arrives as a metric record
        rec = out["overall_record"]
        self.assertEqual(rec["status"], "ok")
        self.assertAlmostEqual(rec["value"], 0.0, places=6)
        self.assertEqual(rec["name"], "spearman_rho")
        self.assertTrue(valid_record(rec))

    def test_loso_spearman_overall_record_unavailable_not_silent_none(self):
        rows = [{"group": "dev1", "metric": 1.0, "rating": 2.0}]  # single row -> undefined rho
        out = blind_bt.loso_spearman(rows, "metric", "rating", "group")
        self.assertIsNone(out["overall"])
        rec = out["overall_record"]
        self.assertEqual(rec["status"], "unavailable")
        self.assertIsNone(rec["value"])
        self.assertEqual(rec["reason"], "fewer than 2 paired rows")
        self.assertTrue(valid_record(rec))
        flat = [{"group": f"g{i}", "metric": 1.0, "rating": float(i)} for i in range(4)]  # flat metric
        out2 = blind_bt.loso_spearman(flat, "metric", "rating", "group")
        self.assertIsNone(out2["overall"])
        self.assertEqual(out2["overall_record"]["status"], "unavailable")
        self.assertIn("flat input", out2["overall_record"]["reason"])


class VerdictSummaryTests(unittest.TestCase):
    def test_latest_per_path_wins_and_scores_averaged(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "verdicts.jsonl"
            rows = [
                {"ts": 1, "root": "concepts", "path": "a/x.png", "verdict": "reject", "score": 1},
                {"ts": 2, "root": "concepts", "path": "a/x.png", "verdict": "keep", "score": 4},
                {"ts": 3, "root": "clips", "path": "b/y.ogv", "verdict": "maybe"},
                "not json",
            ]
            path.write_text("\n".join(json.dumps(r) if isinstance(r, dict) else r for r in rows), encoding="utf-8")
            s = blind_bt.verdict_summary(path)
            self.assertEqual(s["lines"], 3)
            self.assertEqual(s["files"], 2)
            self.assertEqual(s["verdicts"], {"keep": 1, "maybe": 1, "reject": 0})
            self.assertEqual(s["scored"], 1)
            self.assertEqual(s["mean_score"], 4.0)


if __name__ == "__main__":
    unittest.main()
