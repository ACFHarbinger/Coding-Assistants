"""Memory retention and the Danger purges (``store/messages/wakes.rs``, ``store/danger.rs``).

* ``purge_stale_memories`` hard-deletes memories already marked stale (M5 retention).
* ``mark_short_term_stale_older_than`` marks old short-term memories stale (soft retention).
* The three workspace purges hard-delete a workspace's transcript, memories or both, and
  write one approved settings audit row in the same transaction: a purge never commits
  without its audit row, and the combined purge is one unit.

Rust runs the purges in a deferred transaction; here they take ``BEGIN IMMEDIATE``, as
``audit.record_audit_event`` does, so two writers wait instead of one failing.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta

from src.agents.store.audit import SETTINGS_AUDIT_ROOT, insert_audit_event
from src.agents.store.clock import now_ns, rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

_PURGE_TABLES = ("messages", "memories")
# chrono's Duration::hours panics past i64::MAX milliseconds; Rust's command then fails.
_MAX_HOURS = 2_562_047_788_015  # i64::MAX // 3_600_000
_YEAR_ONE_NS = -62_135_596_800 * 1_000_000_000  # 0001-01-01T00:00:00Z


def purge_stale_memories(hub: Hub) -> int:
    """Delete every memory marked stale; the number deleted."""
    return hub.conn.execute("DELETE FROM memories WHERE stale = 1").rowcount


def _utc_text(ns: int) -> str:
    """``to_rfc3339`` for any year from 1 on, with the year zero-padded as chrono pads it."""
    seconds, nanos = divmod(ns, 1_000_000_000)
    dt = datetime(1970, 1, 1, tzinfo=UTC) + timedelta(seconds=seconds)
    base = f"{dt.year:04d}-{dt.month:02d}-{dt.day:02d}T{dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"
    if nanos == 0:
        frac = ""
    elif nanos % 1_000_000 == 0:
        frac = f".{nanos // 1_000_000:03d}"
    elif nanos % 1_000 == 0:
        frac = f".{nanos // 1_000:06d}"
    else:
        frac = f".{nanos:09d}"
    return f"{base}{frac}+00:00"


def mark_short_term_stale_older_than(hub: Hub, max_age_hours: int) -> int:
    """Mark short-term memories created before now minus ``max_age_hours`` as stale."""
    if max_age_hours < 0:
        raise invalid("max_age_hours must be >= 0")
    if max_age_hours > _MAX_HOURS:
        raise invalid("max_age_hours is out of range")  # chrono's Duration::hours panics here
    cutoff_ns = now_ns() - max_age_hours * 3_600_000_000_000
    # Before year 1 the cutoff is older than any stored time; chrono writes a signed year,
    # which compares below every digit just as this does.
    cutoff = _utc_text(cutoff_ns) if cutoff_ns >= _YEAR_ONE_NS else "-0001-01-01T00:00:00+00:00"
    return hub.conn.execute(
        "UPDATE memories SET stale = 1, updated_at = ?"
        " WHERE tier = 'short_term' AND stale = 0 AND created_at < ?",
        (rfc3339(now_ns()), cutoff),
    ).rowcount


def workspace_purge_paths(workspace: str) -> list[str]:
    """The path as given, plus its canonical form when that differs (symlinked checkouts)."""
    try:
        resolved = os.path.realpath(workspace, strict=True)
    except OSError:
        return [workspace]
    return [workspace, resolved] if resolved != workspace else [workspace]


def _delete_where_workspace(hub: Hub, table: str, workspace: str) -> int:
    assert table in _PURGE_TABLES  # fixed per call site, never caller input
    return sum(
        hub.conn.execute(f"DELETE FROM {table} WHERE workspace_path = ?", (path,)).rowcount
        for path in workspace_purge_paths(workspace)
    )


def _purge(hub: Hub, workspace: str, tables: tuple[str, ...], field: str, operation) -> tuple[int, ...]:
    conn = hub.conn
    conn.execute("BEGIN IMMEDIATE")
    try:
        counts = tuple(_delete_where_workspace(hub, table, workspace) for table in tables)
        process_json = to_compact({"field": field, "scope": workspace})
        event = insert_audit_event(conn, SETTINGS_AUDIT_ROOT, field, operation(*counts), process_json, None)
        if conn.execute("UPDATE audit_events SET status = 'approved' WHERE id = ?", (event["id"],)).rowcount == 0:
            raise not_found(f"audit event {event['id']}")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
    return counts


def purge_messages_in_workspace_with_audit(hub: Hub, workspace: str) -> int:
    """Hard-delete the workspace transcript (every kind and status) with its audit row."""
    return _purge(hub, workspace, ("messages",), "transcript", lambda n: f"purge:{n}")[0]


def purge_memories_in_workspace_with_audit(hub: Hub, workspace: str) -> int:
    """Hard-delete the workspace memories (all tiers, stale or not) with its audit row."""
    return _purge(hub, workspace, ("memories",), "memory", lambda n: f"purge:{n}")[0]


def purge_workspace_data_with_audit(hub: Hub, workspace: str) -> tuple[int, int]:
    """Hard-delete transcript and memories with one audit row, as one transaction."""
    messages, memories = _purge(
        hub, workspace, ("messages", "memories"), "workspace-data",
        lambda m, n: f"purge:messages={m},memories={n}",
    )
    return messages, memories


def workspace_path(workspace: str) -> str:
    """The Tauri danger commands' check: the trimmed path, refused when empty."""
    trimmed = trim(workspace)
    if not trimmed:
        raise invalid_workspace()
    return trimmed


class EmptyWorkspace(ValueError):
    """``workspace must not be empty`` (a plain ``Err(String)`` in Tauri, not a HubError)."""


def invalid_workspace() -> EmptyWorkspace:
    return EmptyWorkspace("workspace must not be empty")
