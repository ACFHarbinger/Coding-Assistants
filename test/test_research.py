"""Research tooling (round 11l): journals parser/appends, runs listing, image serving,
T1 checks and the one-job-at-a-time launcher.

Everything runs on synthetic journals and a synthetic runs root in tmp dirs. The
launcher uses fake commands (a tiny python script), never ComfyUI or the GPU. One test
reads the real journal in docs/design/journals and asserts it parses with 0 errors.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from src.artlab.accounts import bootstrap_overseer
from src.artlab.jobs import JobError
from src.artlab.server import serve
from src.dashboard import research_journals as rj
from src.dashboard import research_runs as rr

REPO = Path(__file__).resolve().parents[2]
MINUS = "−"

JOURNAL = textwrap.dedent(f"""\
    ---
    journal: test-line
    title: Test line of work
    pipeline: comfyui   # comment is stripped
    status: active
    baseline: temp/ref-frames/runs/base/config.json
    updated: 2026-11-30
    ---

    # Test journal

    Intro text.

    ## Goal

    Find a recipe.

    ## Setup

    ```markdown
    ## Not a heading inside a fence
    | ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |
    ```

    ## Current state

    | | Config | DEV | EVAL |
    | --- | --- | --- | --- |
    | Baseline | `x` | 0.7 | 0.6 |

    ## Log

    ### 2026-11-30 · Newest session (Claude Cross)

    Narrative before.

    | ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | g_cfg30 | c3 | all | `cfg` 5.0 → 3.0 | 0.7546 ({MINUS}0.0003) | **0.6868 (+0.0200)** | candidate | `_agent_claude_g_cfg30` |
    | **c3** | v2 | dev4, dev5 | **d4a + d5a** | **0.7549 (+0.0041)** | 0.6668 | **candidate** | `_agent_claude_c3` |
    | j3 | v1 | dev1 | a \\| b | — | — | keep (in v2) | `_agent_cursor_j3` |
    | d6c | v2 | dev6 | wall | 0.7501 (−0.0007) | 0.6616 (−0.0036) | visual-vs-metric call | `_agent_claude_d6c` |

    Narrative after.

    ### 2026-11-29 · Older session

    No table here yet.

    ## What worked

    - Things.

    ## Dead ends

    ## Open questions and future work
    """)


class JournalBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        self.dir = self.repo / "docs" / "design" / "journals"
        self.dir.mkdir(parents=True)
        (self.dir / "README.md").write_text("# not a journal\n", encoding="utf-8")
        self.path = self.dir / "test_line.md"
        self.path.write_bytes(JOURNAL.encode("utf-8"))


class JournalParseTests(JournalBase):
    def test_parse_front_matter_sections_sessions_rows(self):
        j = rj.get_journal("test-line", self.repo)
        self.assertEqual(j["errors"], [])
        self.assertEqual(j["path"], "docs/design/journals/test_line.md")
        self.assertEqual(j["front_matter"]["pipeline"], "comfyui")
        self.assertEqual(j["front_matter"]["updated"], "2026-11-30")
        self.assertEqual([s["anchor"] for s in j["sections"]],
                         ["goal", "setup", "current-state", "log", "what-worked", "dead-ends",
                          "open-questions-and-future-work"])
        self.assertEqual(len(j["sessions"]), 2)
        newest = j["sessions"][0]
        self.assertEqual(newest["date"], "2026-11-30")
        self.assertEqual(newest["title"], "Newest session (Claude Cross)")
        self.assertEqual(newest["anchor"], "2026-11-30--newest-session-claude-cross")
        self.assertIn("Narrative before.", newest["narrative"])
        self.assertIn("Narrative after.", newest["narrative"])
        self.assertNotIn("| ID |", newest["narrative"])
        rows = {r["id"]: r for r in newest["rows"]}
        self.assertEqual(list(rows), ["g_cfg30", "c3", "j3", "d6c"])
        g = rows["g_cfg30"]
        self.assertEqual(g["dev"], {"value": 0.7546, "delta": -0.0003, "text": f"0.7546 ({MINUS}0.0003)"})
        self.assertEqual(g["eval"]["value"], 0.6868)
        self.assertAlmostEqual(g["eval"]["delta"], 0.02)
        self.assertEqual(g["eval"]["text"], "**0.6868 (+0.0200)**")
        self.assertEqual(g["change"], "`cfg` 5.0 → 3.0")
        self.assertEqual(g["run"], "_agent_claude_g_cfg30")
        self.assertEqual(g["verdict"], "candidate")
        c3 = rows["c3"]
        self.assertEqual(c3["verdict"], "candidate")
        self.assertEqual(c3["verdict_text"], "**candidate**")
        self.assertIsNone(c3["eval"]["delta"])
        self.assertEqual(rows["j3"]["dev"], None)
        self.assertEqual(rows["j3"]["eval"], None)
        self.assertEqual(rows["j3"]["change"], "a | b")
        self.assertEqual(rows["j3"]["verdict"], "keep")
        self.assertIsNone(rows["d6c"]["verdict"])
        self.assertEqual(len(j["warnings"]), 1)
        self.assertEqual(j["sessions"][1]["rows"], [])
        self.assertIsNone(j["sessions"][1]["table_line"])

    def test_list(self):
        listed = rj.list_journals(self.repo)["journals"]
        self.assertEqual(len(listed), 1)
        entry = listed[0]
        self.assertEqual(entry["id"], "test-line")
        self.assertEqual(entry["rows"], 4)
        self.assertEqual(entry["errors"], 0)
        self.assertIsNone(entry["candidate"])
        self.assertEqual(entry["updated"], "2026-11-30")

    def test_errors_are_reported_per_line(self):
        bad = JOURNAL.replace("| j3 | v1 | dev1 | a \\| b | — | — | keep (in v2) | `_agent_cursor_j3` |",
                              "| j3 | v1 | dev1 | — | — | keep |\n| g_cfg30 | v1 | all | x | 0.1 | 0.2 | drop | `r` |"
                              "\n| k9 | v1 | all | x | abc | 0.2 | drop | `r` |")
        bad = bad.replace("### 2026-11-29 · Older session", "### Older session without a date")
        self.path.write_text(bad, encoding="utf-8")
        j = rj.get_journal("test-line", self.repo)
        messages = {e["line"]: e["message"] for e in j["errors"]}
        lines = bad.splitlines()
        short = next(i for i, ln in enumerate(lines, 1) if ln.startswith("| j3 "))
        dup = next(i for i, ln in enumerate(lines, 1) if ln.startswith("| g_cfg30 | v1"))
        nonnum = next(i for i, ln in enumerate(lines, 1) if ln.startswith("| k9 "))
        heading = next(i for i, ln in enumerate(lines, 1) if ln.startswith("### Older"))
        self.assertIn("6 cells", messages[short])
        self.assertIn("duplicate", messages[dup])
        self.assertIn("DEV", messages[nonnum])
        self.assertIn("YYYY-MM-DD", messages[heading])
        self.assertEqual(rj.check_all(self.repo)["errors"], 4)
        self.assertEqual(rj._check_main(self.repo), 1)

    def test_missing_front_matter(self):
        self.path.write_text("# no front matter\n\n## Log\n", encoding="utf-8")
        report = rj.check_all(self.repo)
        self.assertGreaterEqual(report["errors"], 1)
        self.assertEqual(report["journals"][0]["errors"][0]["line"], 1)

    def test_real_journal_parses_with_zero_errors(self):
        report = rj.check_all(REPO)
        ids = [j["id"] for j in report["journals"]]
        self.assertIn("comfyui-style-recreation", ids)
        self.assertEqual(report["errors"], 0, report)
        real = rj.get_journal("comfyui-style-recreation", REPO)
        self.assertGreater(sum(len(s["rows"]) for s in real["sessions"]), 30)


class JournalAppendTests(JournalBase):
    def test_append_session_is_byte_stable(self):
        before = self.path.read_bytes()
        out = rj.append_session("test-line", {"date": "2026-12-01", "title": "Next round",
                                              "narrative": "Line one.\nLine two."}, self.repo)
        after = self.path.read_bytes()
        block = ("### 2026-12-01 · Next round\n\nLine one.\nLine two.\n\n"
                 "| ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |\n"
                 "| --- | --- | --- | --- | --- | --- | --- | --- |\n\n").encode()
        anchor = "### 2026-11-30 · Newest session".encode()
        cut = before.index(anchor)
        self.assertEqual(after, before[:cut] + block + before[cut:])
        self.assertEqual(out["session"]["date"], "2026-12-01")
        self.assertEqual(out["session"]["rows"], [])
        self.assertEqual(rj.get_journal("test-line", self.repo)["errors"], [])
        # No temp files left behind.
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["README.md", "test_line.md"])

    def test_append_row_is_byte_stable_and_parses_back(self):
        before = self.path.read_bytes()
        out = rj.append_row("test-line", {"id": "g_new", "base": "c3", "shots": "dev3_gym", "change": "x | y",
                                          "dev": f"0.7500 ({MINUS}0.0049)", "eval": "—", "verdict": "drop (noise)",
                                          "run": "_agent_claude_g_new"}, self.repo)
        after = self.path.read_bytes()
        last = "| d6c | v2 | dev6 | wall | 0.7501 (−0.0007) | 0.6616 (−0.0036) | visual-vs-metric call | `_agent_claude_d6c` |\n"
        cut = before.index(last.encode("utf-8")) + len(last.encode("utf-8"))
        row = (f"| g_new | c3 | dev3_gym | x \\| y | 0.7500 ({MINUS}0.0049) | — | drop (noise) | "
               "`_agent_claude_g_new` |\n").encode()
        self.assertEqual(after, before[:cut] + row + before[cut:])
        r = out["row"]
        self.assertEqual(r["id"], "g_new")
        self.assertEqual(r["change"], "x | y")
        self.assertEqual(r["dev"]["delta"], -0.0049)
        self.assertIsNone(r["eval"])
        self.assertEqual(r["verdict"], "drop")
        self.assertEqual(r["run"], "_agent_claude_g_new")

    def test_append_row_to_session_without_table(self):
        anchor = rj.get_journal("test-line", self.repo)["sessions"][1]["anchor"]
        out = rj.append_row("test-line", {"session_anchor": anchor, "id": "p1", "base": "v1", "shots": "all",
                                          "change": "c", "dev": "0.5", "eval": "0.4", "verdict": "pending",
                                          "run": "_agent_x_p1"}, self.repo)
        self.assertEqual(out["row"]["verdict"], "pending")
        j = rj.get_journal("test-line", self.repo)
        self.assertEqual(j["errors"], [])
        self.assertEqual([r["id"] for r in j["sessions"][1]["rows"]], ["p1"])
        self.assertIn("No table here yet.\n\n| ID | Base |", self.path.read_text(encoding="utf-8"))

    def test_session_then_row_goes_into_new_session(self):
        rj.append_session("test-line", {"date": "2026-12-01", "title": "Next"}, self.repo)
        rj.append_row("test-line", {"id": "n1", "base": "c3", "shots": "all", "change": "c", "dev": "—",
                                    "eval": "—", "verdict": "pending", "run": "r"}, self.repo)
        j = rj.get_journal("test-line", self.repo)
        self.assertEqual(j["errors"], [])
        self.assertEqual([r["id"] for r in j["sessions"][0]["rows"]], ["n1"])

    def test_append_refusals(self):
        good = {"id": "z1", "base": "c3", "shots": "all", "change": "c", "dev": "0.1", "eval": "0.2",
                "verdict": "keep", "run": "r"}
        before = self.path.read_bytes()
        cases = [
            ({**good, "id": "g_cfg30"}, 409),
            ({**good, "id": "**c3**"}, 409),
            ({**good, "verdict": "maybe"}, 400),
            ({**good, "verdict": "visual call, keep"}, 400),
            ({k: v for k, v in good.items() if k != "run"}, 400),
            ({k: v for k, v in good.items() if k != "dev"}, 400),
            ({**good, "dev": "high"}, 400),
            ({**good, "change": "two\nlines"}, 400),
            ({**good, "session_anchor": "nope"}, 404),
        ]
        for payload, status in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(JobError) as ctx:
                    rj.append_row("test-line", payload, self.repo)
                self.assertEqual(ctx.exception.status, status)
        for payload, status in [({"date": "2026-13-01", "title": "x"}, 400), ({"date": "2026-12-01"}, 400),
                                ({"date": "2026-12-01", "title": "x", "narrative": "## heading"}, 400)]:
            with self.subTest(payload=payload):
                with self.assertRaises(JobError) as ctx:
                    rj.append_session("test-line", payload, self.repo)
                self.assertEqual(ctx.exception.status, status)
        with self.assertRaises(JobError) as ctx:
            rj.get_journal("missing", self.repo)
        self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(self.path.read_bytes(), before)

    def test_crlf_journal_keeps_crlf(self):
        self.path.write_bytes(JOURNAL.replace("\n", "\r\n").encode("utf-8"))
        rj.append_row("test-line", {"id": "w1", "base": "c3", "shots": "all", "change": "c", "dev": "—",
                                    "eval": "—", "verdict": "keep", "run": "r"}, self.repo)
        data = self.path.read_bytes()
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))
        self.assertEqual(rj.get_journal("test-line", self.repo)["errors"], [])


# --------------------------------------------------------------------- runs

PNG = b"\x89PNG\r\n\x1a\nfake"


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    elif isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data), encoding="utf-8")


def _score(composite: float, files: list[str]) -> dict:
    return {"composite_score": composite, "dino_style_cos": 0.9, "siglip_cos": 0.8, "dino_cos": 0.7,
            "cel_low_zdist": 2.0, "per_image": [{"file": f, "dino_cos": 0.7, "dino_style_cos": 0.9,
                                                 "siglip_cos": 0.8} for f in files]}


SHOT_FILES = [f"{s}_s{seed}.png" for s in rr.DEV_SHOTS for seed in (101, 202)]


class RunsBase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.ref = self.tmp / "ref"
        self.runs = self.ref / "runs"
        self.runs.mkdir(parents=True)
        env = patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.runs),
                                      "ROGUE_PLAY_REF_FRAMES": str(self.ref),
                                      "ROGUE_PLAY_DATA": str(self.tmp / "data"),
                                      "ROGUE_PLAY_HOT": str(self.tmp / "hot")})
        env.start()
        self.addCleanup(env.stop)
        # Reference frames: names sort in shot order.
        for i, _shot in enumerate(rr.DEV_SHOTS):
            _write(self.ref / "dev" / "t1" / f"Show - 0{i} [x]_{i}ms.png", PNG + bytes([i]))
        cfg = {"workflow_defaults": {"cfg": 5.0, "seeds": [101, 202]},
               "shots": {s: {"positive": "p", "negative": "n"} for s in rr.DEV_SHOTS}}
        base = self.runs / "base_v2"
        _write(base / "baseline_config.json", cfg)
        for f in SHOT_FILES:
            _write(base / "images" / f, PNG)
        _write(base / "score_dev_t1.json", _score(0.75, SHOT_FILES))
        _write(base / "score_eval_t1.json", _score(0.66, SHOT_FILES))
        # A summary run with a recorded base.
        new = self.runs / "_agent_claude_g_cfg30"
        _write(new / "config.json", cfg)
        _write(new / "change.txt", "w['cfg']=3.0\n")
        for f in SHOT_FILES[4:6]:
            _write(new / "images" / f, PNG + b"new")
        for f in SHOT_FILES:
            _write(new / "full16" / f, PNG)
        _write(new / "summary.json", {
            "base": "base_v2", "shots": "dev3_gym",
            "dev": {k: [0.75, 0.7546] for k in rr.METRICS}, "eval": {k: [0.66, 0.6868] for k in rr.METRICS},
            "dev_shots": {"dev3_gym_s101.png": -0.131}, "eval_shots": {"dev3_gym_s101.png": 0.01}})
        _write(new / "T1_NOTE.txt", "deleted one image\n")
        # A score-only run (no summary): fallback.
        old = self.runs / "_agent_gemini_a_old"
        for f in SHOT_FILES:
            _write(old / "images" / f, PNG)
        _write(old / "score_dev_t1.json", _score(0.71, SHOT_FILES))
        # Not runs.
        _write(self.runs / "_claude_lab" / "config.json", {})
        _write(self.runs / "sheets_only" / "a.jpg", b"x")


class RunsReadTests(RunsBase):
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


# --------------------------------------------------------------------- launcher

FAKE_EXP = textwrap.dedent("""\
    import json, os, sys, time
    from pathlib import Path
    name, shots, edit, trace, sleep = sys.argv[1:6]
    out = Path(os.environ["ROGUE_PLAY_RESEARCH_RUNS"]) / f"_agent_{os.environ['AGENT']}_{name}"
    with open(trace, "a") as f:
        f.write(f"start {name} {time.time()} {os.environ.get('ROGUE_PLAY_GPU_LOCK_HELD')} {os.environ['BASE']}\\n")
    print("[style_lab] phase=render", flush=True)
    time.sleep(float(sleep))
    print("[style_lab] phase=score", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text("{}")
    (out / "summary.json").write_text(json.dumps({"base": os.environ["BASE"], "shots": shots,
        "dev": {"composite_score": [0.75, 0.76]}, "eval": {"composite_score": [0.66, 0.65]}}))
    with open(trace, "a") as f:
        f.write(f"end {name} {time.time()}\\n")
    if name.startswith("fail"):
        sys.exit(3)
    print("done", name, flush=True)
    """)


class LauncherTests(RunsBase):
    def setUp(self) -> None:
        super().setUp()
        self.script = self.tmp / "fake_exp.py"
        self.script.write_text(FAKE_EXP)
        self.trace = self.tmp / "trace.txt"
        self.sleep = {"default": "0.3"}
        self.lock = self.tmp / "lab" / "gpu.lock"

        def command(job):
            req = job["request"]
            return [sys.executable, str(self.script), req["name"], req["shots"], req["edit"], str(self.trace),
                    self.sleep.get(req["name"], self.sleep["default"])]

        self.launcher = rr.RunLauncher(command=command, health=lambda: True, lock_path=lambda: self.lock,
                                       lock_poll=0.05)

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

    def test_failed_job(self):
        job = self.launcher.submit({"name": "fail1", "base": "base_v2", "edit": "pass"})
        done = self.launcher.wait(job["id"])
        self.assertEqual(done["status"], "failed")
        self.assertEqual(done["returncode"], 3)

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

    def test_job_reports_its_slot(self):
        job = self.launcher.submit({"name": "s1", "base": "base_v2", "edit": "pass"})
        self.assertIsNone(job["slot"])
        done = self.launcher.wait(job["id"])
        self.assertEqual(done["slot"], {"index": 0, "url": rr.comfy_url(), "cuda": None})

    def test_refusals(self):
        down = rr.RunLauncher(command=lambda job: ["false"], health=lambda: False, lock_path=lambda: self.lock)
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

    def test_cancel_unknown(self):
        with self.assertRaises(JobError) as ctx:
            self.launcher.cancel("0" * 32)
        self.assertEqual(ctx.exception.status, 404)


# --------------------------------------------------------------------- exp.py end to end (fake python)

FAKE_PYTHON = textwrap.dedent("""\
    #!{python}
    import json, sys
    from pathlib import Path
    script, args = Path(sys.argv[1]).name, sys.argv[2:]
    def opt(name, default=None):
        return args[args.index(name) + 1] if name in args else default
    def slot_held():
        import fcntl, os
        for lock in (Path(os.environ["ROGUE_PLAY_RESEARCH_RUNS"]) / "_claude_lab").glob("gpu*.lock"):
            with open(lock, "a+") as fh:
                try:
                    fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return True
                fcntl.flock(fh, fcntl.LOCK_UN)
        return False
    # exp.py holds the GPU slot for the renders only; both scorers run after it is released.
    # (A caller that says it holds the slot itself is not checked: nothing here locks then.)
    if __import__("os").environ.get("ROGUE_PLAY_GPU_LOCK_HELD") != "1":
        assert slot_held() == (script == "run_t1_baseline.py"), (script, slot_held())
    if script == "run_t1_baseline.py":
        cfg = json.loads(Path(opt("--config")).read_text())
        out = Path(opt("--out-dir"))
        shots = opt("--shots", "").split(",") if opt("--shots") else list(cfg["shots"])
        for s in shots:
            for seed in cfg["workflow_defaults"]["seeds"]:
                (out / "images" / f"{{s}}_s{{seed}}.png").write_bytes(b"new")
                print(f"{{s}}_s{{seed}}.png (0.0s)")
    elif script == "score_ref_style.py":
        cand = Path(opt("--cand"))
        files = sorted(p.name for p in cand.glob("*.png"))
        per = [{{"file": f, "dino_cos": 0.8 if (cand / f).read_bytes() == b"new" else 0.7}} for f in files]
        res = {{"composite_score": 0.8, "dino_style_cos": 0.9, "siglip_cos": 0.8, "dino_cos": 0.72,
               "cel_low_zdist": 2.0, "per_image": per}}
        Path(opt("--json-out")).write_text(json.dumps(res))
    elif script == "score_extra.py":
        # The slot was released after the render: score_extra takes it itself (gpu_slot).
        assert args[0] == "score" and "--no-lock" not in args, args
        assert __import__("os").environ.get("ROGUE_PLAY_GPU_SLOT") == "0"
        for folder, role in ((Path(args[1]), "run"), (Path(opt("--base")), "base")):
            sub = next(d for d in (("images", "full16") if role == "run" else ("full16", "images"))
                       if (folder / d).is_dir() and any((folder / d).glob("*.png")))
            val = {{"csd_cos": 0.9, "gram_set": 0.4}} if role == "run" else {{"csd_cos": 0.8, "gram_set": 0.5}}
            per = {{p.name: dict(val, face_dino_set=None) for p in sorted((folder / sub).glob("*.png"))}}
            for split in ("dev", "eval"):
                (folder / f"score_extra_{{split}}.json").write_text(json.dumps({{
                    "per_image": per, "mean": val, "n_images": len(per), "image_dir": sub,
                    "orientation": {{"csd_cos": 1, "gram_set": -1}}}}))
        print("[score_extra] done")
    else:
        sys.exit("unexpected script " + script)
    """)


class ExpScriptTests(RunsBase):
    def test_exp_end_to_end_with_fake_python(self):
        fake = self.tmp / "fakepython"
        fake.write_text(FAKE_PYTHON.format(python=sys.executable))
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        env = dict(os.environ, ROGUE_PLAY_STYLE_PYTHON=str(fake), BASE="base_v2", AGENT="tester",
                   COMFYUI_URL="http://127.0.0.1:9", ROGUE_PLAY_GPU_POOL="")
        env.pop("ROGUE_PLAY_GPU_LOCK_HELD", None)
        edit = "w['cfg'] = 3.0; add_neg('dev3_gym', 'calm'); rep('dev3_gym', 'positive', 'p', 'q')"
        proc = subprocess.run([sys.executable, str(REPO / "harness" / "src" / "style_lab" / "exp.py"), "e1", "dev3_gym", edit],
                              env=env, capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = self.runs / "_agent_tester_e1"
        cfg = json.loads((out / "config.json").read_text())
        self.assertEqual(cfg["workflow_defaults"]["cfg"], 3.0)
        self.assertEqual(cfg["shots"]["dev3_gym"]["negative"], "n, calm")
        self.assertEqual(cfg["shots"]["dev3_gym"]["positive"], "q")
        self.assertEqual((out / "change.txt").read_text(), edit + "\n")
        self.assertEqual(sorted(p.name for p in (out / "images").glob("*.png")),
                         ["dev3_gym_s101.png", "dev3_gym_s202.png"])
        self.assertEqual(len(list((out / "full16").glob("*.png"))), 16)
        self.assertEqual((out / "full16" / "dev3_gym_s101.png").read_bytes(), b"new")
        summary = json.loads((out / "summary.json").read_text())
        self.assertEqual(summary["base"], "base_v2")
        self.assertEqual(summary["shots"], "dev3_gym")
        self.assertEqual(summary["dev"]["composite_score"], [0.75, 0.8])
        self.assertEqual(summary["dev_shots"], {"dev3_gym_s101.png": 0.1, "dev3_gym_s202.png": 0.1})
        self.assertIn("[style_lab] phase=score", proc.stdout)
        self.assertIn("dev3_gym_s101.png (0.0s)", (out / "run.log").read_text())
        self.assertTrue((self.runs / "_claude_lab" / "gpu.lock").exists())
        listed = {r["name"]: r for r in rr.list_runs()["runs"]}
        self.assertEqual(listed["_agent_tester_e1"]["base"], "base_v2")
        self.assertEqual(listed["_agent_tester_e1"]["dev"]["delta"], 0.05)
        # Slot bookkeeping: base_v2 predates the pool, so a shot-local run warns.
        self.assertEqual(summary["slot"], {"index": 0, "url": "http://127.0.0.1:9", "cuda": None, "warmup": True})
        self.assertIsNone(summary["base_slot"])
        self.assertIn("slot_warning", summary)
        self.assertIn("WARNING: base base_v2 was rendered on an unknown slot", proc.stdout)
        self.assertIn("Pass --rebase", proc.stdout)
        self.assertNotIn("extra", summary)

    def _run_exp(self, name: str, *extra: str, shots: str = "dev3_gym", env_extra: dict | None = None,
                 pass_fds: tuple = ()) -> tuple[subprocess.CompletedProcess, Path]:
        fake = self.tmp / "fakepython"
        fake.write_text(FAKE_PYTHON.format(python=sys.executable))
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        env = dict(os.environ, ROGUE_PLAY_STYLE_PYTHON=str(fake), BASE="base_v2", AGENT="tester",
                   ROGUE_PLAY_GPU_POOL="http://127.0.0.1:9=1")  # nothing answers: no render mode
        env.pop("ROGUE_PLAY_GPU_LOCK_HELD", None)
        env.pop("ROGUE_PLAY_GPU_SLOT", None)
        env.update(env_extra or {})
        proc = subprocess.run([sys.executable, str(REPO / "harness" / "src" / "style_lab" / "exp.py"), name,
                               shots, "w['cfg'] = 3.0", *extra],
                              env=env, capture_output=True, text=True, timeout=60, check=False, pass_fds=pass_fds)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return proc, self.runs / f"_agent_tester_{name}"

    def _slot_lock(self) -> Path:
        """The lock file of the one slot ``_run_exp`` configures."""
        sys.path.insert(0, str(REPO))
        from harness.src.style_lab import lab_paths as lp

        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9=1"}):
            lock = lp.gpu_slots()[0]["lock"]
        lock.parent.mkdir(parents=True, exist_ok=True)
        return lock

    def _free(self, lock: Path) -> bool:
        with open(lock, "a+") as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
            fcntl.flock(fh, fcntl.LOCK_UN)
            return True

    def test_a_caller_hold_passed_down_is_released_after_the_render(self):
        # The launcher holds the slot and hands exp.py the lock's descriptor. Scoring must not
        # keep the slot: the fake scorer fails if any slot lock is held while it runs.
        lock = self._slot_lock()
        with open(lock, "a+") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            proc, _ = self._run_exp("fd1", "--extra", pass_fds=(held.fileno(),), env_extra={
                "ROGUE_PLAY_GPU_LOCK_HELD": "1", "ROGUE_PLAY_GPU_SLOT": "0",
                "ROGUE_PLAY_GPU_LOCK_FD": str(held.fileno())})
            out = proc.stdout
            self.assertIn("[style_lab] slot released", out)
            self.assertLess(out.index("[style_lab] phase=render"), out.index("[style_lab] slot released"))
            self.assertLess(out.index("[style_lab] slot released"), out.index("[style_lab] phase=score"))
            self.assertTrue(self._free(lock))  # our descriptor is still open, and no longer holds it

    def test_a_caller_hold_without_a_descriptor_or_with_a_wrong_one_is_kept(self):
        lock = self._slot_lock()
        other = self.tmp / "not-the-lock"
        other.write_text("")
        with open(lock, "a+") as held, open(other, "a+") as wrong:
            fcntl.flock(held, fcntl.LOCK_EX)
            base = {"ROGUE_PLAY_GPU_LOCK_HELD": "1", "ROGUE_PLAY_GPU_SLOT": "0"}
            proc, _ = self._run_exp("fd2", env_extra=base)
            self.assertNotIn("slot released", proc.stdout)
            proc, _ = self._run_exp("fd3", pass_fds=(wrong.fileno(),),
                                    env_extra=base | {"ROGUE_PLAY_GPU_LOCK_FD": str(wrong.fileno())})
            self.assertNotIn("slot released", proc.stdout)
            self.assertFalse(self._free(lock))

    def test_rebase_same_slot_renders_scores_and_reuses_a_cache(self):
        (self.runs / "base_v2" / "images" / "dev3_gym_s202.png").unlink()  # an T1 deletion stays deleted
        proc, out = self._run_exp("rb1", "--rebase")
        cache = self.runs / "base_v2" / "_slot1_full16"
        self.assertIn("phase=rebase", proc.stdout)
        self.assertTrue((self.runs / "_claude_lab" / "gpu-1.lock").exists())  # locked by device, not position
        imgs = sorted(p.name for p in (cache / "images").glob("*.png"))
        self.assertEqual(len(imgs), 15)
        self.assertNotIn("dev3_gym_s202.png", imgs)
        meta = json.loads((cache / "slot.json").read_text())
        self.assertEqual((meta["url"], meta["cuda"], meta["base"]), ("http://127.0.0.1:9", "1", "base_v2"))
        summary = json.loads((out / "summary.json").read_text())
        self.assertEqual(summary["base_rebased"], "base_v2/_slot1_full16")
        # The base score now comes from the same-slot cache (the fake scores 0.8 everywhere).
        self.assertEqual(summary["dev"]["composite_score"], [0.8, 0.8])
        self.assertEqual((out / "full16" / "dev1_cap_s101.png").read_bytes(), b"new")  # overlay from the cache
        proc2, _ = self._run_exp("rb2", "--rebase-same-slot")
        self.assertNotIn("phase=rebase", proc2.stdout)
        self.assertIn("rebase: reusing _slot1_full16/", proc2.stdout)

    def test_same_slot_base_does_not_warn(self):
        _write(self.runs / "base_v2" / "gpu_slot.txt", "0 http://127.0.0.1:9 1\n")
        proc, out = self._run_exp("ss1")
        self.assertNotIn("WARNING", proc.stdout)
        summary = json.loads((out / "summary.json").read_text())
        self.assertNotIn("slot_warning", summary)
        self.assertEqual(summary["base_slot"]["url"], "http://127.0.0.1:9")
        self.assertEqual((out / "gpu_slot.txt").read_text(), "0 http://127.0.0.1:9 1\n")

    def test_full_run_on_another_slot_warns_and_rebase_compares_same_slot(self):
        _write(self.runs / "base_v2" / "gpu_slot.txt", "0 http://127.0.0.1:8 0\n")  # rendered elsewhere
        proc, out = self._run_exp("fa1", shots="all")
        self.assertIn("WARNING: base base_v2 was rendered on slot 0 (http://127.0.0.1:8, GPU 0)", proc.stdout)
        self.assertIn("Pass --rebase", proc.stdout)
        summary = json.loads((out / "summary.json").read_text())
        self.assertEqual(summary["slot_warning"], "base rendered on another or an unknown slot")
        self.assertEqual(summary["base_slot"]["url"], "http://127.0.0.1:8")
        proc, out = self._run_exp("fa2", "--rebase-same-slot", shots="all")  # the older spelling still works
        self.assertIn("phase=rebase", proc.stdout)
        summary = json.loads((out / "summary.json").read_text())
        self.assertEqual(summary["base_rebased"], "base_v2/_slot1_full16")
        self.assertNotIn("slot_warning", summary)
        self.assertEqual(lab_slot(self.runs / "base_v2" / "_slot1_full16")["url"], "http://127.0.0.1:9")

    def test_a_caller_holding_a_slot_names_it(self):
        _proc, out = self._run_exp("hs1", env_extra={
            "ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:8=0,http://127.0.0.1:9=1",
            "ROGUE_PLAY_GPU_LOCK_HELD": "1", "ROGUE_PLAY_GPU_SLOT": "1"})
        summary = json.loads((out / "summary.json").read_text())
        self.assertEqual(summary["slot"], {"index": 1, "url": "http://127.0.0.1:9", "cuda": "1", "warmup": True})
        self.assertFalse((self.runs / "_claude_lab" / "gpu-1.lock").exists())  # the caller holds it, not exp.py

    def test_extra_folds_key_deltas_into_summary(self):
        proc, out = self._run_exp("x1", "--extra")
        self.assertIn("phase=extra", proc.stdout)
        extra = json.loads((out / "summary.json").read_text())["extra"]
        # Two of the base's 16 images changed: the deltas are diluted over 16.
        self.assertEqual(extra["dev"]["csd_cos"], [0.8, round(0.8 + 0.1 * 2 / 16, 5)])
        self.assertEqual(extra["eval"]["gram_set"], [0.5, round(0.5 - 0.1 * 2 / 16, 5)])
        self.assertNotIn("face_dino_set", extra["dev"])  # no values on either side
        self.assertIn("gram_set", extra["lower_is_better"])
        self.assertNotIn("csd_cos", extra["lower_is_better"])
        detail = rr.get_run("_agent_tester_x1")
        self.assertEqual(detail["extra"]["dev"]["pairs"]["csd_cos"], extra["dev"]["csd_cos"])
        self.assertEqual(detail["extra"]["eval"]["mean"], {"csd_cos": 0.9, "gram_set": 0.4})
        self.assertEqual(detail["extra"]["eval"]["lower_is_better"], ["gram_set"])


SLOT_EXP = textwrap.dedent("""\
    import json, os, sys, time
    from pathlib import Path
    name, trace, sleep = sys.argv[1:4]
    env = os.environ
    with open(trace, "a") as f:
        f.write(json.dumps({"event": "start", "name": name, "t": time.time(), "slot": env.get("ROGUE_PLAY_GPU_SLOT"),
                            "url": env.get("COMFYUI_URL"), "cuda": env.get("CUDA_VISIBLE_DEVICES"),
                            "pool": env.get("ROGUE_PLAY_GPU_POOL"), "held": env.get("ROGUE_PLAY_GPU_LOCK_HELD")}) + "\\n")
    print("[style_lab] phase=render", flush=True)
    time.sleep(float(sleep))
    with open(trace, "a") as f:
        f.write(json.dumps({"event": "end", "name": name, "t": time.time()}) + "\\n")
    """)


class SlotPoolLauncherTests(RunsBase):
    """One job per GPU slot at a time (fake runner, lock files in a temp folder)."""

    def setUp(self) -> None:
        super().setUp()
        self.script = self.tmp / "slot_exp.py"
        self.script.write_text(SLOT_EXP)
        self.trace = self.tmp / "trace.jsonl"
        lab = self.tmp / "lab"
        self.pool = [{"index": 0, "url": "http://127.0.0.1:9", "cuda": "0", "lock": lab / "gpu.lock"},
                     {"index": 1, "url": "http://127.0.0.1:10", "cuda": "1", "lock": lab / "gpu-1.lock"}]
        self.up = {0: True, 1: True}
        self.sleep = "0.6"

        def command(job):
            return [sys.executable, str(self.script), job["request"]["name"], str(self.trace), self.sleep]

        self.launcher = rr.RunLauncher(command=command, health=lambda: True, slots=lambda: list(self.pool),
                                       slot_up=lambda slot: self.up[slot["index"]], lock_poll=0.05)

    def _events(self) -> list[dict]:
        return [json.loads(ln) for ln in self.trace.read_text().splitlines()] if self.trace.exists() else []

    def _submit(self, name: str) -> dict:
        return self.launcher.submit({"name": name, "base": "base_v2", "edit": "pass"})

    def test_two_jobs_run_at_once_on_different_slots_and_a_third_waits(self):
        jobs = [self._submit(n) for n in ("p1", "p2", "p3")]
        done = [self.launcher.wait(j["id"]) for j in jobs]
        self.assertEqual([d["status"] for d in done], ["done"] * 3, done)
        ev = self._events()
        start = {e["name"]: e for e in ev if e["event"] == "start"}
        end = {e["name"]: e for e in ev if e["event"] == "end"}
        # The first two overlap, each on its own slot with that slot's URL and CUDA device.
        self.assertLess(start["p2"]["t"], end["p1"]["t"])
        self.assertLess(start["p1"]["t"], end["p2"]["t"])
        self.assertEqual({start["p1"]["slot"], start["p2"]["slot"]}, {"0", "1"})
        for name in ("p1", "p2", "p3"):
            slot = self.pool[int(start[name]["slot"])]
            self.assertEqual((start[name]["url"], start[name]["cuda"], start[name]["held"]),
                             (slot["url"], slot["cuda"], "1"))
            self.assertEqual(start[name]["pool"], "http://127.0.0.1:9=0,http://127.0.0.1:10=1")
        # The third started only after one of the first two released its slot.
        self.assertGreaterEqual(start["p3"]["t"], min(end["p1"]["t"], end["p2"]["t"]))
        # The job status reports the slot it took.
        for d in done:
            self.assertEqual(d["slot"], {k: self.pool[d["slot"]["index"]][k] for k in ("index", "url", "cuda")})
            self.assertEqual(str(d["slot"]["index"]), start[d["request"]["name"]]["slot"])

    def test_a_slot_held_by_someone_else_is_skipped(self):
        self.pool[0]["lock"].parent.mkdir(parents=True)
        holder = open(self.pool[0]["lock"], "a+")  # noqa: SIM115 — held across the test
        self.addCleanup(holder.close)
        fcntl.flock(holder, fcntl.LOCK_EX)
        self.sleep = "0.05"
        done = [self.launcher.wait(self._submit(n)["id"]) for n in ("h1", "h2")]
        self.assertEqual([d["slot"]["index"] for d in done], [1, 1])
        fcntl.flock(holder, fcntl.LOCK_UN)

    def test_a_slot_whose_comfyui_is_down_is_skipped_and_none_up_fails(self):
        self.sleep = "0.05"
        self.up[0] = False
        done = self.launcher.wait(self._submit("d1")["id"])
        self.assertEqual((done["status"], done["slot"]["index"]), ("done", 1))
        self.up[1] = False
        failed = self.launcher.wait(self._submit("d2")["id"])
        self.assertEqual(failed["status"], "failed")
        self.assertIn("no ComfyUI in the GPU pool", failed["error"])
        self.assertIsNone(failed["slot"])

    def test_cancel_while_every_slot_is_busy(self):
        self.sleep = "30"
        busy = [self._submit(n) for n in ("b1", "b2")]
        waiting = self._submit("b3")
        deadline = time.time() + 10
        while len([e for e in self._events() if e["event"] == "start"]) < 2 and time.time() < deadline:
            time.sleep(0.02)
        self.assertEqual(self.launcher.get(waiting["id"])["status"], "queued")  # both workers are busy
        self.launcher.cancel(waiting["id"])
        self.assertEqual(self.launcher.wait(waiting["id"])["status"], "cancelled")
        for job in busy:
            self.launcher.cancel(job["id"])
        self.assertEqual([self.launcher.wait(j["id"], timeout=15)["status"] for j in busy], ["cancelled"] * 2)
        self.assertEqual(len([e for e in self._events() if e["event"] == "start"]), 2)

    def test_gpu_lock_state_reports_every_slot(self):
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9=0,http://127.0.0.1:10=1"}):
            second = rr.pool_slots()[1]["lock"]
            second.parent.mkdir(parents=True, exist_ok=True)
            holder = open(second, "a+")  # noqa: SIM115 — held across the check
            self.addCleanup(holder.close)
            fcntl.flock(holder, fcntl.LOCK_EX)
            state = rr.gpu_lock_state()
            fcntl.flock(holder, fcntl.LOCK_UN)
        self.assertEqual(state, {"lock": "free", "slots": [
            {"index": 0, "url": "http://127.0.0.1:9", "cuda": "0", "lock": "free"},
            {"index": 1, "url": "http://127.0.0.1:10", "cuda": "1", "lock": "held"}]})
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "nonsense"}), self.assertRaises(JobError) as ctx:
            rr.gpu_lock_state()
        self.assertEqual(ctx.exception.status, 500)

    def test_a_slot_the_experiment_gave_back_is_free_and_is_not_interrupted_on_cancel(self):
        # exp.py unlocks the launcher's hold after its renders (ROGUE_PLAY_GPU_LOCK_FD). From
        # then on the slot belongs to whoever takes it, so a cancel must not interrupt it.
        code = ("import fcntl, os, sys, time\n"
                "fd = int(os.environ['ROGUE_PLAY_GPU_LOCK_FD'])\n"
                "assert os.environ['ROGUE_PLAY_GPU_LOCK_HELD'] == '1'\n"
                "print('[style_lab] phase=render', flush=True)\n"
                "fcntl.flock(fd, fcntl.LOCK_UN)\n"
                "print('[style_lab] slot released', flush=True)\n"
                "print('[style_lab] phase=score', flush=True)\n"
                "time.sleep(30)\n")
        calls = []
        self.launcher._interrupt = lambda slot: calls.append(slot["url"])
        self.launcher._command = lambda job: [sys.executable, "-c", code]
        job = self._submit("g1")
        deadline = time.time() + 10
        while self.launcher.get(job["id"])["status"] != "scoring" and time.time() < deadline:
            time.sleep(0.02)
        running = self.launcher.get(job["id"])
        self.assertEqual(running["status"], "scoring", running)
        lock = self.pool[running["slot"]["index"]]["lock"]
        with open(lock, "a+") as fh:  # free while the job is still scoring
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(fh, fcntl.LOCK_UN)
        self.launcher.cancel(job["id"])
        self.assertEqual(self.launcher.wait(job["id"], timeout=15)["status"], "cancelled")
        self.assertEqual(calls, [])

    def test_cancel_interrupts_the_slots_comfyui_and_a_finished_job_does_not(self):
        calls = []
        self.launcher._interrupt = lambda slot: calls.append(slot["url"])
        self.sleep = "0.05"
        self.assertEqual(self.launcher.wait(self._submit("i0")["id"])["status"], "done")
        self.assertEqual(calls, [])
        self.sleep = "30"
        job = self._submit("i1")
        deadline = time.time() + 10
        while not [e for e in self._events() if e.get("name") == "i1"] and time.time() < deadline:
            time.sleep(0.02)
        self.launcher.cancel(job["id"])
        done = self.launcher.wait(job["id"], timeout=15)
        self.assertEqual(done["status"], "cancelled")
        self.assertEqual(calls, [self.pool[done["slot"]["index"]]["url"]])

        def boom(slot):
            raise OSError("down")

        self.launcher._interrupt = boom  # a ComfyUI that is down never fails the cancel
        job = self._submit("i2")
        while not [e for e in self._events() if e.get("name") == "i2"] and time.time() < deadline + 10:
            time.sleep(0.02)
        self.launcher.cancel(job["id"])
        done = self.launcher.wait(job["id"], timeout=15)
        self.assertEqual(done["status"], "cancelled")
        self.assertTrue(any("could not interrupt ComfyUI" in line for line in done["log_tail"]))

    def test_explicit_launchers_never_touch_a_real_comfyui(self):
        self.assertIsNone(rr.RunLauncher(command=lambda job: ["true"], lock_path=lambda: self.tmp / "x.lock")._interrupt)
        self.assertIsNone(rr.RunLauncher(command=lambda job: ["true"], slots=lambda: list(self.pool))._interrupt)
        self.assertIs(rr.RunLauncher()._interrupt, rr.comfy_interrupt)

    def test_default_pool_comes_from_lab_paths(self):
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9=0,http://127.0.0.1:10=1"}):
            slots = rr.pool_slots()
        self.assertEqual([(s["index"], s["url"], s["cuda"], s["lock"].name) for s in slots],
                         [(0, "http://127.0.0.1:9", "0", "gpu.lock"), (1, "http://127.0.0.1:10", "1", "gpu-1.lock")])
        self.assertEqual(slots[0]["lock"], rr.gpu_lock_path())


def lab_slot(folder: Path) -> dict:
    return json.loads((folder / "slot.json").read_text())


# --------------------------------------------------------------------- HTTP routes

class ResearchApiTests(RunsBase):
    def setUp(self) -> None:
        super().setUp()
        self.repo = self.tmp / "repo"
        jdir = self.repo / "docs" / "design" / "journals"
        jdir.mkdir(parents=True)
        (jdir / "test_line.md").write_text(JOURNAL, encoding="utf-8")
        repo_patch = patch.object(rj, "repo_root", return_value=self.repo)
        repo_patch.start()
        self.addCleanup(repo_patch.stop)
        self.token = bootstrap_overseer("test-overseer")
        launcher = rr.RunLauncher(
            command=lambda job: [sys.executable, "-c", "print('[style_lab] phase=render')"],
            health=lambda: True, lock_path=lambda: self.tmp / "lab" / "gpu.lock")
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

    def test_paper_run_gallery_root(self):
        with patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp / "approved-runs")}):
            self.assertEqual(rj._figure_path("runs/pass/example.jpg", self.repo),
                             self.tmp / "approved-runs/pass/example.jpg")
        for blocked in ("temp/ref-frames/runs", "generation/benchmark/keys"):
            with patch.dict(os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": str(self.tmp / blocked)}):
                self.assertIsNone(rj._figure_path("runs/pass/example.jpg", self.repo))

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

    def test_launch_refused_when_comfy_down(self):
        rr.set_launcher(rr.RunLauncher(command=lambda job: ["false"], health=lambda: False))
        status, out = self._req("POST", "/research/runs", {"name": "api2", "base": "base_v2", "edit": "pass"})
        self.assertEqual(status, 503)
        self.assertIn("ComfyUI", out["error"])


    # -- round 11m: lineage, sweep, queue watcher routes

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


# --------------------------------------------------------------------- round 11m: lineage, queue, sweep

def _dead_port() -> int:
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _FakeComfy:
    """Tiny ComfyUI stand-in: answers /queue and /system_stats on a loopback port."""

    def __init__(self, queue: dict) -> None:
        import http.server
        import threading

        body = json.dumps(queue).encode()

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 — http.server API
                payload = body if self.path == "/queue" else b"{}"
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def _journal(rows: list[dict], jid: str = "line") -> dict:
    return {"id": jid, "sessions": [{"rows": [{"verdict_text": r.get("verdict"), **r} for r in rows]}]}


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

    def test_seeds_classification(self):
        nodes = {n["name"]: n for n in rr.lineage(self.journals)["nodes"]}
        self.assertEqual((nodes["_agent_claude_c3"]["seeds"], nodes["_agent_claude_c3"]["standard_seeds"]),
                         ([101, 202], True))
        self.assertEqual((nodes["_agent_codex_seeds"]["seeds"], nodes["_agent_codex_seeds"]["standard_seeds"]),
                         ([303, 404], False))
        self.assertEqual((nodes["_agent_gemini_a_old"]["seeds"], nodes["_agent_gemini_a_old"]["standard_seeds"]),
                         (None, None))
        self.assertEqual(nodes["base_v2"]["seeds"], [101, 202])  # from baseline_config.json

    def test_run_detail_uses_the_journal_base_when_none_is_recorded(self):
        index = rr.journal_index(self.journals)
        with patch.object(rr, "journal_index", return_value=index):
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

    def test_reads_journals_from_the_repo_when_not_given(self):
        repo = self.tmp / "repo"
        jdir = repo / "docs" / "design" / "journals"
        jdir.mkdir(parents=True)
        (jdir / "test_line.md").write_text(JOURNAL, encoding="utf-8")
        with patch.object(rj, "repo_root", return_value=repo):
            nodes = {n["name"]: n for n in rr.lineage()["nodes"]}
        self.assertEqual(nodes["_agent_claude_g_cfg30"]["journal"], "test-line")
        self.assertEqual(nodes["_agent_claude_g_cfg30"]["verdict"], "candidate")


class QueueWatcherTests(RunsBase):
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

    def test_comfy_down_is_503(self):
        with patch.dict(os.environ, {"COMFYUI_URL": f"http://127.0.0.1:{_dead_port()}"}):
            with self.assertRaises(JobError) as ctx:
                rr.comfy_queue(timeout=0.5)
        self.assertEqual(ctx.exception.status, 503)

    def test_gpu_lock_held_and_free(self):
        lock = rr.gpu_lock_path()
        free = {"lock": "free", "slots": [{"index": 0, "url": rr.comfy_url(), "cuda": None, "lock": "free"}]}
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
        self.lock = self.tmp / "lab" / "gpu.lock"
        self.health = True

        def command(job):
            req = job["request"]
            return [sys.executable, str(self.script), req["name"], req["shots"], req["edit"], str(self.trace), "0.05"]

        self.launcher = rr.RunLauncher(command=command, health=lambda: self.health, lock_path=lambda: self.lock,
                                       lock_poll=0.05)
        self.payload = {"name": "sw", "agent": "claude", "base": "base_v2", "shots": "dev3_gym",
                        "template": "w['cfg']={v}", "values": ["3.0", 3.5, "4.0"]}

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

    def test_cap_is_twelve(self):
        out = self.launcher.submit_sweep({**self.payload, "name": "cap",
                                          "values": [f"{3 + i / 10:.1f}" for i in range(rr.SWEEP_MAX)]})
        self.assertEqual(len(out["jobs"]), 12)
        self.assertEqual(out["jobs"][-1]["name"], "_agent_claude_cap_12")
        for job in out["jobs"]:
            self.launcher.cancel(job["id"])
        for job in out["jobs"]:
            self.launcher.wait(job["id"])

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

    def test_runs_without_a_slot_record_report_none(self):
        row = {r["name"]: r for r in rr.list_runs()["runs"]}["_agent_claude_g_cfg30"]
        for key in ("slot", "base_slot", "base_rebased", "slot_warning", "sig", "sig_splits"):
            self.assertIsNone(row[key], key)
        d = rr.get_run("_agent_claude_g_cfg30")
        self.assertIsNone(d["slot"])
        self.assertIsNone(d["slot_warning"])
        self.assertEqual(d["scored"], {"dev": {"run": None, "base": 16}, "eval": {"run": None, "base": 16}})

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

    def test_gpu_slot_txt_is_the_fallback(self):
        _write(self.runs / "_agent_gemini_a_old" / "gpu_slot.txt", "0 http://127.0.0.1:8188 0\n")
        row = {r["name"]: r for r in rr.list_runs()["runs"]}["_agent_gemini_a_old"]
        self.assertEqual(row["slot"], {"index": 0, "url": "http://127.0.0.1:8188", "cuda": "0",
                                       "render_mode": None})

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

    def test_score_coverage_counts_the_scored_images(self):
        run = self.runs / "_agent_claude_g_cfg30"
        _write(run / "score_dev_t1.json", _score(0.75, SHOT_FILES[:15]))
        _write(run / "score_eval_t1.json", {"composite_score": 0.66, "n_cand": 15})
        self.assertEqual(rr.get_run("_agent_claude_g_cfg30")["scored"],
                         {"dev": {"run": 15, "base": 16}, "eval": {"run": 15, "base": 16}})

    def test_launch_flags_are_optional_booleans_that_reach_exp(self):
        launcher = rr.RunLauncher(command=lambda job: ["true"], health=lambda: True,
                                  lock_path=lambda: self.tmp / "lab" / "gpu.lock")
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
