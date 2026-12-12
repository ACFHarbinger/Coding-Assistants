"""Lineage, ComfyUI queue watcher, sweep and slot/significance view tests."""

from __future__ import annotations

import fcntl
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from src.dashboard.research import runs as rr
from src.shared.errors import JobError

from _research_util import (
    one_slot,
    FAKE_EXP,
    JOURNAL,
    PNG,
    SHOT_FILES,
    RunsBase,
    _dead_port,
    _FakeComfy,
    _journal,
    _patch_journal_repo,
    _score,
    _write,
)
from rp_host import needs_host


class LineageTests(RunsBase):
    def setUp(self) -> None:
        super().setUp()
        std = {"workflow_defaults": {"seeds": [101, 202]}, "shots": {}}
        # c3: score-only child of base_v2 through the journal (v2 -> base_v2).
        _write(self.runs / "_agent_claude_c3" / "config.json", std)
        _write(self.runs / "_agent_claude_c3" / "score_dev_t1.json", _score(0.7549, SHOT_FILES))
        # A child recorded in change.txt (BASE=) without a summary: delta comes from the parent.
        _write(self.runs / "_agent_claude_child" / "config.json", std)
        _write(self.runs / "_agent_claude_child" / "change.txt", "# BASE=_agent_claude_c3\nw['steps']=36\n")
        _write(self.runs / "_agent_claude_child" / "score_dev_t1.json", _score(0.7500, SHOT_FILES))
        # Other seeds.
        _write(self.runs / "_agent_codex_seeds" / "config.json", {"workflow_defaults": {"seeds": [303, 404]}})
        _write(self.runs / "_agent_codex_seeds" / "score_dev_t1.json", _score(0.70, SHOT_FILES))
        # A base cycle.
        for a, b in (("_agent_claude_loop_a", "_agent_claude_loop_b"), ("_agent_claude_loop_b", "_agent_claude_loop_a")):
            _write(self.runs / a / "config.json", std)
            _write(self.runs / a / "summary.json", {"base": b, "dev": {"composite_score": [0.7, 0.71]}})
        self.journals = [_journal([
            {"id": "g_cfg30", "base": "c3", "run": "_agent_claude_g_cfg30", "verdict": "candidate"},
            {"id": "c3", "base": "v2", "run": "_agent_claude_c3", "verdict": "keep"},
            {"id": "v2", "base": "v1", "run": "temp/ref-frames/runs/base_v2/", "verdict": "locked"},
            {"id": "old", "base": "v1", "run": "_agent_gemini_a_old", "verdict": "drop"},
            {"id": "dup", "base": "v1", "run": "_agent_claude_c3", "verdict": "drop"},  # older row loses
            {"id": "bad", "base": "v1", "run": "../../etc", "verdict": "drop"},
        ])]

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_tree_edges_and_verdicts(self):
        out = rr.lineage(self.journals)
        nodes = {n["name"]: n for n in out["nodes"]}
        self.assertEqual((nodes["_agent_claude_g_cfg30"]["parent"], nodes["_agent_claude_g_cfg30"]["parent_via"]),
                         ("base_v2", "run"))  # the recorded base wins over the journal's Base cell
        self.assertEqual((nodes["_agent_claude_c3"]["parent"], nodes["_agent_claude_c3"]["parent_via"]),
                         ("base_v2", "journal"))
        self.assertEqual(nodes["_agent_claude_c3"]["verdict"], "keep")
        self.assertEqual(nodes["_agent_claude_c3"]["base_label"], "v2")
        self.assertEqual(nodes["base_v2"]["verdict"], "locked")  # path-style Run cell
        self.assertIsNone(nodes["base_v2"]["parent"])
        self.assertEqual(nodes["_agent_claude_child"]["parent"], "_agent_claude_c3")
        self.assertEqual(nodes["_agent_claude_child"]["dev"],
                         {"value": 0.75, "delta": round(0.75 - 0.7549, 4), "delta_from": "parent"})
        self.assertEqual(nodes["_agent_claude_g_cfg30"]["dev"]["delta_from"], "summary")
        self.assertIsNone(nodes["_agent_claude_child"]["verdict"])
        loops = [nodes["_agent_claude_loop_a"]["parent"], nodes["_agent_claude_loop_b"]["parent"]]
        self.assertEqual(loops.count(None), 1, "a base cycle is broken exactly once")
        self.assertEqual(set(out["roots"]), {n for n, v in nodes.items() if v["parent"] is None})
        self.assertEqual(len(out["edges"]), len(nodes) - len(out["roots"]))
        for edge in out["edges"]:
            self.assertIn(edge["from"], nodes)
        self.assertNotIn("etc", nodes)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_seeds_classification(self):
        nodes = {n["name"]: n for n in rr.lineage(self.journals)["nodes"]}
        self.assertEqual((nodes["_agent_claude_c3"]["seeds"], nodes["_agent_claude_c3"]["standard_seeds"]),
                         ([101, 202], True))
        self.assertEqual((nodes["_agent_codex_seeds"]["seeds"], nodes["_agent_codex_seeds"]["standard_seeds"]),
                         ([303, 404], False))
        self.assertEqual((nodes["_agent_gemini_a_old"]["seeds"], nodes["_agent_gemini_a_old"]["standard_seeds"]),
                         (None, None))
        self.assertEqual(nodes["base_v2"]["seeds"], [101, 202])  # from baseline_config.json

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_run_detail_uses_the_journal_base_when_none_is_recorded(self):
        index = rr.journal_index(self.journals)
        with patch.object(rr.runs, "journal_index", return_value=index):
            c3 = rr.get_run("_agent_claude_c3")
            self.assertEqual((c3["base"], c3["base_via"]), ("base_v2", "journal"))
            self.assertEqual(len(c3["base_images"]), 16)
            self.assertEqual(rr.image_file("_agent_claude_c3", "dev1_cap_s101.png", "base"),
                             self.runs / "base_v2" / "images" / "dev1_cap_s101.png")
            recorded = rr.get_run("_agent_claude_g_cfg30")
            self.assertEqual((recorded["base"], recorded["base_via"]), ("base_v2", "run"))
            old = rr.get_run("_agent_gemini_a_old")  # its row's Base (v1) cites no run
            self.assertEqual((old["base"], old["base_via"], old["base_images"]), (None, None, []))
            with self.assertRaises(JobError) as ctx:
                rr.image_file("_agent_gemini_a_old", "dev1_cap_s101.png", "base")
            self.assertEqual(ctx.exception.status, 404)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_run_detail_extra_reads_the_score_extra_files(self):
        run = self.runs / "_agent_claude_x"
        _write(run / "summary.json", {
            "base": "base_v2", "dev": {"composite_score": [0.7, 0.71]},
            "extra": {"dev": {"csd_cos": [0.8, 0.81], "bad": "x", "short": [1.0]},
                      "eval": "nope", "lower_is_better": ["gram_set", 3]}})
        _write(run / "images" / "dev1_cap_s101.png", PNG)
        self.assertIsNone(rr.get_run("_agent_claude_x")["extra"])  # no score_extra files yet
        _write(run / "score_extra_dev.json", {
            "split": "dev", "n_images": 16, "image_dir": "full16",
            "orientation": {"csd_cos": 1, "gram_set": -1, "junk": "x"},
            "mean": {"csd_cos": 0.81, "gram_set": 0.4, "text": "no", "flag": True},
            "per_image": {"dev1_cap_s101.png": {"csd_cos": 0.81}}})
        d = rr.get_run("_agent_claude_x")
        self.assertEqual(d["extra"], {
            "dev": {"mean": {"csd_cos": 0.81, "gram_set": 0.4}, "n_images": 16, "image_dir": "full16",
                    "lower_is_better": ["gram_set"], "pairs": {"csd_cos": [0.8, 0.81]}},
            "eval": None})
        _write(run / "score_extra_eval.json", {"mean": {"csd_cos": 0.7}})
        d = rr.get_run("_agent_claude_x")
        self.assertEqual(d["extra"]["eval"], {"mean": {"csd_cos": 0.7}, "n_images": None, "image_dir": None,
                                              "lower_is_better": []})
        _write(run / "score_extra_dev.json", "not json {")
        self.assertIsNone(rr.get_run("_agent_claude_x")["extra"]["dev"])
        self.assertIsNone(rr.get_run("_agent_claude_g_cfg30")["extra"])

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_reads_journals_from_the_repo_when_not_given(self):
        repo = self.tmp / "repo"
        jdir = repo / "docs" / "design" / "journals"
        jdir.mkdir(parents=True)
        (jdir / "test_line.md").write_text(JOURNAL, encoding="utf-8")
        with _patch_journal_repo(repo):
            nodes = {n["name"]: n for n in rr.lineage()["nodes"]}
        self.assertEqual(nodes["_agent_claude_g_cfg30"]["journal"], "test-line")
        self.assertEqual(nodes["_agent_claude_g_cfg30"]["verdict"], "candidate")


