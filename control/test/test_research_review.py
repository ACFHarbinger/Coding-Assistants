"""Regression tests from the 2026-11-30 review of the Research tooling.

Synthetic journals and a synthetic runs root in tmp dirs; exp.py runs against a fake
python that stands in for the runner and the scorer. No ComfyUI, no GPU.
"""

from __future__ import annotations

import fcntl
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

from src.dashboard.research import journals as rj
from src.dashboard.research import runs as rr
from src.server import serve
from src.shared.errors import JobError

from _research_util import one_slot
from common import gpu_lock
from rp_host import HOST as REPO, needs_host, needs_package  # harness/ is the host's

CONTROL = Path(__file__).resolve().parents[1]
PNG = b"\x89PNG\r\n\x1a\nfake"
SHOTS = ("dev1_cap", "dev2_bucket", "dev3_gym", "dev4_behind", "dev5_cheer_stand",
         "dev6_cheer_shock", "dev7_bikini_up", "dev8_closeup")
SHOT_FILES = [f"{s}_s{seed}.png" for s in SHOTS for seed in (101, 202)]
METRICS = ("composite_score", "dino_style_cos", "siglip_cos", "dino_cos", "cel_low_zdist")


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(data, bytes):
        path.write_bytes(data)
    elif isinstance(data, str):
        path.write_text(data, encoding="utf-8")
    else:
        path.write_text(json.dumps(data), encoding="utf-8")


def _score(composite: float, files: list[str]) -> dict:
    out = dict.fromkeys(METRICS, 0.7)
    out.update({"composite_score": composite, "per_image": [{"file": f, "dino_cos": 0.7} for f in files]})
    return out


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
        self.cfg = {"workflow_defaults": {"cfg": 5.0, "seeds": [101, 202]},
                    "shots": {s: {"positive": "p", "negative": "n"} for s in SHOTS}}
        base = self.runs / "base_v2"
        _write(base / "baseline_config.json", self.cfg)
        for f in SHOT_FILES:
            _write(base / "images" / f, PNG)
        _write(base / "score_dev_t1.json", _score(0.75, SHOT_FILES))
        _write(base / "score_eval_t1.json", _score(0.66, SHOT_FILES))


# --------------------------------------------------------------------- exp.py

# Stands in for the runner and the scorer. Like the real runner it strips the shot names.
FAKE_PYTHON = textwrap.dedent("""\
    #!{python}
    import json, sys
    from pathlib import Path
    script, args = Path(sys.argv[1]).name, sys.argv[2:]
    def opt(name, default=None):
        return args[args.index(name) + 1] if name in args else default
    if script == "run_t1_baseline.py":
        cfg = json.loads(Path(opt("--config")).read_text())
        out = Path(opt("--out-dir"))
        shots = [s.strip() for s in opt("--shots", "").split(",") if s.strip()] or list(cfg["shots"])
        if cfg["workflow_defaults"]["cfg"] == 666:
            sys.exit("render failed")
        for s in shots:
            for seed in cfg["workflow_defaults"]["seeds"]:
                (out / "images" / f"{{s}}_s{{seed}}.png").write_bytes(b"new")
    elif script == "score_ref_style.py":
        cand = Path(opt("--cand"))
        files = sorted(p.name for p in cand.glob("*.png"))
        per = [{{"file": f, "dino_cos": 0.8 if (cand / f).read_bytes() == b"new" else 0.7}} for f in files]
        res = {{"composite_score": 0.8, "dino_style_cos": 0.9, "siglip_cos": 0.8, "dino_cos": 0.72,
               "cel_low_zdist": 2.0, "per_image": per}}
        Path(opt("--json-out")).write_text(json.dumps(res))
    else:
        sys.exit("unexpected script " + script)
    """)


