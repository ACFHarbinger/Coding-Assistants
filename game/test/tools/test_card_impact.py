"""CARD-IMPACT-001 (RP-30E): ablation deck logic, paired stats, and a driven run.

The pure functions are imported from game/tools/experiments/card_impact.py.
The driven run uses a fake rp_sim that loses every game when the ablated card
is `advance`, so the report must rank `advance` last with a detectable effect
and every other card as "no detectable effect". A real mini-run against the
built rp_sim checks the JSONL pairing and rerun determinism; it skips (77)
when the binary is missing.
"""

import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "game" / "tools" / "experiments" / "card_impact.py"
SIM = ROOT / "game" / "build" / "rp_sim"

spec = importlib.util.spec_from_file_location("card_impact", SCRIPT)
card_impact = importlib.util.module_from_spec(spec)
spec.loader.exec_module(card_impact)

FAKE = """#!/bin/sh
# Fake rp_sim: parse --seed/--games/--deck; lose every game when the deck
# ablates `advance`, win otherwise. Rows mimic the run JSONL schema.
seed=0 games=0 deck=""
while [ $# -gt 0 ]; do
    case "$1" in
        --seed) seed=$2; shift 2 ;;
        --games) games=$2; shift 2 ;;
        --deck) deck=$2; shift 2 ;;
        *) shift ;;
    esac
done
i=0
while [ "$i" -lt "$games" ]; do
    s=$((seed + i))
    case "$deck" in
        *without_advance*) won=0 hp=2 ;;
        *) won=3 hp=20 ;;
    esac
    printf '{"seed":%s,"game":%s,"policy":"greedy","outcome":"x","turns":5,"player_hp_end":%s,"enemies_alive_end":0,"allure_end":1,"events":10,"log_fnv1a":"0","fights_won":%s,"fight_count":3,"hp_end":%s,"fight_turns":[2,2,1],"turns_per_fight":[2,2,1]}\\n' "$s" "$i" "$hp" "$won" "$hp"
    i=$((i + 1))
done
"""

DECK = {"draw_per_turn": 5, "energy_per_turn": 3, "deck": ["strike", "strike", "advance", "block"]}


class AblateDeckTests(unittest.TestCase):
    def test_removes_every_copy(self):
        out, removed = card_impact.ablate_deck(DECK, "strike")
        self.assertEqual(removed, 2)
        self.assertEqual(out["deck"], ["advance", "block"])
        self.assertEqual(out["draw_per_turn"], 5)

    def test_missing_card_raises(self):
        with self.assertRaises(ValueError):
            card_impact.ablate_deck(DECK, "focus")

    def test_unique_ids_in_order(self):
        self.assertEqual(card_impact.deck_card_ids(DECK), ["strike", "advance", "block"])


class PairedIntervalTests(unittest.TestCase):
    def _rows(self, wins, hps):
        return {i + 1: {"fights_won": w, "fight_count": 3, "hp_end": h}
                for i, (w, h) in enumerate(zip(wins, hps))}

    def test_constant_shift_interval_excludes_zero(self):
        base = self._rows([3, 3, 3, 3], [20, 20, 20, 20])
        abl = self._rows([0, 0, 0, 0], [2, 2, 2, 2])
        win = card_impact.paired_interval(base, abl, card_impact.row_win)
        self.assertAlmostEqual(win["mean"], -1.0)
        self.assertTrue(win["detectable"])
        hp = card_impact.paired_interval(base, abl, lambda r: float(40 - r["hp_end"]))
        self.assertAlmostEqual(hp["mean"], 18.0)
        self.assertTrue(hp["detectable"])

    def test_zero_difference_is_no_detectable_effect(self):
        base = self._rows([3, 0, 3, 0], [20, 5, 20, 5])
        abl = self._rows([3, 0, 3, 0], [20, 5, 20, 5])
        win = card_impact.paired_interval(base, abl, card_impact.row_win)
        self.assertAlmostEqual(win["mean"], 0.0)
        self.assertFalse(win["detectable"])

    def test_unpaired_seeds_raise(self):
        base = self._rows([3], [20])
        abl = {99: {"fights_won": 3, "fight_count": 3, "hp_end": 20}}
        with self.assertRaises(ValueError):
            card_impact.paired_interval(base, abl, card_impact.row_win)


