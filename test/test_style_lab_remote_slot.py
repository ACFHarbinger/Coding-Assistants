"""Unit tests for remote GPU slot support in ``harness/src/style_lab/``."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from typing import Self

from harness.src.style_lab import gpu_slot as gs
from harness.src.style_lab import lab_paths, run_t1_baseline

QUIET = {"announce": lambda m: None, "poll": 0.02}


class _FakeResp:
    def __init__(self, body: bytes) -> None:
        self._buf = io.BytesIO(body)

    def read(self, n: int = -1) -> bytes:
        return self._buf.read(n)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


class RemoteSlotTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        env = {"ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp), "AGENT": "tester", "ROGUE_PLAY_HOT": str(self.tmp / "hot")}
        p = patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        for key in (
            "ROGUE_PLAY_GPU_POOL",
            "ROGUE_PLAY_GPU_SLOT",
            "ROGUE_PLAY_GPU_LOCK_HELD",
            "ROGUE_PLAY_BUDGET_USD",
            "ROGUE_PLAY_REMOTE_SLOT",
            "ROGUE_PLAY_REMOTE_READY_JSON",
            "COMFYUI_OUTPUT_DIR",
            "CUDA_VISIBLE_DEVICES",
        ):
            os.environ.pop(key, None)

    def test_parses_named_remote_line_shorthand_and_json_pool(self) -> None:
        lab_dir = self.tmp / "_claude_lab"
        lab_dir.mkdir(parents=True, exist_ok=True)
        pool_txt = lab_dir / "gpu_pool.txt"
        pool_txt.write_text(
            "http://127.0.0.1:8188=0\n"
            "gcp-spot-0 = http://127.0.0.1:9188 remote=true host=rp-comfy-spot-1 ready=/tmp/r.json\n",
            encoding="utf-8",
        )
        slots = lab_paths.gpu_slots()
        self.assertEqual(len(slots), 2)
        self.assertFalse(slots[0]["remote"])
        self.assertTrue(slots[1]["remote"])
        self.assertEqual(slots[1]["name"], "gcp-spot-0")
        self.assertEqual(slots[1]["host"], "rp-comfy-spot-1")
        self.assertEqual(slots[1]["ready_path"], "/tmp/r.json")
        self.assertEqual(slots[1]["lock"].name, "gpu-remote-gcp-spot-0.lock")

        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9189=remote:spot-b"}):
            (rs,) = lab_paths.gpu_slots()
            self.assertTrue(rs["remote"])
            self.assertEqual(rs["name"], "spot-b")

        pool_json = lab_dir / "gpu_pool.json"
        pool_json.write_text(
            json.dumps([
                {"url": "http://127.0.0.1:8188", "cuda": "0", "remote": False},
                {"url": "http://127.0.0.1:9190", "remote": True, "name": "gcp-spot-1", "host": "vm-1"},
            ]),
            encoding="utf-8",
        )
        jslots = lab_paths.gpu_slots()
        self.assertEqual(len(jslots), 2)
        self.assertTrue(jslots[1]["remote"])
        self.assertEqual(jslots[1]["host"], "vm-1")

    def test_remote_slot_requires_positive_budget_and_leases_exclusively(self) -> None:
        pool_txt = self.tmp / "_claude_lab" / "gpu_pool.txt"
        pool_txt.parent.mkdir(parents=True, exist_ok=True)
        pool_txt.write_text(
            "http://127.0.0.1:8188=0\n"
            "gcp-spot-0 = http://127.0.0.1:9188 remote=true host=rp-spot-1\n",
            encoding="utf-8",
        )
        with self.assertRaises(ValueError), gs.gpu_slot("gcp-spot-0", **QUIET):
            pass
        with self.assertRaises(ValueError), gs.gpu_slot("gcp-spot-0", budget_usd=0.0, **QUIET):
            pass

        events: list[str] = []
        with gs.gpu_slot("gcp-spot-0", purpose="parity gate", budget_usd=15.0, **QUIET) as slot:
            self.assertTrue(slot["remote"])
            holder = json.loads(gs.holder_file(slot).read_text(encoding="utf-8"))
            self.assertEqual(holder["host"], "rp-spot-1")
            self.assertTrue(holder["remote"])
            self.assertEqual(holder["budget_usd"], 15.0)

            def waiter() -> None:
                with gs.gpu_slot("gcp-spot-0", purpose="second job", budget_usd=10.0, **QUIET):
                    events.append("second")

            t = threading.Thread(target=waiter)
            t.start()
            time.sleep(0.15)
            self.assertEqual(events, [])
            events.append("first_done")
        t.join(5)
        self.assertEqual(events, ["first_done", "second"])

    def test_auto_acquire_skips_remote_unless_include_remote(self) -> None:
        with patch.dict(
            os.environ,
            {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9188=remote:gcp-0,http://127.0.0.1:8188=0"},
        ):
            hold, slot = lab_paths.acquire_slot(poll=0.02, announce=lambda _: None)
            self.assertFalse(slot["remote"])
            self.assertEqual(slot["url"], "http://127.0.0.1:8188")
            hold.release()

    def test_slot_env_and_fetch_output_force_view_for_remote(self) -> None:
        remote_slot = {
            "index": 1,
            "name": "gcp-spot-0",
            "url": "http://127.0.0.1:9188",
            "cuda": None,
            "remote": True,
            "host": "rp-spot-1",
            "lock": self.tmp / "remote.lock",
        }
        base_env = {
            "COMFYUI_OUTPUT_DIR": str(self.tmp / "local_out"),
            "CUDA_VISIBLE_DEVICES": "0",
        }
        renv = lab_paths.slot_env(remote_slot, base_env)
        self.assertEqual(renv["COMFYUI_URL"], "http://127.0.0.1:9188")
        self.assertEqual(renv["ROGUE_PLAY_REMOTE_SLOT"], "1")
        self.assertNotIn("COMFYUI_OUTPUT_DIR", renv)
        self.assertNotIn("CUDA_VISIBLE_DEVICES", renv)

        dest = self.tmp / "fetched.png"
        with patch.dict(os.environ, {**renv, "COMFYUI_OUTPUT_DIR": str(self.tmp / "missing_local")}), patch(
            "urllib.request.urlopen",
            return_value=_FakeResp(b"PNGDATA"),
        ) as mock_open:
            run_t1_baseline.fetch_output({"filename": "x.png", "subfolder": ""}, dest)
            self.assertEqual(dest.read_bytes(), b"PNGDATA")
            self.assertIn("/view?filename=x.png", mock_open.call_args.args[0])

    def test_ready_json_provenance_and_remote_slot_record(self) -> None:
        ready_file = self.tmp / "READY.json"
        ready_file.write_text(
            json.dumps({
                "host": "rp-comfy-spot-1",
                "gpu_name": "NVIDIA L4",
                "comfy_commit": "abc123",
                "ready_sha256": "deadbeef" * 8,
            }),
            encoding="utf-8",
        )
        slot = {
            "index": 2,
            "name": "gcp-spot-0",
            "url": "http://127.0.0.1:9188",
            "cuda": None,
            "remote": True,
            "host": "rp-comfy-spot-1",
            "ready_path": str(ready_file),
        }
        ready = lab_paths.read_ready_info(slot)
        self.assertIsNotNone(ready)
        rec = lab_paths.slot_record(slot, "dynamic", ready=ready)
        self.assertTrue(rec["remote"])
        self.assertEqual(rec["host"], "rp-comfy-spot-1")
        self.assertEqual(rec["gpu_name"], "NVIDIA L4")
        self.assertEqual(rec["ready_sha256"], "deadbeef" * 8)

        local_rec = lab_paths.slot_record({"index": 0, "url": "http://127.0.0.1:8188", "cuda": "0"}, "dynamic")
        self.assertEqual(
            local_rec,
            {"index": 0, "url": "http://127.0.0.1:8188", "cuda": "0", "render_mode": "dynamic"},
        )


if __name__ == "__main__":
    unittest.main()