class ExpScriptTests(RunsBase):
    def exp(self, name: str, shots: str, edit: str = "w['cfg'] = 3.0", ok: bool = True,
            base: str = "base_v2") -> Path:
        fake = self.tmp / "fakepython"
        fake.write_text(FAKE_PYTHON.format(python=sys.executable))
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
        env = dict(os.environ, ROGUE_PLAY_STYLE_PYTHON=str(fake), BASE=base, AGENT="tester")
        env.pop("ROGUE_PLAY_GPU_LOCK_HELD", None)
        proc = subprocess.run([sys.executable, str(REPO / "harness" / "src" / "style_lab" / "exp.py"),
                               name, shots, edit], env=env, capture_output=True, text=True, timeout=60, check=False)
        self.assertEqual(proc.returncode == 0, ok, proc.stdout + proc.stderr)
        return self.runs / f"_agent_tester_{name}"

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_reused_run_folder_does_not_score_the_previous_attempts_images(self):
        # First attempt renders dev3 with one edit, the second renders dev5 with another.
        self.exp("e1", "dev3_gym", "w['cfg'] = 3.0")
        out = self.exp("e1", "dev5_cheer_stand", "w['cfg'] = 4.0")
        self.assertEqual(sorted(p.name for p in (out / "images").glob("*.png")),
                         ["dev5_cheer_stand_s101.png", "dev5_cheer_stand_s202.png"])
        # dev3 was not rendered with cfg 4.0, so full16 must hold the base image for it.
        self.assertEqual((out / "full16" / "dev3_gym_s101.png").read_bytes(), PNG)
        self.assertEqual((out / "full16" / "dev5_cheer_stand_s101.png").read_bytes(), b"new")
        per = {x["file"]: x["dino_cos"] for x in json.loads((out / "score_dev_t1.json").read_text())["per_image"]}
        self.assertEqual(per["dev3_gym_s101.png"], 0.7)

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_failed_rerun_does_not_keep_the_previous_attempts_results(self):
        out = self.exp("e3", "dev3_gym", "w['cfg'] = 3.0")
        rr.save_t1("_agent_tester_e3", {"dev3_gym_s101.png": True})
        self.exp("e3", "dev3_gym", "w['cfg'] = 666", ok=False)
        self.assertEqual((out / "change.txt").read_text(), "w['cfg'] = 666\n")
        # The folder now describes the cfg 666 attempt: the cfg 3.0 scores are not its scores,
        # and the T1 check was made on an image that no longer exists.
        for stale in ("summary.json", "score_dev_t1.json", "score_eval_t1.json", "t1_checked.json"):
            self.assertFalse((out / stale).exists(), stale)
        listed = {r["name"]: r for r in rr.list_runs()["runs"]}["_agent_tester_e3"]
        self.assertIsNone(listed["dev"])
        self.assertEqual(listed["t1"], {"checked": 0, "total": 0})

    def test_base_without_scores_is_refused_before_anything_is_rendered(self):
        # There is nothing to compare against: this used to fail in summarize(), after the
        # whole render and both scoring passes had held the GPU.
        _write(self.runs / "unscored" / "config.json", self.cfg)
        _write(self.runs / "unscored" / "images" / SHOT_FILES[0], PNG)
        _write(self.runs / "unscored" / "score_dev_t1.json", _score(0.75, SHOT_FILES))
        out = self.exp("e4", "dev3_gym", ok=False, base="unscored")
        self.assertFalse(out.exists())

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_inherited_second_pass_on_the_base_image_is_not_applied_twice(self):
        # second_pass was itself made with post_input "base": its dev3 image already has the
        # colour match. Using it as a base with an unrelated edit would skip the render
        # (dropping the edit for that shot) and colour-match the matched image again.
        cfg = json.loads(json.dumps(self.cfg))
        cfg["shots"]["dev3_gym"].update({"post": [{"type": "color_match", "strength": 0.5}], "post_input": "base"})
        base = self.runs / "second_pass"
        _write(base / "config.json", cfg)
        for f in SHOT_FILES:
            _write(base / "images" / f, PNG)
        _write(base / "score_dev_t1.json", _score(0.75, SHOT_FILES))
        _write(base / "score_eval_t1.json", _score(0.66, SHOT_FILES))
        out = self.exp("e5", "dev3_gym", "add_pos('dev3_gym', 'smile')", ok=False, base="second_pass")
        self.assertEqual(list((out / "images").glob("*.png")), [])
        # Shots without the inherited pass, a changed pass and a fresh render are all fine.
        self.exp("e6", "dev5_cheer_stand", base="second_pass")
        self.exp("e7", "dev3_gym", "d['shots']['dev3_gym']['post'][0]['strength'] = 0.75", base="second_pass")
        self.exp("e8", "dev3_gym", "d['shots']['dev3_gym']['post_input'] = 'render'", base="second_pass")

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_shot_list_with_spaces_keeps_every_shot_in_the_summary(self):
        out = self.exp("e2", "dev3_gym, dev5_cheer_stand")
        summary = json.loads((out / "summary.json").read_text())
        self.assertEqual(sorted(summary["dev_shots"]),
                         ["dev3_gym_s101.png", "dev3_gym_s202.png",
                          "dev5_cheer_stand_s101.png", "dev5_cheer_stand_s202.png"])

    def full16(self, out: Path) -> list[str]:
        return sorted(p.name for p in (out / "full16").glob("*.png"))

    def scored(self, out: Path) -> list[str]:
        return sorted(x["file"] for x in json.loads((out / "score_dev_t1.json").read_text())["per_image"])

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_fresh_seed_run_scores_only_its_own_seeds(self):
        fresh = sorted(f"{s}_s{seed}.png" for s in SHOTS for seed in (303, 404, 505, 606))
        out = self.exp("s4", "all", "w['seeds'] = [303, 404, 505, 606]")
        self.assertEqual(self.full16(out), fresh)  # 32 images; it was 48 with the base's 16 copies
        self.assertEqual(self.scored(out), fresh)
        # Other seeds than the base: the run has a value, but no base value and no delta.
        summary = json.loads((out / "summary.json").read_text())
        self.assertEqual(summary["dev"]["composite_score"], [None, 0.8])
        self.assertEqual(summary["dev_shots"], {})
        self.assertEqual(summary["seed_mismatch"]["dev"],
                         {"base": ["101", "202"], "run": ["303", "404", "505", "606"]})
        listed = {r["name"]: r for r in rr.list_runs()["runs"]}["_agent_tester_s4"]
        self.assertEqual(listed["dev"], {"base": None, "value": 0.8, "delta": None})
        # A run on top of it has the same 32 images on both sides, and is a paired delta again.
        nxt = self.exp("s4b", "all", base="_agent_tester_s4")
        self.assertEqual(self.full16(nxt), fresh)
        summary = json.loads((nxt / "summary.json").read_text())
        self.assertEqual(summary["dev"]["composite_score"], [0.8, 0.8])
        self.assertEqual(len(summary["dev_shots"]), 32)
        self.assertNotIn("seed_mismatch", summary)

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_old_mixed_seed_base_does_not_pass_its_stale_copies_on(self):
        # A fresh-seed run made before the fix: its full16 still holds its base's s101/s202.
        old = self.exp("old", "all", "w['seeds'] = [303, 404]")
        files = self.full16(old) + SHOT_FILES
        for f in SHOT_FILES:
            _write(old / "full16" / f, PNG)
        for split in ("dev", "eval"):
            _write(old / f"score_{split}_t1.json", _score(0.75, files))
        out = self.exp("new", "dev3_gym", base="_agent_tester_old")
        self.assertEqual(self.full16(out), sorted(f"{s}_s{seed}.png" for s in SHOTS for seed in (303, 404)))
        self.assertEqual((out / "full16" / "dev5_cheer_stand_s303.png").read_bytes(), b"new")
        # The base's stored mean covers the s101/s202 copies too, so it is not a paired base value.
        self.assertIsNone(json.loads((out / "summary.json").read_text())["dev"]["composite_score"][0])

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_shot_local_run_with_new_seeds_is_refused_before_rendering(self):
        done = self.exp("local", "dev3_gym")
        out = self.exp("local", "dev3_gym", "w['seeds'] = [101, 303]", ok=False)
        self.assertEqual(out, done)
        self.assertTrue((out / "summary.json").exists())  # refused before the old attempt was cleared
        self.assertFalse((out / "images" / "dev3_gym_s303.png").exists())
        # Naming every shot leaves nothing to reuse, so that is a full run.
        out = self.exp("named", ",".join(SHOTS), "w['seeds'] = [303]")
        self.assertEqual(self.full16(out), sorted(f"{s}_s303.png" for s in SHOTS))

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_shot_local_run_on_fewer_seeds_reuses_only_those(self):
        out = self.exp("fewer", "dev3_gym", "w['seeds'] = [202]")
        self.assertEqual(self.full16(out), sorted(f"{s}_s202.png" for s in SHOTS))
        self.assertEqual((out / "full16" / "dev5_cheer_stand_s202.png").read_bytes(), PNG)
        self.assertIsNone(json.loads((out / "summary.json").read_text())["dev"]["composite_score"][0])

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_second_pass_on_a_base_image_needs_the_bases_seeds(self):
        post = "d['shots']['dev3_gym'].update(post=[{'type': 'color_match'}], post_input='base'); "
        out = self.exp("pass2", "all", post + "w['seeds'] = [303]", ok=False)
        self.assertEqual(list((out / "images").glob("*.png")), [])
        override = "d['shots']['dev3_gym']['seed_overrides'] = {'303': {'post_input': 'base'}}; "
        out = self.exp("pass2", "all", override + "w['seeds'] = [101, 303]", ok=False)
        self.assertEqual(list((out / "images").glob("*.png")), [])
        self.exp("pass2", "dev3_gym", post)  # the base's own seeds still work

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_image_the_base_deleted_is_not_copied_back(self):
        (self.runs / "base_v2" / "images" / "dev1_cap_s202.png").unlink()
        out = self.exp("t1", "dev3_gym")
        self.assertEqual(self.full16(out), sorted(set(SHOT_FILES) - {"dev1_cap_s202.png"}))
        summary = json.loads((out / "summary.json").read_text())
        self.assertEqual(summary["dev"]["composite_score"], [0.75, 0.8])  # same seeds: still compared