class QueueWatcherTests(RunsBase):
    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_comfy_queue_summary(self):
        fake = _FakeComfy({"queue_running": [[12, "run-1", {"1": {}}, {"client_id": "x"}, []]],
                           "queue_pending": [[14, "p-b", {}, {}, []], [13, "p-a", {"1": {}, "2": {}}, {}, []],
                                             "junk", [None]]})
        self.addCleanup(fake.close)
        with patch.dict(os.environ, {"COMFYUI_URL": fake.url}):
            out = rr.comfy_queue()
        self.assertEqual((out["running"], out["pending"]), (1, 2))
        self.assertEqual([i["prompt_id"] for i in out["items"]], ["run-1", "p-a", "p-b"])
        self.assertEqual(out["items"][1], {"state": "pending", "number": 13, "prompt_id": "p-a", "nodes": 2})

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_comfy_down_is_503(self):
        with patch.dict(os.environ, {"COMFYUI_URL": f"http://127.0.0.1:{_dead_port()}"}):
            with self.assertRaises(JobError) as ctx:
                rr.comfy_queue(timeout=0.5)
        self.assertEqual(ctx.exception.status, 503)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_gpu_lock_held_and_free(self):
        lock = Path(rr.pool_slots()[0]["lock"])
        free = {"lock": "free", "slots": [{"index": 0, "url": rr.comfy_url(), "cuda": "0", "lock": "free"}]}
        self.assertEqual(rr.gpu_lock_state(), free)
        self.assertFalse(lock.exists(), "probing never creates the lock file")
        lock.parent.mkdir(parents=True, exist_ok=True)
        holder = open(lock, "a+")  # noqa: SIM115 — closed by cleanup
        self.addCleanup(holder.close)
        fcntl.flock(holder, fcntl.LOCK_EX)
        self.assertEqual(rr.gpu_lock_state()["lock"], "held")
        self.assertEqual(rr.gpu_lock_state()["slots"][0]["lock"], "held")
        fcntl.flock(holder, fcntl.LOCK_UN)
        self.assertEqual(rr.gpu_lock_state(), free)


