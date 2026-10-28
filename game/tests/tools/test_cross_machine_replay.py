"""Argv and exit checks for the E1 greedy cross-machine replay. The fake is not rp_sim."""
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "game/tools/bench/cross_machine_replay.sh"
ENCOUNTER = REPO / "game/data/encounters/p_a/e1_sparring_partner.json"

FAKE = """#!/usr/bin/env python3
import json
import os
import sys

log = os.environ["ARGV_LOG"]
with open(log, "a", encoding="utf-8") as handle:
    handle.write(json.dumps(sys.argv[1:]) + "\\n")
sys.stdout.write("e1 greedy\\n")
"""


class CrossMachineReplayTests(unittest.TestCase):
    def test_fake_rp_sim_runs_greedy_twice(self):
        with tempfile.TemporaryDirectory() as root:
            fake = Path(root) / "rp_sim"
            log = Path(root) / "argv.log"
            fake.write_text(FAKE, encoding="utf-8")
            fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
            env = os.environ.copy()
            env["RP_SIM"] = str(fake)
            env["ARGV_LOG"] = str(log)
            env["GAMES"] = "1"
            env.pop("EXPECT_MD5", None)
            result = subprocess.run(
                [str(SCRIPT)],
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            rows = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(rows), 2)
        for call in rows:
            self.assertIn("--policy", call)
            self.assertEqual(call[call.index("--policy") + 1], "greedy")
            self.assertIn("--seed", call)
            self.assertEqual(call[call.index("--seed") + 1], "1")
            self.assertIn("--games", call)
            self.assertEqual(call[call.index("--games") + 1], "1")
            self.assertIn(str(ENCOUNTER), call)
            self.assertNotIn("--search", call)
