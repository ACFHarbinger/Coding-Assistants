"""Sync rows on the hub's audit chain (``HubStore::record_audit_for_sync``).

``store.audit.record_audit_event`` refuses while the sync lock is held, and sync writes its
rows exactly then, so this is a minimal private copy until the audit lane folds it in: it
requires the lock instead of refusing it, and appends through ``store.audit.insert_audit_event``.
"""

from __future__ import annotations

import sqlite3

from src.agents.store import audit, sync_lock
from src.agents.store.errors import StoreError, invalid as store_invalid
from src.agents.store.hub import Hub
from src.agents.sync.errors import invalid

SYNC_ROOT = "sync"


def _borrowed_record_audit_for_sync(
    hub: Hub, path: str, operation: str, process_json: str, content_hash: str | None = None,
) -> dict:
    """Append one ``audit_events`` row (root ``sync``) while this run holds the sync lock.

    Errors read as Rust's ``SyncError::Invalid(hub_error.to_string())``.
    """
    try:
        if not sync_lock.is_held(hub.data_dir):
            raise store_invalid("sync lock is required to record sync audit")
        conn = hub.conn
        conn.execute("BEGIN IMMEDIATE")  # take the write lock before reading the chain tip
        try:
            event = audit.insert_audit_event(conn, SYNC_ROOT, path, operation, process_json, content_hash)
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        conn.execute("COMMIT")
        return event
    except sqlite3.Error as error:
        raise invalid(str(StoreError("sqlite", str(error)))) from error
    except StoreError as error:
        raise invalid(str(error)) from error
