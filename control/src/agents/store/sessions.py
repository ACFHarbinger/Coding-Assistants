"""Work sessions (``store/agents/work_sessions.rs`` and the session half of ``agents/mod.rs``).

``get_work_session`` is lane P4's (``store/workspaces.py``) and is used as it is.
"""

from __future__ import annotations

import uuid

from src.agents.store.agents import list_agents
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.text import trim
from src.agents.store.workspaces import get_work_session

MAX_NAME_BYTES = 120

__all__ = [
    "add_work_session_member",
    "create_work_session",
    "get_work_session",
    "is_session_member",
    "list_work_sessions",
]


def create_work_session(
    hub: Hub, name: str, members: list[str] | None = None, workspace_id: str | None = None
) -> dict:
    """``create_work_session_with_members_in_workspace``.

    ``members`` is the whole first roster (it may be empty); ``None`` copies the current team.
    A failed create leaves no row.
    """
    name = trim(name)
    if not name or len(name.encode("utf-8")) > MAX_NAME_BYTES:
        raise invalid("work session name must be between 1 and 120 characters")
    if workspace_id is not None:
        workspace_id = trim(workspace_id) or None
    if workspace_id is not None:
        exists = hub.conn.execute("SELECT EXISTS(SELECT 1 FROM workspaces WHERE id = ?)", (workspace_id,)).fetchone()[0]
        if not exists:
            raise not_found(workspace_id)
    session_id, created_at = str(uuid.uuid4()), now_rfc3339()
    conn = hub.conn
    conn.execute("BEGIN")
    try:
        conn.execute(
            "INSERT INTO work_sessions(id, name, created_at, workspace_id) VALUES (?, ?, ?, ?)",
            (session_id, name, created_at, workspace_id),
        )
        if members is not None:
            for member in members:
                member = trim(member)
                if not member:
                    raise invalid("work-session member must not be empty")
                if not conn.execute("SELECT EXISTS(SELECT 1 FROM agents WHERE id = ?)", (member,)).fetchone()[0]:
                    raise not_found(member)
                conn.execute(
                    "INSERT OR IGNORE INTO work_session_members(session_id, agent_id, created_at) VALUES (?, ?, ?)",
                    (session_id, member, created_at),
                )
        else:
            conn.execute(
                "INSERT INTO work_session_members(session_id, agent_id, created_at)"
                " SELECT ?, id, ? FROM agents WHERE team_member = 1",
                (session_id, created_at),
            )
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
    found = get_work_session(hub, session_id)
    if found is None:
        raise not_found(session_id)
    return found


def list_work_sessions(hub: Hub) -> list[dict]:
    """Newest first."""
    ids = [r[0] for r in hub.conn.execute("SELECT id FROM work_sessions ORDER BY created_at DESC")]
    return [s for s in (get_work_session(hub, i) for i in ids) if s is not None]


def add_work_session_member(hub: Hub, session_id: str, agent_id: str) -> dict:
    """Add a known agent to a session; adding a member twice changes nothing."""
    if get_work_session(hub, session_id) is None:
        raise not_found(session_id)
    if not any(agent["id"] == agent_id for agent in list_agents(hub)):
        raise not_found(agent_id)
    hub.conn.execute(
        "INSERT OR IGNORE INTO work_session_members(session_id, agent_id, created_at) VALUES (?, ?, ?)",
        (session_id, agent_id, now_rfc3339()),
    )
    found = get_work_session(hub, session_id)
    if found is None:
        raise not_found(session_id)
    return found


def is_session_member(hub: Hub, session_id: str, agent_id: str) -> bool:
    return hub.conn.execute(
        "SELECT 1 FROM work_session_members WHERE session_id = ? AND agent_id = ?", (session_id, agent_id)
    ).fetchone() is not None
