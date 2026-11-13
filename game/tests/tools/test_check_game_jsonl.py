"""Exit codes for the rp_sim game JSONL schema check. Fixtures are temp files."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

GAME = Path(__file__).resolve().parents[2]


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, GAME / relative)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


check = module("check_game_jsonl", "tools/experiments/check_game_jsonl.py")


def policy_row(**overrides):
    row = {
        "seed": 1,
        "game": 0,
        "policy": "greedy",
        "outcome": "win",
        "turns": 4,
        "player_hp_end": 40,
        "enemies_alive_end": 0,
        "allure_end": 1,
        "events": 8,
        "log_fnv1a": "0123456789abcdef",
    }
    row.update(overrides)
    return row


def run_row(**overrides):
    row = policy_row(
        turns=4,
        fights_won=3,
        fight_count=3,
        hp_end=40,
        fight_turns=[2, 1, 1],
        turns_per_fight=[2, 1, 1],
    )
    row.update(overrides)
    return row


def beam_row(**overrides):
    row = {
        "seed": 1,
        "game": 0,
        "outcome": None,
        "turns": 3,
        "player_hp_end": 50,
        "enemies_alive_end": 1,
        "allure_end": 0,
        "events": 5,
        "log_fnv1a": "fedcba9876543210",
        "search": "beam",
        "label": "unwinnable",
        "search_incomplete": False,
    }
    row.update(overrides)
    return row


def dump(row):
    return json.dumps(row) + "\n"


class CheckGameJsonlTests(unittest.TestCase):
    def run_check(self, text):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "games.jsonl"
            path.write_text(text, encoding="utf-8")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = check.main([str(path)])
            return code, out.getvalue(), err.getvalue(), str(path)

    def test_policy_fight_row_exits_0(self):
        code, out, err, _path = self.run_check(dump(policy_row()))
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")

    def test_run_row_exits_0(self):
        code, out, err, _path = self.run_check(dump(run_row()))
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")

    def test_hp_end_mismatch_exits_1(self):
        code, out, err, path = self.run_check(dump(run_row(hp_end=39)))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)

    def test_beam_null_outcome_exits_0(self):
        code, out, err, _path = self.run_check(dump(beam_row()))
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        self.assertNotIn("policy", beam_row())

    def test_beam_with_policy_exits_1(self):
        code, out, err, path = self.run_check(dump(beam_row(policy="greedy")))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)

    def test_empty_file_exits_1(self):
        code, out, err, path = self.run_check("")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)

    def test_unknown_field_exits_1(self):
        row = policy_row()
        row["timestamp"] = 1
        code, out, err, path = self.run_check(dump(row))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)

    def test_missing_log_fnv1a_exits_1(self):
        row = policy_row()
        del row["log_fnv1a"]
        code, out, err, path = self.run_check(dump(row))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)

    def test_malformed_line_exits_1(self):
        code, out, err, path = self.run_check("{")
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)

    def test_hook_block_exits_0(self):
        row = run_row(policy="greedy_both")
        row.update(
            {
                "hook_model": "1",
                "hook_params_id": "m1",
                "fight_climax": [True, False, False],
                "fight_climax_turn": [2, 0, 0],
                "fight_flips": [1, 0, 2],
                "fight_hook_plays": [3, 1, 4],
                "fight_hook_offband": [1, 1, 0],
                "fight_gain_plays": [2, 0, 1],
                "fight_gain_abandon": [1, 0, 0],
                "fight_entered_abandon": [True, False, True],
                "fight_player_turns": [4, 3, 5],
                "fight_turns_end_abandon": [1, 0, 2],
                "fight_allure_end": [5, 2, 8],
                "fight_stance_end": ["abandon", "composure", "composure"],
            }
        )
        code, out, err, _path = self.run_check(dump(row))
        self.assertEqual(code, 0, err)
        self.assertEqual(err, "")

    def test_partial_hook_block_exits_1(self):
        row = policy_row(policy="greedy_stance")
        row["hook_model"] = "2"
        code, _out, err, path = self.run_check(dump(row))
        self.assertEqual(code, 1)
        self.assertTrue(err.startswith(f"{path}:"), err)
