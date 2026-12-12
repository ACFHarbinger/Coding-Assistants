"""Research run listing and run launcher tests."""

from __future__ import annotations

import fcntl
import json
import os
import sys
import time
import unittest

from src.dashboard.research import runs as rr
from src.shared.errors import JobError

from _research_util import FAKE_EXP, PNG, RunsBase, _write, one_slot
from common import gpu_lock
from rp_host import needs_host


class RunsReadTests(RunsBase):
    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_list_runs(self):
        listed = rr.list_runs()
        self.assertEqual(listed["root"], str(self.runs.resolve()))
        names = [r["name"] for r in listed["runs"]]
        self.assertEqual(names, ["_agent_claude_g_cfg30", "_agent_gemini_a_old", "base_v2"])
        runs = {r["name"]: r for r in listed["runs"]}
        new = runs["_agent_claude_g_cfg30"]
        self.assertEqual(new["agent"], "claude")
        self.assertEqual(new["change"], "w['cfg']=3.0")
        self.assertEqual(new["base"], "base_v2")
        self.assertEqual(new["shots"], "dev3_gym")
        self.assertEqual(new["dev"], {"base": 0.75, "value": 0.7546, "delta": 0.0046})
        self.assertEqual(new["n_images"], 2)
        self.assertEqual(new["t1"], {"checked": 0, "total": 2})
        self.assertTrue(new["has_t1_note"])
        old = runs["_agent_gemini_a_old"]
        self.assertEqual(old["agent"], "gemini_a")
        self.assertEqual(old["dev"], {"base": None, "value": 0.71, "delta": None})
        self.assertIsNone(old["eval"])
        self.assertEqual(old["shots"], "all")
        self.assertIsNone(old["base"])
        self.assertEqual([r["name"] for r in rr.list_runs("_agent_claude_")["runs"]], ["_agent_claude_g_cfg30"])

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_get_run_and_summary_fallback(self):
        d = rr.get_run("_agent_claude_g_cfg30")
        self.assertEqual(d["scores"]["dev"]["composite_score"], [0.75, 0.7546])
        self.assertEqual(d["shot_deltas"]["dev"], {"dev3_gym_s101.png": -0.131})
        self.assertEqual(d["images"], ["dev3_gym_s101.png", "dev3_gym_s202.png"])
        self.assertEqual(len(d["full16"]), 16)
        self.assertEqual(len(d["base_images"]), 16)
        self.assertEqual(d["og"]["dev1_cap"], "dev/t1/Show - 00 [x]_0ms.png")
        self.assertEqual(d["og"]["dev8_closeup"], "dev/t1/Show - 07 [x]_7ms.png")
        self.assertEqual(d["notes"], ["deleted one image"])
        self.assertEqual(d["config"]["workflow_defaults"]["cfg"], 5.0)
        old = rr.get_run("_agent_gemini_a_old")
        self.assertEqual(old["scores"]["dev"]["composite_score"], [None, 0.71])
        self.assertNotIn("eval", old["scores"])
        self.assertEqual(old["shot_deltas"], {"dev": {}, "eval": {}})
        self.assertEqual(old["base_images"], [])

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_graph_listing_serving_and_traversal(self):
        run = self.runs / "_agent_claude_g_cfg30"
        self.assertEqual(rr.get_run("_agent_claude_g_cfg30")["graphs"], [])
        graph = {"3": {"class_type": "KSampler", "inputs": {"seed": 101}}}
        _write(run / "graphs" / "dev3_gym_s101.json", graph)
        _write(run / "graphs" / "notes.txt", "ignored")
        self.assertEqual(rr.get_run("_agent_claude_g_cfg30")["graphs"], ["dev3_gym_s101.json"])
        self.assertEqual(json.loads(rr.graph_bytes("_agent_claude_g_cfg30", "dev3_gym_s101.json")), graph)
        _write(self.tmp / "secret.json", {"x": 1})
        os.symlink(self.tmp / "secret.json", run / "graphs" / "evil.json")
        for bad, code in (("../secret.json", 400), ("x.png", 400), (".h.json", 400),
                          ("evil.json", 400), ("missing.json", 404)):
            with self.assertRaises(rr.JobError) as ctx:
                rr.graph_bytes("_agent_claude_g_cfg30", bad)
            self.assertEqual(ctx.exception.status, code, bad)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_image_serving_and_traversal(self):
        self.assertEqual(rr.image_bytes("_agent_claude_g_cfg30", "dev3_gym_s101.png"), PNG + b"new")
        self.assertEqual(rr.image_bytes("_agent_claude_g_cfg30", "dev3_gym_s101.png", "full16"), PNG)
        self.assertEqual(rr.image_bytes("_agent_claude_g_cfg30", "dev3_gym_s101.png", "base"), PNG)
        self.assertEqual(rr.image_bytes("_agent_claude_g_cfg30", "dev3_gym", "og"), PNG + bytes([2]))
        _write(self.tmp / "secret.png", b"secret")
        os.symlink(self.tmp / "secret.png", self.runs / "_agent_claude_g_cfg30" / "images" / "evil.png")
        bad = [
            ("_agent_claude_g_cfg30", "../secret.png", "run", 400),
            ("_agent_claude_g_cfg30", "images/x.png", "run", 400),
            ("_agent_claude_g_cfg30", "x.jpg", "run", 400),
            ("_agent_claude_g_cfg30", ".hidden.png", "run", 400),
            ("_agent_claude_g_cfg30", "evil.png", "run", 400),
            ("_agent_claude_g_cfg30", "../dev3_gym", "og", 400),
            ("_agent_claude_g_cfg30", "dev9_none", "og", 404),
            ("_agent_claude_g_cfg30", "a.png", "other", 400),
            ("_agent_claude_g_cfg30", "missing.png", "run", 404),
            ("..", "a.png", "run", 400),
            ("_claude_lab", "a.png", "run", 400),
            ("a/b", "a.png", "run", 400),
            ("_agent_gemini_a_old", "dev3_gym_s101.png", "base", 404),
        ]
        for name, file, which, status in bad:
            with self.subTest(name=name, file=file, which=which):
                with self.assertRaises(JobError) as ctx:
                    rr.image_bytes(name, file, which)
                self.assertEqual(ctx.exception.status, status)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_t1_merge(self):
        run = "_agent_claude_g_cfg30"
        self.assertEqual(rr.save_t1(run, {"dev3_gym_s101.png": True}), {"dev3_gym_s101.png": True})
        merged = rr.save_t1(run, {"dev3_gym_s202.png": False})
        self.assertEqual(merged, {"dev3_gym_s101.png": True, "dev3_gym_s202.png": False})
        on_disk = json.loads((self.runs / run / "t1_checked.json").read_text())
        self.assertEqual(on_disk, merged)
        self.assertEqual(rr.list_runs("_agent_claude_")["runs"][0]["t1"], {"checked": 1, "total": 2})
        self.assertEqual(rr.get_run(run)["t1"], merged)
        for payload in ({"../x.png": True}, {"dev3_gym_s101.png": "yes"}, {"nope.png": True}, {}):
            with self.subTest(payload=payload):
                with self.assertRaises(JobError) as ctx:
                    rr.save_t1(run, payload)
                self.assertEqual(ctx.exception.status, 400)


