"""Worker processes: code that needs packages outside the standard library (plan section 3).

The control server stays standard-library only. Code that needs onnxruntime, sqlite-vec or
cryptography (memory vectors, sync encryption) runs in a long-lived child process instead,
as Rogue Play runs Cast in a subprocess under the repo's ``.venv``. A worker lives in
``src/agents/workers/<name>/`` and starts with ``python -m src.agents.workers.<name>``; its
``__main__`` calls ``protocol.serve(handlers)``.

The server side calls ``call(name, method, params)``. The protocol is one JSON object per line:

    request   {"id": 1, "method": "embed", "params": {...}}
    reply     {"id": 1, "result": ...}
           or {"id": 1, "error": {"message": "...", "status": 400}}

One request is in flight per worker at a time. A worker that dies is started again on the next
call; a call that times out kills the worker and raises ``JobError(..., 504)``. An error reply
raises ``JobError(message, status)``. A worker's stderr goes to
``<data root>/control/workers/<name>.log``.

Which Python runs a worker: ``CA_WORKER_PYTHON`` when set, else ``<repo>/.venv/bin/python`` when
it exists, else the server's own interpreter. Tests in a worktree without ``.venv`` set
``CA_WORKER_PYTHON``.
"""

from __future__ import annotations

import atexit
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

from src.agents import paths
from src.shared.errors import JobError

CONTROL_DIR = Path(__file__).resolve().parents[3]
REPO_ROOT = CONTROL_DIR.parent
DEFAULT_TIMEOUT = 60.0
_NAME = re.compile(r"[a-z][a-z0-9_]{0,31}")


def python_command() -> str:
    explicit = os.environ.get("CA_WORKER_PYTHON", "").strip()
    if explicit:
        return explicit
    venv = REPO_ROOT / ".venv" / "bin" / "python"
    return str(venv) if venv.exists() else sys.executable


class Worker:
    """One child process and its pipes. Thread-safe: calls are serialised."""

    def __init__(self, name: str) -> None:
        if not _NAME.fullmatch(name):
            raise ValueError(f"bad worker name {name!r}")
        self.name = name
        self._lock = threading.Lock()
        self._proc: subprocess.Popen[str] | None = None
        self._next_id = 0

    def _start(self) -> subprocess.Popen[str]:
        log_dir = paths.data_root() / "control" / "workers"
        log_dir.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, PYTHONPATH=str(CONTROL_DIR), PYTHONUNBUFFERED="1")
        with open(log_dir / f"{self.name}.log", "ab") as log:
            return subprocess.Popen(
                [python_command(), "-m", f"src.agents.workers.{self.name}"],
                cwd=CONTROL_DIR, env=env, text=True, encoding="utf-8",
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log)

    def _alive(self) -> subprocess.Popen[str]:
        if self._proc is None or self._proc.poll() is not None:
            self._proc = self._start()
        return self._proc

    def call(self, method: str, params: object = None, timeout: float = DEFAULT_TIMEOUT) -> object:
        with self._lock:
            proc = self._alive()
            self._next_id += 1
            request_id = self._next_id
            line = json.dumps({"id": request_id, "method": method, "params": params}, ensure_ascii=False)
            try:
                assert proc.stdin is not None and proc.stdout is not None
                proc.stdin.write(line + "\n")
                proc.stdin.flush()
                reply_line = _read_line(proc, timeout)
            except (BrokenPipeError, OSError) as exc:
                self._kill()
                raise JobError(f"worker {self.name} is not running", 503) from exc
            if reply_line is None:
                self._kill()
                raise JobError(f"worker {self.name} timed out after {timeout:g} s", 504)
            if not reply_line:
                self._kill()
                raise JobError(f"worker {self.name} exited", 503)
            try:
                reply = json.loads(reply_line)
            except ValueError as exc:
                self._kill()
                raise JobError(f"worker {self.name} sent a bad reply", 502) from exc
            if not isinstance(reply, dict) or reply.get("id") != request_id:
                self._kill()
                raise JobError(f"worker {self.name} sent a reply out of order", 502)
            if "error" in reply:
                error = reply["error"] if isinstance(reply["error"], dict) else {}
                status = error.get("status", 500)
                raise JobError(str(error.get("message", "worker error")),
                               status if isinstance(status, int) and 400 <= status <= 599 else 500)
            return reply.get("result")

    def _kill(self) -> None:
        proc, self._proc = self._proc, None
        if proc is None:
            return
        if proc.poll() is None:
            proc.kill()
            proc.wait(5)
        for stream in (proc.stdin, proc.stdout):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass

    def stop(self) -> None:
        with self._lock:
            if self._proc is not None and self._proc.poll() is None:
                try:
                    assert self._proc.stdin is not None
                    self._proc.stdin.close()  # end of input: the worker's loop returns
                    self._proc.wait(5)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            self._kill()


def _read_line(proc: subprocess.Popen[str], timeout: float) -> str | None:
    """One line from the worker, ``""`` at end of file, ``None`` on timeout."""
    result: list[str] = []
    reader = threading.Thread(target=lambda: result.append(proc.stdout.readline()), daemon=True)
    reader.start()
    reader.join(timeout)
    return result[0] if result else None


_WORKERS: dict[str, Worker] = {}
_WORKERS_LOCK = threading.Lock()


def worker(name: str) -> Worker:
    with _WORKERS_LOCK:
        if name not in _WORKERS:
            _WORKERS[name] = Worker(name)
        return _WORKERS[name]


def call(name: str, method: str, params: object = None, timeout: float = DEFAULT_TIMEOUT) -> object:
    """Ask worker ``name`` to run ``method``; start it first if needed."""
    return worker(name).call(method, params, timeout)


def stop_all() -> None:
    with _WORKERS_LOCK:
        workers = list(_WORKERS.values())
        _WORKERS.clear()
    for item in workers:
        item.stop()


atexit.register(stop_all)