class SweepTests(RunsBase):
    def setUp(self) -> None:
        super().setUp()
        self.script = self.tmp / "fake_exp.py"
        self.script.write_text(FAKE_EXP)
        self.trace = self.tmp / "trace.txt"
        self.health = True

        def command(job):
            req = job["request"]
            return [sys.executable, str(self.script), req["name"], req["shots"], req["edit"], str(self.trace), "0.05"]

        self.launcher = rr.RunLauncher(command=command, health=lambda: self.health, slots=one_slot,
                                       lock_poll=0.05)
        self.payload = {"name": "sw", "agent": "claude", "base": "base_v2", "shots": "dev3_gym",
                        "template": "w['cfg']={v}", "values": ["3.0", 3.5, "4.0"]}

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_sweep_queues_named_jobs_in_order(self):
        out = self.launcher.submit_sweep(self.payload)
        self.assertEqual([j["name"] for j in out["jobs"]], ["_agent_claude_sw_1", "_agent_claude_sw_2",
                                                             "_agent_claude_sw_3"])
        self.assertEqual([j["request"]["edit"] for j in out["jobs"]],
                         ["w['cfg']=3.0", "w['cfg']=3.5", "w['cfg']=4.0"])
        self.assertTrue(all(j["request"]["shots"] == "dev3_gym" for j in out["jobs"]))
        for job in out["jobs"]:
            self.assertEqual(self.launcher.wait(job["id"])["status"], "done")
        starts = [ln.split()[1] for ln in self.trace.read_text().splitlines() if ln.startswith("start")]
        self.assertEqual(starts, ["sw_1", "sw_2", "sw_3"])

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_refusals_queue_nothing(self):
        _write(self.runs / "_agent_claude_sw_2" / "config.json", {})
        cases = [
            ({"template": "w['cfg']=3.0"}, 400),
            ({"values": []}, 400),
            ({"values": "3.0, 3.5"}, 400),
            ({"values": [str(i) for i in range(rr.SWEEP_MAX + 1)]}, 400),
            ({"values": ["3.0", "3.0"]}, 400),
            ({"values": ["3.0", "a\nb"]}, 400),
            ({"values": [True]}, 400),
            ({"name": "../x"}, 400),
            ({"base": "nope"}, 404),
            ({"base": "../etc"}, 400),
            ({"shots": "dev9_none"}, 400),
            ({"values": ["1", "2"]}, 409),  # _agent_claude_sw_2 already exists
        ]
        for patch_, status in cases:
            with self.subTest(patch=patch_):
                with self.assertRaises(JobError) as ctx:
                    self.launcher.submit_sweep({**self.payload, **patch_})
                self.assertEqual(ctx.exception.status, status)
        self.health = False
        with self.assertRaises(JobError) as ctx:
            self.launcher.submit_sweep({**self.payload, "name": "fresh"})
        self.assertEqual(ctx.exception.status, 503)
        self.assertEqual(self.launcher.list()["jobs"], [])

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_cap_is_twelve(self):
        out = self.launcher.submit_sweep({**self.payload, "name": "cap",
                                          "values": [f"{3 + i / 10:.1f}" for i in range(rr.SWEEP_MAX)]})
        self.assertEqual(len(out["jobs"]), 12)
        self.assertEqual(out["jobs"][-1]["name"], "_agent_claude_cap_12")
        for job in out["jobs"]:
            self.launcher.cancel(job["id"])
        for job in out["jobs"]:
            self.launcher.wait(job["id"])

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_sweep_passes_the_rebase_and_extra_flags_to_every_job(self):
        out = self.launcher.submit_sweep({**self.payload, "name": "fl", "values": ["3.0", "3.5"],
                                          "rebase": True, "extra": True})
        self.assertTrue(all(j["request"]["rebase"] and j["request"]["extra"] for j in out["jobs"]))
        with self.assertRaises(JobError) as ctx:
            self.launcher.submit_sweep({**self.payload, "name": "fl2", "extra": "yes"})
        self.assertEqual(ctx.exception.status, 400)
        for job in out["jobs"]:
            self.launcher.wait(job["id"])


