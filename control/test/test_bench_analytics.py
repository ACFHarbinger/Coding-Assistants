"""Bench Lab step 4: analytics across runs, image embedding, training runs (curves, health,
landscape geometry and persistence) and the static web panel route."""

from __future__ import annotations

import json
import math
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from rp_host import require_host

require_host("pipeline/src/core/contracts/__init__.py")  # src.dashboard.bench imports it

from src.dashboard.bench import analytics as ban
from src.dashboard.bench import static as bench_static
from src.dashboard.bench import training as bt
from src.server import serve
from src.server.accounts import bootstrap_overseer
from src.shared.errors import JobError

from test_bench_runs import BenchBase

try:
    import numpy  # noqa: F401
    import PIL  # noqa: F401
    HAVE_EMBED = True
except ImportError:
    HAVE_EMBED = False


class AnalyticsTests(BenchBase):
    def test_runs_metrics_params_and_per_image(self):
        data = ban.analytics()
        names = [r["name"] for r in data["runs"]]
        self.assertEqual(names, ["_agent_claude_bench_base", "_agent_claude_bench_child"])
        child = data["runs"][1]
        self.assertEqual(child["scores"]["dev_t2"]["composite_score"], 0.74)
        self.assertEqual(child["params"]["cfg"], 5.0)
        self.assertEqual(child["params"]["steps"], 4.0)
        self.assertIn("composite_score", data["metrics"])
        self.assertIn("cfg", data["params"])
        rows = [p for p in data["per_image"] if p["run"] == "_agent_claude_bench_child"]
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["shot"], "dev1_cap")
        self.assertEqual(rows[0]["seed"], 101)

    def test_run_params_flattens_loras_and_ipadapter(self):
        cfg = {"workflow_defaults": {"cfg": 4.5, "loras": [["dir/ref_char_01.safetensors", 1.0], {"name": "x y.safetensors", "strength": 0.5}],
                                     "steps": True},
               "shots": {"a": {"ipadapter_weight": 0.3}, "b": {"ipadapter_weight": 0.5}}}
        p = ban.run_params(cfg)
        self.assertEqual(p, {"cfg": 4.5, "lora:ref_char_01": 1.0, "lora:x_y": 0.5, "ipadapter_weight_mean": 0.4})
        self.assertEqual(ban.run_params(None), {})

    def test_pca_orders_axes_by_variance(self):
        if not HAVE_EMBED:
            self.skipTest("numpy/Pillow missing")
        rows = [[i, 2 * i, 0.01 * (i % 2)] for i in range(10)]
        coords, ratio = ban.pca(rows, 3)
        self.assertEqual(len(coords), 10)
        self.assertGreater(ratio[0], 0.99)
        self.assertAlmostEqual(sum(ratio), 1.0, places=4)

    @unittest.skipUnless(HAVE_EMBED, "numpy/Pillow missing")
    def test_embedding_includes_og_frames_once(self):
        emb = ban.embedding(["_agent_claude_bench_base", "_agent_claude_bench_child"], 3)
        kinds = [p["kind"] for p in emb["points"]]
        self.assertEqual(kinds.count("og"), 2)  # dev1_cap + dev2_bucket, shared by both runs
        self.assertEqual(kinds.count("gen"), 4 + 3)  # child misses one variant
        self.assertTrue(all(len(p["xyz"]) == 3 for p in emb["points"]))
        self.assertEqual(len(emb["explained"]), 3)

    def test_embedding_refusals(self):
        with self.assertRaises(JobError):
            ban.embedding([], 3)
        with self.assertRaises(JobError):
            ban.embedding(["_agent_claude_bench_child"], 4)
        with self.assertRaises(JobError):
            ban.embedding(["../x"], 3)

    @unittest.skipUnless(HAVE_EMBED, "numpy/Pillow missing")
    def test_embedding_deduplicates_runs_and_skips_corrupt_images(self):
        (self.child / "images" / "dev1_cap_s101.png").write_bytes(b"corrupt")
        emb = ban.embedding(["_agent_claude_bench_child", "_agent_claude_bench_child"], 3)
        gens = [p for p in emb["points"] if p["kind"] == "gen"]
        self.assertEqual(len(gens), 2)
        self.assertNotIn("dev1_cap_s101.png", [p.get("file") for p in gens])

    def test_significance_extraction_and_paired_fallback(self):
        # Child has base=_agent_claude_bench_base (0.70) and dev_t2=0.74 -> paired_fallback +0.04 ("real")
        data = ban.analytics()
        by_name = {r["name"]: r for r in data["runs"]}
        self.assertIsNone(by_name["_agent_claude_bench_base"]["significance"])
        sig = by_name["_agent_claude_bench_child"]["significance"]
        self.assertIsNotNone(sig)
        self.assertEqual(sig["source"], "paired_fallback")
        self.assertAlmostEqual(sig["dev"]["delta"], 0.04, places=4)
        self.assertEqual(sig["dev"]["label"], "real")
        self.assertEqual(sig["sig"], "real")

        # When significance.json exists, it takes precedence with exact ci95 & floor95
        (self.child / "significance.json").write_text(json.dumps({
            "version": 1, "run": "_agent_claude_bench_child", "base": "_agent_claude_bench_base",
            "sig": "mixed",
            "dev": {"n_images": 4, "n_changed": 4,
                    "composite": {"delta": 0.04, "ci95": [0.02, 0.06], "shots_improved": 2, "shots_worsened": 0,
                                  "one_shot_carries": False, "wilcoxon_p": 0.05},
                    "noise": {"floor95": 0.0128, "z": 6.1, "label": "real"}},
            "eval": {"n_images": 4, "n_changed": 4,
                     "composite": {"delta": 0.002, "ci95": [-0.01, 0.014], "shots_improved": 1, "shots_worsened": 1},
                     "noise": {"floor95": 0.0167, "z": 0.23, "label": "noise"}},
        }))
        by_name2 = {r["name"]: r for r in ban.analytics()["runs"]}
        sig2 = by_name2["_agent_claude_bench_child"]["significance"]
        self.assertEqual(sig2["source"], "significance.json")
        self.assertEqual(sig2["sig"], "mixed")
        self.assertEqual(sig2["dev"]["ci95"], [0.02, 0.06])
        self.assertEqual(sig2["eval"]["label"], "noise")

    def test_parameter_importance_monotonic_and_u_shaped(self):
        # Synthetic analytics snapshot: cfg has U-shaped optimum at 3.0 (non-monotonic), steps monotonic, width constant
        snap = {"runs": [
            {"name": "r1", "kind": "benchmark", "scores": {"dev_t1": {"composite_score": 0.70}},
             "params": {"cfg": 1.0, "steps": 10, "width": 512}},
            {"name": "r2", "kind": "benchmark", "scores": {"dev_t1": {"composite_score": 0.80}},
             "params": {"cfg": 3.0, "steps": 20, "width": 512}},
            {"name": "r3", "kind": "benchmark", "scores": {"dev_t1": {"composite_score": 0.79}},
             "params": {"cfg": 3.0, "steps": 30, "width": 512}},
            {"name": "r4", "kind": "benchmark", "scores": {"dev_t1": {"composite_score": 0.71}},
             "params": {"cfg": 5.0, "steps": 10, "width": 512}},
        ]}
        imp = ban.parameter_importance(metric="composite_score", score_key="dev_t1", data=snap)
        names = [p["param"] for p in imp["params"]]
        self.assertNotIn("width", names)  # constant param skipped
        self.assertIn("cfg", names)
        self.assertIn("steps", names)
        cfg_row = next(p for p in imp["params"] if p["param"] == "cfg")
        self.assertGreater(cfg_row["eta2"], 0.9)  # U-shaped optimum captured by eta2
        self.assertEqual(cfg_row["best_value"], 3.0)
        self.assertAlmostEqual(sum(p["importance"] for p in imp["params"]), 1.0, places=3)

    def test_compare_runs_metrics_params_and_shots(self):
        # Change child cfg to 3.5 so param diff shows cfg changed
        cfg = json.loads((self.child / "config.json").read_text())
        cfg["workflow_defaults"]["cfg"] = 3.5
        (self.child / "config.json").write_text(json.dumps(cfg))
        cmp = ban.compare_runs("_agent_claude_bench_child", "_agent_claude_bench_base", score_key="dev_t1")
        self.assertEqual(cmp["run_a"], "_agent_claude_bench_child")
        self.assertEqual(cmp["run_b"], "_agent_claude_bench_base")
        changed_names = [p["param"] for p in cmp["params"]["changed"]]
        self.assertIn("cfg", changed_names)
        with self.assertRaises(JobError):
            ban.compare_runs("", "_agent_claude_bench_base")
        with self.assertRaises(JobError):
            ban.compare_runs("../escape", "_agent_claude_bench_base")


class TrainingTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "training"
        self.root.mkdir()
        self.hpo_root = Path(tmp.name) / "hpo_empty"
        self.hpo_root.mkdir()
        env = patch.dict(
            os.environ,
            {
                "ROGUE_PLAY_TRAINING_RUNS": str(self.root),
                "ROGUE_PLAY_HPO_RUNS": str(self.hpo_root),
            },
        )
        env.start()
        self.addCleanup(env.stop)

    def test_demo_run_lists_and_analyses(self):
        bt.write_demo_run(self.root / "demo")
        listed = bt.list_training()["runs"]
        self.assertEqual(listed[0]["name"], "demo")
        self.assertTrue(listed[0]["synthetic"] and listed[0]["has_landscape"])
        run = bt.get_training("demo")
        self.assertIn("train_loss", run["curves"])
        self.assertEqual(run["curves"]["val_loss"][0][0], 0)
        kinds = {a["kind"] for a in run["alerts"]}
        self.assertIn("grad_norm_spike", kinds)  # the demo spikes at step 120
        self.assertIn("overfit", kinds)          # val rises after 70%
        an = run["landscape"]["analysis"]
        self.assertAlmostEqual(an["min"]["x"], 0.35, delta=0.06)
        self.assertAlmostEqual(an["min"]["y"], -0.2, delta=0.06)
        self.assertGreaterEqual(an["n_significant"], 2)  # the deep and the shallow basin
        self.assertTrue(an["persistence"][0]["essential"])
        self.assertEqual(len(run["trajectory"]), 25)
        with self.assertRaises(FileExistsError):
            bt.write_demo_run(self.root / "demo")

    def test_persistence_counts_basins(self):
        # 1D-like valley with two minima (0 and 1) separated by a ridge of 5.
        z = [[0, 3, 5, 3, 1], [0, 3, 5, 3, 1]]
        pairs = bt.persistence(z)
        self.assertEqual(len(pairs), 2)
        self.assertEqual((pairs[0]["birth"], pairs[0]["death"], pairs[0].get("essential")), (0, 5, True))
        self.assertEqual((pairs[1]["birth"], pairs[1]["death"]), (1, 5))
        flat = bt.persistence([[1, 1], [1, 1]])
        self.assertEqual(len(flat), 1)

    def test_sharpness_labels(self):
        xs = [i / 10 - 1 for i in range(21)]
        def land(k):
            return {"x": xs, "y": xs, "loss": [[k * (a * a + b * b) for a in xs] for b in xs]}
        self.assertEqual(bt.landscape_analysis(land(1.0))["basin"], "moderate")
        sharp = {"x": xs, "y": xs, "loss": [[min(1.0, 50 * (a * a + b * b)) for a in xs] for b in xs]}
        self.assertEqual(bt.landscape_analysis(sharp)["basin"], "sharp")
        self.assertIsNone(bt.landscape_analysis({"x": [0], "y": [0], "loss": [[0]]}))
        self.assertIsNone(bt.landscape_analysis({"x": xs, "y": xs, "loss": [[float("nan")] * 21] * 21}))

    def test_metrics_parsing_and_health(self):
        run = self.root / "r1"
        run.mkdir()
        lines = ['{"step": 2, "train_loss": 1.0}', "not json", '{"step": "x"}', '{"step": 1, "train_loss": NaN}',
                 '{"step": 3, "train_loss": 0.5, "flag": true}']
        (run / "metrics.jsonl").write_text("\n".join(lines) + "\n")
        rows, bad = bt.read_metrics(run / "metrics.jsonl")
        self.assertEqual([r["step"] for r in rows], [1, 2, 3])
        self.assertEqual(bad, 1)
        self.assertNotIn("flag", rows[2])
        alerts = bt.health(rows, bad)
        self.assertEqual(alerts[0]["kind"], "non_finite")
        data = bt.get_training("r1")
        self.assertIsNone(data["landscape"])
        for bad_name in ("../r1", "nope", ""):
            with self.assertRaises(JobError):
                bt.get_training(bad_name)

    def test_curves_downsample_keeps_extremes(self):
        rows = [{"step": i, "loss": math.sin(i / 50.0) + (5 if i == 3001 else 0)} for i in range(10000)]
        out = bt.curves(rows)["loss"]
        self.assertLessEqual(len(out), bt.MAX_POINTS + 2)
        self.assertEqual(out[0][0], 0)
        self.assertEqual(out[-1][0], 9999)
        self.assertTrue(any(p[0] == 3001 for p in out))  # the spike survives

    def test_training_symlinks_hpo_health_and_trajectory_guards(self):
        # Aligned overfit check: val rises while train is flat -> no false positive
        flat_rows = [{"step": s, "train_loss": 0.2, "val_loss": 0.2 + s * 0.01} for s in range(0, 100, 5)]
        self.assertNotIn("overfit", {a["kind"] for a in bt.health(flat_rows, 0)})

        # training_health.jsonl + trajectory filtering + symlink skip + HPO discovery
        outside = self.root.parent / "outside_run"
        outside.mkdir()
        (outside / "metrics.jsonl").write_text('{"step": 1, "train_loss": 0.5}\n')
        (self.root / "sym_run").symlink_to(outside)

        hpo = self.root.parent / "hpo"
        hpo.mkdir()
        with patch.dict(os.environ, {"ROGUE_PLAY_HPO_RUNS": str(hpo)}):
            bt.write_demo_run(hpo / "study_a")
            run = hpo / "study_a"
            (run / "meta.json").write_text(json.dumps({"status": "completed", "backend": "optuna", "created_at": "2026-12-01T00:00:00Z"}))
            (run / "training_health.jsonl").write_text('{"kind": "nan_grad", "level": "error", "text": "custom alert"}\n')
            traj = json.loads((run / "trajectory.json").read_text())
            traj["points"][0]["loss"] = float("nan")
            traj["points"][1]["off_plane"] = 0.12
            traj["points"][1]["loss_actual"] = 0.45
            (run / "trajectory.json").write_text(json.dumps(traj))

            listed = bt.list_training()
            names = [r["name"] for r in listed["runs"]]
            self.assertNotIn("sym_run", names)
            self.assertEqual(names, ["study_a"])
            self.assertEqual((listed["runs"][0]["kind"], listed["runs"][0]["status"], listed["runs"][0]["backend"]),
                             ("hpo", "completed", "optuna"))
            detail = bt.get_training("study_a")
            self.assertIn("nan_grad", {a["kind"] for a in detail["alerts"]})
            self.assertEqual(len(detail["trajectory"]), 24)
            self.assertEqual(detail["trajectory"][0]["off_plane"], 0.12)

        # Negative coordinate order + tiny dx handled cleanly
        rev = [1.0 - i * 0.2 for i in range(5)]
        an = bt.landscape_analysis({"x": rev, "y": rev, "loss": [[(a * a + b * b) for a in rev] for b in rev]})
        self.assertIsNotNone(an)
        tiny = [0.0, 1e-13, 2e-13]
        self.assertIsNotNone(bt.landscape_analysis({"x": tiny, "y": tiny, "loss": [[0.0, 1.0, 0.0], [1.0, 0.0, 1.0], [0.0, 1.0, 0.0]]}))

    def test_static_allows_uppercase_license_and_blocks_dotfiles(self):
        self.assertIsNone(bench_static.static("/benchlab/.hidden.js"))
        lic = bench_static.static("/benchlab/vendor/THREE_LICENSE.txt")
        if lic is not None:
            self.assertEqual(lic[1], "text/plain; charset=utf-8")


