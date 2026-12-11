"""Sync rows on the hub's audit chain.

The write is ``store.audit.record_audit_for_sync``; this adapter only turns its errors into the
sync error the Rust callers make of them (``SyncError::Invalid(hub_error.to_string())``).
"""

from __future__ import annotations

import sqlite3

from src.agents.store import audit
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.sync.errors import invalid

SYNC_ROOT = "sync"


def record_sync_audit(
    hub: Hub, path: str, operation: str, process_json: str, content_hash: str | None = None,
) -> dict:
    """Append one ``audit_events`` row (root ``sync``) while this run holds the sync lock."""
    try:
        return audit.record_audit_for_sync(hub, SYNC_ROOT, path, operation, process_json, content_hash)
    except sqlite3.Error as error:
        raise invalid(str(StoreError("sqlite", str(error)))) from error
    except StoreError as error:
        raise invalid(str(error)) from error
