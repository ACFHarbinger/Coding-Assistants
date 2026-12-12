"""Processes control starts for harnesses: plain pipes, reaped, and stopped on shutdown.

A headless spawn is ``spawn_explicit_owned`` (``harness/spawn.rs``): the program and its argv,
cwd the workspace, stdin and stdout to ``/dev/null``, stderr piped. Every child control starts is
kept in one registry. A reaper thread waits for it, so no child is left a zombie and an early exit
is seen at once (Rust's ``try_wait``), and a separate thread drains its stderr, keeping the last
``STDERR_TAIL`` bytes: a grandchild that holds the pipe open does not hide the exit.

``stop_all`` stops every child still running (SIGTERM, then SIGKILL after a grace period). It runs
at interpreter exit, as the workers' does, and on SIGTERM: importing this module on the main
thread, when SIGTERM still has its default action, makes SIGTERM raise ``SystemExit(143)`` so the
exit handlers run instead of the process dying with its children left behind.

A user-facing terminal window (the terminal relaunch, the Claude Channel terminal) is tracked
with ``keep=True``: it is reaped like any child but left open when control stops (Cross,
2026-12-11). Background harness processes are still stopped.

``kill_pid`` and ``is_pid_running`` are ``bridge/relaunch/process.rs``: they act on any pid, such
as one stored in a registration by an earlier server.
"""

from __future__ import annotations

import atexit
import os
import signal
import subprocess
import threading
import time
from collections.abc import Callable
from pathlib import Path

from src.agents.providers.values import io_error_text

# The waits Rust sleeps; tests shorten them.
KILL_GRACE = 0.2  # SIGTERM -> SIGKILL (kill_pid)
KILL_SETTLE = 0.05  # after SIGKILL
STOP_GRACE = 2.0  # stop_all: SIGTERM -> SIGKILL for children this process owns
STDERR_TAIL = 65_536  # bytes of a child's stderr kept
PROC_ROOT = Path("/proc")
I32_MAX = 2**31 - 1


class Child:
    """One started process and its reaper. ``when_done`` runs once, after the process is reaped."""

    def __init__(self, popen: subprocess.Popen, label: str, keep: bool = False) -> None:
        self.popen = popen
        self.label = label
        self.keep = keep  # a user-facing window: left running when control stops
        self.pid = popen.pid
        self.returncode: int | None = None
        self.stderr = b""
        self._lock = threading.Lock()
        self._done = threading.Event()
        self._on_exit: Callable[[int], None] | None = None
        self._reaper = threading.Thread(target=self._reap, name=f"reap-{label}-{self.pid}", daemon=True)
        self._drainer = threading.Thread(target=self._drain, name=f"stderr-{label}-{self.pid}", daemon=True)

    def _drain(self) -> None:
        """Read stderr to EOF, keeping the last ``STDERR_TAIL`` bytes. EOF may come long after
        the exit when a grandchild inherited the pipe, so nothing waits for this thread."""
        stream = self.popen.stderr
        if stream is None:
            return
        try:
            while chunk := stream.read1(65_536):
                self.stderr = (self.stderr + chunk)[-STDERR_TAIL:]
        except (OSError, ValueError):
            pass
        finally:
            try:
                stream.close()
            except OSError:
                pass

    def _reap(self) -> None:
        returncode = self.popen.wait()
        with self._lock:
            self.returncode = returncode
            self._done.set()
            callback = self._on_exit
        _forget(self)
        if callback is not None:
            try:
                callback(returncode)
            except Exception:  # noqa: BLE001  (Rust's reaper ignores a store failure)
                pass

    def wait_exit(self, timeout: float) -> int | None:
        """The exit code if the process ended within ``timeout`` seconds, else None."""
        self._done.wait(timeout)
        with self._lock:
            return self.returncode

    def when_done(self, callback: Callable[[int], None]) -> bool:
        """Run ``callback(returncode)`` after the reap. False (and no callback) if already reaped."""
        with self._lock:
            if self._done.is_set():
                return False
            self._on_exit = callback
            return True

    def join(self, timeout: float | None = None) -> None:
        self._reaper.join(timeout)


_LOCK = threading.Lock()
_CHILDREN: dict[int, Child] = {}


def _forget(child: Child) -> None:
    with _LOCK:
        if _CHILDREN.get(child.pid) is child:
            del _CHILDREN[child.pid]


def track(popen: subprocess.Popen, label: str, keep: bool = False) -> Child:
    """Register a started process and start its reaper. ``keep``: a user-facing window that
    ``stop_all`` leaves running."""
    child = Child(popen, label, keep)
    with _LOCK:
        _CHILDREN[child.pid] = child
    child._reaper.start()
    child._drainer.start()
    return child


