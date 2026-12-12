"""CPU-only tests for ``common.gpu_lock``: a temporary hot folder, real processes, no GPU."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
from pathlib import Path
from unittest import mock

from common import gpu_lock

REPO = Path(__file__).resolve().parents[2]
TIMEOUT_S = 60
_SCRUB = ("AGENT", "ROGUE_PLAY_AGENT", "CUDA_VISIBLE_DEVICES", "ROGUE_PLAY_GPU_SLOT",
          gpu_lock.HELD_ENV, gpu_lock.DEVICES_ENV, gpu_lock.FD_ENV)

# Holds the devices of argv[1] until a line arrives on stdin.
HOLDER = """
    import sys
    from common import gpu_lock
    say = lambda text: print(text, flush=True)
    with gpu_lock.acquire(sys.argv[1].split(","), purpose="holder",
                          announce=lambda message: say("waiting")):
        say("held")
        sys.stdin.readline()
    say("released")
"""


class LockCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        env = {k: v for k, v in os.environ.items() if k not in _SCRUB}
        # `unittest discover` does not load common/test/conftest.py. Copy the same
        # opt-out into this environment so acquire() and its children stay off the
        # machine bus unless the test named its own log.
        if gpu_lock.BUS_LOG_ENV not in env:
            env[gpu_lock.BUS_CLAIMS_ENV] = "0"
        env.update({"ROGUE_PLAY_DATA": str(self.tmp / "data"),
                    "ROGUE_PLAY_HOT": str(self.tmp / "hot"), "PYTHONPATH": str(REPO)})
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def spawn(self, code: str, *args: str, **kwargs) -> subprocess.Popen:
        proc = subprocess.Popen([sys.executable, "-c", textwrap.dedent(code), *args],
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                cwd=self.tmp, **kwargs)
        timer = threading.Timer(TIMEOUT_S, proc.kill)  # a deadlock fails, never hangs
        timer.start()

        def stop() -> None:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
            proc.communicate()

        self.addCleanup(stop)
        return proc

    def line(self, proc: subprocess.Popen) -> str:
        assert proc.stdout is not None
        return proc.stdout.readline().strip()

    def say(self, proc: subprocess.Popen) -> None:
        assert proc.stdin is not None
        proc.stdin.write("go\n")
        proc.stdin.flush()

    def in_thread(self, fn):
        out: list = []

        def run() -> None:
            try:
                out.append(("ok", fn()))
            except Exception as exc:  # noqa: BLE001 — handed to the test
                out.append(("raised", exc))

        thread = threading.Thread(target=run)
        thread.start()
        thread.join(TIMEOUT_S)
        self.assertFalse(thread.is_alive(), "thread is still waiting")
        return out[0]


class NameTests(LockCase):
    def test_file_is_named_by_device_in_the_hot_folder(self):
        self.assertEqual(gpu_lock.lock_path(1), (self.tmp / "hot" / "gpu" / "gpu-1.lock").resolve())
        self.assertEqual(gpu_lock.lock_path("01"), gpu_lock.lock_path(1))
        self.assertEqual(gpu_lock.lock_path("remote-box_2").name, "gpu-remote-box_2.lock")
        self.assertEqual(gpu_lock.holder_path(0).name, "gpu-0.lock.holder.json")

    def test_a_list_position_or_junk_is_not_a_device(self):
        for bad in ("", "-1", "0,1", "cuda:0", "None", "../x", -1):
            with self.assertRaises(ValueError, msg=repr(bad)):
                gpu_lock.device_key(bad)
        for bad in (None, True, 1.0):
            with self.assertRaises(TypeError, msg=repr(bad)):
                gpu_lock.device_key(bad)
        with self.assertRaises(ValueError):
            gpu_lock.acquire([])


class HoldTests(LockCase):
    def test_taking_a_lock_runs_no_process(self):
        """The agent-bus bridge looks for the main checkout without git: a test that stands in
        for subprocess.run must not see a call from it."""
        with mock.patch("subprocess.run", side_effect=AssertionError("a process was started")), \
                gpu_lock.acquire(0, purpose="no git"):
            pass

    def test_the_bus_log_of_a_linked_worktree_is_the_main_checkouts(self):
        root = self.tmp / "wt"
        root.mkdir()
        (root / ".git").write_text(f"gitdir: {self.tmp}/main/.git/worktrees/wt\n")
        with mock.patch.object(gpu_lock.paths, "repo_root", return_value=root):
            self.assertEqual(gpu_lock._default_bus_log(), self.tmp / "main/.agent/bus/events.jsonl")

    def test_holder_record_while_held_and_lock_file_never_removed(self):
        self.assertFalse(gpu_lock.is_held(0))
        self.assertFalse(gpu_lock.lock_dir().exists(), "a probe creates nothing")
        os.environ["AGENT"] = "tester"
        with gpu_lock.acquire(0, purpose="p", info={"slot": 3, "url": "http://x"}) as held:
            self.assertEqual(held.devices, ("0",))
            self.assertTrue(gpu_lock.is_held(0))
            record = json.loads(gpu_lock.holder_path(0).read_text(encoding="utf-8"))
            self.assertEqual(set(record), {"slot", "url", "cuda", "holder", "pid", "started",
                                           "purpose", "command"})
            self.assertEqual((record["slot"], record["cuda"], record["holder"], record["pid"]),
                             (3, "0", "tester", os.getpid()))
            self.assertEqual(gpu_lock.read_holder(0), record)
            inode = gpu_lock.lock_path(0).stat().st_ino
        self.assertFalse(gpu_lock.is_held(0))
        self.assertFalse(gpu_lock.holder_path(0).exists())
        self.assertEqual(gpu_lock.lock_path(0).stat().st_ino, inode)

    def test_info_callable_and_extra_fields(self):
        with gpu_lock.acquire([0, 1], info=lambda key: {"run_id": f"r{key}", "pid": 1}):
            for key in ("0", "1"):
                record = gpu_lock.read_holder(key)
                self.assertEqual((record["run_id"], record["pid"]), (f"r{key}", os.getpid()))

    def test_a_dead_holder_record_is_ignored_and_the_file_content_is_not_touched(self):
        gpu_lock.lock_dir().mkdir(parents=True)
        gpu_lock.lock_path(0).write_text("not json", encoding="utf-8")
        done = subprocess.Popen([sys.executable, "-c", "pass"])
        done.wait()
        gpu_lock.holder_path(0).write_text(json.dumps({"pid": done.pid}), encoding="utf-8")
        self.assertIsNone(gpu_lock.read_holder(0))
        with gpu_lock.acquire(0, wait=False):
            pass
        self.assertEqual(gpu_lock.lock_path(0).read_text(encoding="utf-8"), "not json")

    def test_reentrant_in_one_thread_only(self):
        def try_it():
            gpu_lock.acquire(0, wait=False).release()

        outer = gpu_lock.acquire(0, purpose="outer")
        inner = gpu_lock.acquire(0, purpose="inner")
        self.assertEqual(self.in_thread(try_it)[0], "raised")
        outer.release()  # not in nesting order: the inner hold keeps the lock
        outer.release()  # and releasing twice does nothing
        self.assertTrue(gpu_lock.is_held(0))
        self.assertEqual(gpu_lock.read_holder(0)["purpose"], "outer")
        inner.release()
        self.assertFalse(gpu_lock.is_held(0))
        self.assertEqual(self.in_thread(try_it)[0], "ok")

    def test_several_devices_are_taken_in_device_order(self):
        order: list[str] = []
        with gpu_lock.acquire([10, "2", 2], info=lambda key: order.append(key) or {}) as held:
            self.assertEqual(held.devices, ("2", "10"))
            self.assertEqual(order, ["2", "10"])
            self.assertEqual(len(held.filenos()), 2)
        self.assertFalse(gpu_lock.is_held(2) or gpu_lock.is_held(10))

    def test_all_or_none(self):
        other = self.spawn(HOLDER, "1")
        self.assertEqual(self.line(other), "held")
        with self.assertRaises(gpu_lock.LockHeld):
            gpu_lock.acquire([0, 1], wait=False)
        self.assertFalse(gpu_lock.is_held(0))
        self.assertFalse(gpu_lock.holder_path(0).exists())
        self.assertTrue(gpu_lock.is_held(1))

    def test_a_failing_info_callable_leaves_nothing_locked(self):
        def info(key):
            if key == "1":
                raise KeyError(key)
            return {}

        with self.assertRaises(KeyError):
            gpu_lock.acquire([0, 1], info=info)
        self.assertFalse(gpu_lock.is_held(0) or gpu_lock.is_held(1))

    def test_waiting_below_a_held_device_is_refused(self):
        with gpu_lock.acquire(1):
            with self.assertRaises(gpu_lock.LockOrderError):
                gpu_lock.acquire(0)
            gpu_lock.acquire(0, wait=False).release()  # trying cannot deadlock
            gpu_lock.acquire(2).release()  # upwards is in order
            gpu_lock.acquire([1]).release()
        with gpu_lock.acquire([0, 1]), gpu_lock.acquire(0), gpu_lock.acquire([1, 2]):
            pass
        self.assertFalse(any(gpu_lock.is_held(d) for d in (0, 1, 2)))

    def test_cancel_stops_the_wait_and_returns_what_was_taken(self):
        other = self.spawn(HOLDER, "1")
        self.assertEqual(self.line(other), "held")
        answers = iter([False, False, False, True])
        said: list[str] = []
        with self.assertRaises(gpu_lock.LockCancelled):
            gpu_lock.acquire([0, 1], cancelled=lambda: next(answers), poll=0.01,
                             announce=said.append)
        self.assertFalse(gpu_lock.is_held(0))
        self.assertEqual(len(said), 1)
        self.assertIn("held by unknown", said[0])


class FirstFreeTests(LockCase):
    def test_takes_the_first_free_one_in_the_order_given(self):
        other = self.spawn(HOLDER, "1")
        self.assertEqual(self.line(other), "held")
        with gpu_lock.acquire_first([1, 0]) as held:
            self.assertEqual(held.devices, ("0",))
            # "any device" inside a hold means the one already held
            with gpu_lock.acquire_first([1, 0]) as again:
                self.assertEqual(again.devices, ("0",))
        with self.assertRaises(gpu_lock.LockHeld):
            gpu_lock.acquire_first([1], wait=False)

    def test_waits_until_one_is_free(self):
        first, second = self.spawn(HOLDER, "0"), self.spawn(HOLDER, "1")
        self.assertEqual((self.line(first), self.line(second)), ("held", "held"))
        with self.assertRaises(gpu_lock.LockHeld):
            gpu_lock.acquire_first([0, 1], wait=False)

        def release_second(message: str) -> None:
            self.say(second)

        with gpu_lock.acquire_first([0, 1], poll=0.01, announce=release_second) as held:
            self.assertEqual(held.devices, ("1",))


class ProcessTests(LockCase):
    def test_a_second_process_waits_until_the_first_releases(self):
        first = self.spawn(HOLDER, "0")
        self.assertEqual(self.line(first), "held")
        second = self.spawn(HOLDER, "0")
        self.assertEqual(self.line(second), "waiting")
        self.assertEqual(gpu_lock.read_holder(0)["pid"], first.pid)
        self.say(first)
        self.assertEqual(self.line(second), "held")
        self.assertEqual(gpu_lock.read_holder(0)["pid"], second.pid)
        self.say(second)
        self.assertEqual(self.line(second), "released")

    def test_a_killed_holder_frees_the_lock(self):
        first = self.spawn(HOLDER, "0")
        self.assertEqual(self.line(first), "held")
        first.kill()
        first.wait()
        gpu_lock.acquire(0, wait=False).release()

    def test_two_holders_of_both_devices_never_deadlock(self):
        loop = """
            import sys
            from common import gpu_lock
            for _ in range(200):
                with gpu_lock.acquire(sys.argv[1].split(","), announce=lambda m: None):
                    pass
            print("done", flush=True)
        """
        procs = [self.spawn(loop, "0,1"), self.spawn(loop, "1,0")]
        self.assertEqual([self.line(p) for p in procs], ["done", "done"])


class ChildTests(LockCase):
    # Reports, for each device of argv[1], whether the child locked it itself.
    CHILD = """
        import json, os, sys
        from common import gpu_lock
        out = {"cuda": os.environ.get("CUDA_VISIBLE_DEVICES")}
        for device in sys.argv[1].split(","):
            try:
                with gpu_lock.acquire(device, wait=False):
                    record = gpu_lock.read_holder(device)
                    out[device] = "own" if record and record["pid"] == os.getpid() else "parent"
            except gpu_lock.LockHeld:
                out[device] = "busy"
        print(json.dumps(out), flush=True)
    """

    def run_child(self, devices: str, env: dict) -> dict:
        proc = self.spawn(self.CHILD, devices, env=env)
        return json.loads(self.line(proc))

    def test_child_skips_the_parents_device_and_locks_any_other(self):
        with gpu_lock.acquire(0) as held:
            env = held.child_env()
            self.assertEqual((env[gpu_lock.HELD_ENV], env[gpu_lock.DEVICES_ENV]), ("1", "0"))
            self.assertEqual(self.run_child("0,1", env), {"cuda": "0", "0": "parent", "1": "own"})
            self.assertTrue(gpu_lock.is_held(0))

    def test_child_of_a_two_device_hold(self):
        with gpu_lock.acquire([1, 0]) as held:
            env = held.child_env()
            self.assertEqual(env["CUDA_VISIBLE_DEVICES"], "0,1")
            self.assertEqual(self.run_child("0,1", env),
                             {"cuda": "0,1", "0": "parent", "1": "parent"})

    def test_a_remote_hold_hides_the_local_cards(self):
        os.environ["CUDA_VISIBLE_DEVICES"] = "0"
        with gpu_lock.acquire("remote-box") as held:
            env = held.child_env()
            self.assertNotIn("CUDA_VISIBLE_DEVICES", env)
            self.assertEqual(self.run_child("remote-box,0", env),
                             {"cuda": None, "remote-box": "parent", "0": "own"})

    def test_which_devices_a_held_flag_covers(self):
        covered = gpu_lock.inherited_devices
        self.assertEqual(covered({}), frozenset())
        self.assertEqual(covered({"CUDA_VISIBLE_DEVICES": "1"}), frozenset())
        self.assertEqual(covered({gpu_lock.HELD_ENV: "1"}), {"0"})
        self.assertEqual(covered({gpu_lock.HELD_ENV: "1", "CUDA_VISIBLE_DEVICES": "1"}), {"1"})
        self.assertEqual(covered({gpu_lock.HELD_ENV: "1", "CUDA_VISIBLE_DEVICES": ""}), frozenset())
        self.assertEqual(covered({gpu_lock.HELD_ENV: "1", "CUDA_VISIBLE_DEVICES": "1",
                                  gpu_lock.DEVICES_ENV: "0"}), {"0"})

    def test_a_released_hold_gives_no_child_env(self):
        held = gpu_lock.acquire(0)
        held.release()
        with self.assertRaises(RuntimeError):
            held.child_env()
        self.assertEqual(held.filenos(), ())

    def test_child_releases_the_parents_lock_early(self):
        child = """
            import os, sys
            from common import gpu_lock
            wrong = gpu_lock.release_inherited(1)
            right = gpu_lock.release_inherited(0)
            say = lambda *a: print(*a, flush=True)
            say(wrong, right, gpu_lock.HELD_ENV in os.environ)
            sys.stdin.readline()
        """
        gpu_lock.lock_dir().mkdir(parents=True)
        gpu_lock.lock_path(1).touch()
        self.assertFalse(gpu_lock.release_inherited(0), "nothing was inherited")
        held = gpu_lock.acquire(0, purpose="parent")
        proc = self.spawn(child, env=held.child_env(child_may_release=True),
                          pass_fds=held.filenos())
        self.assertEqual(self.line(proc), "False True False")
        self.assertFalse(gpu_lock.is_held(0))
        # Someone else takes it; the parent's late release leaves their record alone.
        other = self.spawn(HOLDER, "0")
        self.assertEqual(self.line(other), "held")
        held.release()
        self.assertTrue(gpu_lock.is_held(0))
        self.assertEqual(gpu_lock.read_holder(0)["pid"], other.pid)

    # Gives device 0 back when told to, then stays until told again.
    BORROWER = """
        import sys
        from common import gpu_lock
        sys.stdin.readline()
        print(gpu_lock.release_inherited(0), flush=True)
        sys.stdin.readline()
    """

    def assert_not_counted_on(self, held: gpu_lock.Hold) -> None:
        for options in ({"wait": False}, {"cancelled": lambda: True}):
            with self.assertRaises(gpu_lock.LockHeld, msg=repr(options)):
                gpu_lock.acquire(0, **options)
        with self.assertRaises(gpu_lock.LockHeld):
            gpu_lock.acquire([1, 0], wait=False)
        self.assertFalse(gpu_lock.is_held(1), "all or none")
        with self.assertRaises(gpu_lock.LockHeld):
            gpu_lock.acquire_first([0], wait=False)
        with gpu_lock.acquire_first([0, 1], wait=False) as other:
            self.assertEqual(other.devices, ("1",))
        for may_release in (False, True):
            with self.assertRaises(RuntimeError, msg=may_release):
                held.child_env(child_may_release=may_release)

    def test_a_lent_lock_is_not_counted_on_before_or_after_the_child_gives_it_back(self):
        held = gpu_lock.acquire(0, purpose="parent")
        env = held.child_env(child_may_release=True)
        proc = self.spawn(self.BORROWER, env=env, pass_fds=held.filenos())
        self.assertTrue(gpu_lock.is_held(0))
        self.assert_not_counted_on(held)  # the child could give it back at any moment
        self.say(proc)
        self.assertEqual(self.line(proc), "True")
        self.assert_not_counted_on(held)
        self.assertFalse(gpu_lock.is_held(0), "asking did not take it back")
        other = self.spawn(HOLDER, "0")
        self.assertEqual(self.line(other), "held")
        self.assert_not_counted_on(held)
        self.say(other)
        self.assertEqual(self.line(other), "released")
        held.release()
        with gpu_lock.acquire(0, wait=False) as again:  # a lock of its own again
            self.assertEqual(self.line(self.spawn(HOLDER, "0")), "waiting")
            self.assertEqual(gpu_lock.read_holder(0)["pid"], os.getpid())
            self.assertEqual(again.child_env()[gpu_lock.HELD_ENV], "1")

    def test_every_candidate_lent_does_not_wait(self):
        with gpu_lock.acquire(0) as first, gpu_lock.acquire(1) as second:
            first.child_env(child_may_release=True)
            second.child_env(child_may_release=True)
            with self.assertRaises(gpu_lock.LockHeld):
                gpu_lock.acquire_first([0, 1], cancelled=lambda: True)

    def test_only_a_lock_nothing_else_rests_on_can_be_lent(self):
        with gpu_lock.acquire(0) as outer:
            with gpu_lock.acquire(0) as inner:
                for held in (inner, outer):
                    with self.assertRaises(ValueError):
                        held.child_env(child_may_release=True)
                # a refusal lends nothing
                gpu_lock.acquire(0, wait=False).release()
            outer.child_env(child_may_release=True)  # the only hold left
        with gpu_lock.acquire(0) as held:
            held.child_env()  # that child may still be running
            with self.assertRaises(ValueError):
                held.child_env(child_may_release=True)
            held.child_env()
        with gpu_lock.acquire([0, 1]) as both, self.assertRaises(ValueError):
            both.child_env(child_may_release=True)

    def test_a_child_cannot_give_the_lock_back_while_it_is_still_using_it(self):
        child = """
            import threading
            from common import gpu_lock
            with gpu_lock.acquire(0):
                inside = gpu_lock.release_inherited(0)
            started, done = threading.Event(), threading.Event()
            def work():
                with gpu_lock.acquire(0):
                    started.set()
                    done.wait()
            worker = threading.Thread(target=work)
            worker.start()
            started.wait()
            beside = gpu_lock.release_inherited(0)
            print(inside, beside, gpu_lock.is_held(0), flush=True)
            done.set()
            worker.join()
            try:  # a failed acquire must not keep counting on the parent's lock
                gpu_lock.acquire([0, 1], wait=False)
            except gpu_lock.LockHeld:
                pass
            print(gpu_lock.release_inherited(0), gpu_lock.is_held(0), flush=True)
        """
        other = self.spawn(HOLDER, "1")
        self.assertEqual(self.line(other), "held")
        with gpu_lock.acquire(0) as held:
            env = held.child_env(child_may_release=True)
            proc = self.spawn(child, env=env, pass_fds=held.filenos())
            self.assertEqual(self.line(proc), "False False True")
            self.assertEqual(self.line(proc), "True False")

    def test_an_inherited_descriptor_keeps_the_lock_after_the_parent_is_gone(self):
        parent = """
            import subprocess, sys
            from common import gpu_lock
            held = gpu_lock.acquire(0)
            subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.readline()"],
                             pass_fds=held.filenos(), env=held.child_env())
            print("started", flush=True)
            import os
            os._exit(0)
        """
        proc = self.spawn(parent)  # the grandchild shares this stdin
        self.assertEqual(self.line(proc), "started")
        proc.wait()
        self.assertTrue(gpu_lock.is_held(0))
        self.say(proc)
        self.assertEqual(proc.stdout.read(), "")  # closed once the grandchild ends
        gpu_lock.acquire(0).release()


class CardTests(LockCase):
    def setUp(self) -> None:
        super().setUp()
        self.cards = {"0": "GPU-aaaa-1", "1": "GPU-bbbb-2"}
        patcher = mock.patch.object(gpu_lock, "_cards", lambda: dict(self.cards))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_visible_devices_reads_numbers_and_uuids_as_cuda_does(self):
        for raw, want in ((None, ("0", "1")), ("1", ("1",)), ("1,0", ("1", "0")), ("GPU-bbbb", ("1",)),
                          ("", ()), ("-1", ()), ("1,-1,0", ("1",))):
            env = {} if raw is None else {"CUDA_VISIBLE_DEVICES": raw}
            self.assertEqual(gpu_lock.visible_devices(env), want, raw)
        self.cards = {}
        self.assertEqual(gpu_lock.visible_devices({}), ("0",))

    def test_a_card_nobody_can_name_is_an_error_not_an_unlocked_run(self):
        for name in ("GPU-cccc", "GPU-", "MIG-1"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                gpu_lock.device_numbers([name])

    def test_torch_card_follows_the_visible_order(self):
        self.assertEqual(gpu_lock.torch_card("cuda", {}), "0")
        self.assertEqual(gpu_lock.torch_card("cuda:1", {}), "1")
        self.assertEqual(gpu_lock.torch_card("cuda", {"CUDA_VISIBLE_DEVICES": "1"}), "1")
        self.assertEqual(gpu_lock.torch_card("cuda:1", {"CUDA_VISIBLE_DEVICES": "1,0"}), "0")
        for device, raw in (("cpu", "0"), ("cuda:2", "0,1"), ("cuda", "")):
            self.assertIsNone(gpu_lock.torch_card(device, {"CUDA_VISIBLE_DEVICES": raw}), (device, raw))

    def test_torch_device_is_torch_card_the_other_way(self):
        self.assertEqual(gpu_lock.torch_device("1", {}), "cuda:1")
        self.assertEqual(gpu_lock.torch_device(1, {"CUDA_VISIBLE_DEVICES": "1"}), "cuda:0")
        self.assertEqual(gpu_lock.torch_device("0", {"CUDA_VISIBLE_DEVICES": "1,0"}), "cuda:1")
        for card, raw in (("0", "1"), ("0", ""), ("1", "-1")):
            self.assertIsNone(gpu_lock.torch_device(card, {"CUDA_VISIBLE_DEVICES": raw}), (card, raw))

    def test_held_devices_is_this_threads_and_the_parents_but_not_a_lent_one(self):
        with gpu_lock.acquire(0) as hold:
            self.assertEqual(gpu_lock.held_devices(), {"0"})
            self.assertEqual(self.in_thread(gpu_lock.held_devices), ("ok", frozenset()))
            hold.child_env(child_may_release=True)
            self.assertEqual(gpu_lock.held_devices(), frozenset())
        with mock.patch.dict(os.environ, {gpu_lock.HELD_ENV: "1", gpu_lock.DEVICES_ENV: "1"}):
            self.assertEqual(gpu_lock.held_devices(), {"1"})


class ExecTests(LockCase):
    COMMAND = """
        import os, sys
        print(os.environ.get("ROGUE_PLAY_GPU_LOCK_DEVICES"), os.environ.get("ROGUE_PLAY_GPU_LOCK_HELD"),
              os.getpid(), flush=True)
        sys.stdin.readline()
    """

    def run_exec(self, **env: str) -> subprocess.Popen:
        with mock.patch.dict(os.environ, env):
            proc = subprocess.Popen(
                [sys.executable, str(REPO / "common" / "gpu_exec.py"), "--purpose", "server", "--",
                 sys.executable, "-c", textwrap.dedent(self.COMMAND)],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        timer = threading.Timer(TIMEOUT_S, proc.kill)
        timer.start()
        self.addCleanup(lambda: (timer.cancel(), proc.kill(), proc.communicate()))
        return proc

    def test_the_command_holds_the_locks_until_it_ends(self):
        proc = self.run_exec(CUDA_VISIBLE_DEVICES="1,0")
        self.assertEqual(self.line(proc), f"0,1 1 {proc.pid}")  # the same process, now the command
        self.assertTrue(gpu_lock.is_held(0) and gpu_lock.is_held(1))
        record = gpu_lock.read_holder(1)
        self.assertEqual((record["pid"], record["purpose"]), (proc.pid, "server"))
        self.say(proc)
        proc.wait(TIMEOUT_S)
        self.assertFalse(gpu_lock.is_held(0) or gpu_lock.is_held(1))
        self.assertIsNone(gpu_lock.read_holder(0))

    def test_no_visible_card_means_no_lock(self):
        proc = self.run_exec(CUDA_VISIBLE_DEVICES="")
        self.assertEqual(self.line(proc), f"None None {proc.pid}")
        self.assertFalse((self.tmp / "hot" / "gpu").exists())
        self.say(proc)
        self.assertEqual(proc.wait(TIMEOUT_S), 0)


class ImportTests(LockCase):
    def test_standard_library_only(self):
        code = "import common.paths, common.gpu_lock, common.fsio"
        subprocess.run([sys.executable, "-S", "-c", code], cwd=REPO, check=True, timeout=TIMEOUT_S)


if __name__ == "__main__":
    unittest.main()
