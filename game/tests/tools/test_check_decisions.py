"""Exit codes for the rp_sim decisions JSONL schema check. Fixtures are strings."""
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


check = module("check_decisions", "tools/experiments/check_decisions.py")


def play_row(**overrides):
    row = {
        "game": 0,
        "fight_index": 0,
        "fight": 0,
        "turn": 0,
        "allure": 0,
        "legal_actions": 2,
        "legal_action_count": 2,
        "hand_index": 0,
        "target_index": 0,
        "action_kind": "play_card",
        "card_id": "strike",
        "chosen_action": "strike",
        "blind_chosen_action": "end_turn",
        "differs_from_blind": False,
    }
    row.update(overrides)
    return row


def dump(row):
    return json.dumps(row) + "\n"


class CheckDecisionsTests(unittest.TestCase):
    def run_check(self, text, flag=False):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "decisions.jsonl"
            path.write_text(text, encoding="utf-8")
            argv = ["--decisions", str(path)] if flag else [str(path)]
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = check.main(argv)
            return code, out.getvalue(), err.getvalue(), str(path)

    def assert_error(self, text):
        code, out, err, path = self.run_check(text)
        self.assertEqual(code, 1)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)
        line_no, _sep, message = err[len(path) + 1 :].partition(": ")
        self.assertTrue(line_no.isdigit(), err)
        self.assertTrue(message.strip(), err)
        return err

    def test_minimal_play_card_exits_0(self):
        code, out, err, _path = self.run_check(dump(play_row()) + "\n")
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        code, out, err, _path = self.run_check(dump(play_row()), flag=True)
        self.assertEqual(code, 0)
        self.assertEqual(err, "")

    def test_end_turn_empty_card_id_exits_0(self):
        row = play_row(action_kind="end_turn", card_id="", chosen_action="end_turn")
        code, out, err, _path = self.run_check(dump(row))
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")

    def test_play_card_empty_card_id_exits_1(self):
        self.assert_error(dump(play_row(card_id="", chosen_action="")))

    def test_bool_game_exits_1(self):
        self.assert_error(dump(play_row(game=True)))

    def test_unknown_field_exits_1(self):
        row = play_row()
        row["extra"] = 1
        self.assert_error(dump(row))

    def test_stance_one_side_exits_1(self):
        row = play_row()
        row["stance_before"] = "composure"
        self.assert_error(dump(row))

    def test_outcome_exits_1(self):
        row = play_row()
        row["outcome"] = "win"
        self.assert_error(dump(row))

    def test_empty_file_exits_1(self):
        self.assert_error("")

    def test_missing_card_id_exits_1(self):
        row = play_row()
        del row["card_id"]
        self.assert_error(dump(row))

    def test_malformed_line_exits_1(self):
        self.assert_error("{")

    def test_hook_divergence_block_exits_0(self):
        row = play_row(
            greedy_chosen="strike",
            meter_chosen="tempt",
            stance_chosen="pivot",
            differs_from_greedy=True,
            differs_from_meter=True,
            differs_from_stance=False,
            chosen_flips=False,
            stance_choice_flips=True,
        )
        code, _out, err, _path = self.run_check(dump(row))
        self.assertEqual(code, 0, err)

    def test_partial_hook_divergence_exits_1(self):
        row = play_row(greedy_chosen="strike")
        self.assert_error(dump(row))
