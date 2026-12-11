"""The shared coordination log (``store/bus_entries.rs``, C15 / #330).

Agents append bus entries and task-board rows to ``bus_entries``; ``ca journal append --shared``
and ``ca journal list`` read and write it. A record is a dict with the ``BusEntryRecord`` fields,
in its order: ``id``, ``agent``, ``topic``, ``body``, ``created_at``, ``issue_ref``, ``task_id``.
"""

from __future__ import annotations

import uuid

from src.agents.store import sync_lock
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.text import opt_trimmed, trim

FIELDS = ("id", "agent", "topic", "body", "created_at", "issue_ref", "task_id")
DEFAULT_LIMIT = 50


def append_bus_entry(
    hub: Hub,
    agent: str,
    topic: str | None,
    body: str,
    issue_ref: str | None,
    task_id: str | None,
) -> dict:
    """Append one entry. A blank agent or body is refused; a blank topic is ``log``."""
    sync_lock.ensure_mutable(hub.data_dir)
    agent = trim(agent)
    if not agent:
        raise invalid("bus entry agent is required")
    if not trim(body):
        raise invalid("bus entry body must not be empty")
    record = {
        "id": str(uuid.uuid4()),
        "agent": agent,
        "topic": opt_trimmed(topic) or "log",
        "body": body,
        "created_at": now_rfc3339(),
        "issue_ref": opt_trimmed(issue_ref),
        "task_id": opt_trimmed(task_id),
    }
    hub.conn.execute(
        "INSERT INTO bus_entries(id, agent, topic, body, created_at, issue_ref, task_id)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        tuple(record[f] for f in FIELDS),
    )
    return record


def list_bus_entries(hub: Hub, flt: dict) -> list[dict]:
    """Entries newest first. ``flt`` is a ``BusEntryFilter``: ``agent``, ``topic``, ``issue_ref``,
    ``task_id`` (exact, trimmed, blank ignored), ``since`` (RFC 3339 lower bound on
    ``created_at``) and ``limit`` (an i64, default 50, at least 1). Every filter combines with AND.
    """
    clauses: list[str] = []
    values: list[str] = []
    for column in ("agent", "topic", "issue_ref", "task_id"):
        value = opt_trimmed(flt.get(column))
        if value is not None:
            clauses.append(f"{column} = ?{len(values) + 1}")
            values.append(value)
    since = opt_trimmed(flt.get("since"))
    if since is not None:
        clauses.append(f"created_at >= ?{len(values) + 1}")
        values.append(since)
    sql = "SELECT id, agent, topic, body, created_at, issue_ref, task_id FROM bus_entries"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
    limit = flt.get("limit")
    # Rust binds the limit as text, as every other value here.
    values.append(str(max(DEFAULT_LIMIT if limit is None else limit, 1)))
    return [dict(zip(FIELDS, row)) for row in hub.conn.execute(sql, values).fetchall()]
