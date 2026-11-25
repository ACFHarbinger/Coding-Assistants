"""Exit codes for the schema-1 telemetry JSONL check. Fixtures are temp files.

main() reads sys.argv and does not take an argument list. These tests run the
script in a subprocess so the exit code and stderr are the process result.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

GAME = Path(__file__).resolve().parents[2]
SCRIPT = GAME / "tools" / "telemetry" / "check_telemetry.py"


def run_start(**overrides):
    row = {
        "schema_version": 1,
        "event": "run_start",
        "run_id": "r",
        "seq": 1,
        "fight_index": 0,
        "turn": 0,
        "run_seed": 1,
        "deck_id": "p_a_full",
        "rules_build": "test",
        "started_at": "2026-10-30T00:00:00Z",
        # #184: rp-replay-header@1 JSON line from the run-start snapshot.
        "replay_header": "",
    }
    row.update(overrides)
    return row


def dump(row):
    return json.dumps(row) + "\n"


class CheckTelemetryTests(unittest.TestCase):
    def run_check(self, text):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "telemetry.jsonl"
            path.write_text(text, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPT), str(path)],
                capture_output=True,
                text=True,
                check=False,
            )
            return result.returncode, result.stdout, result.stderr, str(path)

    def test_valid_run_start_exits_0(self):
        row = run_start()
        self.assertEqual(len(row["started_at"]), 20)
        code, out, err, _path = self.run_check(dump(row))
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")

    def test_missing_run_id_exits_nonzero(self):
        row = run_start()
        del row["run_id"]
        code, out, err, path = self.run_check(dump(row))
        self.assertNotEqual(code, 0)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)

    def test_schema_version_2_exits_nonzero(self):
        code, out, err, path = self.run_check(dump(run_start(schema_version=2)))
        self.assertNotEqual(code, 0)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)

    def test_malformed_line_exits_nonzero(self):
        code, out, err, path = self.run_check("{")
        self.assertNotEqual(code, 0)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)

    def test_seq_1_then_3_exits_nonzero(self):
        text = dump(run_start(seq=1)) + dump(run_start(seq=3))
        code, out, err, path = self.run_check(text)
        self.assertNotEqual(code, 0)
        self.assertEqual(out, "")
        self.assertTrue(err.startswith(f"{path}:"), err)
