"""Lane 7: one L3 export, validated as rp-component@1, launched dry through L2.

The graph builder's ``export_l2_config`` writes ``rp-workbench-run@1``. This test
builds that document (solver mode, one optimizer node) instead of opening Qt.
It checks the node against the L0 schema, launches it with
``python -m pipeline.controllers.train run --spec … --local --dry-run --cpu --wait``
and with ``POST /workbench/runs`` (``dry_run=true``), then points L4 and L5 at the
workbench runs directory and checks they list the runs.

No GPU, no renders, no ComfyUI.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rp_host import HOST as _REPO, require_host

require_host("pipeline/controllers/train.py")

if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

from pipeline.src.core.contracts import validate
from pipeline.src.core.contracts.component import COMPONENT_SCHEMA
from src.dashboard.bench import analytics as bench_analytics
from src.dashboard.bridge import jobs as workbench_runs
from src.dashboard.research import hpo_studies
from src.server import routes


def _optimizer() -> dict:
    """Portless L0 component. The zoo catalog is models and layers, so the solver
    node is the schema's own optimizer golden, checked with the same validator."""
    doc = {
        "schema": "rp-component@1",
        "id": "alns-framework",
        "kind": "optimizer",
        "name": "ALNS framework",
        "origin": "optim",
        "factory": "pipeline.src.optimization.alns:ALNS",
        "params": {
            "iterations": {"type": "int", "low": 1, "high": 1000000, "default": 1000},
            "seed": {"type": "int", "low": 0, "high": 2147483647, "default": 0},
        },
        "ports": [],
    }
    issues = validate(doc, schema=COMPONENT_SCHEMA)
    if issues:
        raise AssertionError(f"L0 rejected the dry-run component: {issues}")
    return doc


def _export(component: dict, *, run_name: str, iterations: int) -> dict:
    """Same shape as ``export_l2_config`` for a one-node solver graph."""
    params = {}
    for name, spec in component.get("params", {}).items():
        if isinstance(spec, dict) and "default" in spec:
            params[name] = spec["default"]
    params["iterations"] = iterations
    return {
        "schema": "rp-workbench-run@1",
        "mode": "solver",
        "run_name": run_name,
        "seed": 7,
        "time_limit_s": 1.0,
        "root": {
            "id": "root",
            "component_id": component["id"],
            "kind": component["kind"],
            "factory": component["factory"],
            "params": params,
        },
        "cuts": [],
        "operators": [],
        "optimizers": [],
        "sub_solvers": [],
        "links": [],
    }


class WorkbenchDryRunE2ETests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.component = _optimizer()

    def test_l3_name_field_is_run_name(self) -> None:
        spec = _export(self.component, run_name="lane7-dry", iterations=10)
        norm = workbench_runs.normalize_run_request(
            {**spec, "dry_run": True, "gpu": False, "agent": "cursor"}
        )
        self.assertEqual(norm["name"], "lane7-dry")
        self.assertEqual(norm["kind"], "solver")
        self.assertTrue(norm["dry_run"])
        self.assertFalse(norm["gpu"])

    def test_dry_run_reaches_l4_and_l5(self) -> None:
        runs_dir = self.root / "workbench" / "runs"
        cli_id = self._launch_cli(iterations=10, run_name="lane7-a")
        api_ids = [
            self._launch_api(iterations=20, run_name="lane7-b"),
            self._launch_api(iterations=40, run_name="lane7-c"),
        ]
        ids = [cli_id, *api_ids]
        self.assertEqual(len(set(ids)), 3)
        for run_id in ids:
            self.assertTrue((runs_dir / run_id / "study.json").is_file(), run_id)
            self.assertTrue((runs_dir / run_id / "score_dev_t1.json").is_file(), run_id)

        previous = {
            key: os.environ.get(key) for key in ("ROGUE_PLAY_RESEARCH_RUNS", "ROGUE_PLAY_HPO_DIR")
        }
        os.environ["ROGUE_PLAY_RESEARCH_RUNS"] = str(runs_dir)
        os.environ["ROGUE_PLAY_HPO_DIR"] = str(runs_dir)
        try:
            snap = bench_analytics.analytics()
            ranked = bench_analytics.parameter_importance(data=snap)
            compared = bench_analytics.compare_runs(ids[0], ids[1])
            studies = hpo_studies.list_studies()
            detail = hpo_studies.get_study(ids[0])
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        seen = {row["name"] for row in snap["runs"]}
        self.assertTrue(set(ids) <= seen, seen)
        self.assertEqual(ranked["runs_considered"], 3)
        self.assertTrue(any(item["param"] == "cfg" for item in ranked["params"]), ranked)
        self.assertEqual(compared["score_key"], "dev_t1")
        self.assertTrue(any(row["param"] == "cfg" for row in compared["params"]["changed"]))
        self.assertTrue(set(ids) <= {row["name"] for row in studies["studies"]})
        self.assertEqual(detail["schema"], "rp-hpo-study@1")
        self.assertEqual(detail["strategy"], "dry-run")
        self.assertEqual(detail["trials"][0]["status"], "ok")

    def _launch_cli(self, *, iterations: int, run_name: str) -> str:
        spec_path = self.root / f"{run_name}.json"
        spec_path.write_text(
            json.dumps(_export(self.component, run_name=run_name, iterations=iterations)),
            encoding="utf-8",
        )
        env = os.environ.copy()
        env["ROGUE_PLAY_DATA"] = str(self.root)
        env["ROGUE_PLAY_AGENT"] = "cursor"
        env["ROGUE_PLAY_TRAIN_NO_HYDRA"] = "1"
        env["PYTHONPATH"] = str(_REPO) + os.pathsep + env.get("PYTHONPATH", "")
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "pipeline.controllers.train",
                "run",
                "--spec",
                str(spec_path),
                "--local",
                "--dry-run",
                "--cpu",
                "--wait",
                "--agent",
                "cursor",
            ],
            cwd=_REPO,
            env=env,
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        run = json.loads(proc.stdout)
        self.assertEqual(run["status"], "done", run.get("error"))
        self.assertEqual(run["name"], run_name)
        self.assertTrue(run["dry_run"])
        self.assertFalse(run["gpu"])
        self.assertEqual(run["command"][-1], "list")
        return run["id"]

    def _launch_api(self, *, iterations: int, run_name: str) -> str:
        spec = _export(self.component, run_name=run_name, iterations=iterations)
        payload = {**spec, "dry_run": True, "gpu": False, "agent": "cursor"}
        manager = workbench_runs.WorkbenchRunManager(root=self.root / "workbench", bus_audit=False)
        with patch.object(workbench_runs.manager, "_DEFAULT_MANAGER", manager):
            status, body, _ctype = routes.handle(
                "POST", "/workbench/runs", {}, payload, b"", None
            )
        self.assertEqual(status, 201)
        finished = manager.wait(body["id"], timeout=120)
        self.assertEqual(finished["status"], "done", finished.get("error"))
        self.assertEqual(finished["name"], run_name)
        self.assertTrue(finished["dry_run"])
        return finished["id"]


if __name__ == "__main__":
    unittest.main()
