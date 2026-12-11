"""Start managed (``bridge/relaunch/managed.rs``, ``bridge/relaunch_claude.rs``, the Vibe start in
``harness/vibe_spawn.rs``).

A headless managed worker is a one-shot CLI run under a fresh ``managed-<uuid>`` id, registered
``queued`` with its pid. A worker that exits within ``IMMEDIATE_EXIT_GRACE`` is reported then
(``started`` on success, ``unavailable`` otherwise); a longer one is reaped in the background and
its row finished with the data dir the spawn used. Claude has no headless worker: its managed
start opens a Channel-connected terminal through the Claude bridge.

Errors are ``JobError`` with Rust's ``String`` texts; a store error keeps its own wording.
"""

from __future__ import annotations

import os
import time
import uuid
from collections.abc import Callable
from pathlib import Path

from src.agents.harness import bridges, ids, processes
from src.agents.harness.start import start_harness_owned
from src.agents.store import open_hub
from src.agents.store import harness_sessions as hs
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute
from src.shared.errors import JobError

IMMEDIATE_EXIT_GRACE = 0.75
CLAUDE_KILL_SETTLE = 0.3
CLAUDE_CHANNEL_WAIT_ATTEMPTS = 16
CLAUDE_CHANNEL_WAIT = 0.4


def fresh_managed_session_id() -> str:
    return f"managed-{uuid.uuid4()}"


def exit_detail(harness: str, returncode: int) -> str:
    if returncode >= 0:
        return f"{harness} managed worker exited immediately (exit code {returncode}). Retry Start managed."
    return f"{harness} managed worker exited immediately after a signal. Retry Start managed."


def _fail(err: Exception) -> JobError:
    """Rust's ``map_err(|e| e.to_string())``: the same text; a store error keeps its status."""
    if isinstance(err, JobError):
        return err
    if isinstance(err, StoreError):
        return err.job_error()
    return JobError(str(err), 400)


def _finish(data_dir: Path, harness: str, workspace: str, pid: int, returncode: int) -> None:
    """``finish_child``: a store failure is ignored, as in Rust."""
    try:
        with open_hub(data_dir) as hub:
            hs.finish_managed_harness_process(hub, harness, workspace, pid, returncode == 0)
    except StoreError:
        pass


def kill_prior_managed_pid(hub: Hub, harness: str, workspace: str, skip_self: bool = False) -> None:
    try:
        existing = hs.get_harness_session(hub, harness, workspace)
    except StoreError:
        return
    if existing is not None and (pid := existing["managed_pid"]) is not None:
        if not (skip_self and pid == os.getpid()):
            processes.kill_pid(pid)


def start_managed_harness(hub: Hub, harness_id: str, workspace: str, disk_session_id: str,
                          prompt: str) -> tuple[dict, dict]:
    """``start_managed_harness``: ``(HarnessStartResult, registration)``. ``disk_session_id`` is
    ignored on purpose: a caller's id may name someone else's transcript."""
    del disk_session_id
    try:
        harness = ids.parse(harness_id)
    except StoreError as err:
        raise _fail(err) from None
    if harness == "claude":
        raise JobError("Claude has no headless managed worker; Start managed must open a Channel-connected terminal")
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    if harness in bridges.START_MANAGED:
        return bridges.call(bridges.START_MANAGED[harness], hub, workspace, prompt)  # type: ignore[return-value]
    if harness == "vibe":
        return start_vibe_managed_harness(hub, workspace, prompt)

    session_id = fresh_managed_session_id()
    kill_prior_managed_pid(hub, harness, workspace)
    try:
        started, child = start_harness_owned({"harness": harness, "workspace": workspace, "session_id": session_id,
                                              "prompt": prompt})
        registration = hs.register_managed_harness_session_with_state(hub, harness, workspace, session_id,
                                                                      child.pid, "queued")
    except StoreError as err:
        raise _fail(err) from None
    return _settle(hub, harness, workspace, started, child, registration)


def _settle(hub: Hub, harness: str, workspace: str, started: dict, child: processes.Child,
            registration: dict) -> tuple[dict, dict]:
    """Wait ``IMMEDIATE_EXIT_GRACE`` for an early exit, else leave the reaper to finish the row."""
    data_dir, pid = hub.data_dir, child.pid
    returncode = child.wait_exit(IMMEDIATE_EXIT_GRACE)
    if returncode is None:
        if child.when_done(lambda code: _finish(data_dir, harness, workspace, pid, code)):
            return started, registration
        returncode = child.wait_exit(0)
    assert returncode is not None
    started = {**started, "pid": None}
    if returncode == 0:
        started["status"] = "started"
        started["detail"] = (f"{harness} managed startup completed; session is awaiting its first task before "
                             "capture starts.")
    else:
        _finish(data_dir, harness, workspace, pid, returncode)
        started["status"] = "unavailable"
        started["detail"] = exit_detail(harness, returncode)
    try:
        current = hs.get_harness_session(hub, harness, workspace)
    except StoreError as err:
        raise _fail(err) from None
    return started, current if current is not None else registration


