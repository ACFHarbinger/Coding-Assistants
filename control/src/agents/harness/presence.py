"""Workspace agent presence (``crates/hub/src/bridge/presence.rs``): which harnesses are live in a
workspace, from the registrations plus the Claude Channel and the Grok leader. Hermes is not
reported (Rust has no field for it).
"""

from __future__ import annotations

from src.agents.harness import bridges, processes
from src.agents.harness.managed import _fail
from src.agents.harness.stop import same_workspace
from src.agents.store import harness_sessions as hs
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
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


def _channel_live(workspace: str) -> bool:
    try:
        return bool(bridges.is_channel_session_live(workspace))
    except JobError:
        raise
    except Exception:  # noqa: BLE001  (Rust: unwrap_or(false))
        return False


def workspace_agent_presence(hub: Hub, workspace: str) -> dict:
    """``WorkspaceAgentPresence``: one boolean per harness, in Rust's field order."""
    try:
        sessions = hs.list_harness_sessions(hub)
    except StoreError as err:
        raise _fail(err) from None
    leader = bridges.grok_leader_status(workspace)
    out = {"claude": _channel_live(workspace)}
    for field in FIELDS[1:]:
        out[field] = any_managed_live(sessions, workspace, PRESENCE_ALIASES[field])
    out["grok"] = out["grok"] or bool(leader.get("leader_live") and leader.get("live_standalone") is not None)
    return out
