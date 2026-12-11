"""Shared fakes for the remote and V-Tuber tests (no test cases here).

* ``ScriptedServer``: an HTTP server on 127.0.0.1, port 0, that answers from a script of
  ``(status, body)`` or ``(status, body, headers)`` (the last one repeats) and records every
  request.
* ``FakeSecrets``: a dict-backed secret backend patched in as ``secret.active_backend``, with
  the bot-token variables removed from the environment. No keychain, no vault, no real token.
* ``ScriptedTelegram`` / ``ScriptedDiscord``: transports that answer from queues and record sends.
"""

from __future__ import annotations

import http.server
import os
import queue
import threading
import time
from unittest import mock

from src.agents import secret
from src.agents.remote import runner
from src.agents.routes import remote as remote_routes
from src.agents.secret import SecretString

TOKEN_VARS = ("TELEGRAM_BOT_TOKEN", "DISCORD_BOT_TOKEN")


class ScriptedServer:
    """A loopback HTTP server answering from a script."""

    def __init__(self, script: list[tuple]) -> None:
        self.script = list(script)
        self.requests: list[dict] = []
        owner = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def _answer(self) -> None:
                length = int(self.headers.get("Content-Length") or 0)
                body = self.rfile.read(length) if length else b""
                owner.requests.append({"method": self.command, "path": self.path,
                                       "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                status, payload, *extra = owner.script.pop(0) if len(owner.script) > 1 else owner.script[0]
                data = payload.encode() if isinstance(payload, str) else payload
                self.send_response(status)
                for name, value in (extra[0] if extra else {}).items():
                    self.send_header(name, value)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = _answer

            def log_message(self, *args: object) -> None:
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.httpd.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.httpd.serve_forever, args=(0.05,), daemon=True)
        self.thread.start()

    def close(self) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()


def closed_port() -> int:
    """A loopback port nothing listens on (bound, then released)."""
    import socket

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class FakeBackend:
    """A secret backend over a dict."""

    def __init__(self, entries: dict[str, str] | None = None) -> None:
        self.entries = dict(entries or {})

    def kind(self) -> str:
        return "file"

    def available(self) -> bool:
        return True

    def set(self, key: str, value: str) -> None:
        self.entries[key] = value

    def get(self, key: str) -> SecretString | None:
        return SecretString(self.entries[key]) if key in self.entries else None

    def delete(self, key: str) -> None:
        self.entries.pop(key, None)

    def status(self, key: str) -> tuple[bool, int | None]:
        return key in self.entries, None


class FakeSecrets:
    """unittest mixin: ``self.secrets`` is the active (fake) backend; runners stop after each test."""

    def setUp(self) -> None:
        super().setUp()  # type: ignore[misc]
        self.secrets = FakeBackend()
        env = {k: v for k, v in os.environ.items() if k not in TOKEN_VARS}
        for patcher in (mock.patch.object(secret, "active_backend", lambda: self.secrets),
                        mock.patch.dict(os.environ, env, clear=True)):
            patcher.start()
            self.addCleanup(patcher.stop)  # type: ignore[attr-defined]
        runner.stop_all()
        self.addCleanup(runner.stop_all)  # type: ignore[attr-defined]
        saved = dict(remote_routes.TRANSPORTS)
        self.addCleanup(lambda: remote_routes.TRANSPORTS.update(saved))  # type: ignore[attr-defined]


class ScriptedTelegram:
    """``get_updates`` answers queued batches, then blocks briefly with an empty one."""

    def __init__(self) -> None:
        self.batches: queue.Queue = queue.Queue()
        self.sent: list[tuple[str, int, str]] = []
        self.offsets: list[int] = []
        self.fail_with: Exception | None = None

    def get_updates(self, token: str, offset: int):  # noqa: ANN201
        self.offsets.append(offset)
        if self.fail_with is not None:
            raise self.fail_with
        try:
            return self.batches.get(timeout=0.02)
        except queue.Empty:
            return 0, []

    def send_message(self, token: str, chat_id: int, text: str) -> None:
        self.sent.append((token, chat_id, text))


class ScriptedDiscord:
    """``fetch_messages`` answers queued batches per channel (else nothing new)."""

    def __init__(self) -> None:
        self.batches: dict[int, list] = {}
        self.sent: list[tuple[str, int, str]] = []
        self.fetches: list[tuple[int, int | None]] = []

    def fetch_messages(self, token: str, channel_id: int, after: int | None):  # noqa: ANN201
        self.fetches.append((channel_id, after))
        queued = self.batches.get(channel_id) or []
        if queued:
            item = queued.pop(0)
            if isinstance(item, Exception):
                raise item
            return item
        return [], None

    def send_message(self, token: str, channel_id: int, text: str) -> None:
        self.sent.append((token, channel_id, text))


def wait_for(predicate, timeout: float = 5.0) -> bool:  # noqa: ANN001
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()

