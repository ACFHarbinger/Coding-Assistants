"""Processes control starts for harnesses. Cases ported from ``bridge/relaunch/process.rs``
(``is_pid_running_is_false_for_an_implausible_pid``, ``kill_pid_is_a_harmless_noop_for_an_already_dead_pid``,
the two ``hold_open_after_exit`` tests) plus the registry and shutdown stop.

``HarnessHome`` is the base the other ``test_harness_*`` files use: a temp CA_HOME and HOME, a
PATH holding only fake executables, and every child stopped when the test ends.
"""

from __future__ import annotations

import http.client
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from src.agents.harness import bridges, managed, processes, relaunch
from src.agents.settings import harness_ids
from support import TempHome

FAKE = """#!{python}
import json, os, sys, time
if sys.argv[1:] == ["--version"]:
    sys.exit(0)
log = os.environ.get("FAKE_LOG")
if log:
    with open(log, "a") as out:
        out.write(json.dumps({{"argv": sys.argv, "cwd": os.getcwd()}}) + "\\n")
if "--version" in sys.argv[1:]:
    sys.exit(0)
time.sleep(float(os.environ.get("FAKE_SLEEP", "0")))
sys.exit(int(os.environ.get("FAKE_EXIT", "0")))
"""


MISSING = "src.agents._owner_not_merged"
MISSING_OWNERS = {
    "CHANNEL_CONTEXT": f"{MISSING}.context", "CHANNEL_GROK": f"{MISSING}.grok",
    "CHANNEL_SESSIONS": f"{MISSING}.sessions", "CHANNEL_TERMINAL": f"{MISSING}.terminal",
    "CAPTURE_CONTEXT": f"{MISSING}.capture_context", "CAPTURE_SEAMS": f"{MISSING}.capture_seams",
    "PROCESS_LINES": (f"{MISSING}.processes", "proc_process_lines"),
}


class HarnessHome(TempHome):
    """Temp CA_HOME/HOME, fake executables only on PATH, short waits, children stopped."""

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-harness-test-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        self.user_home = self.tmp / "home"
        self.user_home.mkdir()
        self.ws = self.tmp / "ws"
        self.ws.mkdir()
        self.log = self.tmp / "fake.log"
        env = {"PATH": str(self.bin), "HOME": str(self.user_home), "FAKE_LOG": str(self.log),
               "XDG_CONFIG_HOME": str(self.user_home / ".config")}
        patcher = mock.patch.dict(os.environ, env)
        patcher.start()
        self.addCleanup(patcher.stop)
        os.environ.pop("KIMI_CODE_HOME", None)
        os.environ.pop("GROK_LEADER_SOCKET", None)
        os.environ.pop("GROK_HOME", None)
        harness_ids.cursor_executable.cache_clear()
        self.addCleanup(harness_ids.cursor_executable.cache_clear)
        for name, value in ((processes, {"KILL_GRACE": 0.05, "KILL_SETTLE": 0.01, "STOP_GRACE": 1.0}),
                            (managed, {"IMMEDIATE_EXIT_GRACE": 0.3, "CLAUDE_KILL_SETTLE": 0.0,
                                       "CLAUDE_CHANNEL_WAIT": 0.0}),
                            (relaunch, {"KILL_FLUSH": 0.0})):
            for attr, short in value.items():
                p = mock.patch.object(name, attr, short)
                p.start()
                self.addCleanup(p.stop)
        self.addCleanup(processes.stop_all, 1.0, kept=True)  # kept windows too: no fake outlives a test
        # The adapters' owners (P8 part 2, P16) answer as missing, so a test gives the same result
        # before and after those lanes merge. ``use_real_owners`` lifts it.
        self._owners = mock.patch.multiple(bridges, **MISSING_OWNERS)
        self._owners.start()
        self.addCleanup(self._stop_owners)

    def _stop_owners(self) -> None:
        if self._owners is not None:
            self._owners.stop()
            self._owners = None

    def use_real_owners(self) -> None:
        """Let the bridge adapters import their real owners (where they are merged)."""
        self._stop_owners()

    def fake(self, *names: str) -> None:
        """Put a recording fake for each program name on PATH."""
        for name in names:
            path = self.bin / name
            path.write_text(FAKE.format(python=sys.executable))
            path.chmod(0o755)

    def calls(self) -> list[dict]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text().splitlines()]

    def wait_calls(self, count: int, timeout: float = 5.0) -> list[dict]:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if len(calls := self.calls()) >= count:
                return calls
            time.sleep(0.02)
        self.fail(f"expected {count} fake calls, saw {self.calls()}")

    def sleeper(self) -> subprocess.Popen:
        """A long-lived process the test owns (not a harness CLI)."""
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(lambda: (proc.kill(), proc.wait()))
        return proc


