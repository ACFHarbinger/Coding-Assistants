"""Stitch workspace routes: overseer-only, path rules, versioned adjustments, rerun.

The stitched output is real: a synthetic overlapping pan is run through
``pipeline.src.anim.job.run`` in a subprocess (needs numpy + Pillow; skipped
when no such interpreter is found).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

from src.dashboard.review import extract as extract_dashboard
from src.server import routes, serve
from src.server.accounts import bootstrap_overseer, save_account
from src.supervise.store import JobStore
from src.supervise.supervisor import Supervisor
from rp_host import HOST as REPO_ROOT, needs_host  # pipeline/ is the host's

_MAKE = r'''
import json, sys
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
frames_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
frames_dir.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)
W, H, FW, STEP = 640, 240, 320, 48
img = Image.fromarray((np.linspace(0, 255, W)[None, :, None] * np.ones((H, 1, 3))).astype(np.uint8))
d = ImageDraw.Draw(img)
for _ in range(120):
    x, y = int(rng.integers(0, W)), int(rng.integers(0, H)); r = int(rng.integers(6, 30))
    col = tuple(int(c) for c in rng.integers(0, 255, 3))
    (d.ellipse if rng.random() < .5 else d.rectangle)([x, y, x + r, y + r], fill=col, outline=(0, 0, 0))
a = np.asarray(img.filter(ImageFilter.GaussianBlur(0.8)))
paths = []
for i in range(4):
    p = frames_dir / f"f{i:02d}.png"
    Image.fromarray(a[:, i * STEP: i * STEP + FW]).save(p); paths.append(str(p))
from pipeline.src.anim.job import run
print(json.dumps(run({"inputs": paths, "mode": "panorama", "pan_engine": "asp", "pan_mode": "skip",
                      "out_dir": str(out_dir), "stem": "synth", "catalog": False}), default=str))
'''


def _python_with_numpy() -> str | None:
    candidates = [
        Path(os.environ.get("ROGUE_PLAY_DATA", "~/RoguePlay-Data")).expanduser() / "venvs/pyiqa-0.1.15/bin/python",
        Path("~/RoguePlay-Data/venvs/pyiqa-0.1.15/bin/python").expanduser(),
        REPO_ROOT / "pipeline/.venv/bin/python",
        Path(sys.executable),
    ]
    for cand in candidates:
        if not cand.exists():
            continue
        probe = subprocess.run([str(cand), "-c", "import numpy, PIL, yaml"], capture_output=True)
        if probe.returncode == 0:
            return str(cand)
    return None


class StitchWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.py = _python_with_numpy()

    def setUp(self):
        if not self.py:
            self.skipTest("no interpreter with numpy/Pillow")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self._env = mock.patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(self.root),
            "ROGUE_PLAY_HOT": str(self.root / "hot"),
            "ROGUE_PLAY_PIPELINE_PYTHON": self.py,
        })
        self._env.start()
        self.addCleanup(self._env.stop)
        extract_dashboard._stores.clear()
        self.store = JobStore()
        self.supervisor = Supervisor(self.store, cpu_job_cap=1, broker=_NullBroker(),
                                     worker_factory=self.spawn, cancel_grace=0.02)
        self.addCleanup(self.supervisor.close)
        self.overseer = bootstrap_overseer("overseer")
        self.partner = save_account("partner", "partner")["token"]
        self.server = serve(port=0, supervisor=self.supervisor)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def spawn(self, row, env):
        return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.2)"],
                                env=env, start_new_session=True,
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def call(self, method, path, payload=None, token=None):
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(
            self.base + path, data=data, method=method,
            headers={"Authorization": "Bearer " + (token or self.overseer)},
        )
        try:
            response = urllib.request.urlopen(request, timeout=120)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            return response.status, json.load(response)

    def make_output(self, out_dir: Path | None = None) -> Path:
        out_dir = out_dir or self.root / "stitch"
        env = {**os.environ, "PYTHONPATH": str(REPO_ROOT)}
        proc = subprocess.run([self.py, "-c", _MAKE, str(self.root / "frames"), str(out_dir)],
                              capture_output=True, text=True, cwd=REPO_ROOT, env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr[-800:])
        return Path(json.loads(proc.stdout.strip().splitlines()[-1])["output_path"])

    def ws(self, path, token=None):
        from urllib.parse import quote
        return self.call("GET", "/stitch/workspace?path=" + quote(str(path)), token=token)

    # -- permissions and claims ----------------------------------------------

    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_overseer_only_and_claims(self):
        out = self.make_output()
        self.assertEqual(self.ws(out, token=self.partner)[0], 403)
        for path in ("/stitch/adjustments", "/stitch/rerun"):
            self.assertEqual(self.call("POST", path, {}, token=self.partner)[0], 403, path)
        self.assertTrue(routes.claims("GET", "/stitch/workspace"))
        self.assertTrue(routes.claims("POST", "/stitch/adjustments"))
        self.assertTrue(routes.claims("POST", "/stitch/rerun"))
        self.assertFalse(routes.claims("GET", "/stitch/rerun"))

    # -- path rules ----------------------------------------------------------

    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_path_rejection(self):
        self.make_output()
        with tempfile.TemporaryDirectory() as other:
            stray = Path(other).resolve() / "x_stitch1.png"
            stray.write_bytes(b"png")
            status, body = self.ws(stray)
            self.assertEqual(status, 403, body)
        self.assertEqual(self.ws("")[0], 400)
        self.assertEqual(self.ws(self.root / "stitch" / "notes.txt")[0], 400)
        self.assertEqual(self.ws(self.root / "stitch" / "missing_stitch9.png")[0], 404)
        status, body = self.ws(Path.home() / "Downloads/Data/x_stitch1.png")
        self.assertEqual(status, 400)
        self.assertIn("Downloads/Data", body["error"])
        status, _ = self.call("POST", "/stitch/rerun", {"adjustments_path": "/etc/passwd"})
        self.assertEqual(status, 400)
        status, _ = self.call("POST", "/stitch/rerun",
                              {"adjustments_path": "/tmp/nowhere_adjustments.json"})
        self.assertEqual(status, 403)

    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_job_out_dir_is_allowed(self):
        elsewhere = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(lambda: __import__("shutil").rmtree(elsewhere, ignore_errors=True))
        out = self.make_output(elsewhere / "o")
        self.assertEqual(self.ws(out)[0], 403)
        self.supervisor.enqueue("stitch", {"inputs": [], "out_dir": str(elsewhere / "o")})
        status, body = self.ws(out)
        self.assertEqual(status, 200, body)

    # -- workspace read ------------------------------------------------------

    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_workspace_shape_and_sidecar_path(self):
        out = self.make_output()
        status, body = self.ws(out)
        self.assertEqual(status, 200, body)
        self.assertEqual(body["output_path"], str(out))
        self.assertEqual(len(body["poses"]["poses"]), 4)
        self.assertEqual(body["match_graph"]["schema"], "rp-stitch-match-graph@1")
        self.assertEqual(len(body["match_graph"]["edges"]), 6)
        self.assertEqual(len(body["adjustments"]["frames"]), 4)
        self.assertEqual(len(body["inputs"]), 4)
        self.assertTrue(all(p.endswith(".png") for p in body["inputs"]))
        # A sidecar path resolves to the same output.
        sidecar = out.with_name(out.stem + "_poses.json")
        self.assertEqual(self.ws(sidecar)[1]["output_path"], str(out))

    # -- versioned adjustments + rerun ---------------------------------------

    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_adjustments_versioned_and_rerun_never_overwrites(self):
        out = self.make_output()
        orig_adj = out.with_name(out.stem + "_adjustments.json")
        before = orig_adj.read_bytes()
        edit = {"output_path": str(out),
                "adjustments": {"frames": {"3": {"dty": 8.0}, "2": {"enabled": False}},
                                "disabled_edges": [[0, 3]]}}
        status, v2 = self.call("POST", "/stitch/adjustments", edit)
        self.assertEqual(status, 200, v2)
        self.assertEqual(v2["version"], 2)
        self.assertTrue(v2["adjustments_path"].endswith("_adjustments_v2.json"))
        self.assertFalse(v2["edge_disables_applied"])
        status, v3 = self.call("POST", "/stitch/adjustments", edit)
        self.assertEqual((status, v3["version"]), (200, 3))
        self.assertEqual(orig_adj.read_bytes(), before)  # original untouched
        doc = json.loads(Path(v2["adjustments_path"]).read_text())
        self.assertEqual(doc["frames"][3]["dty"], 8.0)
        self.assertFalse(doc["frames"][2]["enabled"])
        self.assertEqual(doc["disabled_edges"], [[0, 3]])

        status, res = self.call("POST", "/stitch/rerun", {"adjustments_path": v2["adjustments_path"]})
        self.assertEqual(status, 200, res)
        new = Path(res["output_path"])
        self.assertEqual(new.name, "synth_stitch2.png")
        self.assertTrue(new.is_file() and out.is_file())
        self.assertEqual(res["enabled_frames"], 3)
        # Second rerun takes the next free N.
        status, res2 = self.call("POST", "/stitch/rerun", {"adjustments_path": v3["adjustments_path"]})
        self.assertEqual(Path(res2["output_path"]).name, "synth_stitch3.png")
        # The new output is itself loadable in the workspace.
        status, body = self.ws(new)
        self.assertEqual(status, 200)
        self.assertEqual(len(body["match_graph"]["edges"]), 6)  # linked from the source stitch
        self.assertEqual(len(body["inputs"]), 4)

    @needs_host("pipeline/src/core/contracts/__init__.py")
    def test_adjustments_validation(self):
        out = self.make_output()
        def post(adj):
            return self.call("POST", "/stitch/adjustments", {"output_path": str(out), "adjustments": adj})[0]
        self.assertEqual(post({"frames": {"9": {"dtx": 1}}}), 400)
        self.assertEqual(post({"frames": {"1": {"dtx": "x"}}}), 400)
        self.assertEqual(post({"frames": {"1": {"dscale": -5}}}), 400)
        self.assertEqual(post({"frames": {str(i): {"enabled": False} for i in range(4)}}), 400)
        self.assertEqual(post({"disabled_edges": [[0, 99]]}), 400)
        self.assertEqual(self.call("POST", "/stitch/adjustments", {"output_path": str(out)})[0], 400)
        self.assertFalse(list(out.parent.glob("*_v2.json")))


class _NullBroker:
    def call(self, operation, **args):
        return {}

    def close(self):
        pass


if __name__ == "__main__":
    unittest.main()
