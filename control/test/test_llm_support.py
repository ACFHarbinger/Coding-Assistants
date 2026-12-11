"""Shared fakes for the ``test_llm_*`` tests: a scripted HTTP server on 127.0.0.1 port 0 and a
scrubbed environment. Nothing here reaches a provider, a keyring or a real CLI.

``ScriptedServer`` accepts one connection per scripted reply, in order. A reply is ``bytes``
(written after the whole request is read, then the connection closes) or a callable
``reply(conn, request)`` for hangs, slow streams and the like. Every request is kept in
``requests`` as ``Seen(head, body)``. ``Blackhole`` is a loopback port whose connects hang.
"""

from __future__ import annotations

import json
import os
import socket
import tempfile
import threading
import time
import unittest
from dataclasses import dataclass
from pathlib import Path
from unittest import mock

from src.agents import events, secret

KEY_VARS = ("OPENAI_API_KEY", "OPENROUTER_API_KEY", "GROK_BOT_API_KEY", "XAI_API_KEY",
            "MODEL_API_KEY", "MISTRAL_API_KEY", "VIBE_HOME", "MCP_CONFIG_FILE")
OFFLINE = "http://127.0.0.1:1"  # nothing listens on port 1: connect is refused at once
DANGEROUS = "; rm -rf / && echo pwned $(whoami)"


@dataclass
class Seen:
    head: str
    body: bytes

    def json(self) -> object:
        return json.loads(self.body)


def read_request(conn: socket.socket) -> Seen | None:
    data = b""
    while b"\r\n\r\n" not in data:
        chunk = conn.recv(65536)
        if not chunk:
            return None
        data += chunk
    head, _, body = data.partition(b"\r\n\r\n")
    text = head.decode("latin-1")
    length = 0
    for line in text.split("\r\n")[1:]:
        name, _, value = line.partition(":")
        if name.strip().lower() == "content-length":
            length = int(value.strip())
    while len(body) < length:
        chunk = conn.recv(65536)
        if not chunk:
            break
        body += chunk
    return Seen(text, body)


def json_response(status: str, payload: object, headers: dict[str, str] | None = None) -> bytes:
    body = payload if isinstance(payload, str) else json.dumps(payload)
    extra = "".join(f"{k}: {v}\r\n" for k, v in (headers or {}).items())
    return (f"HTTP/1.1 {status}\r\nContent-Type: application/json\r\n{extra}"
            f"Content-Length: {len(body.encode())}\r\nConnection: close\r\n\r\n{body}").encode()