# --------------------------------------------------------------------- cross-site writes

class CrossSiteTests(RunsBase):
    """Before the first overseer is bootstrapped an unauthenticated loopback request is
    the overseer. A web page can send such a request as a "simple" cross-site POST (no
    preflight), and the launch body carries Python that exp.py executes."""

    def setUp(self) -> None:
        super().setUp()
        self.marker = self.tmp / "launched.txt"
        launcher = rr.RunLauncher(
            command=lambda job: [sys.executable, "-c",
                                 f"open({str(self.marker)!r}, 'w').write('ran')"],
            health=lambda: True, slots=one_slot)
        rr.set_launcher(launcher)
        self.addCleanup(rr.set_launcher, None)
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def _post(self, path: str, payload: dict, origin: str | None) -> int:
        headers = {"Content-Type": "text/plain;charset=UTF-8"}  # what a no-cors fetch() sends
        if origin is not None:
            headers["Origin"] = origin
        req = urllib.request.Request(self.base + path, data=json.dumps(payload).encode(), method="POST",
                                     headers=headers)
        try:
            with urllib.request.urlopen(req) as response:
                return response.status
        except urllib.error.HTTPError as exc:
            exc.close()
            return exc.code

    def test_a_web_page_cannot_launch_an_experiment(self):
        body = {"name": "pwn", "base": "base_v2", "edit": "__import__('os').system('true')"}
        # Another page on loopback (the retired Vite dashboard's port, say) is a foreign origin too.
        for origin in ("https://evil.example", "http://evil.example:8877", "null", "http://127.0.0.1:5177"):
            with self.subTest(origin=origin):
                self.assertEqual(self._post("/research/runs", body, origin), 403)
                self.assertEqual(self._post("/research/runs/sweep",
                                            {"name": "s", "base": "base_v2", "template": "w['cfg']={v}",
                                             "values": [1]}, origin), 403)
        self.assertEqual(rr.launcher().list()["jobs"], [])
        self.assertFalse(self.marker.exists())

    @needs_host()
    def test_the_app_and_the_servers_own_pages_still_can(self):
        host, port = self.server.server_address[:2]
        for i, origin in enumerate((None, f"http://{host}:{port}")):
            with self.subTest(origin=origin):
                body = {"name": f"ok{i}", "base": "base_v2", "edit": "pass"}
                self.assertEqual(self._post("/research/runs", body, origin), 202)


