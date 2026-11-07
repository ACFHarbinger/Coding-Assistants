"""RP-30F (#33): the native property/fuzz test runs green from the offline suite.

Drives the already-built `rp_sim_tests` binary (path argv, no bare host tool)
and requires its PASS line plus the per-catalog fuzz summary on stderr.
Skips with exit 77 when the binary is not built (same convention as the
ninja glob fixture).
"""

import os
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
BIN = ROOT / "game" / "build" / "rp_sim_tests"


class RulesFuzzTests(unittest.TestCase):
    def test_fuzz_binary_passes(self):
        if not (BIN.exists() and os.access(BIN, os.X_OK)):
            raise unittest.SkipTest("rp_sim_tests binary not built")
        result = subprocess.run(
            [str(BIN)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr[-2000:])
        self.assertIn("rp_sim_tests: PASS", result.stdout)
        self.assertIn("fuzz p_a:", result.stderr)
        self.assertIn("fuzz p_b:", result.stderr)


if __name__ == "__main__":
    unittest.main()