class SlotAndSignificanceViewTests(RunsBase):
    """What the Research screen reads on top of the scores: slot record, noise labels, score
    coverage and the two optional launch flags."""

    SLOT = {"index": 1, "url": "http://127.0.0.1:8189", "cuda": "1", "render_mode": "dynamic", "warmup": True}

    def _summary(self, **extra) -> None:
        path = self.runs / "_agent_claude_g_cfg30" / "summary.json"
        data = json.loads(path.read_text())
        data.update(extra)
        _write(path, data)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_runs_without_a_slot_record_report_none(self):
        row = {r["name"]: r for r in rr.list_runs()["runs"]}["_agent_claude_g_cfg30"]
        for key in ("slot", "base_slot", "base_rebased", "slot_warning", "sig", "sig_splits"):
            self.assertIsNone(row[key], key)
        d = rr.get_run("_agent_claude_g_cfg30")
        self.assertIsNone(d["slot"])
        self.assertIsNone(d["slot_warning"])
        self.assertEqual(d["scored"], {"dev": {"run": None, "base": 16}, "eval": {"run": None, "base": 16}})

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_slot_record_warning_and_rebase_reach_list_detail_and_lineage(self):
        self._summary(slot=self.SLOT, base_slot=None, slot_warning="base rendered on another or an unknown slot")
        slot = {"index": 1, "url": "http://127.0.0.1:8189", "cuda": "1", "render_mode": "dynamic"}
        row = {r["name"]: r for r in rr.list_runs()["runs"]}["_agent_claude_g_cfg30"]
        self.assertEqual(row["slot"], slot)
        self.assertEqual(row["slot_warning"], "base rendered on another or an unknown slot")
        self.assertIsNone(row["base_rebased"])
        d = rr.get_run("_agent_claude_g_cfg30")
        self.assertEqual((d["slot"], d["base_slot"], d["base_via"]), (slot, None, "run"))
        node = {n["name"]: n for n in rr.lineage(journals=[])["nodes"]}["_agent_claude_g_cfg30"]
        self.assertEqual((node["slot"], node["slot_warning"]), (slot, row["slot_warning"]))
        self._summary(slot=self.SLOT, base_slot={"index": 0, "url": "http://127.0.0.1:8188", "cuda": 0},
                      slot_warning=None, base_rebased="base_v2/_slot1_full16")
        d = rr.get_run("_agent_claude_g_cfg30")
        self.assertEqual(d["base_slot"], {"index": 0, "url": "http://127.0.0.1:8188", "cuda": "0",
                                          "render_mode": None})
        self.assertEqual((d["base_rebased"], d["slot_warning"]), ("base_v2/_slot1_full16", None))

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_gpu_slot_txt_is_the_fallback(self):
        _write(self.runs / "_agent_gemini_a_old" / "gpu_slot.txt", "0 http://127.0.0.1:8188 0\n")
        row = {r["name"]: r for r in rr.list_runs()["runs"]}["_agent_gemini_a_old"]
        self.assertEqual(row["slot"], {"index": 0, "url": "http://127.0.0.1:8188", "cuda": "0",
                                       "render_mode": None})

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_noise_labels_per_split(self):
        _write(self.runs / "_agent_claude_g_cfg30" / "significance.json", {
            "sig": "mixed", "dev": {"noise": {"label": "noise"}}, "eval": {"noise": {"label": "real"}}})
        row = {r["name"]: r for r in rr.list_runs()["runs"]}["_agent_claude_g_cfg30"]
        self.assertEqual((row["sig"], row["sig_splits"]), ("mixed", {"dev": "noise", "eval": "real"}))
        node = {n["name"]: n for n in rr.lineage(journals=[])["nodes"]}["_agent_claude_g_cfg30"]
        self.assertEqual((node["sig"], node["sig_splits"]), ("mixed", {"dev": "noise", "eval": "real"}))
        _write(self.runs / "_agent_claude_g_cfg30" / "significance.json", {"sig": "real", "dev": "x"})
        row = {r["name"]: r for r in rr.list_runs()["runs"]}["_agent_claude_g_cfg30"]
        self.assertEqual(row["sig_splits"], {"dev": None, "eval": None})

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_score_coverage_counts_the_scored_images(self):
        run = self.runs / "_agent_claude_g_cfg30"
        _write(run / "score_dev_t1.json", _score(0.75, SHOT_FILES[:15]))
        _write(run / "score_eval_t1.json", {"composite_score": 0.66, "n_cand": 15})
        self.assertEqual(rr.get_run("_agent_claude_g_cfg30")["scored"],
                         {"dev": {"run": 15, "base": 16}, "eval": {"run": 15, "base": 16}})

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_launch_flags_are_optional_booleans_that_reach_exp(self):
        launcher = rr.RunLauncher(command=lambda job: ["true"], health=lambda: True,
                                  slots=one_slot)
        plain = launcher._validate({"name": "p1", "base": "base_v2", "edit": "pass"})
        self.assertEqual((plain["rebase"], plain["extra"]), (False, False))
        both = launcher._validate({"name": "p2", "base": "base_v2", "edit": "pass", "rebase": True, "extra": True})
        self.assertEqual((both["rebase"], both["extra"]), (True, True))
        for bad in ("yes", 1, []):
            with self.assertRaises(JobError) as ctx:
                launcher._validate({"name": "p3", "base": "base_v2", "edit": "pass", "rebase": bad})
            self.assertEqual(ctx.exception.status, 400)
        self.assertEqual(rr.default_command({"request": plain})[-3:], ["p1", "all", "pass"])
        self.assertEqual(rr.default_command({"request": both})[-5:], ["p2", "all", "pass", "--rebase", "--extra"])
        only_extra = dict(plain, extra=True)
        self.assertEqual(rr.default_command({"request": only_extra})[-1], "--extra")
        job = launcher.submit({"name": "p4", "base": "base_v2", "edit": "pass", "extra": True})
        self.assertEqual((job["request"]["rebase"], job["request"]["extra"]), (False, True))
        launcher.wait(job["id"])


if __name__ == "__main__":
    unittest.main()