def run_vibe_worker(workspace: str, prompt: str) -> int | None:
    """One Vibe turn, waited for; its durable transcript is the capture source, not stdout."""
    try:
        started, child = start_harness_owned({"harness": "vibe", "workspace": workspace, "session_id": None,
                                              "prompt": prompt})
    except StoreError as err:
        raise _fail(err) from None
    child.wait_exit(None)  # type: ignore[arg-type]
    return started["pid"]


def start_vibe_managed_harness(hub: Hub, workspace: str, prompt: str,
                               runner: Callable[[str, str], int | None] | None = None,
                               sessions_root: object = None) -> tuple[dict, dict]:
    """``start_vibe_managed_harness_from``: Vibe makes its own session id, so run one turn and
    register the UUID its ``meta.json`` reports (``bridges.latest_vibe_session_id_from``)."""
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    workspace = canonical(workspace)
    bridges.require("latest_vibe_session_id_from")  # an unported bridge refuses before the kill
    root = bridges.vibe_logs_root() if sessions_root is None else sessions_root  # Rust: before the kill
    kill_prior_managed_pid(hub, "vibe", workspace)
    pid = (runner or run_vibe_worker)(workspace, prompt)
    disk_id = bridges.latest_vibe_session_id_from(root, workspace, 200)
    if disk_id is None:
        raise JobError("vibe started but no matching session transcript was found; managed session not registered")
    try:
        registration = hs.register_managed_harness_session_with_state(hub, "vibe", workspace, disk_id, pid, "ready")
    except StoreError as err:
        raise _fail(err) from None
    return ({"harness": "vibe", "pid": pid, "status": "started",
             "detail": f"Vibe managed session started (session {disk_id})"}, registration)


def canonical(path: str) -> str:
    """``path.canonicalize().unwrap_or(path)``."""
    try:
        return os.path.realpath(path, strict=True)
    except (OSError, ValueError):
        return path


# ---------------------------------------------------------------------------- Claude (relaunch_claude.rs)


def _channel_live(workspace: str) -> bool:
    """``is_channel_session_live(ws).unwrap_or(false)``."""
    return bool(bridges.fold("is_channel_session_live", False, workspace))


def _claude_live_pid(workspace: str) -> int | None:
    """``list_active_claude_sessions().ok()?`` then the session's pid."""
    session = bridges.fold("active_claude_session", None, workspace)
    return None if session is None else session.get("pid")


def _register_claude_channel(hub: Hub, workspace: str, live: bool, fallback_pid: int | None) -> dict:
    session = bridges.fold("active_claude_session", None, workspace)
    disk_session_id = session["session_id"] if session is not None else f"channel:{int(time.time())}"
    pid = (session or {}).get("pid") or fallback_pid
    try:
        return hs.register_managed_harness_session_with_state(hub, "claude", workspace, disk_session_id, pid,
                                                              "ready" if live else "queued")
    except StoreError as err:
        raise _fail(err) from None


def start_managed_claude_channel(hub: Hub, workspace: str) -> tuple[dict, dict]:
    """Kill any prior Claude, open a Channel-connected terminal, wait for the Channel to come up."""
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    bridges.require("is_channel_session_live", "active_claude_session")
    if _channel_live(workspace):
        registration = _register_claude_channel(hub, workspace, True, None)
        return ({"harness": "claude", "pid": registration["managed_pid"], "status": "started",
                 "detail": "Channel-connected Claude Code session is already live for this workspace"}, registration)
    bridges.require("launch_claude_channel_session")  # an unported bridge refuses before the kill
    kill_prior_managed_pid(hub, "claude", workspace, skip_self=True)
    if (pid := _claude_live_pid(workspace)) is not None and pid != os.getpid():
        processes.kill_pid(pid)
        time.sleep(CLAUDE_KILL_SETTLE)
    terminal_pid = bridges.launch_claude_channel_session(hub, workspace)
    live = False
    for _ in range(CLAUDE_CHANNEL_WAIT_ATTEMPTS):
        if _channel_live(workspace):
            live = True
            break
        time.sleep(CLAUDE_CHANNEL_WAIT)
    live = live or _channel_live(workspace)
    registration = _register_claude_channel(hub, workspace, live, terminal_pid)  # type: ignore[arg-type]
    detail = ("Opened a Channel-connected Claude Code terminal; Channel session is live" if live else
              "Opened a Channel-connected Claude Code terminal; waiting for the Channel bridge to come up")
    return ({"harness": "claude", "pid": registration["managed_pid"], "status": "started" if live else "queued",
             "detail": detail}, registration)
