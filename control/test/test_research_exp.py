"""Style-lab exp.py script and slot-pool launcher tests."""

from __future__ import annotations

import fcntl
import json
import os
import stat
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from src.dashboard.research import runs as rr
from src.shared.errors import JobError

from _research_util import FAKE_PYTHON, REPO, SLOT_EXP, RunsBase, _write, lab_slot
from common import gpu_lock
from rp_host import needs_host, needs_package


class ExpScriptTests(RunsBase):
    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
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
        self.assertTrue(gpu_lock.lock_path(0).exists())
        listed = {r["name"]: r for r in rr.list_runs()["runs"]}
        self.assertEqual(listed["_agent_tester_e1"]["base"], "base_v2")
        self.assertEqual(listed["_agent_tester_e1"]["dev"]["delta"], 0.05)
        # Slot bookkeeping: base_v2 predates the pool, so a shot-local run warns.
        self.assertEqual(summary["slot"], {"index": 0, "url": "http://127.0.0.1:9", "cuda": "0", "warmup": True})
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

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_a_caller_hold_passed_down_is_released_after_the_render(self):
        # The launcher holds the slot and hands exp.py the lock's descriptor. Scoring must not
        # keep the slot: the fake scorer fails if any slot lock is held while it runs.
        lock = self._slot_lock()
        with open(lock, "a+") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            proc, _ = self._run_exp("fd1", "--extra", pass_fds=(held.fileno(),), env_extra={
                "ROGUE_PLAY_GPU_LOCK_HELD": "1", "ROGUE_PLAY_GPU_LOCK_DEVICES": "1", "ROGUE_PLAY_GPU_SLOT": "0",
                "ROGUE_PLAY_GPU_LOCK_FD": str(held.fileno())})
            out = proc.stdout
            self.assertIn("[style_lab] slot released", out)
            self.assertLess(out.index("[style_lab] phase=render"), out.index("[style_lab] slot released"))
            self.assertLess(out.index("[style_lab] slot released"), out.index("[style_lab] phase=score"))
            self.assertTrue(self._free(lock))  # our descriptor is still open, and no longer holds it

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_a_caller_hold_without_a_descriptor_or_with_a_wrong_one_is_kept(self):
        lock = self._slot_lock()
        other = self.tmp / "not-the-lock"
        other.write_text("")
        with open(lock, "a+") as held, open(other, "a+") as wrong:
            fcntl.flock(held, fcntl.LOCK_EX)
            base = {"ROGUE_PLAY_GPU_LOCK_HELD": "1", "ROGUE_PLAY_GPU_LOCK_DEVICES": "1", "ROGUE_PLAY_GPU_SLOT": "0"}
            proc, _ = self._run_exp("fd2", env_extra=base)
            self.assertNotIn("slot released", proc.stdout)
            proc, _ = self._run_exp("fd3", pass_fds=(wrong.fileno(),),
                                    env_extra=base | {"ROGUE_PLAY_GPU_LOCK_FD": str(wrong.fileno())})
            self.assertNotIn("slot released", proc.stdout)
            self.assertFalse(self._free(lock))

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_rebase_same_slot_renders_scores_and_reuses_a_cache(self):
        (self.runs / "base_v2" / "images" / "dev3_gym_s202.png").unlink()  # an T1 deletion stays deleted
        proc, out = self._run_exp("rb1", "--rebase")
        cache = self.runs / "base_v2" / "_slot1_full16"
        self.assertIn("phase=rebase", proc.stdout)
        self.assertTrue(gpu_lock.lock_path(1).exists())  # locked by device, not position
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

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_same_slot_base_does_not_warn(self):
        _write(self.runs / "base_v2" / "gpu_slot.txt", "0 http://127.0.0.1:9 1\n")
        proc, out = self._run_exp("ss1")
        self.assertNotIn("WARNING", proc.stdout)
        summary = json.loads((out / "summary.json").read_text())
        self.assertNotIn("slot_warning", summary)
        self.assertEqual(summary["base_slot"]["url"], "http://127.0.0.1:9")
        self.assertEqual((out / "gpu_slot.txt").read_text(), "0 http://127.0.0.1:9 1\n")

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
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

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
    def test_a_caller_holding_a_slot_names_it(self):
        # The caller's hold is real. exp.py must render under it: were it to lock device 1
        # itself it would wait for ever, and were it to lock another card that file would show.
        pool = "http://127.0.0.1:8=0,http://127.0.0.1:9=1"
        for hidden in (False, True):
            with self.subTest(cuda="empty" if hidden else "as the caller sets it"), \
                    gpu_lock.acquire(1, purpose="the caller") as held:
                env = held.child_env({"ROGUE_PLAY_GPU_POOL": pool, "ROGUE_PLAY_GPU_SLOT": "1"})
                if hidden:  # the claim is then in ROGUE_PLAY_GPU_LOCK_DEVICES alone
                    env["CUDA_VISIBLE_DEVICES"] = ""
                _proc, out = self._run_exp(f"hs{int(hidden)}", env_extra=env)
                summary = json.loads((out / "summary.json").read_text())
                self.assertEqual(summary["slot"],
                                 {"index": 1, "url": "http://127.0.0.1:9", "cuda": "1", "warmup": True})
                self.assertEqual(gpu_lock.read_holder(1)["purpose"], "the caller")  # still the caller's
                self.assertEqual(sorted(p.name for p in gpu_lock.lock_dir().glob("*.lock")), ["gpu-1.lock"])

    @needs_host("harness/src/style_lab/exp.py")
    @needs_package("PIL", "Pillow")  # exp.py scores with it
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


