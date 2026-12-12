"""Workbench runs in the L4 analytics, run index, training list and L5 HPO viewer;
dry-run placeholders hidden by default; train dry runs do not claim a GPU slot."""

from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from rp_host import require_host

require_host("pipeline/src/core/contracts/__init__.py")  # src.dashboard.bench imports it

from src.dashboard.bench import analytics as bench_analytics
from src.dashboard.bench import run_index
from src.dashboard.bench import training as bench_training
from src.dashboard.bridge import jobs as wb
from src.dashboard.bridge import workbench as workbench_bridge
from src.dashboard.research import hpo_studies
from src.server import routes
from src.shared.errors import JobError

REAL_ID = "a" * 16
DRY_ID = "b" * 16


def _w(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data) if not isinstance(data, str) else data, encoding="utf-8")


def _wb_run(data: Path, run_id: str, *, dry: bool, name: str, composite: float) -> Path:
    run = data / "workbench" / "runs" / run_id
    _w(run / "run.json", {"id": run_id, "name": name, "kind": "train", "agent": "tester", "dry_run": dry,
                          "status": "done", "created_at": "2026-12-02T00:00:00Z"})
    _w(run / "config.json", {"workflow_defaults": {"cfg": 4.0 if dry else 6.0, "steps": 10}})
    _w(run / "score_dev_t1.json", {"composite_score": composite,
                                   "per_image": [{"file": "s_s101.png", "dino_cos": 0.5}]})
    (run / "metrics.jsonl").write_text(
        json.dumps({"seq": 1, "ts": 1.0, "step": 1, "values": {"loss": 0.9}}) + "\n"
        + json.dumps({"seq": 2, "ts": 2.0, "step": 2, "values": {"loss": 0.5, "val_loss": 0.6}}) + "\n",
        encoding="utf-8")
    _w(run / "study.json", {"schema": "rp-hpo-study@1", "strategy": "x", "evaluator": "e", "n_trials": 1,
                            "best": {"index": 0, "objective": composite, "params": {}},
                            "trials": [{"index": 0, "status": "ok", "objective": composite, "params": {}}]})
    return run


class BridgeEnv(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        for sub in ("data", "research", "hpo_dir", "hpo_runs", "train", "ref"):
            (self.tmp / sub).mkdir()
        env = patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(self.tmp / "data"),
            "ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp / "research"),
            "ROGUE_PLAY_REF_FRAMES": str(self.tmp / "ref"),
            "ROGUE_PLAY_HPO_DIR": str(self.tmp / "hpo_dir"),
            "ROGUE_PLAY_HPO_RUNS": str(self.tmp / "hpo_runs"),
            "ROGUE_PLAY_TRAINING_RUNS": str(self.tmp / "train"),
        })
        env.start()
        self.addCleanup(env.stop)
        # An ordinary research run and an ordinary HPO study, to show both sources coexist.
        res = self.tmp / "research" / "plain_run"
        _w(res / "config.json", {"workflow_defaults": {"cfg": 5.0}})
        _w(res / "score_dev_t1.json", {"composite_score": 0.7, "per_image": []})
        _w(self.tmp / "hpo_dir" / "plain_study" / "study.json",
           {"schema": "rp-hpo-study@1", "n_trials": 0, "trials": []})
        data = self.tmp / "data"
        self.real = _wb_run(data, REAL_ID, dry=False, name="real-run", composite=0.8)
        self.dry = _wb_run(data, DRY_ID, dry=True, name="dry-run", composite=0.1)


