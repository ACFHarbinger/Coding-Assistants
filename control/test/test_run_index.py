"""W1-4 tests for control/src/dashboard/bench/run_index.py and the new Bench Lab routes:
stdlib SQLite cross-run index (rebuild, summary, detail, config_diff, compare-vs-base)
plus route smoke for /research/bench/index*, /research/bench/blind/*."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rp_host import require_host

require_host("pipeline/src/core/contracts/__init__.py")  # src.dashboard.bench imports it

from src.dashboard.bench import run_index
from src.dashboard.bench import runs as bench_runs
from src.server import routes
from src.shared.errors import JobError


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


def _cfg(seeds=(101, 202), cfg=5.0) -> dict:
    return {"workflow_defaults": {"ckpt": "m.safetensors", "loras": [], "width": 512, "height": 512, "steps": 4,
                                   "cfg": cfg, "sampler": "euler", "scheduler": "normal", "seeds": list(seeds)},
            "shots": {"dev1_cap": {"positive": "p", "negative": "n", "og_ref": "dev/t1/dev_t1_01.png"}}}


def make_run(runs: Path, name: str, *, base: str | None = None, cfg=5.0, composite=0.70) -> Path:
    run = runs / name
    images = [{"shot": "dev1_cap", "seed": s, "file": f"images/dev1_cap_s{s}.png",
               "graph": f"graphs/dev1_cap_s{s}.json", "og_ref": "dev/t1/dev_t1_01.png", "elapsed_s": 2.0}
              for s in (101, 202)]
    _write(run / "config.json", _cfg(cfg=cfg))
    _write(run / "run_meta.json", {"schema": bench_runs.SCHEMA, "run_name": name,
                                   "created_at": "2026-12-01T00:00:00+00:00", "base_config": base,
                                   "ref_split": "dev", "tier": "t1", "seeds": [101, 202], "shots": ["dev1_cap"],
                                   "dry_run": False, "images": images})
    _write(run / "score_dev_t1.json", {"composite_score": composite, "dino_cos": 0.7 - composite,
                                       "cel_low_zdist": 2.0, "per_image": [
                                           {"file": "dev1_cap_s101.png", "dino_cos": 0.60},
                                           {"file": "dev1_cap_s202.png", "dino_cos": 0.62}]})
    return run


class IndexEnv(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.runs = self.tmp / "runs"
        self.runs.mkdir()
        self.ref = self.tmp / "ref"
        (self.ref / "dev" / "t1").mkdir(parents=True)
        env = patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.runs),
                                      "ROGUE_PLAY_REF_FRAMES": str(self.ref),
                                      "ROGUE_PLAY_DATA": str(self.tmp / "data"),
                                      "ROGUE_PLAY_HOT": str(self.tmp / "hot"),
                                      "ROGUE_PLAY_PACKS": str(self.tmp / "packs")})
        env.start()
        self.addCleanup(env.stop)
        self.base = make_run(self.runs, "_base", composite=0.70)
        self.child = make_run(self.runs, "_child", base=str(self.base / "config.json"), cfg=3.0, composite=0.75)
        _write(self.child / "config_diff.json", {"changed": {"workflow_defaults.cfg": {"from": 5.0, "to": 3.0}}})
        (self.child / "contact_sheet.jpg").write_bytes(b"\xff\xd8jpg")


class IndexTests(IndexEnv):
    def test_rebuild_summary_and_list(self):
        info = run_index.rebuild()
        self.assertEqual(info["runs"], 2)
        self.assertEqual(info["images"], 4)
        s = run_index.summary()
        self.assertEqual(s["schema"], run_index.SCHEMA)
        self.assertEqual(s["by_kind"], {"benchmark": 2})
        names = {r["name"] for r in run_index.list_runs()["runs"]}
        self.assertEqual(names, {"_base", "_child"})

    def test_detail_has_config_diff_compare_and_sheet_flag(self):
        run_index.rebuild()
        detail = run_index.run_detail("_child")
        self.assertEqual(detail["run"]["base"], "_base")
        self.assertEqual(detail["config_diff"], {"changed": {"workflow_defaults.cfg": {"from": 5.0, "to": 3.0}}})
        self.assertEqual(detail["run"]["has_sheet"], 1)
        cmp = detail["compare_vs_base"]
        self.assertEqual(cmp["base"], "_base")
        self.assertAlmostEqual(cmp["deltas"]["dev_t1"]["composite_score"], 0.05, places=6)
        self.assertEqual(len(detail["images"]), 2)

    def test_unknown_or_key_name_refused(self):
        run_index.rebuild()
        with self.assertRaises(JobError):
            run_index.run_detail("nope")
        with self.assertRaises(JobError):
            run_index.run_detail("something_key_file")


class RouteTests(IndexEnv):
    def test_index_routes(self):
        self.assertTrue(routes.claims("GET", "/research/bench/index"))
        self.assertTrue(routes.claims("POST", "/research/bench/index/rebuild"))
        self.assertTrue(routes.claims("GET", "/research/bench/index/_child"))
        self.assertFalse(routes.claims("POST", "/research/bench/index"))
        status, body, _ = routes.handle("GET", "/research/bench/index", {}, None, b"", None)
        self.assertEqual(status, 200)
        self.assertEqual(body["summary"]["runs"], 2)
        status, body, _ = routes.handle("GET", "/research/bench/index/_child", {}, None, b"", None)
        self.assertEqual(status, 200)
        self.assertEqual(body["run"]["name"], "_child")
        self.assertIsNotNone(body["config_diff"])

    def test_blind_routes_pre_reveal_409(self):
        self.assertTrue(routes.claims("GET", "/research/bench/blind/verdicts"))
        self.assertTrue(routes.claims("GET", "/research/bench/blind/leaderboard"))
        status, body, _ = routes.handle("GET", "/research/bench/blind/verdicts", {}, None, b"", None)
        self.assertEqual(status, 200)
        self.assertEqual(body["files"], 0)  # empty tmp data root
        with self.assertRaises(JobError):
            routes.handle("GET", "/research/bench/blind/leaderboard", {"pack": ["demo"]}, None, b"", None)


if __name__ == "__main__":
    unittest.main()