class PidTest(HarnessHome):
    def test_is_pid_running_is_false_for_an_implausible_pid(self) -> None:  # process.rs
        self.assertFalse(processes.is_pid_running(2**32 - 1))
        self.assertFalse(processes.is_pid_running(0))
        self.assertTrue(processes.is_pid_running(os.getpid()))

    def test_a_zombie_or_dead_state_is_not_running(self) -> None:
        proc_root = self.tmp / "proc"
        for pid, state in ((10, "Z (zombie)"), (11, "X (dead)"), (12, "S (sleeping)")):
            (proc_root / str(pid)).mkdir(parents=True)
            (proc_root / str(pid) / "status").write_text(f"Name:\tx\nState:\t{state}\n")
        (proc_root / "13").mkdir()
        (proc_root / "13" / "status").write_text("Name:\tx\n")
        with mock.patch.object(processes, "PROC_ROOT", proc_root):
            self.assertEqual([processes.is_pid_running(p) for p in (10, 11, 12, 13, 14)],
                             [False, False, True, True, False])

    def test_kill_pid_is_a_harmless_noop_for_an_already_dead_pid(self) -> None:  # process.rs
        self.assertFalse(processes.kill_pid(2**32 - 1))

    def test_kill_pid_stops_a_live_process(self) -> None:
        proc = self.sleeper()
        self.assertTrue(processes.kill_pid(proc.pid))
        self.assertEqual(proc.wait(5), -signal.SIGTERM)
        self.assertFalse(processes.is_pid_running(proc.pid))

    def test_kill_pid_escalates_to_sigkill(self) -> None:
        proc = subprocess.Popen([sys.executable, "-c", "import signal, sys, time\n"
                                 "signal.signal(signal.SIGTERM, signal.SIG_IGN)\nsys.stdout.write('r\\n')\n"
                                 "sys.stdout.flush()\ntime.sleep(30)"], stdout=subprocess.PIPE)
        self.addCleanup(lambda: (proc.kill(), proc.wait(), proc.stdout.close()))
        proc.stdout.readline()
        self.assertTrue(processes.kill_pid(proc.pid))
        self.assertEqual(proc.wait(5), -signal.SIGKILL)


class SpawnTest(HarnessHome):
    def test_spawn_explicit_runs_the_program_in_the_workspace_on_plain_pipes(self) -> None:
        self.fake("grok")
        started = processes.spawn_explicit("grok", str(self.ws), ["--cwd", str(self.ws), "a; rm -rf / $(id)"])
        self.assertEqual((started["harness"], started["status"]), ("grok", "started"))
        self.assertEqual(started["detail"], f"spawned grok pid {started['pid']}")
        call = self.wait_calls(1)[0]
        self.assertEqual(call["argv"][1:], ["--cwd", str(self.ws), "a; rm -rf / $(id)"])
        self.assertEqual(call["cwd"], str(self.ws))

    def test_a_missing_program_is_unavailable_not_an_error(self) -> None:
        started = processes.spawn_explicit("grok", str(self.ws), ["x"])
        self.assertEqual(started, {"harness": "grok", "pid": None, "status": "unavailable",
                                   "detail": "grok unavailable: No such file or directory (os error 2)"})

    def test_children_are_reaped_and_forgotten(self) -> None:
        self.fake("grok")
        child = processes.spawn_explicit_owned("grok", str(self.ws), [])
        self.assertEqual(child.wait_exit(5), 0)
        child.join(5)
        self.assertNotIn(child, processes.children())
        self.assertFalse(processes.is_pid_running(child.pid))

    def test_when_done_runs_after_the_reap_with_the_exit_code(self) -> None:
        self.fake("grok")
        seen = []
        with mock.patch.dict(os.environ, {"FAKE_EXIT": "23", "FAKE_SLEEP": "0.3"}):
            child = processes.spawn_explicit_owned("grok", str(self.ws), [])
        self.assertTrue(child.when_done(seen.append))
        child.join(5)
        self.assertEqual(seen, [23])
        self.assertFalse(child.when_done(seen.append), "an already reaped child takes no callback")

    def test_stop_all_stops_every_running_child(self) -> None:
        self.fake("grok")
        with mock.patch.dict(os.environ, {"FAKE_SLEEP": "30"}):
            child = processes.spawn_explicit_owned("grok", str(self.ws), [])
        self.assertIn(child, processes.children())
        processes.stop_all(2.0)
        self.assertEqual(child.wait_exit(5), -signal.SIGTERM)
        self.assertEqual(processes.children(), [])


