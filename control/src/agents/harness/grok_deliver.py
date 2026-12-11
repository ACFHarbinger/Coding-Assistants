"""Deliver a task into a registered Grok session (``deliver_grok_task`` of ``crates/hub/src/bridge/grok.rs``,
lane WIRE-SEAMS).

Grok's supported attach is ``grok agent --leader --leader-socket <sock> stdio``: an ACP (JSON-RPC over
stdio) client of the already-running leader. The client sends ``initialize``, ``session/load`` and
``session/prompt``, collects the ``agent_message_chunk`` updates as the reply, and is killed. It never
starts a TUI. Without a leader socket the answer is ``unavailable`` and the task stays queued.

A reader thread feeds the client's stdout lines to a queue, so each wait has its own deadline
(8 s for the two handshakes, 45 s for the prompt) as in Rust. ``prompt_runner`` is the injection
point tests use to avoid a CLI. ``seam_wiring`` installs ``deliver_grok_task`` behind ``bridges``.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from collections.abc import Callable

from src.agents.harness import bridges, managed, processes
from src.agents.harness.capture.record import record_harness_capture
from src.agents.providers import values as v
from src.agents.providers.values import io_error_text
from src.agents.serde_json import loads
from src.agents.store import harness_sessions as hs
from src.agents.store import messages
from src.agents.store.errors import StoreError, invalid
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute, trim

HANDSHAKE_SECS = 8.0
PROMPT_SECS = 45.0

PromptRunner = Callable[[str, str, str, str], str]


class AcpError(Exception):
    """``Err(String)`` of the ACP client: the text becomes the ``unavailable`` detail."""


def acp_initialize() -> dict:
    return {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": 1, "clientInfo": {"name": "coding-assistants", "version": "0.1.0"},
        "clientCapabilities": {"fs": {"readTextFile": True, "writeTextFile": True}, "terminal": True}}}


def acp_session_load(session_id: str, cwd: str) -> dict:
    return {"jsonrpc": "2.0", "id": 2, "method": "session/load",
            "params": {"sessionId": session_id, "cwd": cwd, "mcpServers": []}}


def acp_session_prompt(session_id: str, text: str) -> dict:
    return {"jsonrpc": "2.0", "id": 3, "method": "session/prompt",
            "params": {"sessionId": session_id, "prompt": [{"type": "text", "text": text}]}}


def grok_acp_client_args(socket: str) -> list[str]:
    return ["agent", "--leader", "--leader-socket", socket, "stdio"]


def _compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


class _Lines:
    """The client's stdout, line by line, with a deadline per read."""

    def __init__(self, stream) -> None:  # noqa: ANN001
        self._queue: queue.Queue[str | None] = queue.Queue()
        threading.Thread(target=self._pump, args=(stream,), name="grok-acp-reader", daemon=True).start()

    def _pump(self, stream) -> None:  # noqa: ANN001
        try:
            for raw in stream:
                self._queue.put(raw.decode("utf-8", "replace"))
        except (OSError, ValueError):
            pass
        self._queue.put(None)

    def next(self, deadline: float) -> str | None | bool:
        """A line, None at EOF, False when the deadline passed."""
        try:
            return self._queue.get(timeout=max(deadline - time.monotonic(), 0.0))
        except queue.Empty:
            return False


def _write(stdin, value: dict) -> None:  # noqa: ANN001
    try:
        stdin.write((_compact(value) + "\n").encode("utf-8"))
        stdin.flush()
    except (OSError, ValueError) as err:
        raise AcpError(io_error_text(err) if isinstance(err, OSError) else str(err)) from None


def _wait_result(lines: _Lines, wanted: int, seconds: float) -> object:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        line = lines.next(deadline)
        if line is None:
            raise AcpError("Grok ACP client closed")
        if line is False:
            break
        try:
            value = loads(trim(line))
        except ValueError:
            continue
        if v.as_i64(v.get(value, "id")) == wanted:
            if v.get(value, "error") is not None:
                raise AcpError(f"Grok ACP error: {_compact(value['error'])}")
            return v.get(value, "result")
    raise AcpError(f"timed out waiting for Grok ACP id {wanted}")


