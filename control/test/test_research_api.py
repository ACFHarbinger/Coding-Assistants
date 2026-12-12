"""Research dashboard API route tests."""

from __future__ import annotations

import hashlib
import json
import os
import sys
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

from src.dashboard.research import journals as rj
from src.dashboard.research import runs as rr
from src.server import serve
from src.server.accounts import bootstrap_overseer

from _research_util import JOURNAL, PNG, RunsBase, _dead_port, _FakeComfy, _patch_journal_repo, one_slot
from rp_host import needs_host

# --------------------------------------------------------------------- HTTP routes

class ResearchApiTests(RunsBase):
    def setUp(self) -> None:
        super().setUp()
        self.repo = self.tmp / "repo"
        jdir = self.repo / "docs" / "design" / "journals"
        jdir.mkdir(parents=True)
        (jdir / "test_line.md").write_text(JOURNAL, encoding="utf-8")
        repo_patch = _patch_journal_repo(self.repo)
        repo_patch.__enter__()
        self.addCleanup(repo_patch.__exit__, None, None, None)
        self.token = bootstrap_overseer("test-overseer")
        launcher = rr.RunLauncher(
            command=lambda job: [sys.executable, "-c", "print('[style_lab] phase=render')"],
            health=lambda: True, slots=one_slot)
        rr.set_launcher(launcher)
        self.addCleanup(rr.set_launcher, None)
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def _req(self, method: str, path: str, payload=None, *, auth: bool = True):
        body = None if payload is None else json.dumps(payload).encode()
        headers = {"Authorization": "Bearer " + self.token} if auth else {}
        if body is not None:
            headers["content-type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req) as response:
                raw = response.read()
                ctype = response.headers.get("Content-Type", "")
                return response.status, (json.loads(raw) if ctype.startswith("application/json") else raw)
        except urllib.error.HTTPError as exc:
            out = json.loads(exc.read().decode() or "{}")
            exc.close()
            return exc.code, out

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_paper_briefing_and_screened_figure_route(self):
        papers = self.repo / rj.PAPERS_REL
        papers.mkdir(parents=True)
        asset = self.repo / "docs/deck/assets/chart.png"
        asset.parent.mkdir(parents=True)
        asset.write_bytes(b"screened test bytes")
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()[:12]
        (papers / "notes.md").write_text("unrelated")
        (asset.parent / "alias.png").symlink_to(asset)
        figures = [
            ("docs/deck/assets/chart.png", "0.39"),
            ("docs/deck/assets/alias.png", "0"),
            ("temp/ref-frames/runs/example.png", "0"),
            ("generation/benchmark/keys/example.png", "0"),
            ("game/art/anchors/example.png", "0"),
            ("game/art/allure-t2/example.png", "0"),
            ("game/art/../private.png", "0"),
            ("game/art/rejected.png", "0.4"),
            ("game/art/missing-screen.png", "nan"),
        ]
        paper = papers / "journal-test.md"
        paper.write_text(JOURNAL.replace("journal: test-line", "journal: journal-test") + """
## Metric tables
### Accuracy
| Case | Score |
| --- | --- |
| First | -0.5 |

## Experiment queue
| Queue ID | Change |
| --- | --- |
| Q1 | Evaluate `a||b` |

## Example figures
| Figure path | SHA-256 (prefix) | NudeNet max | What it demonstrates |
| --- | --- | --- | --- |
""" + "".join(f"| `{path}` | `{digest}` | {score} | Sample |\n" for path, score in figures))
        route = "/research/journals/journal-test"
        _, listed = self._req("GET", "/research/journals")
        self.assertEqual([j["id"] for j in listed["journals"]], ["test-line", "journal-test"])
        status, journal = self._req("GET", route)
        self.assertEqual(status, 200)
        briefing = journal["briefing"]
        self.assertEqual(briefing["metrics"][0]["rows"], [["First", "-0.5"]])
        self.assertEqual(briefing["queue"][0]["rows"], [["Q1", "Evaluate a||b"]])
        self.assertIn("Dead ends", [s["title"] for s in briefing["notes"]])
        self.assertEqual([f["path"] for f in briefing["figures"]], [figures[0][0]])
        url = route + "/figures/" + digest
        self.assertEqual(self._req("GET", url), (200, asset.read_bytes()))
        asset.write_bytes(b"changed")
        self.assertEqual(self._req("GET", url)[0], 404)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_paper_run_gallery_root(self):
        with patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp / "approved-runs")}):
            self.assertEqual(rj._figure_path("runs/pass/example.jpg", self.repo),
                             self.tmp / "approved-runs/pass/example.jpg")
        for blocked in ("temp/ref-frames/runs", "generation/benchmark/keys"):
            with patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp / blocked)}):
                self.assertIsNone(rj._figure_path("runs/pass/example.jpg", self.repo))

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_journal_routes(self):
        status, listed = self._req("GET", "/research/journals")
        self.assertEqual(status, 200)
        self.assertEqual(listed["journals"][0]["id"], "test-line")
        status, j = self._req("GET", "/research/journals/test-line")
        self.assertEqual(status, 200)
        self.assertEqual(len(j["sessions"]), 2)
        status, _ = self._req("GET", "/research/journals/nope")
        self.assertEqual(status, 404)
        status, out = self._req("POST", "/research/journals/test-line/sessions",
                                {"date": "2026-12-01", "title": "Next", "narrative": "n"}, auth=False)
        self.assertEqual(status, 401)
        status, out = self._req("POST", "/research/journals/test-line/sessions",
                                {"date": "2026-12-01", "title": "Next", "narrative": "n"})
        self.assertEqual(status, 201)
        self.assertEqual(out["session"]["title"], "Next")
        row = {"id": "h1", "base": "c3", "shots": "all", "change": "c", "dev": "0.1 (+0.01)", "eval": "—",
               "verdict": "keep", "run": "_agent_claude_h1"}
        status, out = self._req("POST", "/research/journals/test-line/rows", row)
        self.assertEqual(status, 201)
        self.assertEqual(out["row"]["id"], "h1")
        status, _ = self._req("POST", "/research/journals/test-line/rows", row)
        self.assertEqual(status, 409)
        status, _ = self._req("POST", "/research/journals/test-line/rows", {**row, "id": "h2", "verdict": "meh"})
        self.assertEqual(status, 400)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_run_routes(self):
        status, listed = self._req("GET", "/research/runs?prefix=_agent_claude_")
        self.assertEqual(status, 200)
        self.assertEqual([r["name"] for r in listed["runs"]], ["_agent_claude_g_cfg30"])
        status, detail = self._req("GET", "/research/runs/_agent_claude_g_cfg30")
        self.assertEqual(status, 200)
        self.assertEqual(detail["base"], "base_v2")
        status, data = self._req("GET", "/research/runs/_agent_claude_g_cfg30/image?file=dev3_gym_s101.png&set=run")
        self.assertEqual((status, data), (200, PNG + b"new"))
        status, data = self._req("GET", "/research/runs/_agent_claude_g_cfg30/image?file=dev1_cap&set=og")
        self.assertEqual((status, data), (200, PNG + bytes([0])))
        status, _ = self._req("GET", "/research/runs/_agent_claude_g_cfg30/image?file=%2E%2E%2Fx.png")
        self.assertEqual(status, 400)
        status, _ = self._req("PUT", "/research/runs/_agent_claude_g_cfg30/t1", {"dev3_gym_s101.png": True},
                              auth=False)
        self.assertEqual(status, 401)
        status, merged = self._req("PUT", "/research/runs/_agent_claude_g_cfg30/t1", {"dev3_gym_s101.png": True})
        self.assertEqual((status, merged), (200, {"dev3_gym_s101.png": True}))
        status, out = self._req("POST", "/research/runs", {"name": "api1", "base": "base_v2", "edit": "pass"},
                                auth=False)
        self.assertEqual(status, 401)
        status, out = self._req("POST", "/research/runs", {"name": "api1", "base": "base_v2", "edit": "pass"})
        self.assertEqual(status, 202)
        job_id = out["job"]["id"]
        rr.launcher().wait(job_id)
        status, got = self._req("GET", f"/research/runs/jobs/{job_id}")
        self.assertEqual(status, 200)
        self.assertEqual(got["job"]["status"], "done")
        status, jobs = self._req("GET", "/research/runs/jobs")
        self.assertEqual([j["id"] for j in jobs["jobs"]], [job_id])
        status, cancelled = self._req("POST", f"/research/runs/jobs/{job_id}/cancel")
        self.assertEqual((status, cancelled["job"]["status"]), (200, "done"))

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_launch_refused_when_comfy_down(self):
        rr.set_launcher(rr.RunLauncher(command=lambda job: ["false"], health=lambda: False))
        status, out = self._req("POST", "/research/runs", {"name": "api2", "base": "base_v2", "edit": "pass"})
        self.assertEqual(status, 503)
        self.assertIn("ComfyUI", out["error"])


    # -- round 11m: lineage, sweep, queue watcher routes

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_lineage_route_joins_journal_verdicts(self):
        status, out = self._req("GET", "/research/runs/lineage")
        self.assertEqual(status, 200)
        nodes = {n["name"]: n for n in out["nodes"]}
        self.assertEqual(nodes["_agent_claude_g_cfg30"]["verdict"], "candidate")
        self.assertEqual(nodes["_agent_claude_g_cfg30"]["row_id"], "g_cfg30")
        self.assertEqual(nodes["_agent_claude_g_cfg30"]["parent"], "base_v2")
        self.assertIn({"from": "base_v2", "to": "_agent_claude_g_cfg30", "via": "run"}, out["edges"])
        self.assertIn("base_v2", out["roots"])
        # "lineage" and "sweep" are route names, never run folders.
        for path in ("/research/runs/lineage/image?file=a.png", "/research/runs/sweep"):
            status, _ = self._req("GET", path)
            self.assertEqual(status, 404, path)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_sweep_route_is_overseer_only_and_atomic(self):
        payload = {"name": "sw", "agent": "claude", "base": "base_v2", "shots": "all",
                   "template": "w['cfg']={v}", "values": ["3.0", "3.5"]}
        status, _ = self._req("POST", "/research/runs/sweep", payload, auth=False)
        self.assertEqual(status, 401)
        for bad, code in (({**payload, "base": "../etc"}, 400), ({**payload, "template": "w['cfg']=3"}, 400),
                          ({**payload, "values": [str(i) for i in range(13)]}, 400)):
            status, out = self._req("POST", "/research/runs/sweep", bad)
            self.assertEqual(status, code, out)
        self.assertEqual(rr.launcher().list()["jobs"], [])
        status, out = self._req("POST", "/research/runs/sweep", payload)
        self.assertEqual(status, 202, out)
        self.assertEqual([j["name"] for j in out["jobs"]], ["_agent_claude_sw_1", "_agent_claude_sw_2"])
        self.assertEqual([j["request"]["edit"] for j in out["jobs"]], ["w['cfg']=3.0", "w['cfg']=3.5"])
        for job in out["jobs"]:
            rr.launcher().wait(job["id"])

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_comfy_queue_route_and_gpu_lock(self):
        with patch.dict(os.environ, {"COMFYUI_URL": f"http://127.0.0.1:{_dead_port()}"}):
            status, out = self._req("GET", "/research/comfy/queue")
        self.assertEqual(status, 503)
        self.assertIn("ComfyUI", out["error"])
        fake = _FakeComfy({"queue_running": [[7, "abc", {"1": {}, "2": {}}, {}, []]], "queue_pending": []})
        self.addCleanup(fake.close)
        with patch.dict(os.environ, {"COMFYUI_URL": fake.url}):
            status, out = self._req("GET", "/research/comfy/queue")
        self.assertEqual(status, 200)
        self.assertEqual((out["running"], out["pending"]), (1, 0))
        self.assertEqual(out["items"][0], {"state": "running", "number": 7, "prompt_id": "abc", "nodes": 2})
        status, out = self._req("GET", "/research/gpu-lock")
        self.assertEqual((status, out["lock"]), (200, "free"))
        self.assertEqual([slot["lock"] for slot in out["slots"]], ["free"] * len(out["slots"]))
        status, _ = self._req("POST", "/research/gpu-lock", {})
        self.assertIn(status, {401, 403, 404, 405})


if __name__ == "__main__":
    unittest.main()
