"""The worker entry points only inspect the job table; no live backend calls."""

import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from rogue_play_pipeline.__main__ import main
from rogue_play_pipeline.gpu import LeasePool, devices_from_csv
from rogue_play_pipeline.gpu.broker import serve
from rogue_play_pipeline.job_worker import JOB_KINDS


class JobWorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "jobs.sqlite3"
        env = patch.dict(os.environ, {"ROGUE_PLAY_JOB_DB": str(self.path)})
        env.start()
        self.addCleanup(env.stop)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE jobs (id TEXT PRIMARY KEY, kind TEXT, state TEXT, payload TEXT)")
            for kind in JOB_KINDS:
                db.execute("INSERT INTO jobs VALUES (?, ?, 'running', ?)",
                           (kind, kind, json.dumps({"dry_run": True})))

    def invoke(self, kind, job_id):
        with redirect_stdout(io.StringIO()) as output:
            code = main([kind, "--job", job_id])
        return code, json.loads(output.getvalue())

    def test_all_kinds_read_the_row_without_running_work(self):
        for kind in JOB_KINDS:
            with self.subTest(kind=kind):
                code, row = self.invoke(kind, kind)
                self.assertEqual(code, 0)
                self.assertEqual(row, {"id": kind, "kind": kind, "stub": True, "dry_run": True})
        with sqlite3.connect(self.path) as db:
            self.assertEqual({r[0] for r in db.execute("SELECT state FROM jobs")}, {"running"})

    def test_missing_mismatched_or_not_running_rows_fail(self):
        self.assertEqual(self.invoke("crawl", "absent")[0], 1)
        self.assertEqual(self.invoke("crawl", "train")[0], 1)
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE jobs SET state='cancelled' WHERE id='crawl'")
        self.assertEqual(self.invoke("crawl", "crawl")[0], 1)

    def test_missing_database_is_not_created(self):
        missing = self.path.with_name("missing.sqlite3")
        with patch.dict(os.environ, {"ROGUE_PLAY_JOB_DB": str(missing)}):
            self.assertEqual(self.invoke("crawl", "crawl")[0], 1)
        self.assertFalse(missing.exists())

    def test_gpu_protocol_uses_the_same_pool_and_release_guard(self):
        pool = LeasePool(devices_from_csv("GPU-test, NVIDIA GeForce RTX 3090 Ti, 24576 MiB\n"))
        lease = pool.request(count=1, vram_gb=8)
        requests = [
            {"op": "release", "lease_id": lease.lease_id},
            {"op": "process_exited", "lease_id": lease.lease_id},
            {"op": "release", "lease_id": lease.lease_id},
            {"op": "snapshot"},
        ]
        output = io.StringIO()
        serve(pool, io.StringIO("\n".join(json.dumps(r) for r in requests)), output)
        responses = [json.loads(line) for line in output.getvalue().splitlines()]
        self.assertFalse(responses[0]["ok"])
        self.assertTrue(all(row["ok"] for row in responses[1:]))
        self.assertEqual(responses[-1]["result"]["leases"], [])


if __name__ == "__main__":
    unittest.main()
