"""Read-only HPO study routes. No GPU and no writes into the study tree."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from src.dashboard.research import hpo_studies
from src.server import routes
from src.shared.errors import JobError
from rp_host import needs_host

_PNG = b"\x89PNG\r\n\x1a\nfake"


def _study(root: Path, name: str = "demo") -> Path:
    run = root / name / "trial_0000_f0"
    run.mkdir(parents=True)
    (run / "sheet.png").write_bytes(_PNG)
    (run / "notes.txt").write_text("not an image", encoding="utf-8")
    outside = root / "secret.png"
    outside.write_bytes(_PNG)
    doc = {
        "schema": "rp-hpo-study@1",
        "strategy": "nsga2",
        "evaluator": "benchmark",
        "budget": 4,
        "seed": 7,
        "n_trials": 2,
        "n_failed": 1,
        "best": {"index": 0, "objective": 0.8, "params": {"cfg": 3.5}},
        "pareto": [0],
        "pareto_representative": 0,
        "importance": {"cfg": {"eta2": 0.4, "p": 0.02, "share": 1.0}},
        "trials": [
            {
                "index": 0,
                "status": "ok",
                "objective": 0.8,
                "mean": 0.8,
                "se": 0.01,
                "fidelity": 0,
                "values": [0.8, 0.2],
                "params": {"cfg": 3.5},
                "info": {"run_dir": str(run)},
            },
            {"index": 1, "status": "error", "objective": None, "error": "boom", "params": {}},
        ],
    }
    (root / name / "study.json").write_text(json.dumps(doc), encoding="utf-8")
    return run


class HpoStudiesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.prev = os.environ.get("ROGUE_PLAY_HPO_DIR")
        os.environ["ROGUE_PLAY_HPO_DIR"] = str(self.root)

    def tearDown(self) -> None:
        if self.prev is None:
            os.environ.pop("ROGUE_PLAY_HPO_DIR", None)
        else:
            os.environ["ROGUE_PLAY_HPO_DIR"] = self.prev
        self.tmp.cleanup()

    def test_list_and_detail(self) -> None:
        _study(self.root)
        (self.root / "notes.txt").write_text("ignore", encoding="utf-8")
        listed = hpo_studies.list_studies()
        self.assertEqual([row["name"] for row in listed["studies"]], ["demo"])
        self.assertEqual(listed["studies"][0]["best_objective"], 0.8)
        self.assertEqual(listed["studies"][0]["pareto_n"], 1)

        detail = hpo_studies.get_study("demo")
        self.assertEqual(detail["strategy"], "nsga2")
        self.assertEqual(detail["pareto"], [0])
        self.assertTrue(detail["trials"][0]["on_pareto"])
        self.assertFalse(detail["trials"][1]["on_pareto"])
        self.assertEqual(detail["importance"][0]["name"], "cfg")
        self.assertNotIn("spec", detail)

    def test_trial_images_stay_inside_the_study_root(self) -> None:
        _study(self.root)
        files = hpo_studies.trial_files("demo", 0)
        self.assertEqual([row["rel"] for row in files["files"]], ["sheet.png"])
        data, ctype = hpo_studies.media_bytes("demo", 0, "sheet.png")
        self.assertEqual(data, _PNG)
        self.assertEqual(ctype, "image/png")
        with self.assertRaises(JobError):
            hpo_studies.media_bytes("demo", 0, "../secret.png")
        with self.assertRaises(JobError):
            hpo_studies.media_bytes("demo", 0, "notes.txt")

    def test_run_dir_outside_the_root_is_refused(self) -> None:
        _study(self.root)
        with tempfile.TemporaryDirectory() as outside_name:
            other = Path(outside_name)
            (other / "x.png").write_bytes(_PNG)
            path = self.root / "demo" / "study.json"
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc["trials"][0]["info"]["run_dir"] = str(other)
            path.write_text(json.dumps(doc), encoding="utf-8")
            with self.assertRaises(JobError) as caught:
                hpo_studies.trial_files("demo", 0)
            self.assertEqual(caught.exception.status, 403)

    @needs_host()
    def test_routes_are_get_only(self) -> None:
        _study(self.root)
        self.assertTrue(routes.claims("GET", "/hpo/studies"))
        self.assertTrue(routes.claims("GET", "/hpo/studies/demo"))
        self.assertTrue(routes.claims("GET", "/hpo/studies/demo/trials/0/files"))
        self.assertTrue(routes.claims("GET", "/hpo/studies/demo/trials/0/media"))
        self.assertFalse(routes.claims("POST", "/hpo/studies"))
        self.assertFalse(routes.claims("PUT", "/hpo/studies/demo"))
        self.assertTrue(routes.claims("POST", "/hpo/studies/demo/sheet"))
        self.assertTrue(routes.claims("GET", "/hpo/studies/demo/sheet"))
        with self.assertRaises(JobError) as missing_sheet:
            routes.handle("GET", "/hpo/studies/demo/sheet", {}, None, b"", None)
        self.assertEqual(missing_sheet.exception.status, 404)
        with self.assertRaises(JobError) as no_shots:
            routes.handle("POST", "/hpo/studies/demo/sheet", {}, {}, b"", None)
        self.assertEqual(no_shots.exception.status, 400)
        with self.assertRaises(JobError) as bad_out:
            hpo_studies.build_sheet("demo", {"out": "../x.png"})
        self.assertEqual(bad_out.exception.status, 400)

        status, body, ctype = routes.handle("GET", "/hpo/studies", {}, None, b"", None)
        self.assertEqual(status, 200)
        self.assertEqual(body["studies"][0]["name"], "demo")
        self.assertIn("json", ctype)

        status, raw, ctype = routes.handle(
            "GET", "/hpo/studies/demo/trials/0/media", {"rel": ["sheet.png"]}, None, b"", None
        )
        self.assertEqual(status, 200)
        self.assertEqual(raw, _PNG)
        self.assertEqual(ctype, "image/png")

        with self.assertRaises(JobError) as missing:
            routes.handle("GET", "/hpo/studies/nope", {}, None, b"", None)
        self.assertEqual(missing.exception.status, 404)


if __name__ == "__main__":
    unittest.main()
