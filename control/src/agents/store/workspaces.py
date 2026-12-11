"""Saved named workspaces (``store/workspaces.rs``, U24 / #317)."""

from __future__ import annotations

import uuid

from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute, opt_trimmed, trim

MAX_NAME_BYTES = 120


def _validate_name(name: str) -> str:
    name = trim(name)
    if not name or len(name.encode("utf-8")) > MAX_NAME_BYTES:
        raise invalid("workspace name must be between 1 and 120 characters")
    return name


def _normalize_path(path: str) -> str:
    trimmed = trim(path)
    if not trimmed or not is_absolute(trimmed):
        raise invalid("workspace path must be an absolute path")
    if trimmed == "/":
        return "/"
    return trimmed.rstrip("/")


def _record(hub: Hub, row: tuple) -> dict:
    workspace_id, name, path, created_at = row
    linked = hub.conn.execute(
        "SELECT id, name FROM work_sessions WHERE workspace_id = ? ORDER BY created_at DESC LIMIT 1",
        (workspace_id,),
    ).fetchone()
    return {
        "id": workspace_id,
        "name": name,
        "path": path,
        "created_at": created_at,
        "linked_session_id": linked[0] if linked else None,
        "linked_session_name": linked[1] if linked else None,
    }


def _get(hub: Hub, workspace_id: str) -> dict | None:
    row = hub.conn.execute(
        "SELECT id, name, path, created_at FROM workspaces WHERE id = ?", (workspace_id,)
    ).fetchone()
    return None if row is None else _record(hub, row)


def list_workspaces(hub: Hub) -> list[dict]:
    rows = hub.conn.execute(
        "SELECT id, name, path, created_at FROM workspaces ORDER BY name COLLATE NOCASE, created_at"
    ).fetchall()
    return [_record(hub, row) for row in rows]


def _update(hub: Hub, workspace_id: str, name: str, path: str) -> dict:
    changed = hub.conn.execute(
        "UPDATE workspaces SET name = ?, path = ? WHERE id = ?", (name, path, workspace_id)
    ).rowcount
    found = _get(hub, workspace_id) if changed else None
    if found is None:
        raise not_found(workspace_id)
    return found


def save_workspace(
    hub: Hub,
    workspace_id: str | None,
    name: str,
    path: str,
    link_session_id: str | None = None,
) -> dict:
    """Create or update a saved workspace (``save_workspace``).

    With no id, saving a path that is already saved renames that row. ``link_session_id``
    points a work session at the workspace. The path is stored without trailing slashes.
    """
    name = _validate_name(name)
    path = _normalize_path(path)
    workspace_id = opt_trimmed(workspace_id)
    if workspace_id is not None:
        record = _update(hub, workspace_id, name, path)
    else:
        row = hub.conn.execute(
            "SELECT id, name, path, created_at FROM workspaces WHERE path = ?", (path,)
        ).fetchone()
        if row is not None:
            record = _update(hub, row[0], name, path)
        else:
            new_id, created_at = str(uuid.uuid4()), now_rfc3339()
            hub.conn.execute(
                "INSERT INTO workspaces(id, name, path, created_at) VALUES (?, ?, ?, ?)",
                (new_id, name, path, created_at),
            )
            record = _record(hub, (new_id, name, path, created_at))
    session_id = opt_trimmed(link_session_id)
    if session_id is not None:
        set_work_session_workspace(hub, session_id, record["id"])
    found = _get(hub, record["id"])
    if found is None:
        raise not_found(record["id"])
    return found


def delete_workspace(hub: Hub, workspace_id: str) -> None:
    """Delete a saved workspace and unlink the work sessions that pointed at it."""
    workspace_id = trim(workspace_id)
    if not workspace_id:
        raise invalid("workspace id is required")
    hub.conn.execute("UPDATE work_sessions SET workspace_id = NULL WHERE workspace_id = ?", (workspace_id,))
    if hub.conn.execute("DELETE FROM workspaces WHERE id = ?", (workspace_id,)).rowcount == 0:
        raise not_found(workspace_id)


def get_work_session(hub: Hub, session_id: str) -> dict | None:
    row = hub.conn.execute(
        "SELECT id, name, created_at, workspace_id FROM work_sessions WHERE id = ?", (session_id,)
    ).fetchone()
    if row is None:
        return None
    members = [
        r[0]
        for r in hub.conn.execute(
            "SELECT agent_id FROM work_session_members WHERE session_id = ? ORDER BY agent_id", (row[0],)
        )
    ]
    return {"id": row[0], "name": row[1], "created_at": row[2], "member_ids": members, "workspace_id": row[3]}


def set_work_session_workspace(hub: Hub, session_id: str, workspace_id: str | None) -> dict:
    """Point a work session at a saved workspace, or clear it (``set_work_session_workspace``)."""
    if get_work_session(hub, session_id) is None:
        raise not_found(session_id)
    workspace_id = opt_trimmed(workspace_id)
    if workspace_id is not None:
        if _get(hub, workspace_id) is None:
            raise not_found(workspace_id)
        hub.conn.execute("UPDATE work_sessions SET workspace_id = ? WHERE id = ?", (workspace_id, session_id))
    else:
        hub.conn.execute("UPDATE work_sessions SET workspace_id = NULL WHERE id = ?", (session_id,))
    found = get_work_session(hub, session_id)
    if found is None:
        raise not_found(session_id)
    return found
