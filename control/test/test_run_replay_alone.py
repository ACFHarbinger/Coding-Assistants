"""``control/validation/run_replay.py`` run without Rogue Play as the host repository.

``test_run_replay.py`` (pytest, in ``control/validation/``) judges every fixture and needs the host's
``pipeline/validation``. This one needs nothing: the host is an empty temp folder, so an hpo study
is judged ``unknown`` with the reason, and the other kinds of run are judged as usual.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "control" / "validation" / "fixtures" / "run_replay"


class RunReplayWithoutHostTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "host").mkdir()
        for name in ("hpo", "workbench"):
            shutil.copytree(FIXTURES / name, self.root / name)

    def _scan(self) -> tuple[int, dict]:
        env = {**os.environ, "ROGUE_PLAY_HOST_ROOT": str(self.root / "host"),
               "PYTHONPATH": os.pathsep.join([str(REPO), str(REPO / "control")])}
        env.pop("PYTHONSAFEPATH", None)
        done = subprocess.run(
            [sys.executable, "-m", "control.validation.run_replay", "scan",
             str(self.root / "hpo"), str(self.root / "workbench"), "--json"],
            cwd=REPO, env=env, capture_output=True, text=True, timeout=120, check=False)
        self.assertNotIn("Traceback", done.stderr)
        return done.returncode, json.loads(done.stdout)

    def test_the_cli_runs_and_says_why_an_hpo_study_is_unknown(self) -> None:
        code, report = self._scan()
        self.assertEqual(code, report["exit"])
        by_run = {r["run"]: r for r in report["results"]}
        for study in ("study_done", "study_short", "study_all_failed"):
            with self.subTest(study=study):
                row = by_run[f"hpo/{study}"]
                self.assertEqual((row["kind"], row["verdict"]), ("hpo", "unknown"))
                self.assertIn("hpo_trial_check", row["reason"])
        # the study's per-trial folders are still skipped, which needs no checker
        self.assertTrue(any(s["path"].endswith("study_done_trials") for s in report["skipped_dirs"]))

    def test_other_kinds_of_run_are_judged_as_usual(self) -> None:
        _, report = self._scan()
        verdicts = {r["run"]: r["verdict"] for r in report["results"] if r["kind"] == "workbench"}
        self.assertEqual(verdicts, {"workbench/wb_done": "unchecked", "workbench/wb_failed": "failed",
                                    "workbench/wb_never_started": "failed",
                                    "workbench/wb_running": "running-without-end"})


if __name__ == "__main__":
    unittest.main()
