"""Workspace agent presence (``crates/hub/src/bridge/presence.rs``): which harnesses are live in a
workspace, from the registrations plus the Claude Channel and the Grok leader. Hermes is not
reported (Rust has no field for it).

Not in Rust: **embedded registrations**. The dashboard runs harness CLIs in its own PTY panes and
registers each pane's pid here (``POST /ca/harness/sessions/embedded``). They live only in this
process's memory (no schema change), so a control restart forgets them and the dashboard
registers again. One counts for presence only while its pid is running and is the process that
was registered (same start time, so a reused pid does not count); a dead one is dropped on the
next read. Managed start and stop, and ``kill_prior_managed_pid``, read only the hub rows, so they
never see, kill or stop an embedded pane.
"""

from __future__ import annotations

import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass

from src.agents.harness import bridges, ids, processes
from src.agents.harness.managed import _fail
from src.agents.harness.stop import same_workspace
from src.agents.store import harness_sessions as hs
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute, trim
from src.shared.errors import JobError

PRESENCE_ALIASES = {
    "chat": ("chat", "codex"), "gemini": ("gemini", "agy"), "grok": ("grok",), "opencode": ("opencode",),
    "deepseek": ("deepseek",), "vibe": ("vibe",), "muse": ("muse",), "cursor": ("cursor",), "qwen": ("qwen",),
    "kimi": ("kimi",),
}
FIELDS = ("claude", "chat", "gemini", "grok", "opencode", "deepseek", "vibe", "muse", "cursor", "qwen", "kimi")


def registered_session_is_present(session: dict) -> bool:
    if session["state"] not in ("ready", "busy", "queued"):
        return False
    if session["mode"] == "managed":
        if session.get("pid_alive") is not None:
            return bool(session["pid_alive"])
        pid = session["managed_pid"]
        return pid is None or processes.is_pid_running(pid)
    return True


def any_managed_live(sessions: list[dict], workspace: str, aliases: tuple[str, ...]) -> bool:
    return any(s["harness"] in aliases and same_workspace(s["workspace"], workspace)
               and registered_session_is_present(s) for s in sessions)


def workspace_agent_presence(hub: Hub, workspace: str) -> dict:
    """``WorkspaceAgentPresence``: one boolean per harness, in Rust's field order. A live
    embedded pane (not in Rust) also makes its harness present."""
    try:
        sessions = hs.list_harness_sessions(hub)
    except StoreError as err:
        raise _fail(err) from None
    leader = bridges.grok_leader_status(workspace)
    out = {"claude": bool(bridges.fold("is_channel_session_live", False, workspace))}  # unwrap_or(false)
    for field in FIELDS[1:]:
        out[field] = any_managed_live(sessions, workspace, PRESENCE_ALIASES[field])
    out["grok"] = out["grok"] or bool(leader.get("leader_live") and leader.get("live_standalone") is not None)
    embedded = EMBEDDED.live_harnesses(workspace)
    for field in FIELDS:
        out[field] = out[field] or any(name in embedded for name in PRESENCE_ALIASES.get(field, (field,)))
    return out


# ---------------------------------------------------------------------------- embedded panes

EMBEDDED_LIMIT = 256  # live registrations kept at once
TEXT_LIMIT = 1024  # bytes of pane_id or agent_id
PATH_LIMIT = 4096  # bytes of a workspace path (PATH_MAX)
PID_MAX = 2**31 - 1


@dataclass(frozen=True)
class Embedded:
    id: str
    pane_id: str
    pid: int
    harness: str  # the canonical id (``codex`` is ``chat``)
    workspace: str
    agent_id: str | None
    started: str | None  # ``processes.process_start_ticks`` when registered


def _pid_is_the_registered_process(pid: int, started: str | None) -> bool:
    """Running (not a zombie) and, when its start time was read, the same process."""
    if not processes.is_pid_running(pid):
        return False
    return started is None or processes.process_start_ticks(pid) == started


class EmbeddedRegistry:
    """The dashboard's PTY panes, keyed by registration id. ``alive(pid, started)`` and
    ``start_of(pid)`` read ``/proc`` (``processes.PROC_ROOT``) unless a test passes its own."""

    def __init__(self, alive: Callable[[int, str | None], bool] | None = None,
                 start_of: Callable[[int], str | None] | None = None) -> None:
        self._alive = alive or _pid_is_the_registered_process
        self._start_of = start_of or processes.process_start_ticks
        self._lock = threading.Lock()
        self._rows: dict[str, Embedded] = {}

    def _prune(self) -> None:
        """Drop every registration whose process has ended (call with the lock held)."""
        for key, row in list(self._rows.items()):
            if not self._alive(row.pid, row.started):
                del self._rows[key]

    def register(self, pane_id: str, pid: int, harness: str, workspace: str, agent_id: str | None) -> dict:
        """``{id}``. A pane registered again replaces its earlier registration. A pid that is not
        running gets an id but is not kept, so a later process that reuses the pid is not taken
        for the pane."""
        if not trim(pane_id):
            raise JobError("pane_id must not be empty")
        for key, value, limit in (("pane_id", pane_id, TEXT_LIMIT), ("agent_id", agent_id or "", TEXT_LIMIT),
                                  ("workspace", workspace, PATH_LIMIT)):
            if len(value.encode("utf-8")) > limit:
                raise JobError(f"{key} must not exceed {limit} bytes")
        if not 1 <= pid <= PID_MAX:
            raise JobError(f"pid must be an integer from 1 to {PID_MAX}")
        try:
            canonical = ids.parse(harness)
        except StoreError as err:
            raise _fail(err) from None
        if not is_absolute(workspace):
            raise JobError("workspace must be an absolute path")
        row = Embedded(f"embedded-{secrets.token_hex(8)}", pane_id, pid, canonical, workspace, agent_id,
                       self._start_of(pid))
        with self._lock:
            self._prune()
            for key, old in list(self._rows.items()):
                if old.pane_id == pane_id:
                    del self._rows[key]
            if row.started is None and not self._alive(pid, None):
                return {"id": row.id}  # already ended: nothing to keep
            if len(self._rows) >= EMBEDDED_LIMIT:
                raise JobError(f"too many embedded sessions (at most {EMBEDDED_LIMIT})", 409)
            self._rows[row.id] = row
        return {"id": row.id}

    def unregister(self, registration_id: str) -> dict:
        """``{}``; an unknown or expired id is already gone."""
        with self._lock:
            self._rows.pop(registration_id, None)
        return {}

    def live(self) -> list[Embedded]:
        with self._lock:
            self._prune()
            return list(self._rows.values())

    def live_harnesses(self, workspace: str) -> set[str]:
        """The canonical harness ids with a live pane in ``workspace``."""
        return {row.harness for row in self.live() if same_workspace(row.workspace, workspace)}

    def clear(self) -> None:
        with self._lock:
            self._rows.clear()


EMBEDDED = EmbeddedRegistry()
