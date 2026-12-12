"""Harness routes, ``/ca/harness`` (``src-tauri/src/harness/commands/{mod,relaunch}.rs``,
``harness/stop.rs``, ``harness/presence.rs``).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_start_harness`` | ``POST /ca/harness/start`` ``{harness, workspace, session_id?, prompt}`` | OVERSEER |
| ``hub_start_managed_harness`` | ``POST /ca/harness/managed/start`` ``{harness, workspace, disk_session_id, prompt}`` | OVERSEER |
| ``hub_stop_managed_harness`` | ``POST /ca/harness/managed/stop`` ``{harness, workspace}`` | OVERSEER |
| ``hub_relaunch_harness_in_terminal`` | ``POST /ca/harness/relaunch/terminal`` ``{harness, workspace, existing_pid?}`` | OVERSEER |
| ``hub_relaunch_harness_embedded`` | ``POST /ca/harness/relaunch/embedded`` ``{harness, workspace, existing_pid?, instance_key?, cwd?}`` | OVERSEER |
| ``hub_inject_harness`` | ``POST /ca/harness/inject`` ``{harness, workspace, session_id?, message_id?, body, is_task, is_wake}`` | OVERSEER |
| ``hub_register_harness_session`` | ``POST /ca/harness/sessions`` ``{harness, workspace, disk_session_id?, leader_socket?}`` | OVERSEER |
| ``hub_list_harness_sessions`` | ``GET /ca/harness/sessions`` | ANY |
| ``hub_register_managed_harness_session`` | ``POST /ca/harness/sessions/managed`` ``{harness, workspace, disk_session_id, managed_pid}`` | OVERSEER |
| ``hub_workspace_agent_presence`` | ``GET /ca/harness/presence?workspace=`` | ANY |
| (not in Rust) | ``POST /ca/harness/sessions/embedded`` ``{pane_id, pid, harness, workspace, agent_id?}`` -> ``{id}`` | ANY |
| (not in Rust) | ``DELETE /ca/harness/sessions/embedded`` ``{id}`` (or ``?id=``) -> ``{}`` | ANY |

The two embedded rows let the dashboard register the harness CLIs it runs in its own PTY panes,
so presence counts them while their pid lives (``agents.harness.presence``; kept in memory, never
touched by managed start or stop). The DELETE reads ``id`` from its body, or from the query
(which wins when both are sent; the dashboard's terminal grid sends both). An unknown or
expired id is already gone (``{}``).

Web-app harnesses (DeepSeek ``dsh --profile web``) are not PTYs. Control owns the local HTTP
server and the dashboard embeds the printed URL:

| (not in Rust) | ``POST /ca/harness/web/start`` ``{harness, workspace}`` | OVERSEER |
| (not in Rust) | ``GET /ca/harness/web/status?harness=&workspace=`` | ANY |
| (not in Rust) | ``POST /ca/harness/web/stop`` ``{harness, workspace}`` | OVERSEER |

Processes are started on plain pipes and stopped when the server exits
(``agents.harness.processes``), except a terminal window (the terminal relaunch, the Claude
Channel terminal), which stays open. The embedded relaunch starts nothing: it answers the program,
args, cwd and size for the dashboard's own PTY. Vibe, Qwen and Hermes bypass approval and are
refused under a workspace's strict sandbox policy. None of these commands emitted a Tauri event.
A provider bridge another lane owns answers 501 until that lane is merged (adapters) or wires it
(stubs); see ``agents.harness.bridges``.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import TypeVar

from src.agents.harness import bridges, ids, inject, managed, presence, relaunch, start, stop, web_app
from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.settings.store import SettingsStore
from src.agents.settings.validation import SettingsError
from src.agents.store import harness_sessions as hs
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.text import trim
from src.shared.errors import JobError
from src.shared.request import Request

T = TypeVar("T")
U32_MAX = 2**32 - 1
APPROVAL_BYPASS = ("vibe", "qwen", "hermes")


def _no_hub(work: Callable[[], T]) -> T:
    """Run ``work`` (which needs no store); a store error becomes the request's error."""
    try:
        return work()
    except StoreError as err:
        raise err.job_error() from err


