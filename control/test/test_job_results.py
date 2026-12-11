"""Job result/error capture: store migration and supervisor stdout/stderr draining."""

import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from src.supervise.store import JobStore
from src.supervise.supervisor import Supervisor


class _NullBroker:
    def call(self, operation, **args):
        return {}

    def close(self):
        pass


class StoreMigrationTests(unittest.TestCase):
    def test_old_database_gains_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "jobs.sqlite3"
            db = sqlite3.connect(path)
            db.executescript("""
                CREATE TABLE jobs (
                    id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL,
                    state TEXT NOT NULL, priority INTEGER NOT NULL, created TEXT NOT NULL,
                    started TEXT, finished TEXT, error TEXT, gpu_request TEXT, gpu_lease TEXT,
                    suspect INTEGER NOT NULL DEFAULT 0);
                INSERT INTO jobs (id, kind, payload, state, priority, created)
                VALUES ('old', 'stitch', '{}', 'succeeded', 0, 'x');
            """)
            db.commit()
            db.close()
            store = JobStore(path)
            row = store.get("old")
            self.assertIsNone(row["result"])
            self.assertIsNone(row["progress"])
            store.update("old", result={"output_path": "/x.png"}, progress=0.5, status_text="half")
            row = store.get("old")
            self.assertEqual(row["result"], {"output_path": "/x.png"})
            self.assertEqual((row["progress"], row["status_text"]), (0.5, "half"))


class SupervisorCaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self.tmp.name,
                                     "ROGUE_PLAY_HOT": str(Path(self.tmp.name) / "hot")})
        env.start()
        self.addCleanup(env.stop)
        self.script = ""
        self.supervisor = Supervisor(JobStore(), cpu_job_cap=1, broker=_NullBroker(),
                                     worker_factory=self.spawn, cancel_grace=0.05)
        self.addCleanup(self.supervisor.close)

    def spawn(self, row, env):
        return subprocess.Popen([sys.executable, "-c", self.script], env=env,
                                start_new_session=True, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def run_job(self):
        job = self.supervisor.enqueue("stitch", {})
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            self.supervisor.tick()
            row = self.supervisor.store.get(job["id"])
            if row["state"] in {"succeeded", "failed"}:
                return row
            time.sleep(0.01)
        self.fail("job did not finish")

    def test_result_line_stored(self):
        self.script = (
            "import sys\n"
            "sys.stdout.write('x' * 300000 + '\\n')\n"  # flood: must not deadlock
            "sys.stderr.write('e' * 300000)\n"
            "print('{\"progress\": 0.5, \"status\": \"half\"}', flush=True)\n"
            "print('{\"id\": \"j\", \"ok\": true, \"result\": {\"output_path\": \"/tmp/o.png\"}}')\n"
            "print('')\n"
        )
        row = self.run_job()
        self.assertEqual(row["state"], "succeeded")
        self.assertEqual(row["result"], {"output_path": "/tmp/o.png"})
        self.assertIsNone(row["error"])

    def test_failure_stores_stderr_tail(self):
        self.script = "import sys; sys.stderr.write('boom: bad input\\n'); sys.exit(3)"
        row = self.run_job()
        self.assertEqual(row["state"], "failed")
        self.assertEqual(row["error"], "boom: bad input")
        self.assertIsNone(row["result"])

    def test_failure_prefers_json_error(self):
        self.script = "import sys; print('{\"error\": \"no such file\"}'); sys.exit(1)"
        row = self.run_job()
        self.assertEqual(row["error"], "no such file")

    def test_failure_without_output_keeps_generic_error(self):
        self.script = "import sys; sys.exit(2)"
        row = self.run_job()
        self.assertEqual(row["error"], "worker exited with status 2")


if __name__ == "__main__":
    unittest.main()
