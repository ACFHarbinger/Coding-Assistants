from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.request
from unittest.mock import patch

from src.dashboard.review.blind import best_of_four
from src.server import serve
from src.server.accounts import bootstrap_overseer
from src.server.routes import claims
from src.shared.errors import JobError


class BestOfFourTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": self._tmp.name,
                                      "ROGUE_PLAY_HOT": self._tmp.name + "/hot"})
        env.start()
        self.addCleanup(env.stop)
        self.images = {f"run-{i}": {f"image-{i}.png": bytes([i]) * 20} for i in range(4)}
        self.t1 = {run: {file: True for file in files} for run, files in self.images.items()}
        get_run = patch.object(best_of_four.research_runs, "get_run",
                               side_effect=lambda run: {"t1": self.t1[run]})
        get_run.start()
        self.addCleanup(get_run.stop)
        image = patch.object(best_of_four.research_runs, "image_bytes",
                             side_effect=lambda run, file, which: self.images[run][file])
        image.start()
        self.addCleanup(image.stop)

    def payload(self) -> dict:
        return {
            "set_id": "set-a",
            "candidates": [
                {"run": f"run-{i}", "file": f"image-{i}.png", "recipe": f"recipe-{i}",
                 "seed": 100 + i, "scores": {"composite": 0.7 + i / 100}}
                for i in range(4)
            ],
        }

    def test_sheet_hides_metadata_and_serves_permuted_images(self) -> None:
        with patch.object(best_of_four.secrets.SystemRandom, "shuffle",
                          side_effect=lambda order: order.__setitem__(slice(None), [2, 0, 3, 1])):
            public = best_of_four.create_sheet(self.payload())
        self.assertEqual(public["order"], [1, 2, 3, 4])
        self.assertNotIn("recipe", json.dumps(public))
        self.assertNotIn("seed", json.dumps(public))
        self.assertNotIn("run-0", json.dumps(public))
        self.assertEqual(best_of_four.image_bytes(public["sheet_id"], 1), self.images["run-2"]["image-2.png"])
        self.assertEqual(best_of_four.image_bytes(public["sheet_id"], 4), self.images["run-1"]["image-1.png"])

    def test_requires_four_distinct_t1_checked_images(self) -> None:
        bad = self.payload()
        bad["candidates"] = bad["candidates"][:3]
        with self.assertRaisesRegex(JobError, "exactly four"):
            best_of_four.create_sheet(bad)
        bad = self.payload()
        bad["candidates"][3] = bad["candidates"][0]
        with self.assertRaisesRegex(JobError, "distinct"):
            best_of_four.create_sheet(bad)
        self.t1["run-0"]["image-0.png"] = False
        with self.assertRaisesRegex(JobError, "T1-checked"):
            best_of_four.create_sheet(self.payload())

    def test_pick_appends_all_slot_scores_and_seals_sheet(self) -> None:
        public = best_of_four.create_sheet(self.payload())
        result = best_of_four.record_pick({"sheet_id": public["sheet_id"], "reviewer": "Cross",
                                           "selected_slot": 2})
        self.assertEqual(result["pick_count"], 1)
        lines = best_of_four.log_path().read_text().splitlines()
        self.assertEqual(len(lines), 1)
        row = json.loads(lines[0])
        self.assertEqual(row["type"], "rp-blind4-pick@1")
        self.assertEqual(row["selected_slot"], 2)
        self.assertEqual([c["slot"] for c in row["candidates"]], [1, 2, 3, 4])
        self.assertEqual(sorted(c["seed"] for c in row["candidates"]), [100, 101, 102, 103])
        self.assertTrue(all("recipe" in c and "scores" in c for c in row["candidates"]))
        with self.assertRaisesRegex(JobError, "already logged"):
            best_of_four.record_pick({"sheet_id": public["sheet_id"], "reviewer": "Cross",
                                      "selected_slot": 1})
        self.assertEqual(len(best_of_four.log_path().read_text().splitlines()), 1)

    def test_reject_all_reason_is_required_and_validated(self) -> None:
        public = best_of_four.create_sheet(self.payload())
        with self.assertRaisesRegex(JobError, "valid reject_reason"):
            best_of_four.record_pick({"sheet_id": public["sheet_id"], "reviewer": "Cross",
                                      "selected_slot": 0})
        best_of_four.record_pick({"sheet_id": public["sheet_id"], "reviewer": "Cross",
                                  "selected_slot": 0, "reject_reason": "anatomy"})
        row = json.loads(best_of_four.log_path().read_text())
        self.assertEqual(row["reject_reason"], "anatomy")

    def test_http_round_trip(self) -> None:
        headers = {"Authorization": "Bearer " + bootstrap_overseer("test-overseer")}
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"
        request = urllib.request.Request(
            f"{base}/blind4/sheet", data=json.dumps(self.payload()).encode(), method="POST",
            headers={**headers, "Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            self.assertEqual(response.status, 201)
            sheet = json.load(response)
        with urllib.request.urlopen(urllib.request.Request(
                f"{base}/blind4/image?sheet={sheet['sheet_id']}&slot=1", headers=headers)) as response:
            self.assertEqual(response.headers["Content-Type"], "image/png")
            self.assertEqual(len(response.read()), 20)
        pick = {"sheet_id": sheet["sheet_id"], "reviewer": "Cross", "selected_slot": 3}
        request = urllib.request.Request(
            f"{base}/blind4/pick", data=json.dumps(pick).encode(), method="POST",
            headers={**headers, "Content-Type": "application/json"})
        with urllib.request.urlopen(request) as response:
            self.assertEqual(response.status, 201)
            self.assertEqual(json.load(response)["selected_slot"], 3)

    def test_routes_are_claimed(self) -> None:
        self.assertTrue(claims("POST", "/blind4/sheet"))
        self.assertTrue(claims("GET", "/blind4/image"))
        self.assertTrue(claims("POST", "/blind4/pick"))
        self.assertFalse(claims("GET", "/blind4/pick"))


if __name__ == "__main__":
    unittest.main()
