"""The sync plan and the owner-started run (``plan.rs``).

The plan holds category counts only: no secret file names, tokens or absolute paths. A run takes
the hub lock, transfers an encrypted snapshot over ``FsDrive`` and appends a history line.
``start_persisted`` (the desktop and route path) leaves the lock held, even when the run fails,
until ``hub_sync_cancel`` releases it; ``run_locked`` releases it on return.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

from src.agents.store import sync_lock
from src.agents.sync import auth, credentials, history, ops, snapshot, trust
from src.agents.sync.drive import DriveClient, FsDrive
from src.agents.sync.errors import SyncError, invalid
from src.agents.sync.key import CloudSyncKey
from src.agents.sync.merge import LIVE_DB_WARNING
from src.agents.sync.types import SyncConfig, SyncResult, classify, parse_blob_id

DriveFactory = Callable[[Path], DriveClient]


def select_provider(drive: bool, firebase: bool, supabase: bool, onedrive: bool, dropbox: bool) -> tuple[bool, str]:
    """The first connected provider, in Rust's order."""
    for connected, name in ((drive, "google-drive"), (firebase, "firebase"), (supabase, "supabase"),
                            (onedrive, "onedrive"), (dropbox, "dropbox")):
        if connected:
            return True, name
    return False, "none"


def _read_last_verified(home: Path) -> tuple[str | None, str | None] | None:
    """``(schema_version, base)`` from ``sync/last-verified.json``; None when unreadable."""
    try:
        value = json.loads((home / "sync" / "last-verified.json").read_bytes())
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(value, dict):
        return None
    schema, base = value.get("schema_version"), value.get("base")
    if (schema is not None and not isinstance(schema, str)) or (base is not None and not isinstance(base, str)):
        return None
    return schema, base


def count_categories(home: Path) -> dict[str, int]:
    """Files per category under the hub home (symlinks skipped), sorted by category name."""
    from src.agents.sync.types import walk_files  # noqa: PLC0415 — keeps the import list short

    counts: dict[str, int] = {}
    for relative in walk_files(home):
        category = classify(relative)
        counts[category] = counts.get(category, 0) + 1
    return dict(sorted(counts.items()))


def build_plan(home: Path, local_schema: int, action: str) -> dict:
    home = Path(home)
    connected, provider = select_provider(
        credentials.resolve(auth.REFRESH_TOKEN_KEY) is not None,
        credentials.resolve(auth.FIREBASE_REFRESH_TOKEN_KEY) is not None,
        credentials.resolve(auth.SUPABASE_ACCESS_TOKEN_KEY) is not None,
        credentials.resolve(auth.ONEDRIVE_REFRESH_TOKEN_KEY) is not None,
        credentials.resolve(auth.DROPBOX_ACCESS_TOKEN_KEY) is not None,
    )
    last = _read_last_verified(home)
    replica_schema = last[0] if last else None
    last_verified_base = None
    if last and last[1] is not None:
        try:
            last_verified_base = parse_blob_id(last[1])
        except SyncError:
            last_verified_base = None
    local = str(local_schema)
    schema_warning = None
    if replica_schema is not None and replica_schema != local:
        schema_warning = f"hub schema mismatch: local {local}, replica {replica_schema}"
    return {
        "action": action,
        "account_connected": connected,
        "provider": provider,
        "local_schema": local,
        "replica_schema": replica_schema,
        "schema_warning": schema_warning,
        "last_verified_base": last_verified_base,
        "category_counts": count_categories(home),
        "lock_held": sync_lock.is_held(home),
        "errors": [],
    }


def run_locked(home: Path, local_schema: int, action: str, drive_factory: DriveFactory = FsDrive.open_local) -> dict:
    """Owner-started run that releases the lock on return (the CLI path)."""
    if action == "preview":
        raise invalid("preview does not take the hub lock")
    with sync_lock.SyncLockGuard(home, action):
        return _finish_run(Path(home), local_schema, action, drive_factory)


def start_persisted(home: Path, local_schema: int, action: str, drive_factory: DriveFactory = FsDrive.open_local) -> dict:
    """Desktop start: the lock stays held until ``sync_lock.release``."""
    if action == "preview":
        raise invalid("preview does not take the hub lock")
    sync_lock.acquire_persisted(Path(home), action)
    return _finish_run(Path(home), local_schema, action, drive_factory)


def _finish_run(home: Path, local_schema: int, action: str, drive_factory: DriveFactory) -> dict:
    trust.ensure_local_device(home)
    if action == "retry":
        resolved = ops.pending_retry(home)
        if resolved is None:
            raise invalid("no resume file")
    else:
        resolved = action
    if resolved in ("up", "sync"):
        ops.begin_resume(home, resolved)
    plan = build_plan(home, local_schema, resolved)
    plan["lock_held"] = sync_lock.is_held(home)
    try:
        result = _transfer(home, local_schema, resolved, plan, drive_factory)
    except Exception:
        try:
            history.append_history(home, resolved, SyncResult(), False)
        except SyncError:
            pass
        raise
    try:
        history.append_history(home, resolved, result, True)
    except SyncError:
        pass
    return {"plan": plan, "result": result.to_json()}


def _merge_result(into: SyncResult, other: SyncResult) -> None:
    into.uploaded += other.uploaded
    into.downloaded += other.downloaded
    into.pruned += other.pruned
    into.conflicts += other.conflicts
    for warning in other.warnings:
        if warning not in into.warnings:
            into.warnings.append(warning)


def _transfer(home: Path, local_schema: int, action: str, plan: dict, drive_factory: DriveFactory) -> SyncResult:
    result = SyncResult()
    if plan["schema_warning"] is not None:
        result.warnings.append(plan["schema_warning"])
    key = CloudSyncKey.load(home)
    config = SyncConfig.v1_defaults()
    drive = drive_factory(home)
    if action == "up":
        _merge_result(result, snapshot.upload_home(home, key, drive, config, local_schema))
    elif action == "down":
        _merge_result(result, snapshot.download_home(home, key, drive, config))
    elif action == "sync":
        _merge_result(result, snapshot.upload_home(home, key, drive, config, local_schema))
        _merge_result(result, snapshot.download_home(home, key, drive, config))
    else:
        raise invalid(f"unknown sync action: {action}")
    if LIVE_DB_WARNING not in result.warnings:
        result.warnings.append(LIVE_DB_WARNING)
    return result
