"""Stdio the way Rust ``mcp_core::McpServer::run`` reads it.

Rust reads one line, answers it, then reads the next. The SDK dispatches
requests concurrently and drops unanswered ones when stdin closes, so
``Lockstep`` sits between the pipes and the SDK's ``stdio_server``:

- each line is parsed with ``serde_text.loads``; lines serde refuses are
  skipped, and so is everything but ``initialize``, ``tools/list`` and
  ``tools/call`` with an integer or string ``id`` (Rust answers nothing else);
- ``initialize`` always negotiates ``2024-11-05``, as Rust does;
- a ``tools/call``'s ``arguments`` (any JSON value, as serde read it) are
  kept aside for ``BridgeServer`` and the SDK sees only the name;
- a request before any ``initialize`` is preceded by a hidden one whose
  reply is not written, since the SDK refuses requests before it (only that
  one reply is dropped: a client may use the same id);
- the next line, and EOF, wait until the reply to the last request is out.
"""

from __future__ import annotations

import json
from typing import Any, AsyncIterator

import anyio

from . import serde_text

# The revision Rust answers with whatever the client asks for.
PROTOCOL_VERSION = "2024-11-05"
_ANSWERED = ("initialize", "tools/list", "tools/call")
_HIDDEN_ID = "ca-bridge-initialize"


def _request_id(message: dict[str, Any]) -> int | str | None:
    value = message.get("id")
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return None
    return value


def _initialize(request_id: int | str) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": "initialize",
        "params": {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "client", "version": "0"},
        },
    }


class Lockstep:
    def __init__(self) -> None:
        self.arguments: dict[int | str, Any] = {}
        self._pending: int | str | None = None
        self._answered: anyio.Event | None = None
        self._replied = False
        self._initialized = False
        self._hidden = False  # the hidden initialize is in flight

    def forward(self, text: str) -> tuple[dict[str, Any], int | str] | None:
        """The message to hand the SDK and its request id, or ``None`` to skip it."""
        try:
            message = serde_text.loads(text)
        except ValueError:
            return None
        if not isinstance(message, dict) or message.get("method") not in _ANSWERED:
            return None
        request_id = _request_id(message)
        if request_id is None:
            return None
        method = message["method"]
        if method == "initialize":
            return _initialize(request_id), request_id
        out: dict[str, Any] = {"jsonrpc": "2.0", "id": request_id, "method": method}
        if method == "tools/call":
            params = message.get("params")
            params = params if isinstance(params, dict) else {}
            name = params.get("name")
            out["params"] = {"name": name if isinstance(name, str) else ""}
            self.arguments[request_id] = params.get("arguments")
        return out, request_id

    async def lines(self, stdin: Any) -> AsyncIterator[str]:
        """Lines for ``stdio_server``; ``stdin`` is an async binary file."""
        while True:
            raw = await stdin.readline()
            if not raw:
                return
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                return  # Rust's BufRead::lines stops at invalid UTF-8
            forwarded = self.forward(text)
            if forwarded is None:
                continue
            message, request_id = forwarded
            batch = [(message, request_id)]
            if not self._initialized and message["method"] != "initialize":
                batch.insert(0, (_initialize(_HIDDEN_ID), _HIDDEN_ID))
            self._initialized = True
            hidden = len(batch) == 2
            for message, request_id in batch:
                self._pending = request_id
                self._hidden = hidden
                hidden = False
                self._answered = anyio.Event()
                yield json.dumps(message)
                await self._answered.wait()

    def watch(self, stdout: Any) -> _WatchedStdout:
        return _WatchedStdout(self, stdout)

    def _is_reply(self, text: str) -> bool:
        try:
            message = json.loads(text)
        except ValueError:
            return False
        return (
            isinstance(message, dict)
            and ("result" in message or "error" in message)
            and self._pending is not None
            and _request_id(message) == self._pending
        )

    def _done(self) -> None:
        if self._replied and self._answered is not None:
            self._replied = False
            self._pending = None
            self._hidden = False
            self._answered.set()


class _WatchedStdout:
    """The SDK's stdout, telling ``Lockstep`` once a reply is flushed."""

    def __init__(self, lockstep: Lockstep, stdout: Any) -> None:
        self.lockstep = lockstep
        self.stdout = stdout

    async def write(self, text: str) -> None:
        reply = self.lockstep._is_reply(text)
        if not (reply and self.lockstep._hidden):
            await self.stdout.write(text)
        self.lockstep._replied = self.lockstep._replied or reply

    async def flush(self) -> None:
        await self.stdout.flush()
        self.lockstep._done()