class StaticAndRouteTests(BenchBase):
    def setUp(self) -> None:
        super().setUp()
        train = Path(self.tmp) / "training"
        train.mkdir()
        bt.write_demo_run(train / "demo")
        env = patch.dict(os.environ, {"ROGUE_PLAY_TRAINING_RUNS": str(train)})
        env.start()
        self.addCleanup(env.stop)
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

    def test_static_panel_files(self):
        status, ctype, body = self._get("/benchlab/analytics.html", auth=False)
        self.assertEqual((status, ctype), (200, "text/html; charset=utf-8"))
        self.assertIn(b"Bench Lab", body)
        status, ctype, _ = self._get("/benchlab/vendor/three.module.min.js", auth=False)
        self.assertEqual((status, ctype), (200, "text/javascript; charset=utf-8"))
        status, _, _ = self._get("/benchlab/", auth=False)
        self.assertEqual(status, 200)
        for bad in ("/benchlab/../server.py", "/benchlab/x.py", "/benchlab/nope.html", "/benchlab/.hidden.js"):
            self.assertIsNone(bench_static.static(bad), bad)

    def test_data_routes_need_auth(self):
        for path in ("/research/bench/analytics", "/research/bench/importance?metric=composite_score",
                     "/research/bench/compare?a=_agent_claude_bench_child&b=_agent_claude_bench_base",
                     "/research/bench/training", "/research/bench/training/demo"):
            status, _, body = self._get(path)
            self.assertEqual(status, 200, path)
            status, _, _ = self._get(path, auth=False)
            self.assertIn(status, (401, 403), path)
        status, _, body = self._get("/research/bench/training/demo")
        self.assertEqual(json.loads(body)["landscape"]["analysis"]["basin"] in ("flat", "moderate", "sharp"), True)
        status, _, _ = self._get("/research/bench/embedding?runs=&dims=3")
        self.assertEqual(status, 400)
        status, _, _ = self._get("/research/bench/compare?a=&b=x")
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
