"""Exit codes for the EXP-003 played-at-least-once diff. Fixtures are strings, not a sim run."""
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


diff = module("diff_pick_skip", "tools/experiments/diff_pick_skip.py")


def games_jsonl(rows):
    return "".join(json.dumps({"game": game, "outcome": outcome}) + "\n" for game, outcome in rows)


def decisions_jsonl(rows):
    lines = []
    for game, kind, card_id in rows:
        row = {"game": game, "action_kind": kind, "legal_action_count": 3}
        if kind == "end_turn":
            row["card_id"] = ""
        else:
            row["card_id"] = card_id
        lines.append(json.dumps(row))
    return "\n".join(lines) + ("\n" if lines else "")


def paired(games, decisions):
    return games, decisions, games, decisions


class DiffPickSkipTests(unittest.TestCase):
    def run_diff(self, previous_games, previous_decisions, current_games, current_decisions):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            paths = []
            for name, text in (
                ("previous_games.jsonl", previous_games),
                ("previous_decisions.jsonl", previous_decisions),
                ("current_games.jsonl", current_games),
                ("current_decisions.jsonl", current_decisions),
            ):
                path = root / name
                path.write_text(text, encoding="utf-8")
                paths.append(str(path))
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = diff.main(paths)
            return code, out.getvalue(), err.getvalue()

    def test_identical_deltas_exit_0(self):
        games = games_jsonl([(1, "win"), (2, "loss")])
        decisions = decisions_jsonl([(1, "play_card", "strike"), (2, "end_turn", None)])
        code, out, err = self.run_diff(*paired(games, decisions))
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "strike 1.000000 1.000000 0.000000\ncomparable 1 not_comparable 0\n",
        )
        for word in ("time", "duration", "elapsed", "timestamp", "clock"):
            self.assertNotIn(word, out)

    def test_move_of_exactly_threshold_exits_0(self):
        # 1 played win and 19/20 not-played wins is a delta of 1/20 == 0.05.
        previous_games = games_jsonl([(game, "win") for game in range(1, 22)])
        current_rows = [(1, "win")] + [(game, "win") for game in range(2, 21)] + [(21, "loss")]
        current_games = games_jsonl(current_rows)
        decisions = decisions_jsonl([(1, "play_card", "strike")])
        code, out, err = self.run_diff(previous_games, decisions, current_games, decisions)
        self.assertEqual(code, 0, err)
        self.assertEqual(
            out,
            "strike 0.000000 0.050000 0.050000\ncomparable 1 not_comparable 0\n",
        )

    def test_move_just_over_threshold_exits_2(self):
        # 1 played win and 18/19 not-played wins is a delta of 1/19 > 0.05.
        previous_games = games_jsonl([(game, "win") for game in range(1, 21)])
        current_rows = [(1, "win")] + [(game, "win") for game in range(2, 20)] + [(20, "loss")]
        current_games = games_jsonl(current_rows)
        decisions = decisions_jsonl([(1, "play_card", "strike")])
        code, out, err = self.run_diff(previous_games, decisions, current_games, decisions)
        self.assertEqual(code, 2)
        self.assertEqual(err, "")
        self.assertEqual(
            out,
            "strike 0.000000 0.052632 0.052632\ncomparable 1 not_comparable 0\n",
        )

    def test_card_missing_from_one_build_is_not_comparable(self):
        games = games_jsonl([(1, "win"), (2, "win"), (3, "loss"), (4, "loss")])
        previous = decisions_jsonl(
            [
                (1, "play_card", "only_prev"),
                (2, "play_card", "both"),
                (3, "end_turn", None),
                (4, "play_card", "both"),
            ]
        )
        current = decisions_jsonl(
            [
                (1, "end_turn", None),
                (2, "play_card", "both"),
                (3, "end_turn", None),
                (4, "play_card", "both"),
            ]
        )
        code, out, err = self.run_diff(games, previous, games, current)
        self.assertEqual(code, 0, err)
        self.assertNotIn("only_prev", out)
        self.assertEqual(
            out,
            "both 0.000000 0.000000 0.000000\ncomparable 1 not_comparable 1\n",
        )

    def test_malformed_json_exits_1(self):
        games = games_jsonl([(1, "win"), (2, "loss")])
        decisions = decisions_jsonl([(1, "play_card", "strike")])
        code, out, err = self.run_diff(games + "{not json}\n", decisions, games, decisions)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("malformed JSON", err)

    def test_decision_game_missing_from_games_exits_1(self):
        games = games_jsonl([(1, "win")])
        decisions = decisions_jsonl([(99, "play_card", "strike")])
        code, out, err = self.run_diff(*paired(games, decisions))
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertIn("missing from games", err)

    def test_end_turn_does_not_count_as_a_play(self):
        games = games_jsonl([(1, "win"), (2, "loss")])
        decisions = decisions_jsonl(
            [
                (1, "end_turn", None),
                (2, "play_card", "strike"),
                (2, "end_turn", None),
            ]
        )
        code, out, err = self.run_diff(*paired(games, decisions))
        self.assertEqual(code, 0, err)
        self.assertNotIn("end_turn", out.splitlines()[0])
        self.assertEqual(
            out,
            "strike -1.000000 -1.000000 0.000000\ncomparable 1 not_comparable 0\n",
        )

    def test_two_plays_of_the_same_card_in_one_game_count_once(self):
        games = games_jsonl([(1, "win"), (2, "loss"), (3, "loss")])
        decisions = decisions_jsonl(
            [
                (1, "play_card", "strike"),
                (1, "play_card", "strike"),
                (2, "play_card", "strike"),
                (3, "end_turn", None),
            ]
        )
        code, out, err = self.run_diff(*paired(games, decisions))
        self.assertEqual(code, 0, err)
        self.assertIn("strike 0.500000 0.500000 0.000000\n", out)
        self.assertNotIn("0.666667", out)
