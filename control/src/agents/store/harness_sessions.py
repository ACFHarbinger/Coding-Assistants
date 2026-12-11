"""Harness session registrations (``store/agents/sessions.rs``). Lane P8 owns this module.

Only the read ``system_snapshot`` needs is ported: ``list_harness_sessions`` returns the
stored rows. It does not yet parse ``mode`` and ``state`` (Rust fails the read on an unknown
value) or fill ``pid_alive`` (``reconcile_pids``). ``store/sessions.py`` is work sessions.
"""

from __future__ import annotations

from src.agents.store.hub import Hub

_FIELDS = (
    "harness", "workspace", "disk_session_id", "leader_socket", "registered_at", "mode", "state",
    "managed_pid", "writer_owner", "writer_acquired_at",
)


def list_harness_sessions(hub: Hub) -> list[dict]:
    """Every registration, newest first."""
    rows = hub.conn.execute(
        f"SELECT {', '.join(_FIELDS)} FROM harness_session_registrations ORDER BY registered_at DESC"
    ).fetchall()
    return [dict(zip(_FIELDS, row)) for row in rows]
