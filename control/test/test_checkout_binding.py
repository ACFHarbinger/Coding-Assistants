"""Control reads its own checkout, whatever the working folder holds.

``python -m`` searches the working folder before ``PYTHONPATH``, so these run in a
subprocess from a folder that has its own ``common`` package.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from src import REPO_ROOT

_DECOY_PATHS = """\
from pathlib import Path


def repo_root():
    return Path(__file__).resolve().parents[1]


def data_root(explicit=None):
    raise RuntimeError("the working folder's common was imported")
"""

_PROBE = """\
import json, os
from src.dashboard import bus
from src.dashboard.files import worktrees
from src.shared.paths import data_root
from src.supervise import broker
env = broker.worker_environment(data_root() / "jobs.db")
print(json.dumps([str(bus.REPO_ROOT), str(worktrees.repo_root()),
                  env["PYTHONPATH"].split(os.pathsep)[0]]))
"""


class CheckoutBindingTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cwd = Path(tmp.name) / "other"
        workflows = self.cwd / "pipeline" / "data" / "comfyui" / "workflows"
        workflows.mkdir(parents=True)
        (workflows / "marker_only_in_other.v1.json").write_text('{"broken": 1}\n', encoding="utf-8")
        (self.cwd / "common").mkdir()
        (self.cwd / "common" / "__init__.py").write_text("", encoding="utf-8")
        (self.cwd / "common" / "paths.py").write_text(_DECOY_PATHS, encoding="utf-8")
        self.env = {**os.environ, "PYTHONPATH": str(REPO_ROOT / "control"),
                    "ROGUE_PLAY_DATA": str(Path(tmp.name) / "data"),
                    "CA_HOME": str(Path(tmp.name) / "ca")}
        self.env.pop("PYTHONSAFEPATH", None)
        self.env.pop("ROGUE_PLAY_HOST_ROOT", None)  # these tests bind to the checkout holding the code

    def _run(self, *args: str) -> str:
        done = subprocess.run([sys.executable, *args], cwd=self.cwd, env=self.env,
                              capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(done.returncode, 0, done.stdout[-2000:] + done.stderr[-2000:])
        return done.stdout

    def test_cli_checks_the_workflows_of_its_own_checkout(self) -> None:
        expected = sorted(p.name for p in (REPO_ROOT / "pipeline/data/comfyui/workflows").glob("*.json"))
        for module in ("src.main", "controllers"):
            with self.subTest(module=module):
                report = self._run("-m", module, "workflows")
                self.assertNotIn("marker_only_in_other", report)
                self.assertIs(json.loads(report)["ok"], True)
                self.assertEqual(len(json.loads(report)["workflows"]), len(expected))

    def test_roots_and_worker_path_stay_in_its_own_checkout(self) -> None:
        self.assertEqual(json.loads(self._run("-c", _PROBE)), [str(REPO_ROOT)] * 3)


if __name__ == "__main__":
    unittest.main()