def _flag(data: dict, key: str) -> bool:
    value = data.get(key)
    if not isinstance(value, bool):
        raise JobError(f"{key} must be a boolean")
    return value


def _pid(data: dict, key: str, optional: bool) -> int | None:
    return b.int_arg(data, key, 0, U32_MAX, optional=optional)


def sandbox_strictness_blocks(harness: str, workspace: str) -> bool:
    """Strict sandbox policy refuses the approval-bypass harnesses (the raw name, as Rust matches)."""
    strictness = SettingsStore.open().effective(workspace).orchestration.sandbox_strictness
    return harness in APPROVAL_BYPASS and strictness == "strict"


def _sandbox_gate(harness: str, workspace: str) -> None:
    if sandbox_strictness_blocks(harness, workspace):
        raise JobError(f"{harness} requires bypassing approval and is blocked by this workspace's strict sandbox "
                       "policy")


def _selected(harness: str, workspace: str) -> tuple[str | None, str | None, str | None]:
    """The workspace's model, effort and Kimi mode for ``harness``; an unknown harness has none."""
    try:
        eff = SettingsStore.open().effective_harness(workspace, harness)
    except SettingsError:
        return None, None, None
    return eff.selected_model, eff.selected_effort, eff.selected_kimi_mode


def hub_start_harness(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    session_id, prompt = b.opt_text(data, "session_id"), b.text(data, "prompt")
    _sandbox_gate(harness, workspace)
    model, effort, _ = _selected(harness, workspace)
    return _no_hub(lambda: start.start_harness({
        "harness": harness, "workspace": workspace, "session_id": session_id, "prompt": prompt,
        "model": model, "effort": effort}))


def hub_inject_harness(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    fields = {"session_id": b.opt_text(data, "session_id"), "message_id": b.opt_text(data, "message_id"),
              "body": b.text(data, "body"), "is_task": _flag(data, "is_task"), "is_wake": _flag(data, "is_wake")}
    _sandbox_gate(harness, workspace)
    model, effort, kimi_mode = _selected(harness, workspace)
    req = {"harness": harness, "workspace": workspace, **fields, "model": model, "effort": effort,
           "kimi_mode": kimi_mode}
    return b.with_hub(lambda hub: inject.inject_harness_with_store(hub, req))


def hub_register_harness_session(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    disk_session_id, leader_socket = b.opt_text(data, "disk_session_id"), b.opt_text(data, "leader_socket")
    if disk_session_id is not None and trim(disk_session_id):
        session_id = disk_session_id
    elif harness == "grok":
        session_id = bridges.latest_grok_session_id(workspace)
        if session_id is None:
            raise JobError("no on-disk Grok session for this workspace; pass diskSessionId")
    else:
        raise JobError("diskSessionId is required unless Grok can infer the latest session")
    if leader_socket is None:
        default = str(bridges.default_leader_socket())
        leader_socket = default if os.path.exists(default) else None
    return b.with_hub(lambda hub: hs.register_harness_session(hub, harness, workspace, session_id, leader_socket))


def hub_list_harness_sessions(_request: Request) -> list[dict]:
    return b.with_hub(hs.list_harness_sessions)


def hub_register_managed_harness_session(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    session_id, managed_pid = b.text(data, "disk_session_id"), _pid(data, "managed_pid", False)
    if harness in ("gemini", "agy") and (not trim(session_id) or session_id == "general"):
        inferred = bridges.latest_gemini_session_id(workspace)
        if inferred is not None:
            session_id = inferred
    return b.with_hub(lambda hub: hs.register_managed_harness_session(hub, harness, workspace, session_id,
                                                                      managed_pid))


def hub_start_managed_harness(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    disk_session_id, prompt = b.text(data, "disk_session_id"), b.text(data, "prompt")
    _sandbox_gate(harness, workspace)

    parsed = _no_hub(lambda: ids.parse(harness))

    def work(hub: Hub) -> dict:
        if parsed == "claude":
            started, registration = managed.start_managed_claude_channel(hub, workspace)
        else:
            started, registration = managed.start_managed_harness(hub, harness, workspace, disk_session_id, prompt)
        return {"start": started, "registration": registration}

    return b.with_hub(work)


def hub_stop_managed_harness(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    return b.with_hub(lambda hub: stop.stop_managed_harness(hub, harness, workspace))


def hub_relaunch_harness_in_terminal(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    existing_pid = _pid(data, "existing_pid", True)
    return _no_hub(lambda: relaunch.relaunch_harness_in_terminal(harness, workspace, existing_pid))


def hub_relaunch_harness_embedded(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    existing_pid = _pid(data, "existing_pid", True)
    instance_key, cwd = b.opt_text(data, "instance_key"), b.opt_text(data, "cwd")
    return _no_hub(lambda: relaunch.relaunch_harness_embedded(harness, workspace, existing_pid, instance_key, cwd))


def hub_register_embedded_harness_session(request: Request) -> dict:
    data = b.body(request)
    pane_id, pid = b.text(data, "pane_id"), b.int_arg(data, "pid", 1, presence.PID_MAX)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    agent_id = b.opt_text(data, "agent_id")
    return _no_hub(lambda: presence.EMBEDDED.register(pane_id, pid, harness, workspace, agent_id))


def hub_unregister_embedded_harness_session(request: Request) -> dict:
    registration_id = b.query_text(request, "id")
    if registration_id is None:
        registration_id = b.opt_text(b.body(request), "id")
    if registration_id is None:
        raise JobError("id is required")
    return presence.EMBEDDED.unregister(registration_id)


def hub_workspace_agent_presence(request: Request) -> dict:
    workspace = b.query_text(request, "workspace")
    if workspace is None:
        raise JobError("workspace is required")
    return b.with_hub(lambda hub: presence.workspace_agent_presence(hub, workspace))


def hub_web_harness_start(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    return _no_hub(lambda: web_app.start(harness, workspace))


def hub_web_harness_status(request: Request) -> dict | None:
    harness, workspace = b.query_text(request, "harness"), b.query_text(request, "workspace")
    if harness is None or workspace is None:
        raise JobError("harness and workspace are required")
    return _no_hub(lambda: web_app.status(harness, workspace))


def hub_web_harness_stop(request: Request) -> dict:
    data = b.body(request)
    harness, workspace = b.text(data, "harness"), b.text(data, "workspace")
    return _no_hub(lambda: web_app.stop(harness, workspace))


ROUTES = (
    Route("POST", "/ca/harness/start", OVERSEER, hub_start_harness),
    Route("POST", "/ca/harness/managed/start", OVERSEER, hub_start_managed_harness),
    Route("POST", "/ca/harness/managed/stop", OVERSEER, hub_stop_managed_harness),
    Route("POST", "/ca/harness/relaunch/terminal", OVERSEER, hub_relaunch_harness_in_terminal),
    Route("POST", "/ca/harness/relaunch/embedded", OVERSEER, hub_relaunch_harness_embedded),
    Route("POST", "/ca/harness/inject", OVERSEER, hub_inject_harness),
    Route("POST", "/ca/harness/sessions", OVERSEER, hub_register_harness_session),
    Route("GET", "/ca/harness/sessions", ANY, hub_list_harness_sessions),
    Route("POST", "/ca/harness/sessions/managed", OVERSEER, hub_register_managed_harness_session),
    Route("GET", "/ca/harness/presence", ANY, hub_workspace_agent_presence),
    Route("POST", "/ca/harness/sessions/embedded", ANY, hub_register_embedded_harness_session),
    Route("DELETE", "/ca/harness/sessions/embedded", ANY, hub_unregister_embedded_harness_session),
    Route("POST", "/ca/harness/web/start", OVERSEER, hub_web_harness_start),
    Route("GET", "/ca/harness/web/status", ANY, hub_web_harness_status),
    Route("POST", "/ca/harness/web/stop", OVERSEER, hub_web_harness_stop),
)
