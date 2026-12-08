"""Overseer 'seen' records for Review items.

An item is no longer New once the overseer has opened it or recorded a verdict.
The store is ``$ROGUE_PLAY_DATA/dashboard/seen.json``, locked and replaced atomically.
Pack stills are not recorded here.
"""

from __future__ import annotations

import fcntl
import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from src.shared.paths import data_root

_ROOTS = {"concepts", "clips", "models", "ui", "art_models", "outfits"}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def store_path() -> Path:
    path = data_root() / "dashboard" / "seen.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def _locked() -> Iterator[Path]:
    path = store_path()
    lock_path = path.with_suffix(".lock")
    with lock_path.open("a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            yield path
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def _load(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(raw, dict) and isinstance(raw.get("items"), list):
        rows = raw["items"]
    elif isinstance(raw, list):
        rows = raw
    else:
        return []
    return [row for row in rows if isinstance(row, dict) and row.get("path") and row.get("root") in _ROOTS]


def _save(path: Path, items: list[dict]) -> None:
    payload = json.dumps({"items": items}, ensure_ascii=False, indent=2) + "\n"
    tmp = path.with_suffix(".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, payload.encode("utf-8"))
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)


def _key(root: str, path: str, worktree: str) -> tuple[str, str, str]:
    return (root, worktree, path)


def index() -> set[tuple[str, str, str]]:
    """Return (root, worktree, relative path) keys the overseer has opened."""
    with _locked() as path:
        items = _load(path)
    out: set[tuple[str, str, str]] = set()
    for row in items:
        rel = "/".join(p for p in str(row.get("path") or "").split("/") if p)
        out.add(_key(str(row.get("root") or ""), rel, str(row.get("worktree") or "")))
    return out


def mark(root: str, rel: str, worktree: str | None = None) -> dict:
    """Record that the overseer opened this media item. Idempotent."""
    rel = "/".join(p for p in (rel or "").split("/") if p)
    tree = (worktree or "").strip()
    row = {"root": root, "path": rel, "worktree": tree, "seen_at": _now()}
    with _locked() as path:
        items = _load(path)
        for existing in items:
            if _key(str(existing.get("root") or ""), "/".join(p for p in str(existing.get("path") or "").split("/") if p), str(existing.get("worktree") or "")) == _key(root, rel, tree):
                return existing
        items.append(row)
        _save(path, items)
    return row


def mark_many(entries: list[tuple[str, str, str]]) -> int:
    """Record many (root, relative path, worktree) items in one locked write. Returns how many were new."""
    wanted: dict[tuple[str, str, str], dict] = {}
    for root, rel, worktree in entries:
        clean = "/".join(p for p in (rel or "").split("/") if p)
        tree = (worktree or "").strip()
        if root in _ROOTS and clean:
            wanted[_key(root, clean, tree)] = {"root": root, "path": clean, "worktree": tree, "seen_at": _now()}
    if not wanted:
        return 0
    added = 0
    with _locked() as path:
        items = _load(path)
        have = {
            _key(str(r.get("root") or ""), "/".join(p for p in str(r.get("path") or "").split("/") if p), str(r.get("worktree") or ""))
            for r in items
        }
        for key, row in wanted.items():
            if key not in have:
                items.append(row)
                added += 1
        if added:
            _save(path, items)
    return added
