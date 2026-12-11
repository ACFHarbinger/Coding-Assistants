#!/usr/bin/env python3
"""Claude Code Channel MCP bridge (port of ``crates/claude``, ``coding-assistants-claude-channel``).

Claude Code spawns this as a stdio MCP server for a workspace set up for the Channel and
started with ``claude --channels``. It speaks ``crates/mcp/core``'s wire: one compact JSON
value per line, keys sorted as serde_json writes them, protocol ``2024-11-05``.

- ``initialize`` adds ``experimental["claude/channel"]`` and ``["claude/channel/permission"]``.
- Tools: ``reply`` (send back into the hub) and ``check_inbox`` (drain quiet traffic).
- A background loop polls hub.db every 2 s and pushes each wake / task-tagged message as
  ``notifications/claude/channel``, and each human-resolved permission request as
  ``notifications/claude/channel/permission``. It never decides a permission itself.
- An inbound ``notifications/claude/channel/permission_request`` is recorded as pending.

The hub is CA control's hub.db (``CA_HOME``, else ``$ROGUE_PLAY_DATA/ca``), read and written
through control's store package, as the Rust binary uses ``hub::HubStore`` directly.

    bin/coding-assistants-claude-channel [--workspace DIR]
    bin/coding-assistants-claude-channel --setup|--list|--rename|--delete ...
"""

from __future__ import annotations

import os
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

_SRC_DIR = Path(__file__).resolve().parent
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from control_path import hub_error_text  # noqa: E402  (also puts CA control on sys.path)
from src.agents import paths, serde_json  # noqa: E402
from src.agents.store.hub import open_hub  # noqa: E402
from src.agents.store.jsontext import to_compact  # noqa: E402
from src.agents.store.text import trim  # noqa: E402

from events import ChannelEvent, poll_channel_events, poll_quiet_channel_events  # noqa: E402
from permissions import ALLOWED, PENDING, get_permission_request, record_permission_request  # noqa: E402
from protocol import (  # noqa: E402
    ToolResult, check_inbox_outcome, check_inbox_tool_schema, reply_outcome, reply_tool_schema,
)
from reply import record_channel_reply  # noqa: E402

SERVER_NAME = "coding-assistants-channel"
SERVER_VERSION = "0.1.0"  # crates/claude CARGO_PKG_VERSION
MCP_PROTOCOL_VERSION = "2024-11-05"
POLL_INTERVAL = 2.0
POLL_INTERVAL_ENV = "CA_CLAUDE_CHANNEL_POLL_SECONDS"  # not in Rust: tests poll faster
SHUTDOWN_WAIT = 2.0  # seconds a poll pass under way gets to finish at stdin EOF
CLI_COMMANDS = ("--setup", "--list", "--rename", "--delete")

CHANNEL_NOTIFICATION = "notifications/claude/channel"
PERMISSION_NOTIFICATION = "notifications/claude/channel/permission"
PERMISSION_REQUEST = "notifications/claude/channel/permission_request"


