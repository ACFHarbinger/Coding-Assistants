"""The cloud-sync mutation lock, read side (``crates/hub/src/sync/lock.rs``).

A sync run holds ``<data dir>/sync/lock``; while its process lives, store writes that call
``ensure_mutable`` refuse. Lane P12 (sync) owns taking and releasing the lock.
"""

from __future__ import annotations

import json
from pathlib import Path

from src.agents.store.errors import invalid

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