# --------------------------------------------------------------------- launcher and the GPU lock

ORPHANING_SERVER = textwrap.dedent("""\
    import os, sys, time
    from src.dashboard.research import runs as rr
    launcher = rr.RunLauncher(command=lambda job: [sys.executable, "-c", "import time; time.sleep(3)"],
                              health=lambda: True, slot_up=lambda slot: True)
    job = launcher.submit({"name": "orphan", "base": "base_v2", "edit": "pass"})
    while launcher.get(job["id"])["status"] != "running":
        time.sleep(0.02)
    time.sleep(0.2)
    os._exit(0)  # the server dies; the experiment runs in its own session and keeps rendering
    """)


class LauncherLockTests(RunsBase):
    def _lock_is_free(self) -> bool:
        lock = gpu_lock.lock_path(0)
        lock.parent.mkdir(parents=True, exist_ok=True)
        with open(lock, "a+") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return False
            return True

    @needs_host()
    def test_gpu_lock_outlives_the_server_while_its_experiment_still_runs(self):
        env = dict(os.environ, PYTHONPATH=str(CONTROL), ROGUE_PLAY_GPU_POOL=f"{rr.comfy_url()}=0")
        subprocess.run([sys.executable, "-c", ORPHANING_SERVER], env=env, check=True, timeout=30)
        # The experiment was told the lock is held (ROGUE_PLAY_GPU_LOCK_HELD=1) and is still
        # rendering. If the lock were free now, another exp.py would take the same GPU slot.
        self.assertFalse(self._lock_is_free())
        deadline = time.time() + 15
        while not self._lock_is_free() and time.time() < deadline:
            time.sleep(0.1)
        self.assertTrue(self._lock_is_free(), "the lock must be released when the experiment exits")