class ReaperTest(HarnessHome):
    def test_an_early_exit_is_seen_while_a_grandchild_holds_stderr(self) -> None:  # managed.rs: try_wait
        script = self.bin / "forks"
        script.write_text(f"#!/bin/sh\n'{sys.executable}' -c 'import time; time.sleep(3)' &\nexit 1\n")
        script.chmod(0o755)
        started = time.monotonic()
        child = processes.spawn_explicit_owned(str(script), str(self.ws), [])
        self.assertEqual(child.wait_exit(0.75), 1)
        self.assertLess(time.monotonic() - started, 2.0)
        self.assertFalse(processes.is_pid_running(child.pid), "the exited child must be reaped, not a zombie")

    def test_stderr_keeps_only_a_bounded_tail(self) -> None:
        script = self.bin / "noisy"
        script.write_text(f"#!{sys.executable}\nimport sys\nsys.stderr.write('x' * 200000 + 'END')\n")
        script.chmod(0o755)
        child = processes.spawn_explicit_owned(str(script), str(self.ws), [])
        self.assertEqual(child.wait_exit(5), 0)
        child._drainer.join(5)
        self.assertEqual(len(child.stderr), processes.STDERR_TAIL)
        self.assertTrue(child.stderr.endswith(b"xEND"))


SIGTERM_PARENT = """
import sys, time
from src.agents.harness import processes
child = processes.spawn_explicit_owned(sys.executable, ".", ["-c", "import time; time.sleep(30)"])
print(child.pid, flush=True)
time.sleep(30)
"""

KEPT_WINDOW_PARENT = """
import os, sys, time
from src.agents.harness import bridges, processes
window = bridges._tracked_spawn([os.path.join(sys.argv[1], "x-terminal-emulator"), "-e", "claude"], ".",
                                {**os.environ, "FAKE_SLEEP": "30"})
daemon = bridges._tracked_spawn([os.path.join(sys.argv[1], "grok"), "--leader-daemon"], None,
                                {**os.environ, "FAKE_SLEEP": "30"})
child = processes.spawn_explicit_owned(sys.executable, ".", ["-c", "import time; time.sleep(30)"])
print(window, daemon, child.pid, flush=True)
time.sleep(30)
"""


RELAUNCH_PARENT = """
import sys, time
from src.agents.harness import processes, relaunch
relaunch.relaunch_harness_in_terminal("opencode", sys.argv[1], None)
print(next(c.pid for c in processes.children() if c.label == "terminal"), flush=True)
time.sleep(30)
"""

# A terminal window that writes to its stdout and stderr once ``$NOISY_GO`` exists, then marks
# ``$NOISY_MARK``. ``sh`` keeps SIGPIPE's default action, as konsole and xterm do.
NOISY_TERMINAL = """#!/bin/sh
while [ ! -e "$NOISY_GO" ]; do /bin/sleep 0.05; done
echo noise >&2
echo noise
echo "$$" > "$NOISY_MARK"
exec /bin/sleep 30
"""


