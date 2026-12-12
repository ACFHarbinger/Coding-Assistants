"""Offline supervision tests: real local subprocesses, fake workers and GPU inventory."""

import ast
import hashlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from src import REPO_ROOT
from src.server import serve
from src.server.accounts import bootstrap_overseer, save_account
from src.shared.errors import JobError
from src.supervise.broker import BrokerError, GpuBroker, pipeline_command
from src.supervise.store import JobStore
from src.supervise.supervisor import Supervisor, _group_alive, _process_info
from rp_host import needs_host


class FakeBroker:
    def __init__(self):
        self.calls = []
        self.held = False
        self.refuse = False
        self.stale = False
        self.lease = None

    def call(self, operation, **args):
        self.calls.append((operation, args))
        if operation == "request":
            if self.held or self.refuse:
                raise BrokerError("cards held")
            self.held = True
            spec = args.get("spec") or {}
            self.lease = {"lease_id": "fake-lease", "cuda_visible_devices": "GPU-fake",
                          "device_ids": ["GPU-fake"], "job_id": spec.get("job_id"),
                          "state": "stale" if self.stale else "active"}
            return {"lease_id": "fake-lease", "cuda_visible_devices": "GPU-fake",
                    "device_ids": ["GPU-fake"]}
        if operation == "heartbeat":
            self.stale = False
            if self.lease is not None:
                self.lease["state"] = "active"
            return {"lease_id": "fake-lease", "state": "active"}
        if operation == "snapshot":
            if not self.held or self.lease is None:
                return {"leases": []}
            row = dict(self.lease)
            row["state"] = "stale" if self.stale else row.get("state", "active")
            return {"leases": [row]}
        if operation == "release":
            self.held = False
            self.lease = None
        return {}

    def close(self):
        pass

    def ops(self):
        return [op for op, _ in self.calls if op != "snapshot"]


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self.tmp.name,
                                     "ROGUE_PLAY_HOT": str(self.root / "hot")})
        env.start()
        self.addCleanup(env.stop)
        self.store = JobStore()
        self.broker = FakeBroker()
        self.launched = []
        self.script = "import time; time.sleep(20)"
        self.supervisor = Supervisor(self.store, cpu_job_cap=1, broker=self.broker,
                                     worker_factory=self.spawn, cancel_grace=0.02)
        self.addCleanup(self.supervisor.close)

    def spawn(self, row, env):
        self.launched.append((row, env))
        return subprocess.Popen([sys.executable, "-c", self.script], env=env,
                                start_new_session=True, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)

    def until(self, predicate, timeout=4):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self.supervisor.tick()
            if predicate():
                return
            time.sleep(0.01)
        self.fail("supervisor did not reach expected state")

    def test_store_schema_payload_default_and_cli_read(self):
        row = self.supervisor.enqueue("crawl", {"source": "overseer"}, priority=5)
        self.assertEqual(row["payload"], {"source": "overseer", "dry_run": True})
        self.assertEqual(JobStore(self.store.path).get(row["id"]), row)
        with self.store.connect() as db:
            self.assertEqual([r["name"] for r in db.execute("PRAGMA table_info(jobs)")],
                             ["id", "kind", "payload", "state", "priority", "created", "started",
                              "finished", "error", "gpu_request", "gpu_lease", "suspect",
                              "result", "progress", "status_text"])
            self.assertEqual(
                [r["name"] for r in db.execute("PRAGMA table_info(worker_processes)")],
                ["job_id", "pid", "identity", "token_hash"],
            )
            self.assertFalse(row["suspect"])
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0], "wal")
        from src.main import main
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["jobs"]), 0)
        self.assertEqual(json.loads(output.getvalue())["jobs"][0]["id"], row["id"])
        self.assertEqual(self.supervisor.enqueue("retain")["payload"], {"dry_run": True})
        self.assertEqual(self.supervisor.enqueue("retain", {"dry_run": False})["payload"],
                         {"dry_run": False})
        self.assertEqual(self.supervisor.enqueue("embed")["payload"], {})

    def test_invalid_requests_do_not_queue(self):
        for kind, payload, kwargs in [
            ("bad", {}, {}), ([], {}, {}), ("crawl", [], {}),
            ("crawl", {"dry_run": "false"}, {}), ("retain", {"dry_run": 0}, {}),
            ("frames", {}, {"priority": True}),
            ("enrich", {}, {"gpu_request": {"count": 1, "vram_gb": float("nan")}}),
            ("enrich", {}, {"gpu_request": {"count": True, "vram_gb": 8}}),
            ("enrich", {}, {"gpu_request": {"count": 1, "vram_gb": 8, "prefer": []}}),
        ]:
            with self.subTest(kind=kind, payload=payload, kwargs=kwargs), self.assertRaises(JobError):
                self.supervisor.enqueue(kind, payload, **kwargs)
        self.assertEqual(self.store.list(), [])

    def test_cpu_cap_priority_and_queued_cancellation(self):
        low = self.supervisor.enqueue("frames", priority=-1)
        high = self.supervisor.enqueue("crawl", priority=3)
        self.supervisor.tick()
        self.assertEqual(self.launched[0][0]["id"], high["id"])
        self.assertEqual(self.launched[0][1]["CUDA_VISIBLE_DEVICES"], "")
        token = self.launched[0][1]["ROGUE_PLAY_JOB_TOKEN"]
        digest = hashlib.sha256(token.encode("ascii")).hexdigest()
        with self.store.connect() as db:
            stored = db.execute(
                "SELECT token_hash FROM worker_processes WHERE job_id=?", (high["id"],)
            ).fetchone()["token_hash"]
        self.assertEqual(stored, digest)
        self.assertNotEqual(token, stored)
        self.assertEqual(self.store.get(low["id"])["state"], "queued")
        self.assertEqual(self.supervisor.cancel(low["id"])["state"], "cancelled")
        self.assertEqual(len(self.launched), 1)
        self.supervisor.cancel(high["id"])
        self.until(lambda: self.store.get(high["id"])["state"] == "cancelled")
        self.assertIsNotNone(self.store.get(high["id"])["finished"])

    @needs_host()
    def test_stub_worker_command_reads_row_and_succeeds(self):
        self.supervisor.worker_factory = self.supervisor._spawn
        row = self.supervisor.enqueue("crawl")
        self.until(lambda: self.store.get(row["id"])["state"] == "succeeded")
        result = self.store.get(row["id"])
        self.assertIsNotNone(result["started"])
        self.assertIsNone(result["error"])
        self.assertEqual(self.broker.calls, [])  # CPU work never probes a GPU.

    def test_failed_worker_and_failed_launch(self):
        self.script = "raise SystemExit(7)"
        row = self.supervisor.enqueue("frames")
        self.until(lambda: self.store.get(row["id"])["state"] == "failed")
        self.assertIn("7", self.store.get(row["id"])["error"])
        with patch.object(self.supervisor, "worker_factory", side_effect=FileNotFoundError):
            row = self.supervisor.enqueue("enrich", gpu_request={"count": 1, "vram_gb": 8})
            self.supervisor.tick()
        self.assertEqual(self.store.get(row["id"])["state"], "failed")
        self.assertFalse(self.broker.held)
        self.assertEqual(self.broker.ops(), ["request", "process_exited", "release"])

    def test_gpu_refusal_retries_without_blocking_cpu(self):
        gpu = self.supervisor.enqueue("enrich", gpu_request={"count": 1, "vram_gb": 8})
        cpu = self.supervisor.enqueue("frames")
        self.broker.refuse = True
        self.supervisor.tick()
        self.assertEqual(self.store.get(gpu["id"])["state"], "queued")
        self.assertIn("held", self.store.get(gpu["id"])["error"])
        self.assertEqual(self.store.get(cpu["id"])["state"], "running")
        # A refusal that does not change is recorded once, not on every tick.
        with patch.object(self.store, "update", wraps=self.store.update) as update:
            self.supervisor.tick()
            self.supervisor.tick()
        self.assertEqual([c for c in update.call_args_list if c.args[0] == gpu["id"]], [])
        self.broker.refuse = False
        self.supervisor.tick()
        self.assertEqual(self.store.get(gpu["id"])["state"], "running")
        self.assertEqual(self.launched[-1][1]["CUDA_VISIBLE_DEVICES"], "GPU-fake")
        self.supervisor.heartbeat(gpu["id"])
        self.assertEqual(self.broker.calls[-1][0], "heartbeat")

    def test_gpu_lease_waits_for_descendant_process_group_on_cancel(self):
        marker = self.root / "ready"
        prog = ("import signal,time; from pathlib import Path; "
                 "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                 f"Path({str(marker)!r}).write_text('ready'); time.sleep(20)")
        self.script = f"import subprocess,sys; subprocess.Popen([sys.executable, '-c', {prog!r}])"
        row = self.supervisor.enqueue("enrich", gpu_request={"count": 1, "vram_gb": 8})
        self.until(marker.exists)
        running = self.supervisor._running[row["id"]]
        running.process.wait(timeout=2)
        self.supervisor.tick()
        self.assertTrue(_group_alive(running.process.pid))
        self.assertEqual(self.store.get(row["id"])["state"], "running")
        self.assertTrue(self.broker.held)
        self.supervisor.cancel(row["id"])
        self.assertTrue(self.broker.held)
        self.until(lambda: self.store.get(row["id"])["state"] == "cancelled")
        self.assertFalse(_group_alive(running.process.pid))
        self.assertFalse(self.broker.held)
        self.assertEqual(self.broker.ops(), ["request", "process_exited", "release"])

    def test_restart_marks_running_interrupted_and_single_scheduler_lock(self):
        row = self.supervisor.enqueue("train")
        with self.assertRaises(JobError):
            Supervisor(JobStore(self.store.path))
        self.supervisor.close()
        self.store.update(row["id"], state="running", started="before restart")
        restarted = Supervisor(JobStore(self.store.path), broker=FakeBroker())
        self.addCleanup(restarted.close)
        recovered = restarted.store.get(row["id"])
        self.assertEqual(recovered["state"], "interrupted")
        self.assertEqual(recovered["started"], "before restart")
        self.assertIsNotNone(recovered["finished"])
        self.assertEqual(len(self.launched), 0)

    def test_restart_reaps_orphans_before_reusing_gpu(self):
        row = self.supervisor.enqueue("train", gpu_request={"count": 1, "vram_gb": 8})
        self.supervisor.close()
        marker = self.root / "orphan-ready"
        script = ("import signal,time; from pathlib import Path; "
                  "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
                  f"Path({str(marker)!r}).write_text('ready'); time.sleep(20)")
        process = subprocess.Popen([sys.executable, "-c", script], start_new_session=True)
        self.addCleanup(lambda: process.wait(timeout=2))
        self.addCleanup(lambda: os.killpg(process.pid, signal.SIGKILL) if _group_alive(process.pid) else None)
        deadline = time.monotonic() + 2
        while not marker.exists() and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertTrue(marker.exists())
        self.store.update(row["id"], state="running", gpu_lease={"lease_id": "old"})
        with self.store.connect() as db:
            db.execute(
                "INSERT INTO worker_processes (job_id, pid, identity, token_hash) "
                "VALUES (?, ?, ?, ?)",
                (row["id"], process.pid, _process_info(process.pid)[2], "ab" * 32),
            )
        self.supervisor = Supervisor(JobStore(self.store.path), broker=self.broker,
                                     worker_factory=self.spawn, cancel_grace=0.3)
        self.addCleanup(self.supervisor.close)
        queued = self.supervisor.enqueue("enrich", gpu_request={"count": 1, "vram_gb": 8})
        self.supervisor.tick()
        self.assertEqual(self.store.get(row["id"])["state"], "interrupted")
        self.assertEqual(self.store.get(queued["id"])["state"], "queued")
        self.assertEqual(self.broker.calls, [])
        self.until(lambda: self.store.get(queued["id"])["state"] == "running")
        process.wait(timeout=2)
        self.assertFalse(_group_alive(process.pid))

    def test_launch_failure_with_broken_broker_does_not_block_cpu(self):
        original = self.broker.call

        def failing_release(operation, **args):
            if operation == "process_exited":
                raise BrokerError("connection lost")
            return original(operation, **args)

        gpu = self.supervisor.enqueue("enrich", gpu_request={"count": 1, "vram_gb": 8})
        with patch.object(self.broker, "call", side_effect=failing_release), patch.object(
            self.supervisor, "worker_factory", side_effect=FileNotFoundError
        ):
            self.supervisor.tick()
        self.assertEqual(self.store.get(gpu["id"])["state"], "failed")
        self.assertIn("release unavailable", self.store.get(gpu["id"])["error"])
        cpu = self.supervisor.enqueue("frames")
        self.supervisor.tick()
        self.assertEqual(self.store.get(cpu["id"])["state"], "running")

    def test_close_does_not_start_queued_jobs(self):
        a = self.supervisor.enqueue("frames")
        b = self.supervisor.enqueue("frames")
        self.supervisor.tick()
        self.supervisor.close()
        self.assertEqual(self.store.get(a["id"])["state"], "cancelled")
        self.assertEqual(self.store.get(b["id"])["state"], "queued")
        self.assertEqual(len(self.launched), 1)

    @needs_host()
    def test_http_permissions_dry_run_and_art_routes(self):
        overseer = bootstrap_overseer("overseer")
        partner = save_account("partner", "partner")["token"]
        server = serve(port=0, supervisor=self.supervisor)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"

        def call(method, path, payload=None, token=partner):
            data = json.dumps(payload).encode() if payload is not None else None
            request = urllib.request.Request(base + path, data=data, method=method,
                                             headers={"Authorization": "Bearer " + token})
            try:
                response = urllib.request.urlopen(request)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                return response.status, json.load(response)

        for kind in ("train", "eval", "sweep", "asset", "retain"):
            self.assertEqual(call("POST", "/jobs/pipeline", {"kind": kind, "confirm": True})[0], 403)
        self.assertEqual(call("POST", "/jobs/pipeline", {"kind": "train"}, overseer)[0], 400)
        status, job = call("POST", "/jobs/pipeline", {"kind": "train", "confirm": True}, overseer)
        self.assertEqual(status, 201)
        path = "/jobs/pipeline/" + job["id"]
        self.assertEqual(call("GET", path)[0], 200)
        self.assertEqual(call("POST", path + "/cancel")[0], 403)
        self.assertEqual(call("POST", path + "/cancel", token=overseer)[0], 200)
        status, crawl = call("POST", "/jobs/pipeline", {"kind": "crawl"})
        self.assertEqual(status, 201)
        self.assertTrue(crawl["payload"]["dry_run"])
        self.assertEqual(call("GET", "/jobs/pipeline")[0], 200)
        self.assertEqual(call("GET", "/jobs")[0], 200)
        status, art = call("POST", "/jobs", {"workflow": "card_art", "prompt": "wooden dummy", "seed": 2})
        self.assertEqual(status, 201)
        self.assertEqual(call("GET", "/jobs/" + art["id"])[0], 200)
        self.assertEqual(call("GET", "/jobs/pipeline/" + "0" * 32)[0], 404)
        audit = (self.root / "hot/audit.jsonl").read_text()
        self.assertIn('"outcome": "403"', audit)
        self.assertNotIn(overseer, audit)

    def test_list_newest_first(self):
        older = self.supervisor.enqueue("frames")
        newer = self.supervisor.enqueue("crawl")
        listed = self.store.list(newest_first=True)
        self.assertEqual([row["id"] for row in listed], [newer["id"], older["id"]])
        queued = self.store.list("queued")
        self.assertEqual(queued[0]["id"], older["id"])
        overseer = bootstrap_overseer("overseer")
        server = serve(port=0, supervisor=self.supervisor)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        request = urllib.request.Request(
            f"http://127.0.0.1:{server.server_port}/jobs/pipeline",
            headers={"Authorization": "Bearer " + overseer},
        )
        with urllib.request.urlopen(request) as response:
            body = json.load(response)
        self.assertEqual([row["id"] for row in body["jobs"]], [newer["id"], older["id"]])

    def test_stale_lease_marks_suspect_and_blocks_placement(self):
        gpu = self.supervisor.enqueue("enrich", gpu_request={"count": 1, "vram_gb": 8})
        self.supervisor.tick()
        self.assertEqual(self.store.get(gpu["id"])["state"], "running")
        self.broker.stale = True
        waiting = self.supervisor.enqueue("train", gpu_request={"count": 1, "vram_gb": 8})
        cpu = self.supervisor.enqueue("frames")
        self.supervisor.tick()
        self.assertTrue(self.store.get(gpu["id"])["suspect"])
        self.assertEqual(self.store.get(waiting["id"])["state"], "queued")
        self.assertEqual(self.store.get(cpu["id"])["state"], "running")
        self.supervisor.heartbeat(gpu["id"])
        self.assertFalse(self.store.get(gpu["id"])["suspect"])
        self.broker.stale = True
        self.supervisor.tick()
        self.assertTrue(self.store.get(gpu["id"])["suspect"])
        self.supervisor.cancel(gpu["id"])
        self.until(lambda: self.store.get(gpu["id"])["state"] == "cancelled")
        self.broker.stale = False
        self.supervisor.tick()
        self.assertEqual(self.store.get(waiting["id"])["state"], "running")

    def test_heartbeat_route_accepts_only_the_job_token(self):
        overseer = bootstrap_overseer("overseer")
        partner = save_account("partner", "partner")["token"]
        gpu = self.supervisor.enqueue("enrich", gpu_request={"count": 1, "vram_gb": 8})
        self.supervisor.tick()
        job_token = self.launched[-1][1]["ROGUE_PLAY_JOB_TOKEN"]
        server = serve(port=0, supervisor=self.supervisor)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        path = f"/jobs/pipeline/{gpu['id']}/heartbeat"
        base = f"http://127.0.0.1:{server.server_port}"

        def post(token):
            request = urllib.request.Request(
                base + path, data=b"{}", method="POST",
                headers={"Authorization": "Bearer " + token,
                         "Content-Type": "application/json"},
            )
            try:
                response = urllib.request.urlopen(request)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                return response.status, json.load(response)

        self.assertEqual(post(overseer)[0], 401)
        self.assertEqual(post(partner)[0], 401)
        self.assertEqual(post("not-the-job-token")[0], 401)
        status, body = post(job_token)
        self.assertEqual(status, 200)
        self.assertEqual(body.get("state"), "active")
        self.assertIn("heartbeat", [op for op, _ in self.broker.calls])
        request = urllib.request.Request(base + path, data=b"{}", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(request)
        self.assertEqual(err.exception.code, 401)
        err.exception.close()  # else only the garbage collector closes its socket, in a later test

    def test_control_never_imports_pipeline_package(self):
        # One exception (overseer's call, 2026-12-01): the stdlib-only shared contracts.
        # pipeline/test/core/test_contracts.py keeps that package free of third-party imports.
        allowed = "pipeline.src.core.contracts"
        for path in (REPO_ROOT / "control/src").rglob("*.py"):
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    modules = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    base = node.module or ""
                    # "from pipeline.src.core import contracts" names the allowed module too.
                    modules = [f"{base}.{a.name}" for a in node.names] if base == "pipeline.src.core" else [base]
                else:
                    modules = []
                for m in modules:
                    if m == allowed or m.startswith(allowed + "."):
                        continue
                    self.assertFalse(m.startswith(("rogue_play_pipeline", "pipeline")), (path, m))


class BrokerBridgeTests(unittest.TestCase):
    @needs_host()
    def test_real_pool_in_child_uses_fake_inventory_and_exit_guard(self):
        with tempfile.TemporaryDirectory() as root:
            code = ("import sys; from pipeline.src.inventory import LeasePool,devices_from_csv; "
                    "from pipeline.src.inventory.broker import serve; "
                    "serve(LeasePool(devices_from_csv('GPU-fake, NVIDIA GeForce RTX 3090 Ti, 24576 MiB\\n')), "
                    "sys.stdin,sys.stdout)")
            broker = GpuBroker(Path(root) / "jobs.sqlite3", command=[*pipeline_command()[:1], "-c", code])
            self.addCleanup(broker.close)
            lease = broker.call("request", spec={"count": 1, "vram_gb": 8})
            self.assertEqual(lease["cuda_visible_devices"], "GPU-fake")
            with self.assertRaises(BrokerError):
                broker.call("release", lease_id=lease["lease_id"])
            with self.assertRaises(BrokerError):
                broker.call("request", spec={"count": 1, "vram_gb": 8})
            broker.call("heartbeat", lease_id=lease["lease_id"])
            broker.call("process_exited", lease_id=lease["lease_id"])
            broker.call("release", lease_id=lease["lease_id"])
            self.assertEqual(broker.call("snapshot")["leases"], [])

    @needs_host()
    def test_broken_broker_is_not_restarted(self):
        with tempfile.TemporaryDirectory() as root:
            broker = GpuBroker(Path(root) / "jobs.sqlite3", command=[sys.executable, "-c", "pass"])
            self.addCleanup(broker.close)
            with self.assertRaises(BrokerError):
                broker.call("snapshot")
            pid = broker.process.pid
            with self.assertRaises(BrokerError):
                broker.call("snapshot")
            self.assertEqual(broker.process.pid, pid)


if __name__ == "__main__":
    unittest.main()