def _collect_reply(lines: _Lines, seconds: float) -> str:
    deadline = time.monotonic() + seconds
    reply = ""
    while time.monotonic() < deadline:
        line = lines.next(deadline)
        if line is None or line is False:
            break
        try:
            value = loads(trim(line))
        except ValueError:
            continue
        if v.get(value, "method") == "session/update":
            params = v.get(value, "params")
            update = v.get(params, "update")
            update = params if update is None else update
            if v.get(update, "sessionUpdate") == "agent_message_chunk":
                text = v.as_str(v.get(v.get(update, "content"), "text"))
                if text is None:
                    text = v.as_str(v.get(update, "text"))
                if text is not None:
                    reply += text
        if v.as_i64(v.get(value, "id")) == 3:
            if v.get(value, "error") is not None:
                raise AcpError(f"Grok session/prompt error: {_compact(value['error'])}")
            break
    return reply


def run_acp_prompt(socket: str, workspace: str, session_id: str, text: str) -> str:
    """The assistant's reply, or ``AcpError`` with the reason delivery is unavailable."""
    try:
        popen = subprocess.Popen(["grok", *grok_acp_client_args(socket)], cwd=workspace, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except OSError as err:
        raise AcpError(f"could not start Grok ACP client: {io_error_text(err)}") from None
    child = processes.track(popen, "harness")
    try:
        assert popen.stdin is not None and popen.stdout is not None
        lines = _Lines(popen.stdout)
        _write(popen.stdin, acp_initialize())
        _wait_result(lines, 1, HANDSHAKE_SECS)
        _write(popen.stdin, acp_session_load(session_id, workspace))
        _wait_result(lines, 2, HANDSHAKE_SECS)
        _write(popen.stdin, acp_session_prompt(session_id, text))
        reply = _collect_reply(lines, PROMPT_SECS)
    finally:
        try:
            popen.kill()
        except OSError:
            pass
        child.wait_exit(5.0)
        for stream in (popen.stdin, popen.stdout):
            try:
                stream.close()  # type: ignore[union-attr]
            except (OSError, ValueError, AttributeError):
                pass
    if not trim(reply):
        raise AcpError("Grok session/prompt returned no assistant text")
    return reply


def deliver_grok_task(hub: Hub, request: dict, prompt_runner: PromptRunner | None = None) -> dict:
    """``request["session_id"]`` is the Hub work-session id, never Grok's: it is not used."""
    def unavailable(detail: str) -> dict:
        return {"harness": "grok", "pid": None, "status": "unavailable", "detail": detail}

    if not trim(request["body"]):
        raise invalid("inject body must not be empty")
    if not is_absolute(request["workspace"]):
        raise invalid("Grok active-session delivery requires an absolute workspace")
    workspace = managed.canonical(request["workspace"])
    registration = hs.get_harness_session(hub, "grok", workspace)
    session_id = (registration["disk_session_id"] if registration is not None
                  else bridges.fold("latest_grok_session_id", None, workspace))
    if session_id is None:
        return unavailable("no registered or on-disk Grok session for this workspace; connect Grok in leader mode "
                           "(POST /ca/harness/grok/connect), or register one with POST /ca/harness/sessions")
    socket = ((registration["leader_socket"] if registration is not None else None)
              or str(bridges.default_leader_socket()))
    if not os.path.exists(socket):
        return unavailable(f"no leader socket at {socket} — start Grok with --leader (or [cli] use_leader = "
                           "true) to enable delivery. Task stays queued.")
    try:
        reply = (prompt_runner or run_acp_prompt)(socket, workspace, session_id, request["body"])
    except AcpError as err:
        return unavailable(str(err))
    if request.get("message_id"):
        try:
            messages.set_message_status(hub, request["message_id"], "acked")
        except StoreError:
            pass  # `let _ =` in Rust
    try:
        record_harness_capture(hub, "grok", "grok", request.get("session_id"), reply, workspace)
    except StoreError:
        pass
    return {"harness": "grok", "pid": None, "status": "delivered",
            "detail": f"forwarded to registered Grok session {session_id} via leader {socket}"}


NAMES = ("deliver_grok_task",)
