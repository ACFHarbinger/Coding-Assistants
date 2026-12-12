"""Read-only bench-review routes over a synthetic runs root."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.dashboard.bench import review as br
from src.server import routes
from src.shared.errors import JobError

PNG = b"\x89PNG\r\n\x1a\nfake-sheet"


def _score(composite: float, images: list[tuple[str, float]]) -> dict:
    return {
        "composite_score": composite,
        "dino_style_cos": 0.95,
        "siglip_cos": 0.86,
        "dino_cos": sum(v for _, v in images) / len(images),
        "cel_low_zdist": 2.0,
        "per_image": [{"file": name, "dino_cos": value} for name, value in images],
    }


class BenchReviewTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "runs"
        self.root.mkdir()
        self._write_run("base_run", 10, 0.70, 0.60, [("dev1_cap_s101.png", 0.60), ("dev2_bucket_s101.png", 0.62)])
        self._write_run("child_run", 20, 0.74, 0.65, [("dev1_cap_s101.png", 0.70), ("dev2_bucket_s101.png", 0.61)])
        (self.root / "child_run" / "sheet_1.png").write_bytes(PNG)
        (self.root / "child_run" / "summary.json").write_text(json.dumps({"base": "base_run"}), encoding="utf-8")
        self.patch = patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.root)})
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def _write_run(self, name: str, mtime: int, dev: float, ev: float, images: list[tuple[str, float]]) -> None:
        run = self.root / name
        run.mkdir()
        (run / "config.json").write_text("{}", encoding="utf-8")
        (run / "score_dev_t1.json").write_text(json.dumps(_score(dev, images)), encoding="utf-8")
        (run / "score_eval_t1.json").write_text(json.dumps(_score(ev, images)), encoding="utf-8")
        os.utime(run, (mtime, mtime))

    def test_list_runs_scores_and_sheets(self):
        data = br.list_runs()
        names = [r["name"] for r in data["runs"]]
        self.assertEqual(names, ["base_run", "child_run"])
        child = data["runs"][1]
        self.assertEqual(child["n_sheets"], 1)
        self.assertEqual(child["sheets"], ["sheet_1.png"])
        self.assertAlmostEqual(child["dev"]["composite_score"], 0.74)
        self.assertAlmostEqual(child["eval"]["composite_score"], 0.65)
        self.assertIn("dino_cos", child["dev"])
        self.assertEqual(data["metrics"][0], "composite_score")

    def test_trends_sort_by_mtime(self):
        data = br.trends("composite_score", "dev")
        self.assertEqual(data["metric"], "composite_score")
        points = data["series"]["dev"]
        self.assertEqual([p["name"] for p in points], ["base_run", "child_run"])
        self.assertAlmostEqual(points[0]["value"], 0.70)
        self.assertAlmostEqual(points[1]["value"], 0.74)

    def test_trends_refuse_unknown_metric(self):
        with self.assertRaises(JobError) as ctx:
            br.trends("not_a_metric")
        self.assertEqual(ctx.exception.status, 400)

    def test_deltas_vs_chosen_base(self):
        data = br.deltas("child_run", "base_run", "dev")
        rows = {r["file"]: r for r in data["splits"]["dev"]}
        self.assertAlmostEqual(rows["dev1_cap_s101.png"]["delta"], 0.10)
        self.assertEqual(rows["dev1_cap_s101.png"]["shot"], "dev1_cap")
        self.assertAlmostEqual(rows["dev2_bucket_s101.png"]["delta"], -0.01)

    def test_deltas_refuse_same_run(self):
        with self.assertRaises(JobError) as ctx:
            br.deltas("child_run", "child_run")
        self.assertEqual(ctx.exception.status, 400)

    def test_sheet_bytes_and_bad_name(self):
        data, ctype = br.sheet_bytes("child_run", "sheet_1.png")
        self.assertEqual(data, PNG)
        self.assertEqual(ctype, "image/png")
        listed = br.sheets("child_run")
        self.assertEqual(listed["sheets"][0]["file"], "sheet_1.png")
        with self.assertRaises(JobError):
            br.sheet_bytes("child_run", "../sheet_1.png")
        with self.assertRaises(JobError):
            br.sheet_bytes("child_run", "notes.txt")

    def test_api_claims_get_only(self):
        self.assertTrue(routes.claims("GET", "/bench-review/runs"))
        self.assertTrue(routes.claims("GET", "/bench-review/trends"))
        self.assertFalse(routes.claims("POST", "/bench-review/runs"))
        self.assertFalse(routes.claims("GET", "/bench-review/secret"))
        status, payload, ctype = routes.handle("GET", "/bench-review/runs", {}, None, b"", None)
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        self.assertEqual(len(payload["runs"]), 2)
        status, body, image_type = routes.handle(
            "GET", "/bench-review/sheet", {"run": ["child_run"], "file": ["sheet_1.png"]}, None, b"", None)
        self.assertEqual(status, 200)
        self.assertEqual(image_type, "image/png")
        self.assertEqual(body, PNG)


if __name__ == "__main__":
    unittest.main()