# --------------------------------------------------------------------- runs root containment

class RunsContainmentTests(RunsBase):
    def setUp(self) -> None:
        super().setUp()
        self.run = self.runs / "_agent_claude_r1"
        _write(self.run / "config.json", self.cfg)
        _write(self.run / "summary.json", {"base": "base_v2", "shots": "all"})
        self.outside = self.tmp / "outside"
        _write(self.outside / "secret.png", b"secret")
        _write(self.outside / "secret.json", {"token": "secret"})

    def test_image_set_folder_that_is_a_symlink_out_of_the_runs_root(self):
        os.symlink(self.outside, self.run / "images")
        os.symlink(self.outside, self.run / "full16")
        for which in ("run", "full16"):
            with self.subTest(which=which), self.assertRaises(JobError) as ctx:
                rr.image_bytes("_agent_claude_r1", "secret.png", which)
            self.assertEqual(ctx.exception.status, 400)

    def test_graphs_folder_that_is_a_symlink_out_of_the_runs_root(self):
        os.symlink(self.outside, self.run / "graphs")
        with self.assertRaises(JobError) as ctx:
            rr.graph_bytes("_agent_claude_r1", "secret.json")
        self.assertEqual(ctx.exception.status, 400)

    def test_image_set_symlinked_to_another_run_still_serves(self):
        os.symlink(self.runs / "base_v2" / "images", self.run / "full16")
        self.assertEqual(rr.image_bytes("_agent_claude_r1", SHOT_FILES[0], "full16"), PNG)

    def test_folders_that_cannot_be_opened_as_runs_do_not_break_the_lineage(self):
        # A reserved route name and a symlinked folder both look like runs on disk, but
        # run_dir() refuses them: one such folder used to turn the whole lineage into a 400.
        _write(self.runs / "sweep" / "config.json", self.cfg)
        os.symlink(self.runs / "base_v2", self.runs / "latest")
        tree = rr.lineage(journals=[])
        self.assertEqual([n["name"] for n in tree["nodes"]], ["_agent_claude_r1", "base_v2"])
        self.assertEqual([r["name"] for r in rr.list_runs()["runs"]], ["_agent_claude_r1", "base_v2"])


# --------------------------------------------------------------------- journal appends

JOURNAL = textwrap.dedent("""\
    ---
    journal: review-line
    title: Review line
    status: active
    ---

    ## Goal

    Find a recipe.

    ## Log

    ### 2026-11-30 · Newest

    | ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | a1 | v2 | all | first | 0.7500 (+0.0010) | 0.6600 (+0.0010) | keep | `_agent_x_a1` |

    ### 2026-11-29 · Older

    | ID | Base | Shots | Change | DEV | EVAL | Verdict | Run |
    | --- | --- | --- | --- | --- | --- | --- | --- |
    | b1 | v1 | all | older | — | — | drop | `_agent_x_b1` |

    ## What worked

    Nothing yet.
    """)

ROW = {"id": "n1", "base": "a1", "shots": "all", "change": "cfg 3.0", "dev": "0.7510 (+0.0010)",
       "eval": "—", "verdict": "pending", "run": "_agent_x_n1"}


