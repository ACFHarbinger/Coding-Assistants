"""Tests for Workbench L2 launch & monitor (control/src/dashboard/bridge/jobs/).

Uses a fake child script, tmp workbench root, tmp hot folder (GPU locks) and tmp bus file:
never touches real GPUs, ComfyUI, or the real agent bus.
"""

from __future__ import annotations

import os
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.fsm import WORKBENCH_RUN_MACHINE, read_records, replay, verify
from src.dashboard.bridge import jobs as wb
from src.server import routes
from src.shared.errors import JobError

from common import gpu_lock
from rp_host import needs_host

FAKE_WORKER = textwrap.dedent("""\
    import json, os, signal, sys, time
    from pathlib import Path

    mode = sys.argv[1]
    sleep_s = float(sys.argv[2]) if len(sys.argv) > 2 else 0.02
    rdir = Path(os.environ["ROGUE_PLAY_WORKBENCH_RUN_DIR"])

    def _sigterm(_signum, _frame):
        print("[workbench] received SIGTERM", flush=True)
        sys.exit(143)

    signal.signal(signal.SIGTERM, _sigterm)

    print(f"starting mode={mode} gpu_slot={os.environ.get('ROGUE_PLAY_GPU_SLOT', '')} held={os.environ.get('ROGUE_PLAY_GPU_LOCK_HELD', '')} cuda={os.environ.get('CUDA_VISIBLE_DEVICES', '')}", flush=True)
    print(json.dumps({"step": 1, "loss": 0.91, "lr": 1e-4}), flush=True)
    print("[workbench] metric step=2 loss=0.54 val_loss=0.60", flush=True)
    ckpt_dir = rdir / "checkpoints"
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    ckpt1 = ckpt_dir / "step_001.safetensors"
    ckpt1.write_bytes(b"fake-ckpt-1")
    print(json.dumps({"checkpoint": str(ckpt1), "step": 1, "metric": 0.91}), flush=True)
    ckpt2 = ckpt_dir / "step_002.safetensors"
    ckpt2.write_bytes(b"fake-ckpt-2")
    time.sleep(sleep_s)
    if mode == "fail":
        print("boom", flush=True)
        sys.exit(3)
    print("finished ok", flush=True)
""")


class WorkbenchRunsTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.script = self.tmp / "fake_worker.py"
        self.script.write_text(FAKE_WORKER, encoding="utf-8")
        self.bus = self.tmp / "AGENT_BUS.md"
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOT": str(self.tmp / "hot"),
                                      "ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9=0,http://127.0.0.1:10=1"})
        env.start()
        self.addCleanup(env.stop)
        self.sleep_map: dict[str, str] = {"default": "0.02"}
        self.mgr = self._make_manager()

    def _make_manager(self) -> wb.WorkbenchRunManager:
        def cmd(run: dict, _rdir: Path) -> list[str]:
            mode = "fail" if run["name"].startswith("fail") else run["kind"]
            sleep_s = self.sleep_map.get(run["name"], self.sleep_map["default"])
            return [sys.executable, str(self.script), mode, sleep_s]

        return wb.WorkbenchRunManager(
            root=self.tmp / "workbench",
            command=cmd,
            bus_path=self.bus,
            bus_audit=True,
            lock_poll=0.02,
        )

    def _path_of(self, run_id: str) -> list[str | None]:
        rows = [
            r
            for r in read_records(self.mgr.transition_log.path)
            if r["entity"] == run_id and r["kind"] == "transition"
        ]
        return [rows[0]["from"], *[r["to"] for r in rows]] if rows else []

    def test_cpu_solver_run_streams_logs_metrics_checkpoints_and_fsm(self) -> None:
        run = self.mgr.submit({"kind": "solver", "name": "alns_v1", "agent": "gemini", "gpu": False})
        done = self.mgr.wait(run["id"])
        self.assertEqual(done["status"], "done")
        self.assertEqual(done["returncode"], 0)
        self.assertFalse(done["gpu"])
        self.assertIsNone(done["gpu_slot"])
        self.assertEqual(self._path_of(run["id"]), [None, "queued", "running", "done"])
        self.assertFalse(self.bus.exists())  # CPU run does not emit GPU CLAIM/RELEASE

        # Logs, metrics (JSON + prefix), and checkpoints (emitted + scanned)
        self.assertGreaterEqual(len(done["logs"]), 4)
        self.assertEqual(len(done["metrics"]), 2)
        self.assertEqual(done["metrics"][0]["step"], 1)
        self.assertAlmostEqual(done["metrics"][0]["values"]["loss"], 0.91)
        self.assertEqual(done["metrics"][1]["step"], 2)
        self.assertAlmostEqual(done["metrics"][1]["values"]["val_loss"], 0.60)
        self.assertEqual(len(done["checkpoints"]), 2)

        # Incremental cursors return only new entries
        delta = self.mgr.get(
            run["id"],
            since_log=done["next_log_seq"],
            since_metric=1,
            since_checkpoint=1,
        )
        self.assertEqual(delta["logs"], [])
        self.assertEqual(len(delta["metrics"]), 1)
        self.assertEqual(delta["metrics"][0]["step"], 2)
        self.assertEqual(len(delta["checkpoints"]), 1)

        # FSM hash chain verifies cleanly
        ver = verify(self.mgr.transition_log.path, machines={"workbench_run": WORKBENCH_RUN_MACHINE})
        self.assertTrue(ver.ok, ver)
        self.assertEqual(replay(self.mgr.transition_log.path, "workbench_run")[run["id"]], "done")

    @needs_host()
    def test_gpu_train_run_follows_claim_and_release_rules(self) -> None:
        run = self.mgr.submit({"kind": "train", "name": "lora_r1", "agent": "gemini", "gpu": True, "gpu_slot": 1})
        done = self.mgr.wait(run["id"])
        self.assertEqual(done["status"], "done")
        self.assertEqual(self._path_of(run["id"]), [None, "queued", "waiting_gpu", "running", "done"])

        # Child saw the slot, the held claim and only that card
        joined = "\n".join(row["line"] for row in done["logs"])
        self.assertIn("gpu_slot=1 held=1 cuda=1", joined)

        # Sidecar cleaned up after release
        self.assertTrue(gpu_lock.lock_path(1).exists())
        self.assertFalse(gpu_lock.holder_path(1).exists())
        self.assertFalse(gpu_lock.is_held(1))

        # Bus audit contains matching CLAIM and RELEASE lines
        bus_text = self.bus.read_text(encoding="utf-8")
        self.assertIn(f"CLAIM: GPU slot 1, workbench run {run['id']} (train lora_r1)", bus_text)
        self.assertIn(f"RELEASE: GPU slot 1, workbench run {run['id']} (status=done)", bus_text)

    @needs_host()
    def test_a_slot_locks_the_card_the_pool_gives_it(self) -> None:
        # A pool listing only the second card: its slot 0 is CUDA device 1, not device 0.
        self.sleep_map["card"] = "0.5"
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:10=1"}):
            run = self.mgr.submit({"kind": "train", "name": "card", "agent": "gemini", "gpu": True, "gpu_slot": 0})
            deadline = time.time() + 10
            while self.mgr.get(run["id"])["status"] != "running" and time.time() < deadline:
                time.sleep(0.01)
            held = (gpu_lock.is_held(0), gpu_lock.is_held(1))
            record = gpu_lock.read_holder(1)
            done = self.mgr.wait(run["id"])
        self.assertEqual(held, (False, True))
        self.assertEqual((record["cuda"], record["slot"], record["run_id"], record["holder"]),
                         ("1", 0, run["id"], "gemini"))
        self.assertIn("cuda=1", "\n".join(row["line"] for row in done["logs"]))

    def test_a_remote_slot_fails_the_run_instead_of_running_unlocked(self) -> None:
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9=remote:spot"}):
            run = self.mgr.submit({"kind": "train", "name": "far", "agent": "gemini", "gpu": True, "gpu_slot": 0})
            done = self.mgr.wait(run["id"])
        self.assertEqual(done["status"], "failed")
        self.assertIsNone(done["returncode"])

    @needs_host()
    def test_failure_path_releases_gpu_slot(self) -> None:
        run = self.mgr.submit({"kind": "finetune", "name": "fail_run", "agent": "gemini", "gpu": True, "gpu_slot": 0})
        done = self.mgr.wait(run["id"])
        self.assertEqual(done["status"], "failed")
        self.assertEqual(done["returncode"], 3)
        self.assertEqual(self._path_of(run["id"]), [None, "queued", "waiting_gpu", "running", "failed"])
        self.assertFalse(gpu_lock.holder_path(0).exists())
        bus_text = self.bus.read_text(encoding="utf-8")
        self.assertIn(f"RELEASE: GPU slot 0, workbench run {run['id']} (status=failed)", bus_text)

    @needs_host()
    def test_stop_running_and_waiting_gpu_runs(self) -> None:
        self.sleep_map["slow_gpu"] = "15"
        self.sleep_map["queued_gpu"] = "15"
        first = self.mgr.submit({"kind": "train", "name": "slow_gpu", "agent": "gemini", "gpu": True, "gpu_slot": 0})
        deadline = time.time() + 10
        while self.mgr.get(first["id"])["status"] != "running" and time.time() < deadline:
            time.sleep(0.02)
        self.assertEqual(self.mgr.get(first["id"])["status"], "running")

        second = self.mgr.submit({"kind": "train", "name": "queued_gpu", "agent": "gemini", "gpu": True, "gpu_slot": 0})
        deadline = time.time() + 10
        while self.mgr.get(second["id"])["status"] != "waiting_gpu" and time.time() < deadline:
            time.sleep(0.02)
        self.assertEqual(self.mgr.get(second["id"])["status"], "waiting_gpu")

        self.mgr.stop(second["id"])
        self.mgr.stop(first["id"])
        s2 = self.mgr.wait(second["id"], timeout=10)
        s1 = self.mgr.wait(first["id"], timeout=10)
        self.assertEqual(s2["status"], "cancelled")
        self.assertEqual(s1["status"], "cancelled")
        ver = verify(self.mgr.transition_log.path, machines={"workbench_run": WORKBENCH_RUN_MACHINE})
        self.assertTrue(ver.ok, ver)

    def test_comfyui_requires_overseer_approval_unless_dry_run(self) -> None:
        with self.assertRaises(JobError) as ctx:
            wb.normalize_run_request({"kind": "comfyui", "name": "shot1"})
        self.assertEqual(ctx.exception.status, 403)

        ok_dry = wb.normalize_run_request({"kind": "comfyui", "name": "shot1", "dry_run": True})
        self.assertEqual(ok_dry["kind"], "comfyui")
        self.assertTrue(ok_dry["dry_run"])

        ok_approved = wb.normalize_run_request({"kind": "comfyui", "name": "shot1", "approved_by_overseer": True})
        self.assertTrue(ok_approved["approved_by_overseer"])

    def test_l3_workbench_run_spec_normalization(self) -> None:
        ml_req = wb.normalize_run_request({"schema": "rp-workbench-run@1", "mode": "ml_model", "name": "mlp_net"})
        self.assertEqual(ml_req["kind"], "train")
        self.assertTrue(ml_req["gpu"])
        self.assertIsNotNone(ml_req["spec"])

        solver_req = wb.normalize_run_request({"schema": "rp-workbench-run@1", "mode": "solver", "name": "vrp_alns"})
        self.assertEqual(solver_req["kind"], "solver")
        self.assertFalse(solver_req["gpu"])

    def test_api_routing_and_filters(self) -> None:
        self.assertTrue(routes.claims("GET", "/workbench/runs"))
        self.assertTrue(routes.claims("POST", "/workbench/runs"))
        self.assertTrue(routes.claims("GET", "/workbench/runs/transitions"))
        self.assertTrue(routes.claims("GET", "/workbench/runs/0123456789abcdef"))
        self.assertTrue(routes.claims("GET", "/workbench/runs/0123456789abcdef/logs"))
        self.assertTrue(routes.claims("GET", "/workbench/runs/0123456789abcdef/metrics"))
        self.assertTrue(routes.claims("GET", "/workbench/runs/0123456789abcdef/checkpoints"))
        self.assertTrue(routes.claims("POST", "/workbench/runs/0123456789abcdef/stop"))
        self.assertFalse(routes.claims("DELETE", "/workbench/runs"))

        with patch.object(wb.manager, "_DEFAULT_MANAGER", self.mgr):
            code, created, _ = routes.handle(
                "POST", "/workbench/runs", {}, {"kind": "solver", "name": "api_run", "gpu": False}, b"", None
            )
            self.assertEqual(code, 201)
            rid = created["id"]
            self.mgr.wait(rid)

            code, listed, _ = routes.handle("GET", "/workbench/runs", {"kind": ["solver"]}, None, b"", None)
            self.assertEqual(code, 200)
            self.assertEqual([r["id"] for r in listed["runs"]], [rid])

            code, logs, _ = routes.handle("GET", f"/workbench/runs/{rid}/logs", {"since": ["0"]}, None, b"", None)
            self.assertEqual(code, 200)
            self.assertGreaterEqual(len(logs["lines"]), 4)

            code, trans, _ = routes.handle("GET", "/workbench/runs/transitions", {}, None, b"", None)
            self.assertEqual(code, 200)
            self.assertTrue(trans["ok"])


if __name__ == "__main__":
    unittest.main()
