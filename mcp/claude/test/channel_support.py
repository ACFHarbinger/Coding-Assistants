"""Test helpers: a temp hub per test and a live bridge process driven over stdio.

Every test points ``CA_HOME`` and ``HOME`` at a fresh temp dir, so no real hub is touched.
No Claude CLI runs: the tests are the MCP client.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

PACKAGE_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = PACKAGE_DIR / "src"
LAUNCHER = PACKAGE_DIR / "bin" / "coding-assistants-claude-channel"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import control_path  # noqa: E402,F401  (puts CA control on sys.path)
from src.agents.store.hub import open_hub  # noqa: E402

LINE_TIMEOUT = 10.0


class TempHub(unittest.TestCase):
    """``CA_HOME`` and ``HOME`` are a fresh temp dir for each test."""

    def setUp(self) -> None:
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory(prefix="ca-channel-test-")
        self.addCleanup(self._tmp.cleanup)
        self.home = Path(self._tmp.name)
        self.ca_home = self.home / "ca"
        patcher = mock.patch.dict(os.environ, {"CA_HOME": str(self.ca_home), "HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def hub(self):  # noqa: ANN201
        return open_hub(self.ca_home)


class Bridge:
    """The launcher as a subprocess; stdout lines are read on a thread into a queue."""

    def __init__(self, ca_home: Path, home: Path, poll_seconds: float, args: tuple[str, ...] = ()) -> None:
        env = {k: v for k, v in os.environ.items() if k not in ("CA_HOME", "HOME")}
        env.update({"CA_HOME": str(ca_home), "HOME": str(home),
                    "CA_CLAUDE_CHANNEL_POLL_SECONDS": str(poll_seconds)})
        self.proc = subprocess.Popen([sys.executable, str(LAUNCHER), *args], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=str(home))
        self.lines: queue.Queue[bytes | None] = queue.Queue()
        self.backlog: list[bytes] = []  # lines next_line returns before reading more
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        for raw in self.proc.stdout:
            self.lines.put(raw)
        self.lines.put(None)

    def send(self, line: str | bytes) -> None:
        data = line if isinstance(line, bytes) else line.encode("utf-8")
        self.proc.stdin.write(data + b"\n")
        self.proc.stdin.flush()

    def next_line(self, timeout: float = LINE_TIMEOUT) -> bytes:
        if self.backlog:
            return self.backlog.pop(0)
        raw = self.lines.get(timeout=timeout)
        if raw is None:
            raise AssertionError("the bridge closed stdout")
        return raw

    def call(self, request: dict) -> tuple[bytes, list[bytes]]:
        """Send a request; return its response line and any notification lines before it."""
        self.send(json.dumps(request))
        seen = []
        while True:
            raw = self.next_line()
            if json.loads(raw).get("id", object()) == request["id"]:
                return raw, seen
            seen.append(raw)

    def start(self) -> bytes:
        """``initialize``; a push that beats the response stays for ``next_line``."""
        response, seen = self.call({"jsonrpc": "2.0", "id": 0, "method": "initialize"})
        self.backlog.extend(seen)
        return response

    def quiet_for(self, seconds: float) -> list[bytes]:
        """Every line written within ``seconds`` (and any backlog)."""
        found, self.backlog = self.backlog, []
        try:
            while True:
                raw = self.lines.get(timeout=seconds)
                if raw is None:
                    break
                found.append(raw)
        except queue.Empty:
            pass
        return found

    def close(self) -> tuple[int, bytes, bytes]:
        """EOF on stdin; the rest of stdout, stderr and the exit code."""
        self.proc.stdin.close()
        rest = b""
        while True:
            raw = self.lines.get(timeout=LINE_TIMEOUT)
            if raw is None:
                break
            rest += raw
        code = self.proc.wait(timeout=LINE_TIMEOUT)
        err = self.proc.stderr.read()
        self.proc.stderr.close()
        self.proc.stdout.close()
        return code, rest, err


def run_transcript(ca_home: Path, home: Path, stdin: bytes) -> tuple[int, bytes, bytes]:
    """The whole exchange at once, with the poll loop effectively off."""
    env = {k: v for k, v in os.environ.items() if k not in ("CA_HOME", "HOME")}
    env.update({"CA_HOME": str(ca_home), "HOME": str(home), "CA_CLAUDE_CHANNEL_POLL_SECONDS": "3600"})
    done = subprocess.run([sys.executable, str(LAUNCHER)], input=stdin, capture_output=True, env=env,
                          cwd=str(home), timeout=60)
    return done.returncode, done.stdout, done.stderr
