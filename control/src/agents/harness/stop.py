"""Stop managed (``crates/hub/src/bridge/stop.rs``): kill the process that backs liveness for a
harness in a workspace, then mark its rows ``stopped``. Never relaunches.

Claude's stored pid is the terminal emulator, not the session, so Claude kills the live session
and its Channel bridge processes instead (both through the Claude bridge).
"""

from __future__ import annotations

import os
from pathlib import PurePosixPath

from src.agents.harness import bridges, ids, processes
from src.agents.harness.managed import _fail, canonical
from src.agents.store import harness_sessions as hs
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute
from src.shared.errors import JobError

ALIASES = {"chat": ("chat", "codex"), "gemini": ("gemini", "agy")}


def aliases(harness: str) -> tuple[str, ...]:
    """The stored ``harness`` names one canonical id covers."""
    return ALIASES.get(harness, (harness,))


def same_workspace(registered: str, requested: str) -> bool:
    """Rust's ``PathBuf`` equality after ``canonicalize().unwrap_or(path)``: by components, so a
    trailing slash, a ``.`` or a doubled leading slash does not matter for a path that does not
    exist."""
    return _components(canonical(registered)) == _components(canonical(requested))


def _components(path: str) -> tuple[str, ...]:
    """``Path::components``: like ``PurePosixPath.parts``, but a leading ``//`` is one root."""
    parts = PurePosixPath(path).parts
    return ("/", *parts[1:]) if parts and parts[0] == "//" else parts


def matching_rows(sessions: list[dict], harness: str, workspace: str) -> list[dict]:
    names = aliases(harness)
    return [row for row in sessions if row["harness"] in names and same_workspace(row["workspace"], workspace)]


def terminate(harness: str, pid: int) -> bool:
    """Kill ``pid`` unless it is this server; Gemini goes through the agy-aware kill."""
    if pid == os.getpid():
        return False
    if harness == "gemini":
        return bool(bridges.kill_managed_agy_process(pid))
    return processes.kill_pid(pid)


def mark_rows_stopped(hub: Hub, rows: list[dict]) -> None:
    for row in rows:
        try:
            hs.mark_harness_session_stopped(hub, row["harness"], row["workspace"])
        except StoreError:
            pass


def _listed(hub: Hub) -> list[dict]:
    try:
        return hs.list_harness_sessions(hub)
    except StoreError as err:
        raise _fail(err) from None


def stop_claude(hub: Hub, workspace: str) -> dict:
    bridges.require("active_claude_session", "channel_bridge_pids")
    rows = matching_rows(_listed(hub), "claude", workspace)
    killed: list[int] = []
    # Rust: ``if let Ok(...)`` on both lookups; a failed lookup is skipped, not an error.
    session = bridges.fold("active_claude_session", None, workspace)
    if session is not None and session.get("pid") is not None and terminate("claude", session["pid"]):
        killed.append(session["pid"])
    for pid in bridges.fold("channel_bridge_pids", [], workspace):
        if terminate("claude", pid):
            killed.append(pid)
    if not killed:
        raise JobError("nothing honestly live to kill for claude in this workspace (Channel session is the signal; "
                       "the stored terminal-emulator pid is not)")
    mark_rows_stopped(hub, rows)
    return {"harness": "claude", "killed_pids": killed,
            "detail": "Stopped the live Claude Channel session for this workspace"}


def stop_pid_backed(hub: Hub, harness: str, workspace: str) -> dict:
    if harness == "grok":
        bridges.require("active_grok_session_for")  # checked before the row pids are killed
    rows = matching_rows(_listed(hub), harness, workspace)
    killed: list[int] = []
    for row in rows:
        if (pid := row["managed_pid"]) is not None and terminate(harness, pid):
            killed.append(pid)
    if harness == "grok":
        live = bridges.active_grok_session_for(workspace)
        if live is not None and live["pid"] not in killed and terminate(harness, live["pid"]):
            killed.append(live["pid"])
    if not killed:
        raise JobError(f"nothing honestly live to kill for {harness} in this workspace")
    mark_rows_stopped(hub, rows)
    return {"harness": harness, "killed_pids": killed, "detail": f"Stopped the live {harness} session for this workspace"}


def stop_managed_harness(hub: Hub, harness_id: str, workspace: str) -> dict:
    """``StopManagedOutcome``: ``{harness, killed_pids, detail}``."""
    try:
        harness = ids.parse(harness_id)
    except StoreError as err:
        raise _fail(err) from None
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    if harness == "claude":
        return stop_claude(hub, workspace)
    return stop_pid_backed(hub, harness, workspace)
