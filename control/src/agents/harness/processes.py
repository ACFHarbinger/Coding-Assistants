"""Processes control starts for harnesses: plain pipes, reaped, and stopped on shutdown.

A headless spawn is ``spawn_explicit_owned`` (``harness/spawn.rs``): the program and its argv,
cwd the workspace, stdin and stdout to ``/dev/null``, stderr piped. Every child control starts is
kept in one registry with a reaper thread that drains its stderr and waits for it, so no child is
left a zombie. ``stop_all`` (run at interpreter exit, as the workers do) stops every child still
running: SIGTERM, then SIGKILL after a grace period.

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
PROC_ROOT = Path("/proc")
I32_MAX = 2**31 - 1


class Child:
    """One started process and its reaper. ``when_done`` runs once, after the process is reaped."""

    def __init__(self, popen: subprocess.Popen, label: str) -> None:
        self.popen = popen
        self.label = label
        self.pid = popen.pid
        self.returncode: int | None = None
        self.stderr = b""
        self._lock = threading.Lock()
        self._done = threading.Event()
        self._on_exit: Callable[[int], None] | None = None
        self._reaper = threading.Thread(target=self._reap, name=f"reap-{label}-{self.pid}", daemon=True)

    def _reap(self) -> None:
        try:
            if self.popen.stderr is not None:
                self.stderr = self.popen.stderr.read()
                self.popen.stderr.close()
        except (OSError, ValueError):
            pass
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


def track(popen: subprocess.Popen, label: str) -> Child:
    """Register a started process and start its reaper."""
    child = Child(popen, label)
    with _LOCK:
        _CHILDREN[child.pid] = child
    child._reaper.start()
    return child


def spawn_explicit_owned(program: str, workspace: str, args: list[str], label: str = "harness") -> Child:
    """``Command::new(program).current_dir(workspace).args(args)``, stdin/stdout null, stderr piped.

    Raises ``OSError`` when the process cannot start."""
    popen = subprocess.Popen([program, *args], cwd=workspace, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    return track(popen, label)


def spawn_explicit(program: str, workspace: str, args: list[str]) -> dict:
    """A fire-and-forget spawn as ``HarnessStartResult``: ``started`` with its pid, or
    ``unavailable`` (no pid) when the program cannot start. Never raises for a failed start."""
    try:
        child = spawn_explicit_owned(program, workspace, args)
    except OSError as err:
        return {"harness": program, "pid": None, "status": "unavailable",
                "detail": f"{program} unavailable: {io_error_text(err)}"}
    return {"harness": program, "pid": child.pid, "status": "started",
            "detail": f"spawned {program} pid {child.pid}"}


def children() -> list[Child]:
    with _LOCK:
        return list(_CHILDREN.values())


def stop_all(grace: float | None = None) -> None:
    """Stop every child control started that is still running: SIGTERM, then SIGKILL."""
    grace = STOP_GRACE if grace is None else grace
    running = [c for c in children() if c.popen.poll() is None]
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