class AnalyticsTests(BridgeEnv):
    def test_default_hides_dry_and_marks_source(self) -> None:
        names = {r["name"]: r for r in bench_analytics.analytics()["runs"]}
        self.assertEqual(set(names), {"plain_run", f"wb-{REAL_ID}"})
        self.assertEqual(names[f"wb-{REAL_ID}"]["source"], "workbench")
        self.assertEqual(names[f"wb-{REAL_ID}"]["title"], "real-run")
        self.assertFalse(names[f"wb-{REAL_ID}"]["dry_run"])
        self.assertEqual(names["plain_run"]["source"], "research")
        self.assertEqual(names[f"wb-{REAL_ID}"]["params"]["cfg"], 6.0)

    def test_flag_shows_dry(self) -> None:
        names = {r["name"]: r for r in bench_analytics.analytics(include_dry_runs=True)["runs"]}
        self.assertIn(f"wb-{DRY_ID}", names)
        self.assertTrue(names[f"wb-{DRY_ID}"]["dry_run"])
        self.assertTrue(any(p["run"] == f"wb-{DRY_ID}" for p in bench_analytics.analytics(True)["per_image"]))
        self.assertFalse(any(p["run"] == f"wb-{DRY_ID}" for p in bench_analytics.analytics()["per_image"]))

    def test_routes_and_importance(self) -> None:
        code, body, _ = routes.handle("GET", "/research/bench/analytics", {}, None, b"", None)
        self.assertEqual(code, 200)
        self.assertNotIn(f"wb-{DRY_ID}", [r["name"] for r in body["runs"]])
        _, body, _ = routes.handle("GET", "/research/bench/analytics", {"include_dry_runs": ["1"]}, None, b"", None)
        self.assertIn(f"wb-{DRY_ID}", [r["name"] for r in body["runs"]])
        _, imp, _ = routes.handle("GET", "/research/bench/importance",
                                     {"include_dry_runs": ["1"], "kind": ["workbench"]}, None, b"", None)
        self.assertEqual(imp["runs_considered"], 2)
        _, imp, _ = routes.handle("GET", "/research/bench/importance", {"kind": ["workbench"]}, None, b"", None)
        self.assertEqual(imp["runs_considered"], 1)

    def test_compare_by_exact_name_and_unknown(self) -> None:
        out = bench_analytics.compare_runs(f"wb-{REAL_ID}", f"wb-{DRY_ID}")
        self.assertEqual(out["score_key"], "dev_t1")
        with self.assertRaises(JobError):
            bench_analytics.compare_runs(f"wb-{REAL_ID}", "wb-" + "c" * 16)

    def test_bad_records_are_skipped(self) -> None:
        bad = self.tmp / "data" / "workbench" / "runs" / ("d" * 16)
        _w(bad / "run.json", "not json")
        _w(bad / "score_dev_t1.json", {"composite_score": 0.9})
        self.assertEqual(len(workbench_bridge.iter_runs(True)), 2)


class IndexTests(BridgeEnv):
    def test_index_hides_dry(self) -> None:
        info = run_index.rebuild()
        self.assertEqual(info["runs"], 3)
        names = {r["name"]: r for r in run_index.list_runs()["runs"]}
        self.assertIn(f"wb-{REAL_ID}", names)
        self.assertNotIn(f"wb-{DRY_ID}", names)
        self.assertEqual(names[f"wb-{REAL_ID}"]["source"], "workbench")
        self.assertEqual(names["plain_run"]["source"], "research")
        allr = {r["name"] for r in run_index.list_runs(include_dry_runs=True)["runs"]}
        self.assertIn(f"wb-{DRY_ID}", allr)
        self.assertEqual(run_index.summary()["runs"], 2)
        self.assertEqual(run_index.summary(True)["runs"], 3)
        detail = run_index.run_detail(f"wb-{DRY_ID}")
        self.assertEqual(detail["run"]["source"], "workbench")
        _, body, _ = routes.handle("GET", "/research/bench/index", {"include_dry_runs": ["yes"]}, None, b"", None)
        self.assertEqual(body["summary"]["runs"], 3)


class TrainingTests(BridgeEnv):
    def test_training_list_and_detail(self) -> None:
        rows = {r["name"]: r for r in bench_training.list_training()["runs"]}
        self.assertEqual(set(rows), {f"wb-{REAL_ID}"})
        self.assertEqual(rows[f"wb-{REAL_ID}"]["source"], "workbench")
        self.assertEqual(rows[f"wb-{REAL_ID}"]["steps"], 2)
        self.assertEqual(rows[f"wb-{REAL_ID}"]["best_val_loss"], 0.6)
        rows = {r["name"] for r in bench_training.list_training(True)["runs"]}
        self.assertEqual(rows, {f"wb-{REAL_ID}", f"wb-{DRY_ID}"})
        detail = bench_training.get_training(f"wb-{DRY_ID}")
        self.assertEqual(detail["meta"]["source"], "workbench")
        self.assertIn("loss", detail["curves"])
        with self.assertRaises(JobError):
            bench_training.get_training("wb-" + "e" * 16)
        _, body, _ = routes.handle("GET", "/research/bench/training", {"include_dry_runs": ["1"]}, None, b"", None)
        self.assertEqual(len(body["runs"]), 2)


class HpoTests(BridgeEnv):
    def test_studies_default_and_flag(self) -> None:
        rows = {r["name"]: r for r in hpo_studies.list_studies()["studies"]}
        self.assertEqual(set(rows), {"plain_study", f"wb-{REAL_ID}"})
        self.assertEqual(rows[f"wb-{REAL_ID}"]["source"], "workbench")
        self.assertEqual(rows["plain_study"]["source"], "hpo")
        rows = {r["name"] for r in hpo_studies.list_studies(include_dry_runs=True)["studies"]}
        self.assertIn(f"wb-{DRY_ID}", rows)

    def test_route_and_detail(self) -> None:
        _, body, _ = routes.handle("GET", "/hpo/studies", {}, None, b"", None)
        self.assertNotIn(f"wb-{DRY_ID}", [r["name"] for r in body["studies"]])
        _, body, _ = routes.handle("GET", "/hpo/studies", {"include_dry_runs": ["true"]}, None, b"", None)
        self.assertIn(f"wb-{DRY_ID}", [r["name"] for r in body["studies"]])
        _, doc, _ = routes.handle("GET", f"/hpo/studies/wb-{REAL_ID}", {}, None, b"", None)
        self.assertEqual(doc["source"], "workbench")
        self.assertEqual(doc["best"]["objective"], 0.8)
        with self.assertRaises(JobError):
            hpo_studies.get_study("wb-" + "f" * 16)
        self.assertEqual(hpo_studies.trial_files(f"wb-{REAL_ID}", 0)["files"], [])