class FdWriter:
    """Unbuffered writes to a file descriptor (stdout, fd 1, in the server).

    ``sys.stdout.buffer`` is not used: a write blocked on a full pipe would hold its lock, and
    bytes left in its buffer after a failed write would be flushed (and fail) again at
    interpreter shutdown. Rust's process exit has neither problem.
    """

    def __init__(self, fd: int) -> None:
        self.fd = fd

    def write(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            view = view[os.write(self.fd, view):]

    def flush(self) -> None:
        pass


class Emitter:
    """Writes JSON-RPC lines to the client; shared by the request loop and the poll thread."""

    def __init__(self, out: BinaryIO | FdWriter) -> None:
        self._out = out
        self._lock = threading.Lock()
        self._closed = False

    def close(self, wait: float = SHUTDOWN_WAIT) -> None:
        """No more writes: a write already under way gets ``wait`` seconds to finish (a client
        that stopped reading can block it on a full pipe). Called at stdin EOF."""
        got = self._lock.acquire(timeout=max(wait, 0.0))
        self._closed = True
        if got:
            self._lock.release()

    def write_value(self, message: dict) -> None:
        line = (to_compact(message) + "\n").encode("utf-8")
        with self._lock:
            if self._closed:
                return
            try:
                self._out.write(line)
                self._out.flush()
            except (OSError, ValueError):  # Rust ignores write errors (`let _ = writeln!`)
                pass

    def notify(self, method: str, params: object) -> None:
        self.write_value({"jsonrpc": "2.0", "method": method, "params": params})

    def respond(self, request_id: object, result: object) -> None:
        self.write_value({"jsonrpc": "2.0", "id": request_id, "result": result})

    def respond_error(self, request_id: object, code: int, message: str) -> None:
        self.write_value({"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}})


def _get(value: object, key: str) -> object:
    """serde_json ``Value::get`` with a string key: None unless ``value`` is an object."""
    return value.get(key) if isinstance(value, dict) else None


def _str_or(value: object, key: str, default: str | None) -> str | None:
    found = _get(value, key)
    return found if isinstance(found, str) else default


def result_body(outcome: ToolResult) -> dict:
    text, is_error = outcome
    body: dict = {"content": [{"type": "text", "text": text}]}
    if is_error:
        body["isError"] = True
    return body


class ChannelProvider:
    """The Channel tools, capabilities and the permission-request handler (``ChannelProvider``).

    ``open_store`` opens a hub (one connection per use, so the poll thread and the request
    loop never share one); ``store_lock`` serialises hub use as Rust's store mutex does.
    """

    def __init__(self, open_store: Callable[[], object]) -> None:
        self.open_store = open_store
        self.store_lock = threading.Lock()
        # request ids seen via permission_request, in arrival order; read by the poll loop.
        self.known_permission_requests: dict[str, None] = {}
        self.known_lock = threading.Lock()
        # Disturb events the poll loop pushed, kept for check_inbox (a client may not
        # surface the experimental notification, and the event is already acked).
        self.pending_disturb: list[ChannelEvent] = []
        self.pending_lock = threading.Lock()

    def tools(self) -> list[dict]:
        return [reply_tool_schema(), check_inbox_tool_schema()]

    def extra_capabilities(self) -> dict:
        return {"experimental": {"claude/channel": {}, "claude/channel/permission": {}}}

    def with_hub(self, action: Callable[[object], object]) -> object:
        with self.store_lock, self.open_store() as hub:
            return action(hub)

    def call(self, name: str, arguments: object) -> ToolResult:
        if name == "reply":
            text = _str_or(arguments, "text", "")
            in_reply_to = _str_or(arguments, "in_reply_to", None)
            session_id = _str_or(arguments, "session_id", None)
            try:
                sent = self.with_hub(lambda hub: record_channel_reply(hub, in_reply_to, session_id, text))
            except Exception as err:  # noqa: BLE001  (HubError -> tool error text)
                return reply_outcome(hub_error_text(err))
            return reply_outcome(sent)
        if name == "check_inbox":
            try:
                quiet = self.with_hub(poll_quiet_channel_events)
            except Exception as err:  # noqa: BLE001
                quiet = hub_error_text(err)
            with self.pending_lock:  # taken even when the drain failed, as in Rust
                disturb, self.pending_disturb = self.pending_disturb, []
            return check_inbox_outcome(quiet, disturb)
        return f"unknown tool {name}", True

    def on_notification(self, method: str, params: object, _emitter: Emitter) -> None:
        if method != PERMISSION_REQUEST:
            return
        request_id = _str_or(params, "request_id", "")
        if not request_id:
            return
        tool_name = _str_or(params, "tool_name", "")
        description = _str_or(params, "description", "")
        input_preview = _str_or(params, "input_preview", "")
        try:
            self.with_hub(lambda hub: record_permission_request(
                hub, request_id, tool_name, description, input_preview))
        except Exception:  # noqa: BLE001  (Rust drops the error and does not track the id)
            return
        with self.known_lock:
            self.known_permission_requests[request_id] = None


class McpServer:
    """``mcp_core::McpServer``: the line loop and the initialize / tools dispatch."""

    def __init__(self, provider: ChannelProvider, out: BinaryIO) -> None:
        self.provider = provider
        self.emitter = Emitter(out)

    def run(self, stdin: BinaryIO) -> None:
        """Read lines until EOF. A line that is not UTF-8 ends the loop, as ``lines()`` does."""
        while True:
            raw = stdin.readline()
            if not raw:
                return
            if raw.endswith(b"\n"):
                raw = raw[:-1]
                if raw.endswith(b"\r"):
                    raw = raw[:-1]
            try:
                line = raw.decode("utf-8")
            except UnicodeDecodeError:
                return
            if not trim(line):
                continue
            try:
                request = serde_json.loads(line)
            except ValueError:
                continue
            self.dispatch(request)

    def dispatch(self, request: object) -> None:
        method = _get(request, "method")
        method = method if isinstance(method, str) else ""
        has_id = isinstance(request, dict) and "id" in request
        request_id = _get(request, "id")
        params = _get(request, "params")
        emitter = self.emitter
        if method == "initialize":
            if not has_id:
                return
            capabilities = {"tools": {}}
            capabilities.update(self.provider.extra_capabilities())
            emitter.respond(request_id, {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "capabilities": capabilities,
            })
        elif method == "tools/list":
            if has_id:
                emitter.respond(request_id, {"tools": self.provider.tools()})
        elif method == "tools/call":
            if not has_id:
                return
            name = _str_or(params, "name", "")
            arguments = _get(params, "arguments")
            if not name:
                emitter.respond_error(request_id, -32602, "tools/call requires a params.name")
            elif not any(tool["name"] == name for tool in self.provider.tools()):
                emitter.respond_error(request_id, -32601, f"unknown tool {name}")
            else:
                emitter.respond(request_id, result_body(self.provider.call(name, arguments)))
        else:
            self.provider.on_notification(method, params, emitter)


def channel_notification(event: ChannelEvent) -> dict:
    return {
        "content": event.body,
        "meta": {
            "message_id": event.message_id,
            "from": event.from_agent,
            "kind": event.kind,
            "session_id": event.session_id,
        },
    }


def poll_once(provider: ChannelProvider, emitter: Emitter, relayed: set[str]) -> None:
    """One pass of ``poll_loop``: push new disturb events, then relay resolved verdicts once."""
    try:
        events = provider.with_hub(poll_channel_events)
    except Exception:  # noqa: BLE001  (Rust: unwrap_or_default)
        events = []
    for event in events:
        with provider.pending_lock:
            provider.pending_disturb.append(event)
        emitter.notify(CHANNEL_NOTIFICATION, channel_notification(event))
    with provider.known_lock:
        candidates = [rid for rid in provider.known_permission_requests if rid not in relayed]
    for request_id in candidates:
        try:
            verdict = provider.with_hub(lambda hub, rid=request_id: get_permission_request(hub, rid))
        except Exception:  # noqa: BLE001  (Rust: .ok().flatten())
            continue
        if verdict is None or verdict == PENDING:
            continue
        emitter.notify(PERMISSION_NOTIFICATION, {
            "request_id": request_id,
            "behavior": "allow" if verdict == ALLOWED else "deny",
        })
        relayed.add(request_id)


def poll_loop(provider: ChannelProvider, emitter: Emitter, interval: float, stop: threading.Event) -> None:
    relayed: set[str] = set()
    while not stop.wait(interval):
        poll_once(provider, emitter, relayed)


def poll_interval(env: dict[str, str]) -> float:
    raw = env.get(POLL_INTERVAL_ENV, "").strip()
    try:
        value = float(raw)
    except ValueError:
        return POLL_INTERVAL
    return value if 0 < value < float("inf") else POLL_INTERVAL


def run_server(_args: list[str], stdin: BinaryIO | None = None, out: BinaryIO | FdWriter | None = None) -> int:
    # `--workspace` is accepted for parity; the running server does not need it.
    data_dir = paths.data_root()
    try:
        open_hub(data_dir).close()
    except Exception as err:  # noqa: BLE001  (Rust: .expect("open Hub store") panics)
        sys.stderr.write(f"open Hub store: {hub_error_text(err)}\n")
        return 101
    provider = ChannelProvider(lambda: open_hub(data_dir))
    server = McpServer(provider, out if out is not None else FdWriter(sys.stdout.fileno()))
    stop = threading.Event()
    poller = threading.Thread(target=poll_loop, name="channel-poll", daemon=True,
                              args=(provider, server.emitter, poll_interval(dict(os.environ)), stop))
    poller.start()
    try:
        server.run(stdin if stdin is not None else sys.stdin.buffer)
    finally:
        # Rust's process exit ends its poll thread. Here a poll pass under way gets one shared
        # SHUTDOWN_WAIT to finish, then later pushes are dropped. A push stuck on a full pipe
        # is left in its os.write (a daemon thread holding no interpreter lock), so exit goes on.
        deadline = time.monotonic() + SHUTDOWN_WAIT
        stop.set()
        server.emitter.close(deadline - time.monotonic())
        poller.join(max(deadline - time.monotonic(), 0.0))
    return 0


def main(argv: list[str]) -> int:
    if argv and argv[0] in CLI_COMMANDS:
        import cli

        return cli.run(argv[0], argv[1:])
    return run_server(argv)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
