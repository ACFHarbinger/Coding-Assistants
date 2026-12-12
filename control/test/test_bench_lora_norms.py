# Ported from Project-Dark-Star control/src/training/norms.py at 7d720ab; adapted for Rogue Play.
"""Bench Lab: ``GET /research/bench/training/<name>/norms`` (LoRA layer norms per epoch).

Synthetic training runs in a tmp dir; the checkpoint is a hand-written safetensors file
(json header + float32 bytes, stdlib only). The real pipeline module runs as a subprocess
with the test interpreter (needs numpy); no torch, no GPU.
"""

from __future__ import annotations

import json
import os
import struct
import sys
import unittest
import urllib.error
import urllib.request
from array import array
from pathlib import Path
from unittest.mock import patch

from src.dashboard.bench import lora_norms
from src.dashboard.bench import training as bt
from src.server import serve
from src.server.accounts import bootstrap_overseer
from src.shared.errors import JobError

from test_bench_runs import BenchBase
from rp_host import needs_host

try:
    import numpy  # noqa: F401
    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False


def tiny_lora() -> bytes:
    """One kohya pair whose product is rank 1: down (2, 3) row 0 = 1, up (2, 2) column 0 = 1."""
    if sys.byteorder != "little":
        raise unittest.SkipTest("test encoder writes host floats")
    down = [1.0, 1.0, 1.0, 0.0, 0.0, 0.0]
    up = [1.0, 0.0, 1.0, 0.0]
    raw_down, raw_up = array("f", down).tobytes(), array("f", up).tobytes()
    header = {"m.lora_down.weight": {"dtype": "F32", "shape": [2, 3], "data_offsets": [0, len(raw_down)]},
              "m.lora_up.weight": {"dtype": "F32", "shape": [2, 2],
                                   "data_offsets": [len(raw_down), len(raw_down) + len(raw_up)]}}
    head = json.dumps(header).encode()
    return struct.pack("<Q", len(head)) + head + raw_down + raw_up


class NormsRouteTests(BenchBase):
    def setUp(self) -> None:
        super().setUp()
        train = Path(self.tmp) / "training"
        train.mkdir()
        self.run = bt.write_demo_run(train / "demo")
        env = patch.dict(os.environ, {"ROGUE_PLAY_TRAINING_RUNS": str(train),
                                      "ROGUE_PLAY_HPO_RUNS": str(Path(self.tmp) / "hpo_empty")})
        env.start()
        self.addCleanup(env.stop)
        self.command = [sys.executable, "-m", lora_norms.MODULE]
        self.token = bootstrap_overseer("test-overseer")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.url = f"http://{host}:{port}"

    def _get(self, path: str, auth: bool = True):
        req = urllib.request.Request(self.url + path, headers={"Authorization": "Bearer " + self.token} if auth else {})
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read()
        except urllib.error.HTTPError as exc:
            body = exc.read()
            exc.close()
            return exc.code, "", body

    @needs_host()
    def test_route_returns_epochs(self):
        if not HAVE_NUMPY:
            self.skipTest("numpy is needed by the pipeline norms module")
        (self.run / "rp-000002.safetensors").write_bytes(tiny_lora())
        (self.run / "rp.safetensors").write_bytes(tiny_lora())
        with patch.object(lora_norms, "pipeline_command", return_value=[sys.executable, "-m", "pipeline.src"]):
            status, ctype, body = self._get("/research/bench/training/demo/norms")
        self.assertEqual(status, 200, body)
        self.assertEqual(ctype, "application/json; charset=utf-8")
        data = json.loads(body)
        self.assertEqual(data["name"], "demo")
        self.assertIn("do not pick an epoch", data["warning"])
        self.assertEqual([(e["file"], e["epoch"], e["final"]) for e in data["epochs"]],
                         [("rp-000002.safetensors", 2, False), ("rp.safetensors", None, True)])
        layer = data["epochs"][0]["layers"][0]
        self.assertEqual(layer["name"], "m")
        self.assertAlmostEqual(layer["stable_rank"], 1.0, places=6)
        self.assertAlmostEqual(layer["norm"], 6 ** 0.5, places=5)

    def test_route_needs_auth_and_known_run(self):
        status, _, _ = self._get("/research/bench/training/demo/norms", auth=False)
        self.assertIn(status, (401, 403))
        status, _, _ = self._get("/research/bench/training/nope/norms")
        self.assertEqual(status, 404)

    @needs_host("pipeline/src/train/lora/norms.py")
    def test_no_checkpoints_is_empty(self):
        if not HAVE_NUMPY:
            self.skipTest("numpy is needed by the pipeline norms module")
        data = lora_norms.get_norms("demo", command=self.command)
        self.assertEqual(data["epochs"], [])

    def test_symlink_run_is_refused(self):
        link = Path(os.environ["ROGUE_PLAY_TRAINING_RUNS"]) / "linked"
        os.symlink(self.run, link)
        with self.assertRaises(JobError) as ctx:
            lora_norms.get_norms("linked", command=self.command)
        self.assertEqual(ctx.exception.status, 404)
        with self.assertRaises(JobError):
            lora_norms.get_norms("../demo", command=self.command)

    def test_subprocess_failure_maps_to_job_error(self):
        with self.assertRaises(JobError) as ctx:
            lora_norms.get_norms("demo", command=[sys.executable, "-c", "import sys; sys.exit(2)"])
        self.assertEqual(ctx.exception.status, 400)
        with self.assertRaises(JobError) as ctx:
            lora_norms.get_norms("demo", command=[sys.executable, "-c", "print('not json')"])
        self.assertEqual(ctx.exception.status, 500)

    def test_demo_run_still_analyses(self):
        self.assertIn("curves", bt.get_training("demo"))


if __name__ == "__main__":
    unittest.main()
