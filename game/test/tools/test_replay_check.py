"""Exercise RP-26A's three-run equality gate without rerunning benchmarks."""

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "tools/ci/replay_check.py"
spec = importlib.util.spec_from_file_location("replay_check", SCRIPT)
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


class ReplayCheckTests(unittest.TestCase):
    def run_case(self, results):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            root = Path(tmp)
            for relative in ("game/data/cards/p_a", "game/data/decks/p_a_full.json", "game/data/encounters/p_a/e1_sparring_partner.json"):
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            stack.enter_context(mock.patch.object(replay, "REPO_ROOT", root))
            stack.enter_context(mock.patch.object(replay, "find_rp_sim", return_value=root / "rp_sim"))
            stack.enter_context(mock.patch.object(replay, "command_prefix", return_value=[]))
            stack.enter_context(mock.patch.object(replay, "read_godot_version", return_value="4.7.2.test"))
            stack.enter_context(mock.patch.object(replay, "read_compiler_version", return_value="test compiler"))
            stack.enter_context(mock.patch.object(replay.socket, "gethostname", return_value="fixture-host"))
            stack.enter_context(mock.patch.object(replay.Path, "cwd", return_value=root))
            runner = stack.enter_context(mock.patch.object(replay, "run_cell", side_effect=results))
            out, err = io.StringIO(), io.StringIO()
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(err))
            code = replay.main()
            report = json.loads((root / "replay-check-fixture-host.json").read_text())
            self.assertEqual(runner.call_count, 3)
            for call in runner.call_args_list:
                args = call.args[0]
                self.assertEqual(args[args.index("--seed") + 1], "1")
                self.assertEqual(args[args.index("--games") + 1], "10000")
                self.assertEqual(args[args.index("--policy") + 1], "greedy")
                self.assertEqual(args[args.index("--encounter") + 1], str(root / "game/data/encounters/p_a/e1_sparring_partner.json"))
            self.assertEqual(report["hashes"], [result[1] for result in results])
            self.assertEqual(report["recorded_hash"], replay.RECORDED_HASH)
            return code, report, out.getvalue(), err.getvalue()

    def test_three_recorded_hashes_pass(self):
        code, report, out, _ = self.run_case([(0, replay.RECORDED_HASH, "")] * 3)
        self.assertEqual(code, 0)
        self.assertEqual(report["result"], "pass")
        self.assertEqual(report["godot_version"], "4.7.2.test")
        self.assertEqual(out.count("recorded " + replay.RECORDED_HASH), 3)

    def test_one_mismatch_fails_and_still_records_all_three(self):
        code, report, _, _ = self.run_case([
            (0, replay.RECORDED_HASH, ""), (0, "0" * 32, ""), (0, replay.RECORDED_HASH, "")
        ])
        self.assertNotEqual(code, 0)
        self.assertEqual(report["result"], "fail")

    def test_equal_hashes_that_differ_from_recorded_fail(self):
        code, report, _, _ = self.run_case([(0, "0" * 32, "")] * 3)
        self.assertNotEqual(code, 0)
        self.assertEqual(report["result"], "fail")

    def test_process_failure_cannot_pass_even_with_recorded_hash(self):
        code, report, _, err = self.run_case([
            (0, replay.RECORDED_HASH, ""), (2, replay.RECORDED_HASH, "fixture error"), (0, replay.RECORDED_HASH, "")
        ])
        self.assertNotEqual(code, 0)
        self.assertEqual(report["result"], "fail")
        self.assertIn("fixture error", err)


if __name__ == "__main__":
    unittest.main()
