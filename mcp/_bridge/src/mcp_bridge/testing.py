"""Transcript recording and replay shared by the bridge tests.

A scenario is a list of JSON-RPC requests sent to a server over stdio after
``initialize``. A step may instead carry ``raw``, a line sent as is (``$ID``
becomes its id), and ``reply: False`` when Rust sends nothing back. A
``pipelined`` scenario writes every line, closes stdin, then reads to EOF. ``run_scenario`` starts a server command in a scratch
directory with a scrubbed environment, an optional fake app plugin on
127.0.0.1 port 0, and returns a transcript: each request with its response,
the lines the plugin received, and the server's warning lines on stderr.

``record_rust.py`` saves transcripts of the Rust binary under
``mcp/<name>/test/fixtures/rust/``; each server's tests run the same
scenarios against ``src/server.py`` and compare with ``comparable``.
"""

from __future__ import annotations

import json
import os
import queue
import re
import socket
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

RESPONSE_TIMEOUT = 20.0
INITIALIZE = {
    "method": "initialize",
    "params": {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {"name": "ca-mcp-fixtures", "version": "0"},
    },
}
INITIALIZED = {"method": "notifications/initialized"}
# Warnings the Rust ``run`` functions print; everything else on stderr is
# SDK or panic noise and is not compared.
STDERR_PREFIXES = ("ignoring ", "--port needs", "clipstudio config:")
_TOKEN = re.compile(r"confirmToken\W+([0-9a-f]{64})")


@dataclass
class Scenario:
    name: str
    steps: list[dict[str, Any]]
    args: list[str] = field(default_factory=list)
    env: dict[str, str] = field(default_factory=dict)
    # Raw reply lines for the fake plugin, one per connection, in order.
    # ``None`` closes the connection without replying.
    plugin: list[str | None] | None = None
    setup: Callable[[Path], None] | None = None
    initialize: dict[str, Any] | None = None
    initialize_first: bool = True
    pipelined: bool = False


class FakePlugin:
    """A line-JSON TCP plugin on 127.0.0.1 port 0 with canned replies."""

    def __init__(self, replies: list[str | None]) -> None:
        self.replies = list(replies)
        self.received: list[str] = []
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.sock.settimeout(0.2)
        self.port = self.sock.getsockname()[1]
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self.sock.accept()
            except OSError:
                continue
            with conn:
                conn.settimeout(5.0)
                data = b""
                while not data.endswith(b"\n"):
                    try:
                        chunk = conn.recv(65536)
                    except OSError:
                        break
                    if not chunk:
                        break
                    data += chunk
                self.received.append(data.decode("utf-8", errors="replace"))
                reply = self.replies.pop(0) if self.replies else None
                if reply is not None:
                    conn.sendall(reply.encode("utf-8"))

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)
        self.sock.close()


