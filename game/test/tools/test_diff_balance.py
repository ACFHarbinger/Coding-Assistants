"""Exit codes for the EXP-003 game JSONL diff. Fixtures are strings, not a sim run."""
import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest

GAME = Path(__file__).resolve().parents[2]

SAME = """\
{"seed": 1, "outcome": "win", "player_hp_end": 30}
{"seed": 2, "outcome": "loss", "player_hp_end": 0}
{"seed": 3, "outcome": "timeout", "player_hp_end": 4}
"""

PREV = """\
{"seed": 1, "outcome": "win", "player_hp_end": 10}
{"seed": 2, "outcome": "win", "player_hp_end": 10}
{"seed": 3, "outcome": "win", "player_hp_end": 10}
{"seed": 4, "outcome": "win", "player_hp_end": 10}
{"seed": 5, "outcome": "win", "player_hp_end": 10}
{"seed": 6, "outcome": "loss", "player_hp_end": 0}
{"seed": 7, "outcome": "loss", "player_hp_end": 0}
{"seed": 8, "outcome": "loss", "player_hp_end": 0}
{"seed": 9, "outcome": "loss", "player_hp_end": 0}
{"seed": 10, "outcome": "loss", "player_hp_end": 0}
"""

# Six wins against five: a 10 percentage-point gap.
CURR = """\
{"seed": 1, "outcome": "win", "player_hp_end": 8}
{"seed": 2, "outcome": "win", "player_hp_end": 8}
{"seed": 3, "outcome": "win", "player_hp_end": 8}
{"seed": 4, "outcome": "win", "player_hp_end": 8}
{"seed": 5, "outcome": "win", "player_hp_end": 8}
{"seed": 6, "outcome": "win", "player_hp_end": 8}
{"seed": 7, "outcome": "loss", "player_hp_end": 0}
{"seed": 8, "outcome": "loss", "player_hp_end": 0}
{"seed": 9, "outcome": "loss", "player_hp_end": 0}
{"seed": 10, "outcome": "loss", "player_hp_end": 0}
"""

MISSING_HP = """\
{"seed": 1, "outcome": "win"}
"""

ALIAS = """\
{"seed": 1, "outcome": "win", "hp_end": 30}
{"seed": 2, "outcome": "loss", "hp_end": 0}
{"seed": 3, "outcome": "timeout", "hp_end": 4}
"""

PREFER_PLAYER_HP = """\
{"seed": 1, "outcome": "loss", "player_hp_end": 3, "hp_end": 99}
"""


def module(name, relative):
    spec = importlib.util.spec_from_file_location(name, GAME / relative)
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


diff = module("diff_balance", "tools/experiments/diff_balance.py")


class DiffBalanceTests(unittest.TestCase):
    def run_diff(self, previous, current):
        with tempfile.TemporaryDirectory() as root:
            prev_path = Path(root) / "previous.jsonl"
            curr_path = Path(root) / "current.jsonl"
            prev_path.write_text(previous, encoding="utf-8")
            curr_path.write_text(current, encoding="utf-8")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = diff.main([str(prev_path), str(curr_path)])
            return code, out.getvalue(), err.getvalue()

    def test_identical_files_exit_0(self):
        code, out, err = self.run_diff(SAME, SAME)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(out.count("win_rate=0.333333"), 2)
        self.assertEqual(out.count("mean_hp=11.333333"), 2)
        self.assertIn("paired: win_rate_delta=+0.000000 mean_hp_delta=+0.000000", out)
        for word in ("time", "duration", "elapsed", "timestamp", "clock"):
            self.assertNotIn(word, out)

    def test_ten_point_win_rate_gap_exits_2(self):
        code, out, err = self.run_diff(PREV, CURR)
        self.assertEqual(code, 2)
        self.assertEqual(err, "")
        self.assertIn("win_rate=0.500000", out)
        self.assertIn("win_rate=0.600000", out)
        self.assertIn("paired: win_rate_delta=+0.100000 mean_hp_delta=-0.200000", out)

    def test_missing_field_exits_1(self):
        code, out, err = self.run_diff(MISSING_HP, SAME)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("missing player_hp_end", err)

    def test_hp_end_alias_matches(self):
        code, out, err = self.run_diff(ALIAS, ALIAS)
        self.assertEqual(code, 0, err)
        self.assertIn("mean_hp=11.333333", out)
        self.assertIn("paired: win_rate_delta=+0.000000", out)

    def test_player_hp_end_wins_over_hp_end(self):
        code, out, err = self.run_diff(PREFER_PLAYER_HP, PREFER_PLAYER_HP)
        self.assertEqual(code, 0, err)
        self.assertIn("mean_hp=3.000000", out)
        self.assertNotIn("mean_hp=99", out)
        self.assertEqual(out.count("end_hp_p10 3 end_hp_p50 3 end_hp_p90 3"), 2)
        self.assertNotIn("end_hp_p10 99", out)
        self.assertNotIn("end_hp_p50 99", out)
        self.assertNotIn("end_hp_p90 99", out)

    def test_seed_mismatch_exits_1(self):
        other = SAME.replace('"seed": 2', '"seed": 9')
        code, out, err = self.run_diff(SAME, other)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("seed mismatch", err)

    def test_empty_file_exits_1(self):
        code, out, err = self.run_diff("", SAME)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("empty", err)

    def test_malformed_json_exits_1(self):
        code, out, err = self.run_diff(SAME + "{not json}\n", SAME)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("malformed JSON", err)

    def test_nearest_rank_end_hp_percentiles(self):
        # n=10. Indices are 0, 4, and 8: values 1, 5, and 9.
        rows = "".join(
            f'{{"seed": {seed}, "outcome": "win", "player_hp_end": {seed}}}\n'
            for seed in range(1, 11)
        )
        code, out, err = self.run_diff(rows, rows)
        self.assertEqual(code, 0, err)
        self.assertEqual(out.count("end_hp_p10 1 end_hp_p50 5 end_hp_p90 9"), 2)
        self.assertIn(
            "paired_end_hp_p10 0 paired_end_hp_p50 0 paired_end_hp_p90 0",
            out,
        )

    def test_paired_percentile_move_with_zero_win_rate_gap_exits_0(self):
        previous = "".join(
            f'{{"seed": {seed}, "outcome": "win", "player_hp_end": {seed}}}\n'
            for seed in range(1, 11)
        )
        current = "".join(
            f'{{"seed": {seed}, "outcome": "win", "player_hp_end": {seed + 3}}}\n'
            for seed in range(1, 11)
        )
        code, out, err = self.run_diff(previous, current)
        self.assertEqual(code, 0, err)
        self.assertIn("paired: win_rate_delta=+0.000000", out)
        self.assertIn(
            "paired_end_hp_p10 3 paired_end_hp_p50 3 paired_end_hp_p90 3",
            out,
        )

    def test_win_rate_exit_2_unchanged_when_percentiles_differ(self):
        code, out, err = self.run_diff(PREV, CURR)
        self.assertEqual(code, 2)
        self.assertEqual(err, "")
        self.assertIn("end_hp_p10 0 end_hp_p50 0 end_hp_p90 10", out)
        self.assertIn("end_hp_p10 0 end_hp_p50 8 end_hp_p90 8", out)
        self.assertIn(
            "paired_end_hp_p10 0 paired_end_hp_p50 8 paired_end_hp_p90 -2",
            out,
        )