class LauncherTests(RunsBase):
    def setUp(self) -> None:
        super().setUp()
        self.script = self.tmp / "fake_exp.py"
        self.script.write_text(FAKE_EXP)
        self.trace = self.tmp / "trace.txt"
        self.sleep = {"default": "0.3"}
        self.lock = gpu_lock.lock_path(0)  # under the test's own hot folder

        def command(job):
            req = job["request"]
            return [sys.executable, str(self.script), req["name"], req["shots"], req["edit"], str(self.trace),
                    self.sleep.get(req["name"], self.sleep["default"])]

        self.launcher = rr.RunLauncher(command=command, health=lambda: True, slots=one_slot,
                                       lock_poll=0.05)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_serializes_jobs_and_reports_results(self):
        a = self.launcher.submit({"name": "a1", "agent": "claude", "base": "base_v2", "shots": "all",
                                  "edit": "w['cfg']=3.0"})
        b = self.launcher.submit({"name": "b1", "agent": "codex", "base": "base_v2",
                                  "shots": "dev3_gym, dev5_cheer_stand", "edit": "w['cfg']=3.5"})
        self.assertEqual(a["status"], "queued")
        self.assertEqual(b["request"]["shots"], "dev3_gym,dev5_cheer_stand")
        self.assertEqual(b["name"], "_agent_codex_b1")
        done_a = self.launcher.wait(a["id"])
        done_b = self.launcher.wait(b["id"])
        self.assertEqual(done_a["status"], "done", done_a)
        self.assertEqual(done_b["status"], "done", done_b)
        self.assertEqual(done_a["result"]["dev"], {"base": 0.75, "value": 0.76, "delta": 0.01})
        self.assertIn("[style_lab] phase=score", done_a["log_tail"])
        self.assertTrue(done_a["started"] and done_a["ended"])
        events = [ln.split() for ln in self.trace.read_text().splitlines()]
        self.assertEqual([e[0] + e[1] for e in events], ["starta1", "enda1", "startb1", "endb1"])
        self.assertLessEqual(float(events[1][2]), float(events[2][2]))
        self.assertEqual(events[0][3], "1")  # exp.py is told the launcher holds the lock
        self.assertEqual(events[0][4], "base_v2")
        listed = self.launcher.list()["jobs"]
        self.assertEqual([j["id"] for j in listed], [b["id"], a["id"]])
        self.assertEqual(rr.list_runs("_agent_codex_")["runs"][0]["dev"]["value"], 0.76)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_failed_job(self):
        job = self.launcher.submit({"name": "fail1", "base": "base_v2", "edit": "pass"})
        done = self.launcher.wait(job["id"])
        self.assertEqual(done["status"], "failed")
        self.assertEqual(done["returncode"], 3)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_cancel_running_and_queued(self):
        self.sleep["slow"] = "30"
        slow = self.launcher.submit({"name": "slow", "base": "base_v2", "edit": "pass"})
        queued = self.launcher.submit({"name": "next", "base": "base_v2", "edit": "pass"})
        deadline = time.time() + 10
        while self.launcher.get(slow["id"])["status"] not in {"running", "scoring"} and time.time() < deadline:
            time.sleep(0.02)
        while "[style_lab] phase=render" not in self.launcher.get(slow["id"])["log_tail"] and time.time() < deadline:
            time.sleep(0.02)
        self.assertEqual(self.launcher.cancel(queued["id"])["status"], "cancelled")
        t0 = time.time()
        self.launcher.cancel(slow["id"])
        done = self.launcher.wait(slow["id"], timeout=15)
        self.assertEqual(done["status"], "cancelled")
        self.assertLess(time.time() - t0, 10)
        self.assertEqual(self.launcher.wait(queued["id"])["status"], "cancelled")
        self.assertNotIn("start next", self.trace.read_text())

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_waits_for_gpu_lock(self):
        self.lock.parent.mkdir(parents=True)
        holder = open(self.lock, "a+")  # noqa: SIM115 — held across the test, closed by cleanup
        self.addCleanup(holder.close)
        fcntl.flock(holder, fcntl.LOCK_EX)
        job = self.launcher.submit({"name": "w1", "base": "base_v2", "edit": "pass"})
        deadline = time.time() + 5
        while self.launcher.get(job["id"])["status"] != "waiting_gpu" and time.time() < deadline:
            time.sleep(0.02)
        time.sleep(0.2)
        self.assertEqual(self.launcher.get(job["id"])["status"], "waiting_gpu")
        self.assertFalse(self.trace.exists())
        fcntl.flock(holder, fcntl.LOCK_UN)
        self.assertEqual(self.launcher.wait(job["id"])["status"], "done")

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_job_reports_its_slot(self):
        job = self.launcher.submit({"name": "s1", "base": "base_v2", "edit": "pass"})
        self.assertIsNone(job["slot"])
        done = self.launcher.wait(job["id"])
        self.assertEqual(done["slot"], {"index": 0, "url": rr.comfy_url(), "cuda": None})

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_refusals(self):
        down = rr.RunLauncher(command=lambda job: ["false"], health=lambda: False, slots=one_slot)
        with self.assertRaises(JobError) as ctx:
            down.submit({"name": "x", "base": "base_v2", "edit": "pass"})
        self.assertEqual(ctx.exception.status, 503)
        cases = [
            ({"name": "../x", "base": "base_v2", "edit": "pass"}, 400),
            ({"name": "x", "agent": "Bad Agent", "base": "base_v2", "edit": "pass"}, 400),
            ({"name": "x", "base": "nope", "edit": "pass"}, 404),
            ({"name": "x", "base": "../etc", "edit": "pass"}, 400),
            ({"name": "x", "base": "base_v2", "shots": "dev9_none", "edit": "pass"}, 400),
            ({"name": "x", "base": "base_v2", "edit": ""}, 400),
            ({"name": "g_cfg30", "agent": "claude", "base": "base_v2", "edit": "pass"}, 409),
        ]
        for payload, status in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(JobError) as ctx:
                    self.launcher.submit(payload)
                self.assertEqual(ctx.exception.status, status)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_cancel_unknown(self):
        with self.assertRaises(JobError) as ctx:
            self.launcher.cancel("0" * 32)
        self.assertEqual(ctx.exception.status, 404)


if __name__ == "__main__":
    unittest.main()
