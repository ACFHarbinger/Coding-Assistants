"""The worker entry points only inspect the job table; no live backend calls."""

import io
import json
import os
import sqlite3
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from rogue_play_pipeline.__main__ import main
from rogue_play_pipeline.gpu import LeasePool, devices_from_csv
from rogue_play_pipeline.gpu.broker import serve
from rogue_play_pipeline.job_worker import JOB_KINDS, send_heartbeat

# `retain` runs the real retention planner (RetainJobTests); the rest are row-reading stubs.
STUB_KINDS = tuple(kind for kind in JOB_KINDS if kind != "retain")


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
        for kind in STUB_KINDS:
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

    def test_stub_sends_one_loopback_heartbeat(self):
        calls = []

        class Response:
            def read(self):
                return b'{"ok": true}'

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def fake_open(request, timeout=None):
            calls.append((request.full_url, request.get_method(),
                          request.get_header("Authorization"), timeout))
            return Response()

        env = {"ROGUE_PLAY_JOB_DB": str(self.path),
               "ROGUE_PLAY_JOB_TOKEN": "job-token",
               "ROGUE_PLAY_CONTROL_URL": "http://127.0.0.1:8877"}
        with patch.dict(os.environ, env), patch("urllib.request.urlopen", fake_open):
            code, row = self.invoke("crawl", "crawl")
        self.assertEqual(code, 0)
        self.assertTrue(row["stub"])
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0],
                         "http://127.0.0.1:8877/jobs/pipeline/crawl/heartbeat")
        self.assertEqual(calls[0][1], "POST")
        self.assertEqual(calls[0][2], "Bearer job-token")

    def test_heartbeat_skips_non_loopback_control_url(self):
        with patch.dict(os.environ, {"ROGUE_PLAY_JOB_TOKEN": "job-token",
                                     "ROGUE_PLAY_CONTROL_URL": "http://example.com"}), \
                patch("urllib.request.urlopen") as opener:
            send_heartbeat("crawl")
        opener.assert_not_called()


class RetainJobTests(unittest.TestCase):
    """The `retain` worker runs §3.2 retention on temp roots; dry-run is the default."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.db = base / "jobs.sqlite3"
        self.hot, self.cold, self.data = base / "hot", base / "cold", base / "data"
        env = patch.dict(os.environ, {"ROGUE_PLAY_JOB_DB": str(self.db),
                                      "ROGUE_PLAY_HOT": str(self.hot),
                                      "ROGUE_PLAY_COLD": str(self.cold),
                                      "ROGUE_PLAY_DATA": str(self.data)})
        env.start()
        self.addCleanup(env.stop)
        self.ckpt = self.hot / "runs" / "r1" / "checkpoints" / "step-100.safetensors"
        self.ckpt.parent.mkdir(parents=True)
        self.ckpt.write_bytes(b"x" * 16)
        old = time.time() - 10 * 86400
        os.utime(self.ckpt, (old, old))
        self.cold.mkdir()
        with sqlite3.connect(self.db) as db:
            db.execute("CREATE TABLE jobs (id TEXT PRIMARY KEY, kind TEXT, state TEXT, payload TEXT)")

    def run_job(self, job_id, payload):
        with sqlite3.connect(self.db) as db:
            db.execute("INSERT INTO jobs VALUES (?, 'retain', 'running', ?)",
                       (job_id, json.dumps(payload)))
        with redirect_stdout(io.StringIO()) as output:
            code = main(["retain", "--job", job_id])
        return code, json.loads(output.getvalue())

    def test_default_is_dry_run_and_touches_nothing(self):
        code, out = self.run_job("j1", {})
        self.assertEqual(code, 0)
        self.assertTrue(out["dry_run"])
        self.assertFalse(out["executed"])
        report = json.loads(Path(out["report"]).read_text())
        self.assertEqual(Path(out["report"]), self.data / "retention" / "j1.json")
        self.assertEqual([a["action"] for a in report["actions"]], ["demote"])
        self.assertTrue(self.ckpt.exists())
        self.assertFalse((self.cold / "archive").exists())

    def test_pinned_checkpoint_is_kept(self):
        code, out = self.run_job("j2", {"pinned": [str(self.ckpt)]})
        self.assertEqual(code, 0)
        self.assertEqual(out["action_count"], 0)

    def test_explicit_run_demotes_inside_the_roots(self):
        code, out = self.run_job("j3", {"dry_run": False})
        self.assertEqual(code, 0)
        self.assertTrue(out["executed"])
        self.assertFalse(self.ckpt.exists())
        self.assertTrue((self.cold / "archive" / "checkpoints" / "r1" / "step-100.safetensors").exists())

    def test_invalid_payload_fails_without_touching_files(self):
        for job_id, payload in [("b1", {"dry_run": "no"}), ("b2", {"pinned": "x"}),
                                ("b3", {"retired_datasets": [1]}),
                                ("b4", {"prune_rejected": 1})]:
            with self.subTest(payload=payload):
                code, out = self.run_job(job_id, payload)
                self.assertEqual(code, 1)
                self.assertIn("retain failed", out["error"])
        self.assertTrue(self.ckpt.exists())


if __name__ == "__main__":
    unittest.main()
