"""Bench Lab step 2: annotation sidecar (``annotations.json``) validation, atomic save,
counts in the compare view, and the overseer-only PUT route."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from rp_host import require_host

require_host("pipeline/src/core/contracts/__init__.py")  # src.dashboard.bench imports it

from src.dashboard.bench import annotations as ba
from src.dashboard.bench import runs as bench_runs
from src.server import serve
from src.server.accounts import bootstrap_overseer
from src.shared.errors import JobError

from test_bench_runs import BenchBase

RUN = "_agent_claude_bench_child"


def _box(**kw) -> dict:
    item = {"image": {"kind": "gen", "file": "dev1_cap_s101.png"}, "shape": "bbox",
            "points": [[0.1, 0.2], [0.4, 0.5]], "label": "hands", "defect": "extra finger", "severity": 3}
    item.update(kw)
    return item


class AnnotationTests(BenchBase):
    def test_empty_run_has_default_vocabulary(self):
        data = ba.load(RUN)
        self.assertEqual(data["schema"], ba.SCHEMA)
        self.assertEqual(data["items"], [])
        self.assertIn("hands", data["labels"])

    def test_save_round_trip_and_counts(self):
        saved = ba.save(RUN, {"items": [
            _box(id="b1"),
            {"image": {"kind": "og", "shot": "dev2_bucket"}, "shape": "point", "points": [[0.5, 0.5]], "label": "eyes"},
            {"image": {"kind": "gen", "file": "dev1_cap_s101.png"}, "shape": "polyline",
             "points": [[0, 0], [0.5, 0.25], [1, 1]], "label": "lineart", "note": "wobbly contour"},
        ]})
        self.assertEqual(len(saved["items"]), 3)
        self.assertEqual(saved["items"][0]["id"], "b1")
        self.assertEqual(saved["items"][1]["severity"], 2)  # default
        self.assertEqual(ba.load(RUN)["items"], saved["items"])
        on_disk = json.loads((self.child / "annotations.json").read_text())
        self.assertEqual(on_disk["schema"], ba.SCHEMA)
        self.assertEqual(list(self.child.glob(".annotations.*")), [])  # no temp left behind
        cmp = bench_runs.compare(RUN)
        self.assertEqual(cmp["shots"][0]["variants"][0]["annotations"], 2)
        self.assertEqual(cmp["shots"][1]["og_annotations"], 1)
        self.assertEqual(ba.label_counts(self.child), {"hands": 1, "eyes": 1, "lineart": 1})
        self.assertTrue(bench_runs.list_fields(self.child)["bench"]["annotations"])

    def test_refusals_write_nothing(self):
        bad = [
            _box(image={"kind": "gen", "file": "not_in_run.png"}),
            _box(image={"kind": "gen", "file": "../config.json"}),
            _box(image={"kind": "og", "shot": "dev9"}),
            _box(shape="circle"),
            _box(points=[[0.1, 0.2]]),
            _box(points=[[0.1, 0.2], [1.5, 0.5]]),
            _box(points=[[0.1, 0.2], [0.1, 0.5]]),
            _box(label=""),
            _box(label="x" * 65),
            _box(label="<script>"),
            _box(severity=5),
            _box(severity=True),
            _box(id="../x"),
            _box(id=123),
            _box(note="n" * 501),
            _box(note="bad\x00ctrl"),
            _box(label="bad\x07label"),
            _box(created_at="not-a-timestamp"),
            _box(points=[[0.1, 0.2], [float("nan"), 0.5]]),
            {"shape": "point"},
            "not an object",
        ]
        for item in bad:
            with self.assertRaises(JobError, msg=json.dumps(item, allow_nan=True)[:120]):
                ba.save(RUN, {"items": [item]})
        with self.assertRaises(JobError):
            ba.save(RUN, {"items": [_box(id="a"), _box(id="a")]})
        with self.assertRaises(JobError):
            ba.save(RUN, {"items": [_box()] * (ba.MAX_ITEMS + 1)})
        with self.assertRaises(JobError):
            ba.save(RUN, {"nope": []})
        # kind="og" refused when that shot has no valid og_ref
        meta = json.loads((self.child / "run_meta.json").read_text())
        for im in meta["images"]:
            if im["shot"] == "dev1_cap":
                im["og_ref"] = "../sets_KEY.csv"
        (self.child / "run_meta.json").write_text(json.dumps(meta))
        with self.assertRaises(JobError):
            ba.save(RUN, {"items": [{"image": {"kind": "og", "shot": "dev1_cap"}, "shape": "point",
                                     "points": [[0.5, 0.5]], "label": "hands"}]})
        self.assertFalse((self.child / "annotations.json").exists())

    def test_corrupt_sidecar_reads_as_empty(self):
        (self.child / "annotations.json").write_text("{broken")
        self.assertEqual(ba.load(RUN)["items"], [])
        self.assertEqual(ba.counts(self.child), {})


class AnnotationRouteTests(BenchBase):
    def setUp(self) -> None:
        super().setUp()
        self.token = bootstrap_overseer("test-overseer")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.url = f"http://{host}:{port}"

    def _req(self, method: str, path: str, payload=None, auth: bool = True):
        data = None if payload is None else json.dumps(payload).encode()
        headers = {"content-type": "application/json"} if data else {}
        if auth:
            headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req) as resp:
                return resp.status, json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            body = exc.read()
            exc.close()
            return exc.code, json.loads(body or b"{}")

    def test_get_put_annotations(self):
        path = f"/research/bench/runs/{RUN}/annotations"
        status, data = self._req("GET", path)
        self.assertEqual((status, data["items"]), (200, []))
        status, _ = self._req("PUT", path, {"items": [_box()]}, auth=False)
        self.assertIn(status, (401, 403))
        status, data = self._req("PUT", path, {"items": [_box(id="r1")]})
        self.assertEqual(status, 200)
        self.assertEqual(data["items"][0]["id"], "r1")
        status, data = self._req("PUT", path, {"items": [_box(shape="circle")]})
        self.assertEqual(status, 400)
        status, data = self._req("GET", path)
        self.assertEqual([i["id"] for i in data["items"]], ["r1"])  # the refused PUT changed nothing

        # Large valid annotation PUT (>64 KiB, <1 MiB limit) succeeds
        items = [_box(id=f"big_{i}", note="a" * 300) for i in range(250)]
        status, data = self._req("PUT", path, {"items": items})
        self.assertEqual(status, 200)
        self.assertEqual(len(data["items"]), 250)


if __name__ == "__main__":
    import unittest
    unittest.main()
