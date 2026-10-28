"""EXP-002 beam runner: required GAMES, grid refusal, and a fake rp_sim argv."""
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "game" / "tools" / "experiments" / "run_exp002.sh"

FAKE = """#!/bin/sh
printf '%s\\n' "$@" >> "$RP_SIM_ARGV"
echo '{"search":"beam"}'
"""


class RunExp002Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.fake = root / "rp_sim"
        self.fake.write_text(FAKE, encoding="utf-8")
        self.fake.chmod(self.fake.stat().st_mode | stat.S_IEXEC)
        self.argv_path = root / "argv.txt"

    def env(self, **extra):
        env = os.environ.copy()
        env.pop("GAMES", None)
        env.pop("EXP002_ALLOW_GRID", None)
        env["RP_SIM"] = str(self.fake)
        env["RP_SIM_ARGV"] = str(self.argv_path)
        env.update(extra)
        return env

    def run_script(self, **extra):
        return subprocess.run(
            [str(SCRIPT)],
            cwd=ROOT,
            env=self.env(**extra),
            capture_output=True,
            text=True,
            check=False,
        )

    def test_unset_games_exits_1_without_exec(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 1)
        self.assertFalse(self.argv_path.exists())
        self.assertIn("10,000-seed grid was not run", result.stderr)

    def test_grid_without_opt_in_exits_2_without_exec(self):
        result = self.run_script(GAMES="10000")
        self.assertEqual(result.returncode, 2)
        self.assertFalse(self.argv_path.exists())
        self.assertIn("10,000-seed measurement was not run", result.stderr)
        self.assertIn("not a verdict", result.stderr)

    def test_games_1_execs_beam_once(self):
        result = self.run_script(GAMES="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, '{"search":"beam"}\n')
        argv = self.argv_path.read_text(encoding="utf-8").splitlines()
        expected = [
            "--seed",
            "1",
            "--games",
            "1",
            "--search",
            "beam",
            "--cards",
            str(ROOT / "game" / "data" / "cards" / "p_a"),
            "--deck",
            str(ROOT / "game" / "data" / "decks" / "p_a_full.json"),
            "--run",
            str(ROOT / "game" / "data" / "runs" / "p_a_run.json"),
            "--max-turns",
            "200",
            "--max-actions",
            "10000",
        ]
        self.assertEqual(argv, expected)
        self.assertEqual(argv.count("--search"), 1)
        joined = " ".join(argv)
        self.assertNotIn("--policy", joined)
        self.assertNotIn("mcts", joined)
        self.assertIn(
            "EXP-002 beam prefix only. Not a verdict. The 10,000-seed grid was not run.",
            result.stderr,
        )

    def test_opt_in_grid_execs_fake_binary_only(self):
        result = self.run_script(GAMES="10000", EXP002_ALLOW_GRID="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = self.argv_path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(argv[argv.index("--games") + 1], "10000")
        self.assertEqual(argv.count("--games"), 1)
        self.assertNotIn("mcts", " ".join(argv))
        self.assertNotIn("--policy", argv)
