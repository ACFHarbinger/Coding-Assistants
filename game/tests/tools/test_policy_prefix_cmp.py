"""Argv and exit checks for the short P-A policy prefix cmp. The fake is not rp_sim."""
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "game/tools/experiments/policy_prefix_cmp.sh"
CARDS = REPO / "game/data/cards/p_a"
DECK = REPO / "game/data/decks/p_a_full.json"
RUN = REPO / "game/data/runs/p_a_run.json"
POLICIES = (
    "random",
    "greedy",
    "greedy_blind",
    "greedy_meter",
    "greedy_blind_strict",
)
FINAL = "Policy prefix cmp only. 1000-game prefix was not run. Not an EXP-002 verdict."

FAKE = """#!/usr/bin/env python3
import json
import os
import sys

log = os.environ["ARGV_LOG"]
with open(log, "a", encoding="utf-8") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\\n")
args = sys.argv[1:]
policy = args[args.index("--policy") + 1]
sys.stdout.write("prefix " + policy + "\\n")
"""


class PolicyPrefixCmpTests(unittest.TestCase):
    def run_script(self, games=None):
        with tempfile.TemporaryDirectory() as root:
            fake = Path(root) / "rp_sim"
            log = Path(root) / "argv.log"
            fake.write_text(FAKE, encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            env = os.environ.copy()
            env["RP_SIM"] = str(fake)
            env["ARGV_LOG"] = str(log)
            env.pop("GAMES", None)
            if games is not None:
                env["GAMES"] = games
            result = subprocess.run(
                [str(SCRIPT)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            return result, rows

    def assert_calls(self, rows, games):
        self.assertEqual(len(rows), len(POLICIES) * 2)
        for index, policy in enumerate(POLICIES):
            for call in rows[index * 2 : index * 2 + 2]:
                self.assertNotIn("--search", call)
                self.assertNotIn("beam", call)
                self.assertNotIn("mcts", call)
                flags = dict(zip(call[0::2], call[1::2]))
                self.assertEqual(flags["--policy"], policy)
                self.assertEqual(flags["--games"], games)
                self.assertEqual(flags["--seed"], "1")
                self.assertEqual(flags["--cards"], str(CARDS))
                self.assertEqual(flags["--deck"], str(DECK))
                self.assertEqual(flags["--run"], str(RUN))
                self.assertEqual(flags["--max-turns"], "200")
                self.assertEqual(flags["--max-actions"], "10000")

    def test_default_runs_each_policy_twice(self):
        result, rows = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_calls(rows, "2")
        lines = result.stdout.splitlines()
        self.assertEqual(lines[-1], FINAL)
        self.assertIn("1000-game prefix was not run", lines[-1])

    def test_games_override_uses_one_game(self):
        result, rows = self.run_script(games="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assert_calls(rows, "1")
        self.assertEqual(result.stdout.splitlines()[-1], FINAL)
        self.assertIn("1000-game prefix was not run", result.stdout.splitlines()[-1])
