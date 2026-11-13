"""HOOK-001 reader: HP-lost convention, paired intervals, and one bar."""

import importlib.util
from pathlib import Path
import unittest

GAME = Path(__file__).resolve().parents[2]


def load():
    spec = importlib.util.spec_from_file_location(
        "analyze_hook001", GAME / "tools/experiments/analyze_hook001.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


analyze = load()


def game(seed, hp, wins, climax, flips=1, plays=2, off=1, gains=1, gain_abandon=0, entered=False):
    return {
        "seed": seed,
        "fights_won": wins,
        "fight_count": 1,
        "hp_end": hp,
        "fight_climax": climax,
        "fight_climax_turn": [1 if flag else 0 for flag in climax],
        "fight_flips": [flips] * len(climax),
        "fight_hook_plays": [plays] * len(climax),
        "fight_hook_offband": [off] * len(climax),
        "fight_gain_plays": [gains] * len(climax),
        "fight_gain_abandon": [gain_abandon] * len(climax),
        "fight_entered_abandon": [entered] * len(climax),
        "fight_player_turns": [2] * len(climax),
        "fight_turns_end_abandon": [1 if entered else 0] * len(climax),
    }


class AnalyzeHook001Tests(unittest.TestCase):
    def test_hp_lost_counts_a_loss_as_the_full_pool(self):
        self.assertEqual(analyze.hp_lost({"hp_end": 10}), 30)
        self.assertEqual(analyze.hp_lost({"hp_end": 0}), 40)
        self.assertEqual(analyze.hp_lost({"hp_end": -3}), 40)

    def test_identical_paired_interval_includes_zero(self):
        rows = [game(1, 20, 1, [False]), game(2, 10, 1, [True])]
        interval = analyze.paired_diff(rows, rows, analyze.hp_lost)
        self.assertEqual(interval["mean"], 0)
        self.assertLessEqual(interval["lo"], 0)
        self.assertGreaterEqual(interval["hi"], 0)
        self.assertFalse(analyze.excludes_zero(interval))

    def test_mcnemar_sign_follows_the_candidate(self):
        base = [game(1, 0, 0, [False]), game(2, 10, 1, [False])]
        cand = [game(1, 10, 1, [False]), game(2, 10, 1, [False])]
        stats = analyze.mcnemar(base, cand)
        self.assertAlmostEqual(stats["diff"], 0.5)
        self.assertAlmostEqual(stats["cand_rate"] - stats["base_rate"], stats["diff"])

    def test_sharp_model_2_drops(self):
        base = {
            "greedy_both": [game(i, 20, 1, [False]) for i in range(1, 22)],
            "greedy_meter": [game(i, 20, 1, [False]) for i in range(1, 22)],
        }
        sharp_rows = [
            game(i, 20, 1, [True], entered=True, gains=2, gain_abandon=2) for i in range(1, 21)
        ]
        never = [game(21, 20, 1, [False], entered=False, gains=0, gain_abandon=0)]
        cand = {
            "greedy_both": sharp_rows + never,
            "greedy_meter": sharp_rows + never,
            "greedy_stance": sharp_rows + never,
        }
        # The never-abandon fight is one of 21 and did not climax, so its rate is 0.
        # Majority-abandon fights all climax.
        status, _notes = analyze.sim_status_rate("2", base, cand)
        self.assertEqual(status, "sharp")


if __name__ == "__main__":
    unittest.main()