class DrivenRunTests(unittest.TestCase):
    def _write_game_dir(self, root: Path) -> Path:
        game_dir = root / "game"
        (game_dir / "data" / "cards" / "p_a").mkdir(parents=True)
        (game_dir / "data" / "decks").mkdir(parents=True)
        (game_dir / "data" / "runs").mkdir(parents=True)
        (game_dir / "data" / "encounters" / "p_a").mkdir(parents=True)
        (game_dir / "data" / "decks" / "p_a_full.json").write_text(json.dumps(DECK), encoding="utf-8")
        (game_dir / "data" / "runs" / "p_a_run.json").write_text(
            json.dumps({"id": "p_a_run", "encounters": ["data/encounters/p_a/e1.json"]}), encoding="utf-8")
        (game_dir / "data" / "encounters" / "p_a" / "e1.json").write_text(
            json.dumps({"player_hp": 40, "enemies": []}), encoding="utf-8")
        return game_dir

    def test_fake_sim_ranks_advance_last(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            game_dir = self._write_game_dir(root)
            fake = root / "rp_sim"
            fake.write_text(FAKE, encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            out_dir = root / "out"
            result = subprocess.run(
                ["python3", str(SCRIPT),
                 "--sim", str(fake), "--game-dir", str(game_dir),
                 "--catalogs", "p_a", "--games", "12", "--seed", "1",
                 "--out-dir", str(out_dir)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            summary = json.loads((out_dir / "p_a" / "results.json").read_text(encoding="utf-8"))
            cards = {c["card"]: c for c in summary["cards"]}
            self.assertEqual(set(cards), {"strike", "advance", "block"})
            self.assertEqual(summary["hp_start"], 40)
            # advance is ablated in the fake -> every game lost -> detectable, ranked last.
            adv = cards["advance"]
            self.assertTrue(adv["win_rate"]["detectable"])
            self.assertLess(adv["win_rate"]["mean"], 0.0)
            self.assertEqual(summary["cards"][-1]["card"], "advance")
            for other in ("strike", "block"):
                self.assertFalse(cards[other]["win_rate"]["detectable"])
            # Ablated decks were written under the scratch dir, not game/data.
            self.assertTrue((out_dir / "scratch" / "p_a" / "deck_without_advance.json").exists())
            self.assertEqual(list((game_dir / "data" / "decks").iterdir()),
                             [game_dir / "data" / "decks" / "p_a_full.json"])

    @unittest.skipUnless(SIM.exists() and os.access(SIM, os.X_OK), "rp_sim binary not built")
    def test_real_mini_run_is_paired_and_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            out1 = Path(tmp) / "out1"
            out2 = Path(tmp) / "out2"
            for out_dir in (out1, out2):
                result = subprocess.run(
                    ["python3", str(SCRIPT),
                     "--sim", str(SIM), "--catalogs", "p_a", "--games", "30", "--seed", "1",
                     "--out-dir", str(out_dir)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            r1 = json.loads((out1 / "p_a" / "results.json").read_text(encoding="utf-8"))
            r2 = json.loads((out2 / "p_a" / "results.json").read_text(encoding="utf-8"))
            self.assertEqual(r1, r2)
            self.assertEqual(r1["games"], 30)
            self.assertEqual(len(r1["cards"]), 20)  # p_a catalog deck has 20 distinct cards
            for card in r1["cards"]:
                self.assertEqual(card["win_rate"]["n"], 30)
                self.assertEqual(card["hp_lost"]["n"], 30)
            baseline = (out1 / "p_a" / "baseline.jsonl").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(baseline), 30)


if __name__ == "__main__":
    unittest.main()