def charset_response(status: str, body: bytes, charset: str) -> bytes:
    """A reply whose ``Content-Type`` names ``charset`` (any label a server might send)."""
    return (f"HTTP/1.1 {status}\r\nContent-Type: application/json; charset={charset}\r\n"
            f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode() + body


def sse_response(events_: list[str], *, raw: str | None = None) -> bytes:
    body = raw if raw is not None else "".join(f"data: {event}\n\n" for event in events_)
    return ("HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nCache-Control: no-cache\r\n"
            f"Connection: close\r\n\r\n{body}").encode()


def chunk(content: str | None = None, *, role: str | None = None, finish: str | None = None,
          usage: dict | None = None, choices: bool = True) -> str:
    """A ``chat.completion.chunk`` as OpenAI streams it."""
    delta: dict = {}
    if role is not None:
        delta["role"] = role
    if content is not None:
        delta["content"] = content
    payload: dict = {"id": "chatcmpl-1", "object": "chat.completion.chunk", "created": 1,
                     "model": "gpt-4o",
                     "choices": [{"index": 0, "delta": delta, "finish_reason": finish}] if choices else []}
    if usage is not None:
        payload["usage"] = usage
    return json.dumps(payload)


class ScriptedServer:
    def __init__(self, replies: list) -> None:
        self.replies = list(replies)
        self.requests: list[Seen] = []
        self.accepted = threading.Event()
        self.closed_by_client = threading.Event()
        self._sock = socket.create_server(("127.0.0.1", 0))
        self._sock.settimeout(10)
        self.port = self._sock.getsockname()[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self) -> None:
        for reply in self.replies:
            try:
                conn, _ = self._sock.accept()
            except OSError:
                return
            self.accepted.set()
            with conn:
                if callable(reply):
                    try:
                        reply(conn, self)
                    except OSError:
                        pass
                    continue
                seen = read_request(conn)
                if seen is not None:
                    self.requests.append(seen)
                try:
                    conn.sendall(reply)
                except OSError:
                    pass

    def close(self) -> None:
        try:
            self._sock.shutdown(socket.SHUT_RDWR)  # wakes a pending accept() on Linux
        except OSError:
            pass
        self._sock.close()
        self._thread.join(5)

    # Callable replies ---------------------------------------------------------------------

    @staticmethod
    def hang(seconds: float = 30.0):  # noqa: ANN205
        """Read the request, then send nothing for ``seconds``."""
        def reply(conn: socket.socket, server: ScriptedServer) -> None:
            seen = read_request(conn)
            if seen is not None:
                server.requests.append(seen)
            conn.settimeout(seconds)
            try:
                while conn.recv(1024):
                    pass
            except OSError:
                return
            server.closed_by_client.set()
        return reply

    @staticmethod
    def slow_stream(parts: list[bytes], pause: float, then_hold: float = 0.0):  # noqa: ANN205
        """Write each part with a pause between, optionally hold the connection open after."""
        def reply(conn: socket.socket, server: ScriptedServer) -> None:
            seen = read_request(conn)
            if seen is not None:
                server.requests.append(seen)
            for part in parts:
                conn.sendall(part)
                time.sleep(pause)
            if then_hold:
                conn.settimeout(then_hold)
                try:
                    while conn.recv(1024):
                        pass
                    server.closed_by_client.set()
                except OSError:
                    pass
        return reply


class Blackhole:
    """A loopback host whose connects never finish: a listener with backlog 0 whose one queue
    slot is already taken, so Linux drops every further SYN and ``connect`` stays pending (as
    against an unroutable address, without leaving loopback)."""

    def __init__(self) -> None:
        self._listener = socket.socket()
        self._listener.bind(("127.0.0.1", 0))
        self._listener.listen(0)
        self.port = self._listener.getsockname()[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self._filler = socket.create_connection(("127.0.0.1", self.port), timeout=2)

    def close(self) -> None:
        self._filler.close()
        self._listener.close()


class LlmEnv(unittest.TestCase):
    """A temp CA home and user home, the file secret backend, no provider keys in the
    environment, and ``PATH`` holding only ``self.bin`` (for fake CLIs)."""

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-p11-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "ca-home"
        self.user_home = self.root / "home"
        self.bin = self.root / "bin"
        for path in (self.home, self.user_home, self.bin):
            path.mkdir()
        patcher = mock.patch.dict(os.environ, {
            "CA_HOME": str(self.home),
            "HOME": str(self.user_home),
            "XDG_CONFIG_HOME": str(self.root / "xdg-config"),
            "XDG_DATA_HOME": str(self.root / "xdg-data"),
            "XDG_CACHE_HOME": str(self.root / "xdg-cache"),
            "CA_SECRET_BACKEND": "file",
            "PATH": str(self.bin),
        })
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in KEY_VARS:
            os.environ.pop(name, None)
        secret.reset_probe()
        self.addCleanup(secret.reset_probe)
        events.reset()
        self.bus: list[tuple[str, dict]] = []

    def publish(self, topic: str, payload: dict) -> None:
        self.bus.append((topic, payload))

    def kinds(self) -> list[tuple[str, str]]:
        return [(p["event_type"], p["content"]) for _t, p in self.bus]

    def blackhole(self) -> Blackhole:
        hole = Blackhole()
        self.addCleanup(hole.close)
        return hole

    @staticmethod
    def set_later(token: threading.Event, seconds: float) -> None:
        timer = threading.Timer(seconds, token.set)
        timer.daemon = True
        timer.start()

    def serve(self, replies: list) -> ScriptedServer:
        server = ScriptedServer(replies)
        self.addCleanup(server.close)
        return server

    def fake_cli(self, name: str, script: str) -> Path:
        """A ``#!/bin/sh`` program on ``PATH``; use shell builtins or absolute paths inside."""
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + script, encoding="utf-8")
        path.chmod(0o755)
        return path
