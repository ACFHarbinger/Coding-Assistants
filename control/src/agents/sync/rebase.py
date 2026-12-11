"""Fork-aware audit rebase (``rebase.rs``).

After a download, the local and the staged remote ``hub.db`` may each have audit rows the other
lacks. When the two forks observed different paths, the remote rows are replayed onto the local
chain and a ``sync-resolution`` row names both old heads. Same-path forks stay for review.
Only runs while this run holds the sync lock.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from src.agents.store import audit, open_hub, sync_lock
from src.agents.store.errors import StoreError
from src.agents.store.hub import BUSY_TIMEOUT_MS, Hub
from src.agents.sync.audit import _borrowed_record_audit_for_sync
from src.agents.sync.errors import invalid

REPLAY_PROCESS_JSON = '{"kind":"sync-rebase-replay"}'


@dataclass(frozen=True)
class AuditObservation:
    event_hash: str
    previous_hash: str | None
    path: str
    content_hash: str | None
    operation: str


def decide_fork(local_after: list[AuditObservation], remote_after: list[AuditObservation]) -> tuple:
    """``("fast-forward",)``, ``("rebase", local_head, remote_head)`` or ``("review", reason)``."""
    if not remote_after or not local_after:
        return ("fast-forward",)
    local_paths = {row.path for row in local_after}
    remote_paths = {row.path for row in remote_after}
    for path in sorted(local_paths & remote_paths):
        local_hash = next(row.content_hash for row in local_after if row.path == path)
        remote_hash = next(row.content_hash for row in remote_after if row.path == path)
        if local_hash != remote_hash:
            return ("review", "same-path-fork")
    return ("rebase", local_after[-1].event_hash, remote_after[-1].event_hash)


def after_shared(events: list[AuditObservation], shared_head: str | None) -> list[AuditObservation]:
    if shared_head is None:
        return events
    for index, row in enumerate(events):
        if row.event_hash == shared_head:
            return events[index + 1:]
    return events


def shared_head(local: list[AuditObservation], remote: list[AuditObservation]) -> str | None:
    last = None
    for left, right in zip(local, remote):
        if left.event_hash != right.event_hash:
            break
        last = left.event_hash
    return last


def _observations(conn: sqlite3.Connection) -> list[AuditObservation]:
    """``observations_from_store``: every audit row, in ``list_audit_events`` order."""
    return [AuditObservation(row["event_hash"], row["previous_hash"], row["path"], row["content_hash"],
                             row["operation"]) for row in audit.list_audit_events(conn)]


def rebase_onto_local(hub: Hub, remote_after: list[AuditObservation], local_head: str, remote_head: str) -> dict:
    """Replay the remote rows onto the locked local chain, then the ``sync-resolution`` row."""
    if not sync_lock.is_held(hub.data_dir):
        raise invalid("sync lock is required for rebase")
    for row in remote_after:
        _borrowed_record_audit_for_sync(hub, row.path, row.operation, REPLAY_PROCESS_JSON, row.content_hash)
    # Rust formats this text by hand (not serde), in this field order.
    payload = f'{{"kind":"sync-resolution","local_head":"{local_head}","remote_head":"{remote_head}"}}'
    return _borrowed_record_audit_for_sync(hub, "sync-resolution", "sync-resolution", payload, None)


def _looks_like_sqlite(path: Path) -> bool:
    try:
        with open(path, "rb") as handle:
            return handle.read(15) == b"SQLite format 3"
    except OSError:
        return False


def _open_read_only(data_dir: Path) -> sqlite3.Connection:
    """``HubStore::open_existing_read_only``: no migration, no writes."""
    db = data_dir / "hub.db"
    if not db.is_file():
        raise StoreError("not_found", f"no hub.db under {data_dir}")
    conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=BUSY_TIMEOUT_MS / 1000)
    conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
    return conn


def try_rebase_homes(local: Path, remote: Path) -> dict | None:
    """Rebase ``local``'s audit chain over ``remote``'s when both are SQLite hubs and forked."""
    local, remote = Path(local), Path(remote)
    if not sync_lock.is_held(local):
        return None
    if not _looks_like_sqlite(local / "hub.db") or not _looks_like_sqlite(remote / "hub.db"):
        return None
    try:
        hub = open_hub(local)
    except StoreError as error:
        raise invalid(str(error)) from error
    try:
        try:
            remote_conn = _open_read_only(remote)
            try:
                remote_events = _observations(remote_conn)
            finally:
                remote_conn.close()
            local_events = _observations(hub.conn)
        except sqlite3.Error as error:
            raise invalid(str(StoreError("sqlite", str(error)))) from error
        except StoreError as error:
            raise invalid(str(error)) from error
        shared = shared_head(local_events, remote_events)
        local_after = after_shared(local_events, shared)
        remote_after = after_shared(remote_events, shared)
        decision = decide_fork(local_after, remote_after)
        if decision[0] == "rebase":
            return rebase_onto_local(hub, remote_after, decision[1], decision[2])
        return None
    finally:
        hub.close()
