"""Owner conflict list and apply (``review.rs``).

Choices: ``local``, ``remote``, ``keep-both``, ``manual``. ``remote`` on a conflict with no
remote copy is the owner's delete confirmation (a tombstone). Live ``hub.db`` is never replaced.
The audit row holds hashes and the choice only, never file contents.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from src.agents.store import sync_lock
from src.agents.store.clock import now_rfc3339
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim
from src.agents.sync import tombstone
from src.agents.sync.audit import _borrowed_record_audit_for_sync
from src.agents.sync.conflicts import (
    conflicts_root, is_valid_slug, read_text, resolve_path, side_hashes, validate_slug,
)
from src.agents.sync.errors import invalid, io_error
from src.agents.sync.types import atomic_write, is_live_db, read_optional, struct_bytes

CHOICES = ("local", "remote", "keep-both", "manual")


def parse_choice(value: str) -> str:
    """``ConflictChoice::parse``: the trimmed choice name."""
    choice = trim(value) if isinstance(value, str) else ""
    if choice not in CHOICES:
        raise invalid("unknown conflict choice")
    return choice


def _parse_decision(data: bytes | None) -> dict | None:
    if data is None:
        return None
    try:
        value = json.loads(data)
    except (ValueError, RecursionError):
        return None
    if not isinstance(value, dict) or value.get("choice") not in CHOICES or not isinstance(value.get("decided_at"), str):
        return None
    out = {"choice": value["choice"], "decided_at": value["decided_at"]}
    for name in ("local_hash", "remote_hash", "base_hash"):
        item = value.get(name)
        if item is not None and not isinstance(item, str):
            return None
        out[name] = item
    return out


def _read_item(directory: Path, slug: str) -> dict:
    local_hash, remote_hash, base_hash = side_hashes(directory)
    return {
        "slug": slug,
        "path": resolve_path(directory, slug),
        "reason": trim(read_text(directory / "reason.txt") or ""),
        "decision": _parse_decision(read_optional(directory / "decision.json")),
        "local_hash": local_hash,
        "remote_hash": remote_hash,
        "base_hash": base_hash,
    }


def list_conflicts(home: Path) -> list[dict]:
    root = conflicts_root(home)
    if not root.is_dir():
        return []
    try:
        entries = list(os.scandir(root))
    except OSError as error:
        raise io_error(error) from error
    items = []
    for entry in entries:
        try:
            if not entry.is_dir(follow_symlinks=False):
                continue
        except OSError:
            continue
        if not is_valid_slug(entry.name):
            continue
        items.append(_read_item(Path(entry.path), entry.name))
    items.sort(key=lambda item: item["slug"].encode("utf-8"))
    return items


def remote_sibling(live: Path) -> Path:
    """``note.md`` -> ``note.remote.md``; ``README`` and ``.env`` -> ``README.remote``, ``.env.remote``.

    Rust's ``file_stem``/``extension`` split, by hand: pathlib's suffix rules differ by version.
    """
    before, dot, after = live.name.rpartition(".")
    if not dot or not before:
        return live.with_name(f"{live.name}.remote")
    return live.with_name(f"{before}.remote.{after}")


def _atomic_copy(source: Path, dest: Path) -> None:
    try:
        data = source.read_bytes()
    except OSError as error:
        raise io_error(error) from error
    atomic_write(dest, data)


def _restore_if_missing(home: Path, directory: Path, relative: str, side: str) -> None:
    live = home / relative
    if live.is_file():
        return
    source = directory / side
    if source.is_file():
        _atomic_copy(source, live)


def _apply_live(home: Path, directory: Path, relative: str, choice: str) -> None:
    db = is_live_db(relative)
    if choice == "manual":
        return
    if choice == "local":
        _restore_if_missing(home, directory, relative, "local")
        return
    if choice == "remote":
        if db:
            raise invalid("applying remote must not replace live hub.db")
        source = directory / "remote"
        if not source.is_file():
            raise invalid("conflict remote copy is missing")
        _atomic_copy(source, home / relative)
        return
    # keep-both
    if db:
        return
    _restore_if_missing(home, directory, relative, "local")
    remote = directory / "remote"
    if remote.is_file():
        _atomic_copy(remote, remote_sibling(home / relative))


def apply_choice(hub: Hub, slug: str, choice: str) -> dict:
    """Apply the owner's choice under the sync lock; record ``decision.json`` and an audit row."""
    validate_slug(slug)
    home = Path(hub.data_dir)
    directory = conflicts_root(home) / slug
    if not directory.is_dir():
        raise invalid("conflict not found")
    relative = resolve_path(directory, slug)
    local_hash, remote_hash, base_hash = side_hashes(directory)
    with sync_lock.SyncLockGuard(home, "resolve"):
        if choice == "remote" and not (directory / "remote").is_file():
            tombstone.confirm_delete_locked(hub, slug)
        else:
            _apply_live(home, directory, relative, choice)
        decision = {"choice": choice, "decided_at": now_rfc3339(), "local_hash": local_hash,
                    "remote_hash": remote_hash, "base_hash": base_hash}
        atomic_write(directory / "decision.json", struct_bytes(decision))
        payload = {"kind": "sync-conflict-decision", "choice": choice, "slug": slug,
                   "local_hash": local_hash, "remote_hash": remote_hash, "base_hash": base_hash}
        _borrowed_record_audit_for_sync(hub, relative, "sync-conflict-decision", to_compact(payload))
    return decision