class ShutdownTest(HarnessHome):
    """Children are stopped when the process that started them is told to stop."""

    def _child_env(self) -> dict:
        env = dict(os.environ)
        env["PATH"] = f"{self.bin}{os.pathsep}/usr/bin{os.pathsep}/bin"
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
        return env

    def _assert_gone(self, pid: int) -> None:
        deadline = time.monotonic() + 5
        while processes.is_pid_running(pid) and time.monotonic() < deadline:
            time.sleep(0.05)
        if processes.is_pid_running(pid):
            os.kill(pid, signal.SIGKILL)
            self.fail(f"child {pid} outlived the process that started it")

    def test_sigterm_and_a_normal_exit_both_stop_tracked_children(self) -> None:
        for how in ("sigterm", "exit"):
            with self.subTest(how=how):
                code = SIGTERM_PARENT if how == "sigterm" else SIGTERM_PARENT.replace("time.sleep(30)\n", "")
                parent = subprocess.Popen([sys.executable, "-c", code], cwd=self.ws, env=self._child_env(),
                                          stdout=subprocess.PIPE, text=True)
                self.addCleanup(lambda p=parent: (p.kill(), p.wait(), p.stdout.close()))
                pid = int(parent.stdout.readline())
                if how == "sigterm":
                    self.assertTrue(processes.is_pid_running(pid))
                    parent.send_signal(signal.SIGTERM)
                    self.assertEqual(parent.wait(10), 128 + signal.SIGTERM)
                else:
                    self.assertEqual(parent.wait(10), 0)
                self._assert_gone(pid)

    def test_sigterm_keeps_terminal_windows_and_stops_background_children(self) -> None:
        # Cross, 2026-12-11: control's shutdown leaves the user's terminal windows open.
        self.fake("x-terminal-emulator", "grok")
        parent = subprocess.Popen([sys.executable, "-c", KEPT_WINDOW_PARENT, str(self.bin)], cwd=self.ws,
                                  env=self._child_env(), stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (parent.kill(), parent.wait(), parent.stdout.close()))
        window, daemon, child = map(int, parent.stdout.readline().split())
        self.addCleanup(lambda: processes.is_pid_running(window) and os.kill(window, signal.SIGKILL))
        parent.send_signal(signal.SIGTERM)
        self.assertEqual(parent.wait(10), 128 + signal.SIGTERM)
        self._assert_gone(daemon)
        self._assert_gone(child)
        self.assertTrue(processes.is_pid_running(window), "the terminal window was closed with control")

    def test_a_relaunch_window_outlives_control_and_its_closed_output_pipe(self) -> None:
        # Cross, 2026-12-11. The dashboard reads control through a pipe (QProcess) that closes
        # when control stops; a window holding that pipe would die of SIGPIPE at its next write.
        window_path = self.bin / "x-terminal-emulator"
        window_path.write_text(NOISY_TERMINAL)
        window_path.chmod(0o755)
        go, mark = self.tmp / "go", self.tmp / "mark"
        env = {**self._child_env(), "NOISY_GO": str(go), "NOISY_MARK": str(mark)}
        parent = subprocess.Popen([sys.executable, "-c", RELAUNCH_PARENT, str(self.ws)], cwd=self.ws, env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (parent.kill(), parent.wait(), parent.stdout.close(), parent.stderr.close()))
        window = int(parent.stdout.readline())
        self.addCleanup(lambda: processes.is_pid_running(window) and os.kill(window, signal.SIGKILL))
        parent.send_signal(signal.SIGTERM)
        self.assertEqual(parent.wait(10), 128 + signal.SIGTERM)
        parent.stdout.close()  # the reader goes away, as QProcess's does
        parent.stderr.close()
        go.touch()
        deadline = time.monotonic() + 5
        while not mark.exists() and processes.is_pid_running(window) and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertTrue(mark.exists(), "the window died writing to control's closed pipe")
        self.assertTrue(processes.is_pid_running(window), "the relaunch window was closed with control")

    def test_an_existing_sigterm_handler_is_left_alone(self) -> None:
        previous = signal.getsignal(signal.SIGTERM)
        self.addCleanup(signal.signal, signal.SIGTERM, previous)
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        self.assertFalse(processes.install_sigterm_exit())
        self.assertEqual(signal.getsignal(signal.SIGTERM), signal.SIG_IGN)
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        self.assertTrue(processes.install_sigterm_exit())
        self.assertIs(signal.getsignal(signal.SIGTERM), processes._exit_on_sigterm)

    def test_the_control_server_stops_a_started_harness_on_sigterm(self) -> None:
        self.fake("opencode")
        env = {**self._child_env(), "FAKE_SLEEP": "30"}
        server = subprocess.Popen([sys.executable, "-m", "src.server", "--port", "0"], cwd=env["PYTHONPATH"],
                                  env=env, stdout=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (server.kill(), server.wait(), server.stdout.close()))
        banner = server.stdout.readline()
        port = int(banner.rsplit(":", 1)[1].strip().rstrip("/"))
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        connection.request("POST", "/ca/harness/start", body=json.dumps(
            {"harness": "opencode", "workspace": str(self.ws), "prompt": "hi"}).encode(),
            headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        started = json.loads(response.read())
        connection.close()
        self.assertEqual((response.status, started["status"]), (200, "started"), started)
        pid = started["pid"]
        self.wait_calls(1)
        self.assertTrue(processes.is_pid_running(pid))
        held = socket.create_connection(("127.0.0.1", port), timeout=10)  # a request still being read
        self.addCleanup(held.close)
        held.sendall(b"GET /ca/harness/sessions HTTP/1.1\r\nHost: 127.0.0.1\r\n")
        time.sleep(0.2)
        server.send_signal(signal.SIGTERM)
        self.assertEqual(server.wait(10), 128 + signal.SIGTERM)
        self._assert_gone(pid)


class HoldOpenTest(unittest.TestCase):
    def test_hold_open_after_exit_wraps_in_sh_with_program_and_args_as_positionals(self) -> None:  # process.rs
        program, args = relaunch.hold_open_after_exit("codex", ["resume", "abc"])
        self.assertEqual(program, "sh")
        self.assertEqual(args[0], "-c")
        self.assertIn('"$0" "$@"', args[1])
        self.assertEqual(args[2:], ["codex", "resume", "abc"])

    def test_hold_open_after_exit_script_actually_propagates_the_exit_status(self) -> None:  # process.rs
        program, args = relaunch.hold_open_after_exit("/bin/false", [])
        status = subprocess.run([program, *args], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, check=False).returncode
        self.assertEqual(status, 1)


if __name__ == "__main__":
    unittest.main()
