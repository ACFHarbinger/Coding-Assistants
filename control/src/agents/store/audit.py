"""The audit hash chain (``policies/audit_events.rs``, ``policies/settings_audit.rs``).

One chain, ``audit_events``, in rowid order. ``fixtures/golden/audit/algorithm.md`` has the
hash rules. Every writer appends through ``insert_audit_event`` inside its own transaction
(wake resolutions, Danger purges, settings and role changes); reviewers then approve or
quarantine rows with ``set_audit_status``, which is outside the hash. Routes:
``routes/audit.py``.
"""

from __future__ import annotations

import hashlib
import sqlite3
import uuid

from src.agents.store import sync_lock
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

SETTINGS_AUDIT_ROOT = "settings"
STATUSES = ("approved", "quarantined", "pending")
_COLUMNS = (
    "id, root_path, path, operation, observed_at, process_json, content_hash, "
    "previous_hash, event_hash, status"
)
_FIELDS = tuple(c.strip() for c in _COLUMNS.split(","))


def event_hash(event: dict) -> str:
    """SHA-256 of the compact, key-sorted JSON of the eight hashed fields."""
    canonical = {
        key: event[key]
        for key in (
            "id",
            "root_path",
            "path",
            "operation",
            "observed_at",
            "process_json",
            "content_hash",
            "previous_hash",
        )
    }
    return hashlib.sha256(to_compact(canonical).encode("utf-8")).hexdigest()


def insert_audit_event(
    conn: sqlite3.Connection,
    root_path: str,
    path: str,
    operation: str,
    process_json: str,
    content_hash: str | None,
) -> dict:
    """Append one row inside the caller's transaction (``insert_audit_event``)."""
    if not trim(operation) or not trim(process_json):
        raise invalid("audit operation and process metadata are required")
    row = conn.execute("SELECT event_hash FROM audit_events ORDER BY rowid DESC LIMIT 1").fetchone()
    event = {
        "id": str(uuid.uuid4()),
        "root_path": root_path,
        "path": path,
        "operation": operation,
        "observed_at": now_rfc3339(),
        "process_json": process_json,
        "content_hash": content_hash,
        "previous_hash": row[0] if row else None,
    }
    event["event_hash"] = event_hash(event)
    event["status"] = "pending"
    conn.execute(
        "INSERT INTO audit_events(id, root_path, path, operation, observed_at, process_json,"
        " content_hash, previous_hash, event_hash, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')",
        tuple(event[f] for f in _FIELDS[:9]),
    )
    return {f: event[f] for f in _FIELDS}


def record_audit_event(
    hub: Hub,
    root_path: str,
    path: str,
    operation: str,
    process_json: str,
    content_hash: str | None = None,
) -> dict:
    """``HubStore::record_audit_event``: refused while a sync run holds the lock.

    Rust uses a deferred transaction; ``BEGIN IMMEDIATE`` takes the write lock before reading
    the chain tip, so two writers wait for each other instead of one failing.
    """
    sync_lock.ensure_mutable(hub.data_dir)
    conn = hub.conn
    conn.execute("BEGIN IMMEDIATE")
    try:
        event = insert_audit_event(conn, root_path, path, operation, process_json, content_hash)
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
    return event


def record_audit_for_sync(
    hub: Hub,
    root_path: str,
    path: str,
    operation: str,
    process_json: str,
    content_hash: str | None = None,
) -> dict:
    """``HubStore::record_audit_for_sync``: the one audit write that needs the sync lock held.

    Sync writes its rows while it holds the lock, which ``record_audit_event`` refuses.
    """
    if not sync_lock.is_held(hub.data_dir):
        raise invalid("sync lock is required to record sync audit")
    conn = hub.conn
    conn.execute("BEGIN IMMEDIATE")  # as record_audit_event: take the write lock before the tip
    try:
        event = insert_audit_event(conn, root_path, path, operation, process_json, content_hash)
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
    return event


def set_audit_status(conn: sqlite3.Connection, event_id: str, status: str) -> None:
    if status not in STATUSES:
        raise invalid(f"unknown audit status: {status}")
    changed = conn.execute("UPDATE audit_events SET status = ? WHERE id = ?", (status, event_id)).rowcount
    if changed == 0:
        raise not_found(f"audit event {event_id}")


def list_audit_events(conn: sqlite3.Connection, pending_only: bool = False) -> list[dict]:
    """The chain in rowid order (``AuditEvent`` field order); only pending rows if asked."""
    where = " WHERE status = 'pending'" if pending_only else ""
    rows = conn.execute(f"SELECT {_COLUMNS} FROM audit_events{where} ORDER BY rowid").fetchall()
    return [dict(zip(_FIELDS, row)) for row in rows]


def get_audit_event(conn: sqlite3.Connection, event_id: str) -> dict:
    """``get_audit_event``: one row, or ``not found: audit event <id>``."""
    row = conn.execute(f"SELECT {_COLUMNS} FROM audit_events WHERE id = ?", (event_id,)).fetchone()
    if row is None:
        raise not_found(f"audit event {event_id}")
    return dict(zip(_FIELDS, row))


def list_settings_audit_events(conn: sqlite3.Connection) -> list[dict]:
    """``list_settings_audit_events``: the rows whose ``root_path`` is ``settings``."""
    return [event for event in list_audit_events(conn) if event["root_path"] == SETTINGS_AUDIT_ROOT]


def verify_audit_chain(conn: sqlite3.Connection) -> int:
    """``HubStore::verify_audit_chain``: the row count, or the first broken link."""
    previous = None
    events = list_audit_events(conn)
    for event in events:
        if event["previous_hash"] != previous:
            raise invalid(f"audit chain link broken at {event['id']}")
        if event_hash(event) != event["event_hash"]:
            raise invalid(f"audit event hash mismatch at {event['id']}")
        previous = event["event_hash"]
    return len(events)


def record_settings_audit_event(hub: Hub, field: str, scope: str, action: str) -> dict:
    """A settings change on the shared chain, written then marked ``approved``."""
    process_json = to_compact({"field": field, "scope": scope})
    event = record_audit_event(hub, SETTINGS_AUDIT_ROOT, field, action, process_json)
    set_audit_status(hub.conn, event["id"], "approved")
    return {**event, "status": "approved"}
