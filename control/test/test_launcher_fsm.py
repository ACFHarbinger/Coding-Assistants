"""RunLauncher status changes go through LAUNCHER_FSM and a hash-chained log (verification L11).

Fake experiment script, tmp runs root and tmp ROGUE_PLAY_DATA: never ComfyUI or the GPU.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.fsm import read_records, replay, verify
from src.dashboard.research import runs as rr

from _research_util import one_slot
from rp_host import needs_host

FAKE_EXP = textwrap.dedent("""\
    import json, os, sys, time
    from pathlib import Path
    name, sleep = sys.argv[1:3]
    out = Path(os.environ["ROGUE_PLAY_RESEARCH_RUNS"]) / f"_agent_{os.environ['AGENT']}_{name}"
    print("[style_lab] phase=render", flush=True)
    time.sleep(float(sleep))
    print("[style_lab] phase=render", flush=True)  # a same-status write: not a transition
    print("[style_lab] phase=score", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps({"base": os.environ["BASE"], "shots": "all"}))
    if name.startswith("fail"):
        sys.exit(3)
    """)

HAPPY = ["queued", "waiting_gpu", "running", "scoring", "done"]


class LauncherFsmTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.runs = self.tmp / "ref" / "runs"
        base = self.runs / "base_v2"
        base.mkdir(parents=True)
        (base / "baseline_config.json").write_text(json.dumps({"shots": {"dev1_cap": {}}}))
        env = patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.runs),
                                      "ROGUE_PLAY_REF_FRAMES": str(self.tmp / "ref"),
                                      "ROGUE_PLAY_DATA": str(self.tmp / "data"),
                                      "ROGUE_PLAY_HOT": str(self.tmp / "hot")})
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("ROGUE_PLAY_LAUNCHER_LOG", None)
        self.script = self.tmp / "fake_exp.py"
        self.script.write_text(FAKE_EXP)
        self.sleep = {"default": "0.1"}
        self.log_path = self.tmp / "audit" / "transitions.jsonl"
        self.launcher = self._launcher(self.log_path)

    def _launcher(self, log) -> rr.RunLauncher:
        def command(job):
            name = job["request"]["name"]
            return [sys.executable, str(self.script), name, self.sleep.get(name, self.sleep["default"])]

        return rr.RunLauncher(command=command, health=lambda: True, slots=one_slot,
                              lock_poll=0.05, transition_log=log)

    def _submit(self, name: str, launcher: rr.RunLauncher | None = None) -> dict:
        return (launcher or self.launcher).submit({"name": name, "base": "base_v2", "edit": "pass"})

    def _path_of(self, jid: str, path: Path | None = None) -> list[str]:
        rows = [r for r in read_records(path or self.log_path) if r["entity"] == jid and r["kind"] == "transition"]
        return [rows[0]["from"], *[r["to"] for r in rows]] if rows else []

    def _assert_log_replays(self, *jids: str, path: Path | None = None) -> None:
        path = path or self.log_path
        result = verify(path, machines={"research_run": rr.LAUNCHER_FSM})
        self.assertTrue(result.ok, result)
        final = replay(path, "research_run")
        for jid in jids:
            self.assertEqual(final[jid], self.launcher.get(jid)["status"])

    @needs_host()
    def test_normal_run_path(self):
        job = self._submit("ok1")
        done = self.launcher.wait(job["id"])
        self.assertEqual(done["status"], "done", done)
        self.assertEqual(self._path_of(job["id"]), [None, *HAPPY])
        rows = [r for r in read_records(self.log_path) if r["entity"] == job["id"]]
        self.assertEqual(rows[0]["meta"], {"run": "_agent_claude_ok1"})
        self.assertTrue(all(r["kind"] == "transition" for r in rows))
        self._assert_log_replays(job["id"])

    @needs_host()
    def test_failure_path(self):
        job = self._submit("fail1")
        done = self.launcher.wait(job["id"])
        self.assertEqual((done["status"], done["returncode"]), ("failed", 3))
        self.assertEqual(self._path_of(job["id"]), [None, "queued", "waiting_gpu", "running", "scoring", "failed"])
        last = [r for r in read_records(self.log_path) if r["entity"] == job["id"]][-1]
        self.assertEqual(last["meta"], {"returncode": 3, "error": "exit code 3"})
        self._assert_log_replays(job["id"])

    @needs_host()
    def test_queued_then_cancelled_and_a_late_worker_write_is_refused(self):
        self.sleep["slow"] = "30"
        slow = self._submit("slow")
        queued = self._submit("next")
        deadline = time.time() + 10
        while self.launcher.get(slow["id"])["status"] != "running" and time.time() < deadline:
            time.sleep(0.02)
        self.assertEqual(self.launcher.cancel(queued["id"])["status"], "cancelled")
        self.assertEqual(self._path_of(queued["id"]), [None, "queued", "cancelled"])
        # The race the table closes: a worker that read "not cancelled" just before cancel().
        self.assertFalse(self.launcher._set(queued["id"], status="waiting_gpu", started=time.time()))
        view = self.launcher.get(queued["id"])
        self.assertEqual(view["status"], "cancelled")
        self.assertIsNone(view["started"])
        self.assertIn("[launcher] refused cancelled -> waiting_gpu", view["log_tail"])
        refused = [r for r in read_records(self.log_path) if r["kind"] == "refused"]
        self.assertEqual([(r["entity"], r["from"], r["to"]) for r in refused],
                         [(queued["id"], "cancelled", "waiting_gpu")])
        self.launcher.cancel(slow["id"])
        self.assertEqual(self.launcher.wait(slow["id"], timeout=15)["status"], "cancelled")
        self.assertEqual(self.launcher.wait(queued["id"])["status"], "cancelled")
        self.assertEqual(self._path_of(slow["id"]), [None, "queued", "waiting_gpu", "running", "cancelled"])
        self._assert_log_replays(slow["id"], queued["id"])

    @needs_host()
    def test_default_log_lives_under_the_data_dir(self):
        self.assertEqual(rr.transition_log_path(),
                         (self.tmp / "data" / "dashboard" / "research-runs-transitions.jsonl").resolve())
        with patch.dict(os.environ, {"ROGUE_PLAY_LAUNCHER_LOG": str(self.tmp / "elsewhere.jsonl")}):
            self.assertEqual(rr.transition_log_path(), (self.tmp / "elsewhere.jsonl").resolve())
        launcher = self._launcher(None)
        job = self._submit("dflt", launcher)
        self.assertEqual(launcher.wait(job["id"])["status"], "done")
        path = rr.transition_log_path()
        self.assertEqual(self._path_of(job["id"], path), [None, *HAPPY])
        self.assertTrue(verify(path).ok)

    @needs_host()
    def test_a_log_that_cannot_be_written_never_fails_the_job(self):
        blocker = self.tmp / "a-file"
        blocker.write_text("x")
        launcher = self._launcher(blocker / "log.jsonl")  # parent is a file: every append fails
        job = self._submit("nolog", launcher)
        done = launcher.wait(job["id"])
        self.assertEqual(done["status"], "done", done)
        self.assertTrue(any(line.startswith("[launcher] transition log not written") for line in done["log_tail"]))


if __name__ == "__main__":
    unittest.main()