class SlotPoolLauncherTests(RunsBase):
    """One job per GPU slot at a time (fake runner, lock files in a temp folder)."""

    def setUp(self) -> None:
        super().setUp()
        self.script = self.tmp / "slot_exp.py"
        self.script.write_text(SLOT_EXP)
        self.trace = self.tmp / "trace.jsonl"
        self.pool = [{"index": i, "url": f"http://127.0.0.1:{9 + i}", "cuda": str(i), "device": str(i),
                      "lock": gpu_lock.lock_path(i)} for i in (0, 1)]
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

    @needs_host("harness/src/style_lab/lab_paths.py")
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

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_a_slot_held_by_someone_else_is_skipped(self):
        self.pool[0]["lock"].parent.mkdir(parents=True)
        holder = open(self.pool[0]["lock"], "a+")  # noqa: SIM115 — held across the test
        self.addCleanup(holder.close)
        fcntl.flock(holder, fcntl.LOCK_EX)
        self.sleep = "0.05"
        done = [self.launcher.wait(self._submit(n)["id"]) for n in ("h1", "h2")]
        self.assertEqual([d["slot"]["index"] for d in done], [1, 1])
        fcntl.flock(holder, fcntl.LOCK_UN)

    @needs_host("harness/src/style_lab/lab_paths.py")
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

    @needs_host("harness/src/style_lab/lab_paths.py")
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

    @needs_host("harness/src/style_lab/lab_paths.py")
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

    @needs_host("harness/src/style_lab/lab_paths.py")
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

    @needs_host("harness/src/style_lab/lab_paths.py")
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

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_explicit_launchers_never_touch_a_real_comfyui(self):
        self.assertIsNone(rr.RunLauncher(command=lambda job: ["true"], slots=lambda: list(self.pool))._interrupt)
        self.assertIs(rr.RunLauncher()._interrupt, rr.comfy_interrupt)

    @needs_host("harness/src/style_lab/lab_paths.py")
    def test_default_pool_comes_from_lab_paths(self):
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://127.0.0.1:9=0,http://127.0.0.1:10=1"}):
            slots = rr.pool_slots()
        self.assertEqual([(s["index"], s["url"], s["cuda"], s["lock"].name) for s in slots],
                         [(0, "http://127.0.0.1:9", "0", "gpu-0.lock"), (1, "http://127.0.0.1:10", "1", "gpu-1.lock")])
        self.assertEqual(slots[0]["lock"], gpu_lock.lock_path(0))


if __name__ == "__main__":
    unittest.main()
