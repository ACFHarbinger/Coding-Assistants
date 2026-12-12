from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from src.dashboard.review.blind import best_of_four, best_of_four_queue
from src.server import serve
from src.server.accounts import bootstrap_overseer, save_account
from src.server.routes import claims
from src.shared.errors import JobError


class QueueTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.runs = self.root / "runs"
        self.runs.mkdir()
        env = patch.dict(os.environ, {"ROGUE_PLAY_DATA": str(self.root / "data"),
                                      "ROGUE_PLAY_HOT": str(self.root / "hot"),
                                      "ROGUE_PLAY_RESEARCH_RUNS": str(self.runs)})
        env.start()
        self.addCleanup(env.stop)

    def make_run(self, name: str, shots=("shotA",), seeds=(101,), checked=True, scored=True,
                 label: str | None = "label", payload: str | None = None) -> None:
        run = self.runs / name
        (run / "images").mkdir(parents=True)
        (run / "config.json").write_text("{}")
        if label:
            (run / "change.txt").write_text(f"BASE = base\n{label} for {name}\n")
        rows, t1 = [], {}
        for shot in shots:
            for seed in seeds:
                file = f"{shot}_s{seed}.png"
                (run / "images" / file).write_bytes((payload or name).encode() + file.encode())
                rows.append({"file": file, "dino_cos": 0.5, "siglip_cos": 0.6})
                t1[file] = checked
        if scored:
            (run / "score_dev_t1.json").write_text(json.dumps({"per_image": rows}))
        if checked is not None:
            (run / "t1_checked.json").write_text(json.dumps(t1))

    def runs_four(self, **kw) -> None:
        for index in range(4):
            self.make_run(f"run{index}", **kw)

    def test_nothing_is_created_without_t1_checks(self) -> None:
        self.runs_four(checked=False)
        self.make_run("run9", checked=None)
        result = best_of_four_queue.build_queue()
        self.assertEqual((result["created"], result["eligible_sets"], result["queue_total"]), (0, 0, 0))

    def test_unscored_and_three_image_groups_are_skipped(self) -> None:
        for index in range(3):
            self.make_run(f"three{index}", seeds=(7,))
        for index in range(4):
            self.make_run(f"unscored{index}", seeds=(8,), scored=False)
        self.assertEqual(best_of_four_queue.build_queue()["eligible_sets"], 0)

    def test_creates_sets_per_shot_and_seed_and_is_idempotent(self) -> None:
        for index in range(8):
            self.make_run(f"run{index}", shots=("shotA", "shotB"), seeds=(101, 202))
        first = best_of_four_queue.build_queue()
        self.assertEqual((first["created"], first["queue_total"]), (8, 8))
        second = best_of_four_queue.build_queue()
        self.assertEqual((second["created"], second["eligible_sets"], second["queue_total"]), (0, 0, 8))
        for sheet_id in best_of_four.sheet_ids():
            sheet = best_of_four._load_sheet(sheet_id)
            self.assertEqual(len({c["seed"] for c in sheet["candidates"]}), 1)
            self.assertEqual(len({c["file"] for c in sheet["candidates"]}), 1)
            self.assertEqual(len({c["run"] for c in sheet["candidates"]}), 4)

    def test_only_new_images_make_new_sets_and_used_images_are_never_reused(self) -> None:
        self.runs_four()
        best_of_four_queue.build_queue()
        for index in range(4, 8):
            self.make_run(f"run{index}")
        result = best_of_four_queue.build_queue()
        self.assertEqual((result["created"], result["queue_total"]), (1, 2))
        seen = [(c["run"], c["file"]) for sid in best_of_four.sheet_ids()
                for c in best_of_four._load_sheet(sid)["candidates"]]
        self.assertEqual(len(seen), len(set(seen)))

    def test_cap_counts_the_whole_queue_and_dry_run_creates_nothing(self) -> None:
        for index in range(4):
            self.make_run(f"run{index}", seeds=(1, 2, 3))
        dry = best_of_four_queue.build_queue(limit=2, dry_run=True)
        self.assertEqual((dry["would_create"], dry["created"], dry["queue_total"], dry["eligible_sets"]), (2, 0, 0, 3))
        self.assertEqual(best_of_four_queue.build_queue(limit=2)["created"], 2)
        self.assertEqual(best_of_four_queue.build_queue(limit=2)["created"], 0)
        self.assertEqual(best_of_four_queue.build_queue(limit=3)["created"], 1)
        for bad in (0, -1, 10_000, "5", True):
            with self.assertRaises(JobError):
                best_of_four_queue.build_queue(limit=bad)

    def test_identical_pixels_count_once(self) -> None:
        for index in range(4):
            self.make_run(f"dup{index}", payload="same")
        # run names differ, but file bytes include only payload and file name: identical images
        self.assertEqual(best_of_four_queue.build_queue()["eligible_sets"], 0)

    def test_labelled_runs_are_packed_first(self) -> None:
        for index in range(4):
            self.make_run(f"bare{index}", label=None)
        for index in range(4):
            self.make_run(f"named{index}")
        best_of_four_queue.build_queue(limit=1)  # room for one sheet: the labelled set must win it
        sheet = best_of_four._load_sheet(best_of_four.sheet_ids()[0])
        self.assertTrue(all(c["run"].startswith("named") for c in sheet["candidates"]))
        self.assertTrue(all(c["recipe"] != best_of_four_queue._UNLABELLED for c in sheet["candidates"]))

    def test_never_writes_t1_checks(self) -> None:
        self.runs_four()
        self.make_run("run8", checked=False)
        before = {p: p.read_text() for p in self.runs.glob("*/t1_checked.json")}
        best_of_four_queue.build_queue()
        self.assertEqual(before, {p: p.read_text() for p in self.runs.glob("*/t1_checked.json")})
        self.assertFalse(any(c["run"] == "run8" for sid in best_of_four.sheet_ids()
                             for c in best_of_four._load_sheet(sid)["candidates"]))

    def test_next_sheet_is_blind_and_steps_through_the_queue(self) -> None:
        for index in range(4):
            self.make_run(f"run{index}", seeds=(1, 2))
        best_of_four_queue.build_queue()
        seen = []
        for expected in (0, 1):
            nxt = best_of_four.next_sheet()
            self.assertEqual(nxt["progress"], {"picked": expected, "total": 2})
            text = json.dumps(nxt)
            for secret in ("run0", "run3", "label", "seed", "dino_cos", "shotA", ".png", "recipe"):
                self.assertNotIn(secret, text)
            self.assertEqual(nxt["sheet"]["order"], [1, 2, 3, 4])
            self.assertEqual(set(nxt["sheet"]), {"sheet_id", "set_id", "order", "reject_reasons"})
            seen.append(nxt["sheet"]["sheet_id"])
            self.assertEqual(best_of_four.next_sheet()["sheet"]["sheet_id"], seen[-1])  # no pick: same sheet
            best_of_four.record_pick({"sheet_id": seen[-1], "reviewer": "Cross", "selected_slot": 1 + expected})
        self.assertEqual(len(set(seen)), 2)
        done = best_of_four.next_sheet()
        self.assertIsNone(done["sheet"])
        self.assertEqual(done["progress"], {"picked": 2, "total": 2})

    def test_pick_rows_keep_their_format(self) -> None:
        self.runs_four()
        best_of_four_queue.build_queue()
        sheet_id = best_of_four.next_sheet()["sheet"]["sheet_id"]
        best_of_four.record_pick({"sheet_id": sheet_id, "reviewer": "Cross", "selected_slot": 3})
        row = json.loads(best_of_four.log_path().read_text())
        self.assertEqual(set(row), {"type", "recorded_at", "sheet_id", "set_id", "reviewer", "selected_slot",
                                    "reject_reason", "candidates"})
        self.assertEqual(row["type"], "rp-blind4-pick@1")
        self.assertEqual(set(row["candidates"][0]), {"slot", "run", "file", "recipe", "seed", "scores", "image_sha256"})

    def test_cli_dry_run(self) -> None:
        self.runs_four()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(best_of_four_queue.main(["--dry-run", "--limit", "5"]), 0)
        self.assertEqual(json.loads(out.getvalue())["would_create"], 1)
        self.assertEqual(best_of_four.progress()["total"], 0)

    def test_http_flow_and_overseer_gate(self) -> None:
        self.runs_four()
        overseer = {"Authorization": "Bearer " + bootstrap_overseer("test-overseer")}
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"

        def call(method, path, body=None, headers=overseer):
            data = json.dumps(body).encode() if body is not None else None
            request = urllib.request.Request(base + path, data=data, method=method,
                                             headers={**headers, "Content-Type": "application/json"})
            with urllib.request.urlopen(request) as response:
                return response.status, json.load(response)

        self.assertEqual(call("GET", "/blind4/next")[1], {"sheet": None, "progress": {"picked": 0, "total": 0}})
        status, result = call("POST", "/blind4/queue", {"limit": 10, "dry_run": True})
        self.assertEqual((status, result["would_create"]), (201, 1))
        self.assertEqual(call("GET", "/blind4/progress")[1], {"picked": 0, "total": 0})
        self.assertEqual(call("POST", "/blind4/queue", {"limit": 10})[1]["created"], 1)
        nxt = call("GET", "/blind4/next")[1]
        self.assertEqual(nxt["progress"], {"picked": 0, "total": 1})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            call("POST", "/blind4/queue", {"limit": 0})
        self.assertEqual(caught.exception.code, 400)
        caught.exception.close()
        with self.assertRaises(urllib.error.HTTPError) as caught:
            call("POST", "/blind4/queue", {}, headers={})
        self.assertIn(caught.exception.code, (401, 403))
        caught.exception.close()

    def test_every_blind4_route_requires_an_overseer(self) -> None:
        self.runs_four()
        overseer = bootstrap_overseer("test-overseer")
        partner = save_account("pat", "partner")["token"]
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"

        def status(method, path, body=None, token=None):
            headers = {"Content-Type": "application/json"}
            if token is not None:
                headers["Authorization"] = "Bearer " + token
            data = json.dumps(body).encode() if body is not None else None
            request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(request) as response:
                    return response.status
            except urllib.error.HTTPError as exc:
                code = exc.code
                exc.close()
                return code

        routes = [
            ("POST", "/blind4/sheet", {"set_id": "set-a", "candidates": []}),
            ("GET", "/blind4/image?sheet=x&slot=1", None),
            ("GET", "/blind4/next", None),
            ("GET", "/blind4/progress", None),
            ("POST", "/blind4/pick", {"sheet_id": "x", "reviewer": "Cross", "selected_slot": 1}),
            ("POST", "/blind4/queue", {"limit": 1}),
        ]
        for method, path, body in routes:
            self.assertEqual(status(method, path, body), 401, msg=path)
            self.assertEqual(status(method, path, body, token=partner), 403, msg=path)
        self.assertEqual(status("GET", "/blind4/progress", token=overseer), 200)

    def test_routes_are_claimed(self) -> None:
        self.assertTrue(claims("GET", "/blind4/next"))
        self.assertTrue(claims("GET", "/blind4/progress"))
        self.assertTrue(claims("POST", "/blind4/queue"))
        self.assertFalse(claims("GET", "/blind4/queue"))
        self.assertFalse(claims("POST", "/blind4/next"))


if __name__ == "__main__":
    unittest.main()
