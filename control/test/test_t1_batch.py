from __future__ import annotations

import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.dashboard.research.runs import t1_batch
from src.server import serve
from src.server.accounts import bootstrap_overseer, save_account
from src.server.routes import claims
from src.shared.errors import JobError
from rp_host import needs_host


class T1BatchTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.runs = self.root / "runs"
        self.runs.mkdir()
        env = patch.dict(os.environ, {
            "ROGUE_PLAY_DATA": str(self.root / "data"),
            "ROGUE_PLAY_RESEARCH_RUNS": str(self.runs),
            "ROGUE_PLAY_HOT": str(self.root / "hot"),
        })
        env.start()
        self.addCleanup(env.stop)

    def make_run(self, name: str, files: dict[str, bool | None], payload: str | None = None) -> Path:
        run = self.runs / name
        (run / "images").mkdir(parents=True)
        (run / "config.json").write_text("{}")
        t1 = {}
        for file, checked in files.items():
            (run / "images" / file).write_bytes((payload or name).encode() + file.encode())
            if checked is not None:
                t1[file] = checked
        if t1:
            (run / "t1_checked.json").write_text(json.dumps(t1))
        return run

    def test_preview_lists_only_runs_that_rendered_the_shot_and_seed(self) -> None:
        self.make_run("runA", {"shotA_s101.png": False, "shotA_s202.png": False})
        self.make_run("runB", {"shotA_s101.png": True})
        self.make_run("runC", {"shotB_s101.png": False})
        view = t1_batch.preview("shotA", 101)
        self.assertEqual(view["file"], "shotA_s101.png")
        self.assertEqual(view["count"], 2)
        self.assertEqual(view["already_checked"], 1)
        self.assertEqual(view["would_mark"], 1)
        self.assertEqual([row["run"] for row in view["images"]], ["runA", "runB"])
        self.assertEqual([row["checked"] for row in view["images"]], [False, True])

    def test_apply_marks_only_unchecked_images_and_undo_restores_them(self) -> None:
        a = self.make_run("runA", {"shotA_s101.png": False})
        b = self.make_run("runB", {"shotA_s101.png": True})
        c = self.make_run("runC", {"shotA_s101.png": None})
        before_b = (b / "t1_checked.json").read_text()
        result = t1_batch.apply({"shot": "shotA", "seed": 101})
        self.assertEqual(result["marked"], 2)
        self.assertIsNotNone(result["batch_id"])
        self.assertEqual(json.loads((a / "t1_checked.json").read_text())["shotA_s101.png"], True)
        self.assertEqual(json.loads((c / "t1_checked.json").read_text())["shotA_s101.png"], True)
        self.assertEqual((b / "t1_checked.json").read_text(), before_b)
        undone = t1_batch.undo({"batch_id": result["batch_id"]})
        self.assertEqual(undone["restored"], 2)
        self.assertFalse(json.loads((a / "t1_checked.json").read_text())["shotA_s101.png"])
        self.assertFalse(json.loads((c / "t1_checked.json").read_text())["shotA_s101.png"])
        self.assertTrue(json.loads((b / "t1_checked.json").read_text())["shotA_s101.png"])
        with self.assertRaisesRegex(JobError, "already been undone"):
            t1_batch.undo({"batch_id": result["batch_id"]})

    def test_apply_is_idempotent_when_everything_is_already_checked(self) -> None:
        self.make_run("runA", {"shotA_s101.png": True})
        first = t1_batch.apply({"shot": "shotA", "seed": 101})
        self.assertEqual((first["marked"], first["batch_id"]), (0, None))
        self.assertEqual(t1_batch.apply({"shot": "shotA", "seed": 101})["marked"], 0)

    def test_preview_does_not_write_t1_files(self) -> None:
        self.make_run("runA", {"shotA_s101.png": False})
        self.make_run("runB", {"shotA_s101.png": None})
        before = {p: (p.read_text() if p.is_file() else None)
                  for p in (self.runs / "runA" / "t1_checked.json",
                            self.runs / "runB" / "t1_checked.json")}
        t1_batch.preview("shotA", 101)
        after = {p: (p.read_text() if p.is_file() else None) for p in before}
        self.assertEqual(before, after)
        self.assertFalse((self.runs / "runB" / "t1_checked.json").is_file())

    def test_bad_shot_or_seed_or_batch(self) -> None:
        for shot, seed in (("bad shot", 1), ("", 1), ("shotA", -1), ("shotA", True), ("shotA", "x")):
            with self.assertRaises(JobError):
                t1_batch.preview(shot, seed)
        with self.assertRaises(JobError):
            t1_batch.undo({"batch_id": "not-a-uuid"})
        with self.assertRaisesRegex(JobError, "unknown"):
            t1_batch.undo({"batch_id": "12345678-1234-1234-1234-1234567890ab"})

    @needs_host()
    def test_http_preview_apply_undo_and_overseer_gate(self) -> None:
        self.make_run("runA", {"shotA_s101.png": False})
        self.make_run("runB", {"shotA_s101.png": False})
        overseer = bootstrap_overseer("test-overseer")
        partner = save_account("pat", "partner")["token"]
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        host, port = server.server_address[:2]
        base = f"http://{host}:{port}"

        def call(method, path, body=None, token=overseer):
            headers = {"Content-Type": "application/json"}
            if token is not None:
                headers["Authorization"] = "Bearer " + token
            data = json.dumps(body).encode() if body is not None else None
            request = urllib.request.Request(base + path, data=data, method=method, headers=headers)
            try:
                with urllib.request.urlopen(request) as response:
                    return response.status, json.load(response)
            except urllib.error.HTTPError as exc:
                out = json.loads(exc.read().decode() or "{}")
                exc.close()
                return exc.code, out

        status, view = call("GET", "/research/runs/t1-batch?shot=shotA&seed=101")
        self.assertEqual((status, view["would_mark"], view["count"]), (200, 2, 2))
        self.assertEqual(call("GET", "/research/runs/t1-batch?shot=shotA&seed=101", token=None)[0], 401)
        self.assertEqual(call("GET", "/research/runs/t1-batch?shot=shotA&seed=101", token=partner)[0], 403)
        self.assertEqual(call("POST", "/research/runs/t1-batch", {"shot": "shotA", "seed": 101},
                              token=partner)[0], 403)
        status, result = call("POST", "/research/runs/t1-batch", {"shot": "shotA", "seed": 101})
        self.assertEqual((status, result["marked"]), (200, 2))
        self.assertTrue((self.runs / "runA" / "t1_checked.json").is_file())
        status, undone = call("POST", "/research/runs/t1-batch/undo", {"batch_id": result["batch_id"]})
        self.assertEqual((status, undone["restored"]), (200, 2))
        self.assertFalse(json.loads((self.runs / "runA" / "t1_checked.json").read_text())["shotA_s101.png"])

    def test_routes_are_claimed(self) -> None:
        self.assertTrue(claims("GET", "/research/runs/t1-batch"))
        self.assertTrue(claims("POST", "/research/runs/t1-batch"))
        self.assertTrue(claims("POST", "/research/runs/t1-batch/undo"))
        self.assertFalse(claims("GET", "/research/runs/t1-batch/undo"))
        self.assertFalse(claims("PUT", "/research/runs/t1-batch"))


if __name__ == "__main__":
    unittest.main()
