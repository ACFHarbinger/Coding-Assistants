"""Confirm-only tombstones and manual 30-day retention (``tombstone.rs``).

Deletes never propagate on their own: a ``delete-confirm`` conflict becomes a tombstone only when
the owner confirms it. Expired tombstones and conflicts are listed, and purged only on an explicit
owner call. Live ``hub.db`` is never deleted. ``fixtures/golden/sync/tombstone_rules.json``
records every rule.
"""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from src.agents.store import sync_lock
from src.agents.store.clock import Rfc3339Error, now_ns, parse_rfc3339, rfc3339
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim
from src.agents.sync.audit import _borrowed_record_audit_for_sync
from src.agents.sync.conflicts import (
    conflicts_root, hash_file, is_valid_slug, read_text, resolve_path, tombstones_root, validate_slug,
)
from src.agents.sync.errors import invalid, io_error
from src.agents.sync.types import atomic_write, is_live_db, read_optional, struct_bytes

DEFAULT_RETENTION_DAYS = 30
RETENTION_NS = DEFAULT_RETENTION_DAYS * 86_400 * 1_000_000_000
POLICY_CONFIRM_ONLY = "confirm-only"
_FIELDS = ("slug", "path", "created_at", "expires_at", "content_hash", "policy")


def _parse_time(value: str) -> int | None:
    """``DateTime::parse_from_rfc3339(value.trim())`` in UTC nanoseconds, or None."""
    try:
        return parse_rfc3339(trim(value))
    except Rfc3339Error:
        return None


def _is_delete_confirm(directory: Path, home: Path, slug: str) -> bool:
    reason = trim(read_text(directory / "reason.txt") or "")
    if reason == "delete-confirm":
        return True
    remote_missing = not (directory / "remote").is_file()
    try:
        live_present = (home / resolve_path(directory, slug)).is_file()
    except Exception:  # noqa: BLE001 — Rust's unwrap_or(false)
        live_present = False
    local_present = (directory / "local").is_file() or live_present
    return remote_missing and local_present


def confirm_delete(hub: Hub, slug: str) -> dict:
    """Owner confirms a delete: write the tombstone and remove the live file (takes the lock)."""
    validate_slug(slug)
    with sync_lock.SyncLockGuard(hub.data_dir, "tombstone"):
        return confirm_delete_locked(hub, slug)


def confirm_delete_locked(hub: Hub, slug: str) -> dict:
    validate_slug(slug)
    home = Path(hub.data_dir)
    directory = conflicts_root(home) / slug
    if not directory.is_dir():
        raise invalid("conflict not found")
    if not _is_delete_confirm(directory, home, slug):
        raise invalid("conflict is not a confirm-only delete")
    relative = resolve_path(directory, slug)
    if is_live_db(relative):
        raise invalid("confirm-only delete must not remove live hub.db")
    live = home / relative
    content_hash = hash_file(live) or hash_file(directory / "local") or ""
    created = now_ns()
    stone = {
        "slug": slug,
        "path": relative,
        "created_at": rfc3339(created),
        "expires_at": rfc3339(created + RETENTION_NS),
        "content_hash": content_hash,
        "policy": POLICY_CONFIRM_ONLY,
    }
    atomic_write(tombstones_root(home) / f"{slug}.json", struct_bytes(stone))
    if live.is_file():
        try:
            live.unlink()
        except OSError as error:
            raise io_error(error) from error
    payload = {
        "kind": "sync-tombstone",
        "slug": slug,
        "content_hash": content_hash,
        "local_hash": hash_file(directory / "local"),
        "remote_hash": hash_file(directory / "remote"),
        "policy": POLICY_CONFIRM_ONLY,
    }
    _borrowed_record_audit_for_sync(hub, relative, "sync-tombstone", to_compact(payload))
    return stone