def closed_port() -> int:
    """A loopback port nothing listens on (bound, then released)."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _substitute(value: Any, names: dict[str, str]) -> Any:
    if isinstance(value, str):
        for key in sorted(names, key=len, reverse=True):
            value = value.replace(key, names[key])
        return value
    if isinstance(value, list):
        return [_substitute(v, names) for v in value]
    if isinstance(value, dict):
        return {k: _substitute(v, names) for k, v in value.items()}
    return value


class _Reader:
    def __init__(self, stream: Any) -> None:
        self.lines: queue.Queue[str | None] = queue.Queue()
        threading.Thread(target=self._pump, args=(stream,), daemon=True).start()

    def _pump(self, stream: Any) -> None:
        for line in stream:
            self.lines.put(line)
        self.lines.put(None)

    def next(self) -> dict[str, Any]:
        line = self.lines.get(timeout=RESPONSE_TIMEOUT)
        if line is None:
            raise RuntimeError("server closed stdout")
        return json.loads(line)

    def rest(self) -> list[dict[str, Any]]:
        """Every remaining line up to EOF."""
        out = []
        while (line := self.lines.get(timeout=RESPONSE_TIMEOUT)) is not None:
            out.append(json.loads(line))
        return out


def _is_notification(step: dict[str, Any]) -> bool:
    return "raw" not in step and step["method"].startswith("notifications/")


def _ids(sequence: list[dict[str, Any]]) -> list[int]:
    """Request ids 1, 2, ... in order; notifications take none (0)."""
    ids, next_id = [], 1
    for step in sequence:
        if _is_notification(step):
            ids.append(0)
        else:
            ids.append(next_id)
            next_id += 1
    return ids


def _line(step: dict[str, Any], request_id: int, names: dict[str, str]) -> tuple[str, bool]:
    """The wire line for ``step`` and whether a reply is expected."""
    names = {**names, "$ID": str(request_id)}
    if "raw" in step:
        return _substitute(step["raw"], names), step.get("reply", True)
    body = {k: v for k, v in step.items() if k != "reply"}
    request = {"jsonrpc": "2.0", **_substitute(body, names)}
    if _is_notification(step):
        return json.dumps(request), False
    request["id"] = request_id
    return json.dumps(request), step.get("reply", True)


def run_scenario(command: list[str], scenario: Scenario) -> dict[str, Any]:
    """Run ``command + scenario.args`` and return the transcript, placeholders restored."""
    with tempfile.TemporaryDirectory(prefix="ca-mcp-") as tmp:
        root = Path(os.path.realpath(tmp))
        (root / "home").mkdir()
        if scenario.setup is not None:
            scenario.setup(root)
        plugin = FakePlugin(scenario.plugin) if scenario.plugin is not None else None
        port = str(plugin.port if plugin is not None else closed_port())
        forward = {"$ROOT": str(root), "$PORT": port}
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": str(root / "home"),
            "CA_HOME": str(root / "home" / "ca"),
            "LANG": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        env.update(_substitute(scenario.env, forward))
        proc = subprocess.Popen(
            [*command, *_substitute(scenario.args, forward)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            env=env,
            cwd=str(root),
        )
        reader = _Reader(proc.stdout)
        steps: list[dict[str, Any]] = []
        tokens: list[str] = []
        extra: dict[str, Any] = {}
        initialize = INITIALIZE if scenario.initialize is None else scenario.initialize
        opening = [initialize, INITIALIZED] if scenario.initialize_first else []
        sequence = [*opening, *scenario.steps]
        ids = _ids(sequence)
        try:
            if scenario.pipelined:
                lines = [_line(step, i, forward)[0] for step, i in zip(sequence, ids)]
                proc.stdin.write("".join(line + "\n" for line in lines))
                proc.stdin.close()
                replies = reader.rest()
                extra["reply_ids"] = [reply.get("id") for reply in replies]
                by_id = {reply.get("id"): reply for reply in replies}
                for step, request_id in zip(sequence, ids):
                    if _is_notification(step):
                        continue
                    steps.append({"request": step, "response": by_id.get(request_id)})
            else:
                for step, request_id in zip(sequence, ids):
                    token = tokens[-1] if tokens else ""
                    line, reply = _line(step, request_id, {**forward, "$TOKEN": token})
                    proc.stdin.write(line + "\n")
                    proc.stdin.flush()
                    if _is_notification(step):
                        continue
                    response = reader.next() if reply else None
                    tokens += _TOKEN.findall(json.dumps(response))
                    steps.append({"request": step, "response": response})
                proc.stdin.close()
                trailing = reader.rest()
                if trailing:
                    extra["trailing"] = trailing
        finally:
            if not proc.stdin.closed:
                proc.stdin.close()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            stderr = proc.stderr.read()
            proc.stdout.close()
            proc.stderr.close()
            if plugin is not None:
                plugin.close()
        backward = {str(root): "$ROOT", f"127.0.0.1:{port}": "127.0.0.1:$PORT"}
        backward.update({token: "$TOKEN" for token in tokens})
        warnings = [
            line for line in stderr.splitlines() if line.startswith(STDERR_PREFIXES)
        ]
        return {
            "scenario": scenario.name,
            "args": scenario.args,
            "env": scenario.env,
            "steps": _substitute(steps, backward),
            "plugin_received": _substitute(plugin.received if plugin else [], backward),
            "stderr": _substitute(warnings, backward),
            **extra,
        }


_SERDE_SUFFIXES = (
    re.compile(r"(plugin sent invalid JSON: ).+"),
    re.compile(r"(parameters_json: ).+"),
    re.compile(r"(config json: ).+"),
)


def _normalise_text(text: str) -> str:
    for pattern in _SERDE_SUFFIXES:
        text = pattern.sub(r"\1<serde error>", text)
    return text


def comparable(transcript: dict[str, Any]) -> dict[str, Any]:
    """Drop what the Python SDK and the Rust core legitimately differ on.

    - ``initialize``: capabilities reduce to ``{"tools": {}}`` once both
      advertise tools (the SDK adds ``experimental`` and ``listChanged``).
    - ``jsonrpc: "2.0"`` is dropped from responses (both always send it).
    - ``tools/call``: a missing ``isError`` equals ``false``.
    - JSON-RPC errors: ``data`` is dropped (the SDK adds it, Rust never does).
    - serde_json parse messages keep only their prefix.
    - stderr: only lines with ``STDERR_PREFIXES`` were kept when recording.
    """
    out = json.loads(json.dumps(transcript))
    for step in out["steps"]:
        response = step["response"]
        if response is None:
            continue
        response.pop("jsonrpc", None)
        result = response.get("result")
        if isinstance(result, dict):
            caps = result.get("capabilities")
            if isinstance(caps, dict) and "tools" in caps:
                result["capabilities"] = {"tools": {}}
            if result.get("isError") is False:
                del result["isError"]
            for block in result.get("content", []):
                if isinstance(block, dict) and isinstance(block.get("text"), str):
                    block["text"] = _normalise_text(block["text"])
        error = response.get("error")
        if isinstance(error, dict):
            error.pop("data", None)
    out["stderr"] = [_normalise_text(line) for line in out["stderr"]]
    return out


def python_command(server_py: Path) -> list[str]:
    return [sys.executable, str(server_py)]


def fixture_path(server_dir: Path, scenario: Scenario) -> Path:
    return server_dir / "test" / "fixtures" / "rust" / f"{scenario.name}.json"


def load_fixture(server_dir: Path, scenario: Scenario) -> dict[str, Any]:
    return json.loads(fixture_path(server_dir, scenario).read_text(encoding="utf-8"))


def write_fixture(server_dir: Path, scenario: Scenario, transcript: dict[str, Any]) -> Path:
    path = fixture_path(server_dir, scenario)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(transcript, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return path
