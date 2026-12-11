"""The cloud-sync mutation lock (``crates/hub/src/sync/lock.rs``).

A sync run holds ``<data dir>/sync/lock``; while its process lives, store writes that call
``ensure_mutable`` refuse. The read side (``is_held``, ``ensure_mutable``) is lane P4's; the
write side (``read``, ``acquire_persisted``, ``release``, ``SyncLockGuard``) is lane P12's and
raises ``src.agents.sync.errors.SyncError`` with Rust's messages. The lock file never holds
tokens, keys or secret paths. Preview does not take it.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid
from src.agents.store.text import trim
from src.agents.sync import errors as sync_errors

LOCKED_MESSAGE = "hub is locked for cloud sync"


def lock_path(data_dir: Path) -> Path:
    return Path(data_dir) / "sync" / "lock"


def _pid_alive(pid: int) -> bool:
    return pid != 0 and Path(f"/proc/{pid}").exists()


def is_held(data_dir: Path) -> bool:
    """True when a well-formed lock file names a live process (``sync::is_held``)."""
    path = lock_path(data_dir)
    try:
        if not path.is_file():
            return False
        lock = json.loads(path.read_bytes())
    except (OSError, ValueError):
        return False
    if not isinstance(lock, dict):
        return False
    pid, started_at, action = lock.get("pid"), lock.get("started_at"), lock.get("action")
    if isinstance(pid, bool) or not isinstance(pid, int) or not 0 <= pid < 2**32:
        return False
    if not isinstance(started_at, str) or not isinstance(action, str) or not action.strip():
        return False
    return _pid_alive(pid)


def ensure_mutable(data_dir: Path) -> None:
    """``HubStore::ensure_mutable``."""
    if is_held(data_dir):
        raise invalid(LOCKED_MESSAGE)


def read(data_dir: Path) -> dict | None:
    """``lock::read``: the lock record, None when there is no lock file."""
    path = lock_path(data_dir)
    if not path.is_file():
        return None
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise sync_errors.invalid(LOCKED_MESSAGE) from error
    try:
        lock = json.loads(raw)
    except (ValueError, RecursionError):
        lock = None
    if not isinstance(lock, dict):
        raise sync_errors.invalid("sync lock is not json")
    pid, started_at, action = lock.get("pid"), lock.get("started_at"), lock.get("action")
    if (isinstance(pid, bool) or not isinstance(pid, int) or not 0 <= pid < 2**32
            or not isinstance(started_at, str) or not isinstance(action, str)):
        raise sync_errors.invalid("sync lock is not json")
    if not trim(action):
        raise sync_errors.invalid("sync lock is missing action")
    return {"pid": pid, "started_at": started_at, "action": action}


def acquire_persisted(data_dir: Path, action: str) -> dict:
    """Take the lock for this process; it stays until ``release`` (``acquire_persisted``)."""
    action = trim(action)
    if not action:
        raise sync_errors.invalid("sync lock action is required")
    if is_held(data_dir):
        raise sync_errors.invalid(LOCKED_MESSAGE)
    path = lock_path(data_dir)
    try:
        path.unlink()
    except OSError:
        pass
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise sync_errors.io_error(error) from error
    record = {"pid": os.getpid(), "started_at": now_rfc3339(), "action": action}
    body = json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    except OSError as error:
        raise sync_errors.invalid(LOCKED_MESSAGE) from error
    try:
        os.write(fd, body)
    except OSError as error:
        raise sync_errors.io_error(error) from error
    finally:
        os.close(fd)
    return record


def release(data_dir: Path) -> None:
    """Remove the lock file if there is one (``lock::release``; cancel always clears)."""
    path = lock_path(data_dir)
    if path.is_file():
        try:
            path.unlink()
        except OSError as error:
            raise sync_errors.io_error(error) from error


class SyncLockGuard:
    """Holds the lock for a ``with`` block and releases it on the way out, error or not."""

    def __init__(self, data_dir: Path, action: str) -> None:
        self.data_dir = Path(data_dir)
        acquire_persisted(self.data_dir, action)

    def __enter__(self) -> SyncLockGuard:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        try:
            release(self.data_dir)
        except sync_errors.SyncError:
            pass