def _read_tombstone(path: Path) -> dict | None:
    data = read_optional(path)
    if data is None:
        return None
    try:
        value = json.loads(data)
    except (ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or not all(isinstance(value.get(name), str) for name in _FIELDS):
        return None
    return {name: value[name] for name in _FIELDS}


def list_tombstones(home: Path) -> list[dict]:
    """Every readable tombstone, by slug. The slug is the one stored in the file."""
    root = tombstones_root(home)
    if not root.is_dir():
        return []
    try:
        entries = list(os.scandir(root))
    except OSError as error:
        raise io_error(error) from error
    items = []
    for entry in entries:
        name = entry.name
        if not name.endswith(".json"):
            continue
        if not is_valid_slug(name[: -len(".json")]):
            continue
        stone = _read_tombstone(Path(entry.path))
        if stone is not None:
            items.append(stone)
    items.sort(key=lambda stone: stone["slug"].encode("utf-8"))
    return items


def _conflict_aged_at(directory: Path) -> int | None:
    """``created_at.txt``, else ``decision.json``'s ``decided_at``, else the directory mtime."""
    raw = read_text(directory / "created_at.txt")
    if raw is not None:
        parsed = _parse_time(raw)
        if parsed is not None:
            return parsed
    data = read_optional(directory / "decision.json")
    if data is not None:
        try:
            decision = json.loads(data)
        except (ValueError, RecursionError):
            decision = None
        decided = decision.get("decided_at") if isinstance(decision, dict) else None
        if isinstance(decided, str):
            parsed = _parse_time(decided)
            if parsed is not None:
                return parsed
    try:
        return directory.stat().st_mtime_ns
    except OSError:
        return None


def _conflict_ages(home: Path) -> list[tuple[str, int]]:
    root = conflicts_root(home)
    if not root.is_dir():
        return []
    try:
        entries = list(os.scandir(root))
    except OSError as error:
        raise io_error(error) from error
    out = []
    for entry in entries:
        try:
            if not entry.is_dir(follow_symlinks=False):
                continue
        except OSError:
            continue
        if not is_valid_slug(entry.name):
            continue
        aged = _conflict_aged_at(Path(entry.path))
        if aged is not None:
            out.append((entry.name, aged))
    return out


def expired_cleanup_candidates(home: Path, now: int | None = None) -> list[dict]:
    """Expired tombstones and conflicts at ``now`` (UTC ns; default the clock). Deletes nothing."""
    now = now_ns() if now is None else now
    items = []
    for stone in list_tombstones(home):
        expires = _parse_time(stone["expires_at"])
        if expires is not None and expires <= now:
            items.append({"kind": "tombstone", "slug": stone["slug"], "aged_at": stone["expires_at"]})
    for slug, aged in _conflict_ages(home):
        if aged + RETENTION_NS <= now:
            items.append({"kind": "conflict", "slug": slug, "aged_at": rfc3339(aged)})
    items.sort(key=lambda item: (item["slug"].encode("utf-8"), item["kind"].encode("utf-8")))
    return items


def _resolve_owner_slugs(slugs: list[str], candidates: list[dict]) -> list[dict]:
    selected = []
    for slug in slugs:
        validate_slug(slug)
        matches = [item for item in candidates if item["slug"] == slug]
        if not matches:
            raise invalid(f"refusing to purge non-expired or unknown slug {slug}")
        selected.extend(matches)
    return selected


def purge_expired(hub: Hub, slugs: list[str], confirm_all_expired: bool) -> dict:
    """Owner-explicit purge of expired items only. Never purges a slug that has not expired."""
    if not confirm_all_expired and not slugs:
        raise invalid("purge requires explicit slugs or confirm_all_expired")
    home = Path(hub.data_dir)
    candidates = expired_cleanup_candidates(home)
    targets = candidates if confirm_all_expired and not slugs else _resolve_owner_slugs(slugs, candidates)
    if not targets:
        return {"purged": []}
    purged = []
    with sync_lock.SyncLockGuard(home, "purge-expired"):
        for item in targets:
            if item["kind"] == "tombstone":
                path = tombstones_root(home) / f"{item['slug']}.json"
                if path.is_file():
                    try:
                        path.unlink()
                    except OSError as error:
                        raise io_error(error) from error
            elif item["kind"] == "conflict":
                path = conflicts_root(home) / item["slug"]
                if path.is_dir():
                    try:
                        shutil.rmtree(path)
                    except OSError as error:
                        raise io_error(error) from error
            else:
                raise invalid("unknown cleanup kind")
            purged.append(f"{item['kind']}:{item['slug']}")
        payload = {"kind": "sync-purge-expired", "slugs": purged}
        _borrowed_record_audit_for_sync(hub, "tombstones", "sync-purge-expired", to_compact(payload))
    return {"purged": purged}
