"""Seam to the provider bridges (``crates/hub/src/bridge/<harness>.rs`` and ``bridge/channels/*``).

The harness core (start, inject, relaunch, stop, presence) calls these per-harness functions, but
they belong to other lanes: transcript discovery and task delivery (P8 part 2 and later), the
Claude Channel and the Grok leader. Until a lane ports one, it answers
``JobError("not ported yet: <rust name>", 501)``; the core never turns that into a "not live" or
"no session" answer. Callers look the functions up on this module at call time, so a lane wires
its port by assigning it here (``bridges.latest_kimi_session_id = capture.kimi.latest_session_id``)
and tests patch them with ``mock.patch.object``.

Shapes the core expects:

| Function | Returns |
| --- | --- |
| ``active_claude_session(ws)`` | ``{"session_id", "pid"}`` of the live interactive Claude in ``ws``, or None |
| ``is_channel_session_live(ws)`` | bool |
| ``channel_bridge_pids(ws)`` | list of pids |
| ``launch_claude_channel_session(ws)`` | the terminal pid |
| ``grok_leader_status(ws)`` | ``GrokConnectResult`` dict (``leader_live``, ``live_standalone``, ...) |
| ``active_grok_session_for(ws)`` | ``{"session_id", "pid", "cwd", "opened_at"}`` or None |
| ``default_leader_socket()`` | path string |
| ``kill_managed_agy_process(pid)`` | bool |
| ``latest_<harness>_session_id(ws)`` | id or None |
| ``latest_vibe_session_id_from(root, ws, limit)``, ``vibe_logs_root()`` | id or None; a path |
| ``deliver_<harness>_task(hub, request)`` | ``HarnessInjectResult`` dict |
| ``start_<harness>_managed_harness(hub, ws, prompt)`` | ``(HarnessStartResult, registration)`` |
"""

from __future__ import annotations

from collections.abc import Callable

from src.shared.errors import JobError


def _not_ported(name: str) -> Callable[..., object]:
    def missing(*args: object, **kwargs: object) -> object:
        raise JobError(f"not ported yet: {name}", 501)

    missing.__name__ = name
    missing.__qualname__ = name
    return missing


# Claude (bridge/claude.rs, bridge/channels/claude/terminal.rs)
active_claude_session = _not_ported("list_active_claude_sessions")
is_channel_session_live = _not_ported("is_channel_session_live")
channel_bridge_pids = _not_ported("channel_bridge_pids")
launch_claude_channel_session = _not_ported("launch_claude_channel_session")

# Grok (bridge/grok.rs, bridge/channels/grok/leader.rs)
grok_leader_status = _not_ported("grok_leader_status")
active_grok_session_for = _not_ported("active_grok_session_for")
default_leader_socket = _not_ported("default_leader_socket")

# Gemini (bridge/channels/gemini/relaunch.rs)
kill_managed_agy_process = _not_ported("kill_managed_agy_process")

# Session discovery, one per harness (relaunch::latest_session_id's branches)
latest_grok_session_id = _not_ported("latest_grok_session_id")
latest_codex_thread_id = _not_ported("latest_codex_thread_id")
latest_gemini_session_id = _not_ported("latest_gemini_session_id")
latest_muse_session_id = _not_ported("latest_muse_session_id")
latest_cursor_session_id = _not_ported("latest_cursor_session_id")
latest_vibe_session_id = _not_ported("latest_vibe_session_id")
latest_qwen_session_id = _not_ported("latest_qwen_session_id")
latest_kimi_session_id = _not_ported("latest_kimi_session_id")
latest_hermes_session_id = _not_ported("latest_hermes_session_id")
latest_vibe_session_id_from = _not_ported("latest_vibe_session_id_from")
vibe_logs_root = _not_ported("vibe_logs_root")

# Task delivery to a live session (inject with is_task and not is_wake)
deliver_grok_task = _not_ported("deliver_grok_task")
deliver_muse_task = _not_ported("deliver_muse_task")
deliver_gemini_task = _not_ported("deliver_gemini_task")
deliver_claude_task = _not_ported("deliver_claude_task")
deliver_codex_task = _not_ported("deliver_codex_task")
deliver_cursor_task = _not_ported("deliver_cursor_task")
deliver_vibe_task = _not_ported("deliver_vibe_task")
deliver_qwen_task = _not_ported("deliver_qwen_task")
deliver_kimi_task = _not_ported("deliver_kimi_task")
deliver_hermes_task = _not_ported("deliver_hermes_task")

# Managed starts with a provider-assigned session id
start_cursor_managed_harness = _not_ported("start_cursor_managed_harness")
start_gemini_managed_harness = _not_ported("start_gemini_managed_harness")
start_kimi_managed_harness = _not_ported("start_kimi_managed_harness")
start_hermes_managed_harness = _not_ported("start_hermes_managed_harness")

# Harness id -> the name of its discovery or delivery function above.
LATEST_SESSION = {
    "grok": "latest_grok_session_id", "chat": "latest_codex_thread_id", "gemini": "latest_gemini_session_id",
    "muse": "latest_muse_session_id", "cursor": "latest_cursor_session_id", "vibe": "latest_vibe_session_id",
    "qwen": "latest_qwen_session_id", "kimi": "latest_kimi_session_id", "hermes": "latest_hermes_session_id",
}
DELIVER_TASK = {
    "grok": "deliver_grok_task", "muse": "deliver_muse_task", "gemini": "deliver_gemini_task",
    "claude": "deliver_claude_task", "chat": "deliver_codex_task", "cursor": "deliver_cursor_task",
    "vibe": "deliver_vibe_task", "qwen": "deliver_qwen_task", "kimi": "deliver_kimi_task",
    "hermes": "deliver_hermes_task",
}
START_MANAGED = {
    "cursor": "start_cursor_managed_harness", "gemini": "start_gemini_managed_harness",
    "kimi": "start_kimi_managed_harness", "hermes": "start_hermes_managed_harness",
}


def call(name: str, *args: object) -> object:
    """Call the bridge function ``name`` as currently wired."""
    return globals()[name](*args)