def spawn_explicit_owned(program: str, workspace: str, args: list[str], label: str = "harness",
                         extra_env: dict[str, str] | None = None,
                         stdout: int | None = None) -> Child:
    """``Command::new(program).current_dir(workspace).args(args)``, stdin/stdout null, stderr piped.

    ``extra_env`` is merged into a copy of the process environment (API keys for a child).
    ``stdout`` defaults to ``DEVNULL``; a web-app harness passes ``PIPE`` so it can read the
    launch URL. Raises ``OSError`` when the process cannot start."""
    env = None
    if extra_env:
        env = os.environ.copy()
        env.update(extra_env)
    popen = subprocess.Popen(
        [program, *args], cwd=workspace, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL if stdout is None else stdout, stderr=subprocess.PIPE, env=env,
    )
    return track(popen, label)


def spawn_explicit(program: str, workspace: str, args: list[str],
                   extra_env: dict[str, str] | None = None) -> dict:
    """A fire-and-forget spawn as ``HarnessStartResult``: ``started`` with its pid, or
    ``unavailable`` (no pid) when the program cannot start. Never raises for a failed start."""
    try:
        child = spawn_explicit_owned(program, workspace, args, extra_env=extra_env)
    except OSError as err:
        return {"harness": program, "pid": None, "status": "unavailable",
                "detail": f"{program} unavailable: {io_error_text(err)}"}
    return {"harness": program, "pid": child.pid, "status": "started",
            "detail": f"spawned {program} pid {child.pid}"}


def children() -> list[Child]:
    with _LOCK:
        return list(_CHILDREN.values())


def stop_all(grace: float | None = None, *, kept: bool = False) -> None:
    """Stop every child control started that is still running: SIGTERM, then SIGKILL. A child
    tracked with ``keep`` is left alone unless ``kept`` (tests clean up their fake windows)."""
    grace = STOP_GRACE if grace is None else grace
    running = [c for c in children() if c.popen.poll() is None and (kept or not c.keep)]
    for child in running:
        try:
            child.popen.terminate()
        except OSError:
            pass
    deadline = time.monotonic() + grace
    for child in running:
        if child.wait_exit(max(deadline - time.monotonic(), 0.0)) is None:
            try:
                child.popen.kill()
            except OSError:
                pass
    for child in running:
        child.join(1.0)


atexit.register(stop_all)


def _exit_on_sigterm(signum: int, frame: object) -> None:
    """Turn SIGTERM into a normal exit, so ``stop_all`` runs from the exit handlers."""
    raise SystemExit(128 + signum)


def install_sigterm_exit() -> bool:
    """Install ``_exit_on_sigterm`` when SIGTERM still has its default action and this is the
    main thread (the only one that may set handlers). True when it is installed."""
    if threading.current_thread() is not threading.main_thread():
        return False
    current = signal.getsignal(signal.SIGTERM)
    if current is _exit_on_sigterm:
        return True
    if current != signal.SIG_DFL:
        return False
    signal.signal(signal.SIGTERM, _exit_on_sigterm)
    return True


install_sigterm_exit()


def is_pid_running(pid: int) -> bool:
    """True if a process with this pid exists and is not a zombie (``/proc/<pid>/status``)."""
    if pid <= 0 or pid > I32_MAX:
        return False
    try:
        status = (PROC_ROOT / str(pid) / "status").read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return False
    for line in status.splitlines():
        if line.startswith("State:"):
            state = line[len("State:"):].strip()
            return not state.startswith(("Z", "X"))
    return True


def process_start_ticks(pid: int) -> str | None:
    """The process's start time in clock ticks since boot (``/proc/<pid>/stat`` field 22), which
    tells a live process from a later one that reused its pid; None when it cannot be read."""
    if pid <= 0 or pid > I32_MAX:
        return None
    try:
        stat = (PROC_ROOT / str(pid) / "stat").read_bytes().decode("utf-8", errors="replace")
    except OSError:
        return None
    fields = stat.rpartition(")")[2].split()  # the command name may hold spaces and ")"
    return fields[19] if len(fields) > 19 else None


def _signal(pid: int, sig: int) -> None:
    try:
        os.kill(pid, sig)
    except OSError:
        pass


def kill_pid(pid: int) -> bool:
    """SIGTERM, then SIGKILL if still alive after ``KILL_GRACE``. False when it was already gone.

    Rust runs ``kill -15``/``kill -9``; ``os.kill`` sends the same signals without a subprocess."""
    if not is_pid_running(pid):
        return False
    _signal(pid, signal.SIGTERM)
    time.sleep(KILL_GRACE)
    if is_pid_running(pid):
        _signal(pid, signal.SIGKILL)
        time.sleep(KILL_SETTLE)
    return True