class JournalAppendGuardTests(unittest.TestCase):
    """An append must never leave the journal worse than it found it: the file is
    append-only by rule, and `just ci docs` fails on any journal error."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Path(self._tmp.name)
        self.path = self.repo / "docs" / "design" / "journals" / "review_line.md"
        _write(self.path, JOURNAL)

    def assertRefusedUnchanged(self, call, payload: dict) -> None:
        before = self.path.read_bytes()
        with self.assertRaises(JobError) as ctx:
            call("review-line", payload, self.repo)
        self.assertEqual(ctx.exception.status, 400, str(ctx.exception))
        self.assertEqual(self.path.read_bytes(), before)

    def test_row_with_an_unpaired_backtick_is_refused_not_written(self):
        # The backtick opens a code span that swallows the rest of the row's pipes.
        self.assertRefusedUnchanged(rj.append_row, dict(ROW, change="use ` in the prompt"))

    def test_refusal_names_the_new_problem_not_an_older_one_further_down(self):
        _write(self.path, JOURNAL.replace("| b1 | v1 | all | older | — | — |", "| b1 | v1 | all | older | n/a | — |"))
        with self.assertRaises(JobError) as ctx:
            rj.append_row("review-line", dict(ROW, change="use ` in the prompt"), self.repo)
        self.assertIn("cells", str(ctx.exception))
        self.assertNotIn("n/a", str(ctx.exception))

    def test_row_whose_id_is_only_markup_is_refused(self):
        self.assertRefusedUnchanged(rj.append_row, dict(ROW, id="``"))

    def test_session_with_an_unclosed_code_fence_is_refused(self):
        # The open fence would hide every later session and section from the parser.
        self.assertRefusedUnchanged(rj.append_session, {"date": "2026-12-01", "title": "Fence",
                                                         "narrative": "```python\nw['cfg'] = 3.0"})

    def test_well_formed_appends_still_land(self):
        rj.append_session("review-line", {"date": "2026-12-01", "title": "Fence",
                                          "narrative": "```python\nw['cfg'] = 3.0\n```"}, self.repo)
        row = rj.append_row("review-line", dict(ROW, change="`cfg` 5.0 → 3.0"), self.repo)["row"]
        self.assertEqual(row["id"], "n1")
        after = rj.get_journal("review-line", self.repo)
        self.assertEqual(after["errors"], [])
        self.assertEqual([len(s["rows"]) for s in after["sessions"]], [1, 1, 1])
        self.assertEqual([s["heading"] for s in after["sections"]], ["Goal", "Log", "What worked"])

    def _with_edit_after_parse(self, call, payload: dict) -> dict:
        """Run an append while another writer (an agent's editor) adds a line between the
        parse and the rewrite."""
        real_find = rj._find

        def find_then_concurrent_edit(journal_id, repo=None):
            found = real_find(journal_id, repo)
            self.path.write_text(self.path.read_text(encoding="utf-8").replace(
                "Find a recipe.\n", "Find a recipe.\nAnd write it down.\n"), encoding="utf-8")
            return found

        with patch.object(rj.write, "_find", side_effect=find_then_concurrent_edit):
            out = call("review-line", payload, self.repo)
        self.assertIn("And write it down.", self.path.read_text(encoding="utf-8"))
        self.assertEqual(rj.get_journal("review-line", self.repo)["errors"], [])
        return out

    def test_row_is_placed_by_the_bytes_that_are_rewritten(self):
        row = self._with_edit_after_parse(rj.append_row, dict(ROW))["row"]
        self.assertEqual(row["id"], "n1")
        after = rj.get_journal("review-line", self.repo)
        self.assertEqual([r["id"] for r in after["sessions"][0]["rows"]], ["a1", "n1"])

    def test_session_is_placed_by_the_bytes_that_are_rewritten(self):
        self._with_edit_after_parse(rj.append_session, {"date": "2026-12-01", "title": "Next"})
        after = rj.get_journal("review-line", self.repo)
        self.assertEqual([s["title"] for s in after["sessions"]], ["Next", "Newest", "Older"])
        self.assertEqual([len(s["rows"]) for s in after["sessions"]], [0, 1, 1])


if __name__ == "__main__":
    unittest.main()
