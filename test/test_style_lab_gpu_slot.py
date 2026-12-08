"""Tests for the style lab's GPU slot helper (``harness/src/style_lab/gpu_slot.py``).

No GPU, no ComfyUI and no nvidia-smi: the card's use and the bus are injected.
"""

from __future__ import annotations

import fcntl
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))

from harness.src.style_lab import gpu_slot as gs  # noqa: E402
from harness.src.style_lab import lab_paths  # noqa: E402

POOL = "http://a:1=0,http://b:2=1"
QUIET = {"announce": lambda m: None, "poll": 0.02}


class GpuSlotTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.bus = Path(self._tmp.name) / "bus" / "AGENT_BUS.md"
        self.bus.parent.mkdir()
        env = {"ROGUE_PLAY_RESEARCH_RUNS": self._tmp.name, "ROGUE_PLAY_GPU_POOL": POOL,
               "ROGUE_PLAY_HOT": self._tmp.name + "/hot",
               "ROGUE_PLAY_AGENT_BUS": str(self.bus), "AGENT": "tester"}
        p = patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        for name in ("ROGUE_PLAY_GPU_LOCK_HELD", "ROGUE_PLAY_GPU_LOCK_DEVICES", "ROGUE_PLAY_GPU_SLOT",
                     "CUDA_VISIBLE_DEVICES"):
            os.environ.pop(name, None)
        u = patch.object(gs, "gpu_use", lambda cuda: 0.0)
        u.start()
        self.addCleanup(u.stop)

    def locked(self, index: int) -> bool:
        lock = gs.slot_by_index(index)["lock"]
        if not lock.exists():
            return False
        with open(lock, "a+") as fh:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(fh, fcntl.LOCK_UN)
            return False

    def test_holds_the_named_slot_and_writes_then_removes_the_holder_file(self):
        with gs.gpu_slot(1, purpose="render x", **QUIET) as slot:
            self.assertEqual((slot["index"], slot["url"]), (1, "http://b:2"))
            self.assertTrue(self.locked(1))
            self.assertFalse(self.locked(0))
            info = json.loads(gs.holder_file(slot).read_text())
            self.assertEqual((info["slot"], info["holder"], info["pid"], info["purpose"]),
                             (1, "tester", os.getpid(), "render x"))
            self.assertRegex(info["started"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d$")
        self.assertFalse(self.locked(1))
        self.assertFalse(gs.holder_file(slot).exists())

    def test_released_when_the_body_raises(self):
        with self.assertRaises(RuntimeError), gs.gpu_slot(0, **QUIET) as slot:
            raise RuntimeError("render failed")
        self.assertFalse(self.locked(0))
        self.assertFalse(gs.holder_file(slot).exists())

    def test_without_an_index_it_takes_the_first_free_slot(self):
        got: list[int] = []

        def other():  # a second job: slot 0 is taken, so it gets slot 1
            with gs.gpu_slot(**QUIET) as b:
                got.append(b["index"])

        with gs.gpu_slot(**QUIET) as a:
            t = threading.Thread(target=other)
            t.start()
            t.join(5)
        self.assertEqual((a["index"], got), (0, [1]))

    def test_the_environment_names_the_default_slot(self):
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_SLOT": "1"}), gs.gpu_slot(**QUIET) as slot:
            self.assertEqual(slot["index"], 1)
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_SLOT": "one"}), self.assertRaises(ValueError), gs.gpu_slot(**QUIET):
            pass
        with self.assertRaises(ValueError), gs.gpu_slot(7, **QUIET):
            pass

    def test_a_second_holder_waits_and_is_told_who_holds_the_slot(self):
        said: list[str] = []
        order: list[str] = []

        def second():
            with gs.gpu_slot(0, purpose="score", announce=said.append, poll=0.02):
                order.append("second")

        with gs.gpu_slot(0, purpose="render y", **QUIET):
            t = threading.Thread(target=second)  # another thread holds nothing, so it must wait
            t.start()
            time.sleep(0.2)
            order.append("first done")
        t.join(5)
        self.assertEqual(order, ["first done", "second"])
        self.assertEqual(said, [f"waiting for GPU 0 (held by tester, pid {os.getpid()}: render y)..."])

    def test_nested_use_of_a_held_slot_does_not_deadlock(self):
        with gs.gpu_slot(1, purpose="outer", **QUIET) as outer:
            with gs.gpu_slot(1, purpose="inner", **QUIET) as inner:
                self.assertEqual(inner["index"], 1)
                self.assertEqual(json.loads(gs.holder_file(outer).read_text())["purpose"], "outer")
            self.assertTrue(self.locked(1))  # the inner block did not release the outer hold
        self.assertFalse(self.locked(1))

    def test_nested_use_without_an_index_reuses_the_held_slot(self):
        # It used to take a second slot, and to wait on itself in a one-slot pool.
        with gs.gpu_slot(1, **QUIET), gs.gpu_slot(**QUIET) as inner:
            self.assertEqual(inner["index"], 1)
            self.assertFalse(self.locked(0))
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "http://a:1=0"}), \
                gs.gpu_slot(**QUIET) as outer, gs.gpu_slot(**QUIET) as inner:
            self.assertEqual((outer["index"], inner["index"]), (0, 0))
        self.assertFalse(self.locked(0))

    def test_a_caller_that_already_holds_the_lock_is_not_locked_again(self):
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_LOCK_HELD": "1"}), gs.gpu_slot(**QUIET) as slot:
            self.assertEqual(slot["index"], 0)
            self.assertFalse(self.locked(0))
            self.assertFalse(gs.holder_file(slot).exists())

    def test_a_caller_that_holds_another_slot_names_it(self):
        # The launcher runs one job per slot: it holds device 1 and names slot 1.
        claim = {"ROGUE_PLAY_GPU_LOCK_HELD": "1", "ROGUE_PLAY_GPU_LOCK_DEVICES": "1", "ROGUE_PLAY_GPU_SLOT": "1"}
        with patch.dict(os.environ, claim), gs.gpu_slot(**QUIET) as slot:
            self.assertEqual(slot["index"], 1)
            self.assertFalse(self.locked(1))

    def test_a_claim_on_one_card_does_not_skip_the_lock_of_another(self):
        claim = {"ROGUE_PLAY_GPU_LOCK_HELD": "1", "ROGUE_PLAY_GPU_LOCK_DEVICES": "0"}
        with patch.dict(os.environ, claim), gs.gpu_slot(1, **QUIET):
            self.assertTrue(self.locked(1))

    def test_a_card_argument_locks_that_device_and_a_server_url_locks_its_own(self):
        with gs.gpu_slot(0, card="1", **QUIET) as slot:
            self.assertEqual(slot["index"], 0)
            self.assertEqual((self.locked(0), self.locked(1)), (False, True))
        with gs.server_hold("http://b:2/", **QUIET) as slot:
            self.assertEqual(slot["device"], "1")
            self.assertTrue(self.locked(1))
        with patch.object(lab_paths, "_main_runs", lambda: Path(self._tmp.name) / "no-pool"):
            self.assertEqual(lab_paths.server_slot("http://localhost:5999")["device"], "0")
            self.assertEqual(lab_paths.server_slot("http://10.0.0.7:8188")["device"], "remote-10_0_0_7_8188")

    def test_a_checkout_without_the_url_asks_the_main_checkouts_pool(self):
        runs = Path(self._tmp.name) / "main-runs"
        (runs / "_claude_lab").mkdir(parents=True)
        (runs / "_claude_lab" / "gpu_pool.txt").write_text("http://127.0.0.1:8189=1\n")
        with patch.dict(os.environ, {"ROGUE_PLAY_GPU_POOL": "", "COMFYUI_URL": "http://localhost:8189"}), \
                patch.object(lab_paths, "_main_runs", lambda: runs):
            self.assertEqual(lab_paths.server_slot("http://localhost:8189")["device"], "1")
            (slot,) = lab_paths.gpu_slots()
            self.assertEqual((slot["index"], slot["device"]), (0, "1"))

    def test_a_holder_file_left_by_a_dead_process_is_ignored(self):
        slot = gs.slot_by_index(0)
        slot["lock"].parent.mkdir(parents=True, exist_ok=True)
        dead = 2 ** 22 + 12345  # above the default pid range
        gs.holder_file(slot).write_text(json.dumps({"slot": 0, "holder": "gone", "pid": dead, "purpose": "render"}))
        self.assertIsNone(gs.read_holder(slot))
        said: list[str] = []
        with open(slot["lock"], "a+") as fh:  # a bare flock holds it now
            fcntl.flock(fh, fcntl.LOCK_EX)
            self.assertIsNone(gs.status()[0]["holder"])
            t = threading.Thread(target=lambda: gs.gpu_slot(0, announce=said.append, poll=0.02).__enter__())
            t.start()
            time.sleep(0.2)
            fcntl.flock(fh, fcntl.LOCK_UN)
        t.join(5)
        self.assertEqual(len(said), 1)
        self.assertIn("no holder record", said[0])
        self.assertNotIn("gone", said[0])

    def test_closing_the_context_from_another_thread_still_frees_the_slot_for_real(self):
        cm = gs.gpu_slot(0, **QUIET)
        cm.__enter__()
        t = threading.Thread(target=lambda: cm.__exit__(None, None, None))
        t.start()
        t.join(5)
        self.assertFalse(self.locked(0))
        with gs.gpu_slot(0, **QUIET):  # must take the lock again, not count as nested
            self.assertTrue(self.locked(0))

    def test_device_slot_follows_the_visible_card(self):
        self.assertEqual(gs.device_slot(), 0)
        self.assertEqual(gs.device_slot("cuda:1"), 1)
        self.assertEqual(gs.device_slot("cuda"), 0)
        with patch.dict(os.environ, {"CUDA_VISIBLE_DEVICES": "1"}):
            self.assertEqual(gs.device_slot(), 1)
        with patch.dict(os.environ, {"CUDA_VISIBLE_DEVICES": "1", "ROGUE_PLAY_GPU_SLOT": "0"}):
            self.assertEqual(gs.device_slot(), 0)

    def test_status_names_the_holder(self):
        self.assertEqual([r["lock"] for r in gs.status()], ["free", "free"])
        with gs.gpu_slot(1, purpose="embed", **QUIET):
            rows = gs.status()
        self.assertEqual([r["lock"] for r in rows], ["free", "held"])
        self.assertEqual((rows[1]["holder"]["holder"], rows[1]["holder"]["purpose"]), ("tester", "embed"))

    def test_a_bare_flock_shows_as_held_by_an_unknown_holder(self):
        slot = gs.slot_by_index(0)
        slot["lock"].parent.mkdir(parents=True, exist_ok=True)
        with open(slot["lock"], "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            row = gs.status()[0]
            fcntl.flock(fh, fcntl.LOCK_UN)
        self.assertEqual((row["lock"], row["holder"]), ("held", None))


class WatchdogTests(unittest.TestCase):
    def dog(self, use, warn_after=0.0):
        posts: list = []
        said: list = []
        info = {"slot": 1, "url": "http://b:2", "cuda": "1", "holder": "tester", "pid": 42,
                "started": "2026-11-30T22:10:03", "purpose": "score_extra whole script", "command": "score_extra.py"}
        d = gs._Watchdog(info, warn_after, 10.0, 0.01, use=use,
                         post=lambda title, lines: posts.append((title, lines)),
                         announce=lambda m, **_: said.append(m))
        return d, posts, said

    def test_warns_once_about_a_long_idle_hold(self):
        d, posts, said = self.dog(lambda cuda: 2.0)
        self.assertTrue(d.check())
        self.assertFalse(d.check())  # once per hold
        self.assertEqual(len(posts), 1)
        title, lines = posts[0]
        self.assertIn("WARNING: GPU slot 1 held", title)
        self.assertIn("2% GPU use", title)
        self.assertIn("Holder `tester`, pid 42", lines[0])
        self.assertIn("score_extra whole script", lines[0])
        self.assertEqual(len(said), 1)

    def test_a_busy_card_or_a_short_hold_is_not_a_warning(self):
        d, posts, _ = self.dog(lambda cuda: 85.0)
        self.assertFalse(d.check())
        d, posts2, _ = self.dog(lambda cuda: 0.0, warn_after=3600.0)
        self.assertFalse(d.check())
        self.assertEqual(posts + posts2, [])

    def test_no_reading_means_no_warning(self):
        d, posts, _ = self.dog(lambda cuda: None)
        self.assertFalse(d.check())
        self.assertEqual(posts, [])

    def test_the_mean_over_the_hold_decides_not_the_last_sample(self):
        values = iter([90.0, 90.0, 0.0])
        d, posts, _ = self.dog(lambda cuda: next(values))
        self.assertEqual([d.check(), d.check(), d.check()], [False, False, False])  # mean 60%
        self.assertEqual(posts, [])

    def test_the_warning_reaches_the_bus_and_the_job_keeps_the_slot(self):
        with tempfile.TemporaryDirectory() as tmp:
            bus = Path(tmp) / "AGENT_BUS.md"
            bus.write_text("# bus\n")
            env = {"ROGUE_PLAY_RESEARCH_RUNS": tmp, "ROGUE_PLAY_GPU_POOL": POOL, "ROGUE_PLAY_AGENT_BUS": str(bus),
                   "ROGUE_PLAY_HOT": tmp + "/hot"}
            with patch.dict(os.environ, env), patch.object(gs, "gpu_use", lambda cuda: 1.0):
                os.environ.pop("ROGUE_PLAY_GPU_LOCK_HELD", None)
                os.environ.pop("ROGUE_PLAY_GPU_SLOT", None)
                with gs.gpu_slot(1, purpose="cpu scoring under the lock", holder="x9", warn_after=0.0,
                                 sample_s=0.01, announce=lambda m: None) as slot:
                    deadline = time.time() + 5
                    while "WARNING" not in bus.read_text() and time.time() < deadline:
                        time.sleep(0.02)
                    # Still held: the watchdog only reports.
                    with open(slot["lock"], "a+") as fh, self.assertRaises(BlockingIOError):
                        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            text = bus.read_text()
        self.assertTrue(text.startswith("# bus\n"))
        self.assertEqual(text.count("WARNING: GPU slot 1 held"), 1)
        self.assertIn("Holder `x9`", text)
        self.assertIn("cpu scoring under the lock", text)

    def test_post_bus_never_creates_a_missing_bus_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nowhere" / "AGENT_BUS.md"
            self.assertFalse(gs.post_bus("t", ["x"], missing))
            self.assertFalse(missing.parent.exists())


class LabPathsUnchangedTests(unittest.TestCase):
    def test_gpu_slot_uses_the_same_lock_files_as_lab_paths(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
                os.environ, {"ROGUE_PLAY_RESEARCH_RUNS": tmp, "ROGUE_PLAY_GPU_POOL": POOL}):
            self.assertEqual([gs.slot_by_index(i)["lock"] for i in (0, 1)], [s["lock"] for s in lab_paths.gpu_slots()])


if __name__ == "__main__":
    unittest.main()