class GpuDefaultTests(unittest.TestCase):
    def test_dry_run_requests_no_slot_by_default(self) -> None:
        dry = wb.normalize_run_request({"kind": "train", "name": "t", "dry_run": True})
        self.assertFalse(dry["gpu"])
        self.assertIsNone(dry["gpu_slot"])
        real = wb.normalize_run_request({"kind": "train", "name": "t"})
        self.assertTrue(real["gpu"])
        self.assertEqual(real["gpu_slot"], 0)
        asked = wb.normalize_run_request({"kind": "train", "name": "t", "dry_run": True, "gpu": True, "gpu_slot": 2})
        self.assertTrue(asked["gpu"])
        self.assertEqual(asked["gpu_slot"], 2)

    def _manager(self, tmp: Path) -> wb.WorkbenchRunManager:
        return wb.WorkbenchRunManager(
            root=tmp / "wb", command=lambda run, rdir: ["python3", "-c", "print('ok')"],
            bus_audit=False, cwd=tmp)

    def _wait(self, mgr, run_id):
        for _ in range(200):
            if mgr.get(run_id)["status"] in ("done", "failed", "cancelled"):
                return mgr.get(run_id)
            time.sleep(0.05)
        self.fail("run did not finish")

    def test_launcher_touches_no_slot_for_dry_but_does_for_real(self) -> None:
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ, {
                "ROGUE_PLAY_HOT": t + "/hot", "ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9=0"}):
            tmp = Path(t)
            mgr = self._manager(tmp)
            dry = self._wait(mgr, mgr.submit({"kind": "train", "name": "d", "dry_run": True})["id"])
            self.assertEqual(dry["status"], "done")
            self.assertFalse(dry["gpu"])
            self.assertFalse((tmp / "hot" / "gpu").exists())
            real = self._wait(mgr, mgr.submit({"kind": "train", "name": "r"})["id"])
            self.assertEqual(real["status"], "done")
            self.assertTrue(real["gpu"])
            self.assertTrue((tmp / "hot" / "gpu" / "gpu-0.lock").exists())


class RootPointedAtWorkbenchTests(BridgeEnv):
    """A viewer root set to ``<data>/workbench/runs`` (as the lane 7 e2e test does) must not list each
    run twice, once plain and once as ``wb-<id>``."""

    def setUp(self) -> None:
        super().setUp()
        wb_runs = str(self.tmp / "data" / "workbench" / "runs")
        env = patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": wb_runs, "ROGUE_PLAY_HPO_DIR": wb_runs,
                                      "ROGUE_PLAY_HPO_RUNS": wb_runs, "ROGUE_PLAY_TRAINING_RUNS": wb_runs})
        env.start()
        self.addCleanup(env.stop)

    def test_each_run_listed_once(self) -> None:
        for dry in (False, True):
            names = [r["name"] for r in bench_analytics.analytics(dry)["runs"]]
            self.assertEqual(len(names), len(set(names)), names)
            self.assertFalse([n for n in names if n.startswith("wb-")], names)
            studies = [r["name"] for r in hpo_studies.list_studies(dry)["studies"]]
            self.assertEqual(len(studies), len(set(studies)), studies)
            self.assertFalse([n for n in studies if n.startswith("wb-")], studies)
            training = [r["name"] for r in bench_training.list_training(dry)["runs"]]
            self.assertEqual(len(training), len(set(training)), training)
            self.assertFalse([n for n in training if n.startswith("wb-")], training)
        self.assertIn(DRY_ID, [r["name"] for r in bench_analytics.analytics(True)["runs"]])

    def test_default_roots_still_bridge(self) -> None:
        self.assertEqual([n for n, _p, _r in workbench_bridge.iter_runs(True)],
                         ["wb-" + REAL_ID, "wb-" + DRY_ID])
        self.assertEqual(workbench_bridge.iter_runs(True, [self.tmp / "research"]),
                         workbench_bridge.iter_runs(True))
        self.assertEqual(workbench_bridge.iter_runs(True, [self.tmp / "data" / "workbench" / "runs"]), [])


if __name__ == "__main__":
    unittest.main()
