"""Harness session registrations (``store/agents/sessions.rs`` and the register, writer-lease
functions of ``store/agents/mod.rs``). ``store/sessions.py`` is work sessions, not these.

A row is one ``(harness, workspace)`` pair. ``observed`` rows come from discovery; ``managed`` rows
are sessions control started, with an optional worker pid and the single writer lease. Rows are
dicts with ``HarnessSessionRegistration``'s fields in its order; ``pid_alive`` is filled from the
process table (``reconcile_pids``) and never stored. A stored ``mode`` or ``state`` this code does
not know fails the read, as rusqlite's conversion does in Rust.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute, trim

MODES = ("observed", "managed")
STATES = ("ready", "busy", "queued", "unavailable", "stopped")
U32_MAX = 2**32 - 1

_FIELDS = (
    "harness", "workspace", "disk_session_id", "leader_socket", "registered_at", "mode", "state",
    "managed_pid", "writer_owner", "writer_acquired_at",
)
_SELECT = f"SELECT {', '.join(_FIELDS)} FROM harness_session_registrations"
_OPTIONAL_TEXT = {3, 8, 9}
_TYPE_NAMES = {type(None): "Null", int: "Integer", float: "Real", str: "Text", bytes: "Blob"}

# Process table root for ``pid_alive``. Rust lists processes with ``ps -eo pid=,args=``; the
# same pids are the numeric entries of ``/proc``. Tests point this at a fake tree.
PROC_ROOT = Path("/proc")


def process_ids() -> set[int] | None:
    """Every pid in the process table, or None when it cannot be read."""
    try:
        return {int(entry.name) for entry in os.scandir(PROC_ROOT) if entry.name.isdigit()}
    except OSError:
        return None


def reconcile_pids(sessions: list[dict], pids: Callable[[], set[int] | None] | None = None) -> None:
    """Set ``pid_alive`` from the process table: True/False for a managed pid, None without one,
    None for every pid when the table cannot be read. Untouched when no row has a pid."""
    if not any(s["managed_pid"] is not None for s in sessions):
        return
    table = (pids or process_ids)()
    for session in sessions:
        if session["managed_pid"] is None:
            if table is not None:
                session["pid_alive"] = None
        else:
            session["pid_alive"] = None if table is None else session["managed_pid"] in table


def _sqlite(message: str) -> StoreError:
    return StoreError("sqlite", message)


def _row(row: tuple) -> dict:
    """One stored row as ``HarnessSessionRegistration``; a value Rust cannot read fails the read."""
    for index, (name, value) in enumerate(zip(_FIELDS, row)):
        if index == 7:
            if value is not None and not isinstance(value, int):
                raise _sqlite(f"Invalid column type {_TYPE_NAMES[type(value)]} at index: 7, name: {name}")
            if isinstance(value, int) and not 0 <= value <= U32_MAX:
                raise _sqlite(f"Integer {value} out of range at index 7")
        elif not isinstance(value, str) and not (value is None and index in _OPTIONAL_TEXT):
            raise _sqlite(f"Invalid column type {_TYPE_NAMES[type(value)]} at index: {index}, name: {name}")
    session = dict(zip(_FIELDS, row))
    if session["mode"] not in MODES:
        raise _sqlite(f"invalid argument: unknown harness session mode: {session['mode']}")
    if session["state"] not in STATES:
        raise _sqlite(f"invalid argument: unknown harness session state: {session['state']}")
    session["pid_alive"] = None
    return session


def get_harness_session(hub: Hub, harness: str, workspace: str) -> dict | None:
    row = hub.conn.execute(f"{_SELECT} WHERE harness = ? AND workspace = ?", (harness, workspace)).fetchone()
    if row is None:
        return None
    session = _row(row)
    reconcile_pids([session])
    return session


def list_harness_sessions(hub: Hub) -> list[dict]:
    """Every registration, newest first, with ``pid_alive``."""
    sessions = [_row(row) for row in hub.conn.execute(f"{_SELECT} ORDER BY registered_at DESC")]
    reconcile_pids(sessions)
    return sessions


def register_harness_session(hub: Hub, harness: str, workspace: str, disk_session_id: str,
                             leader_socket: str | None) -> dict:
    """An observed registration. Re-registering a pair resets it to observed, ready, no pid or lease."""
    harness, workspace, disk_session_id = trim(harness), trim(workspace), trim(disk_session_id)
    if not harness or not workspace or not disk_session_id:
        raise invalid("harness session registration requires harness, absolute workspace, and disk session id")
    if not is_absolute(workspace):
        raise invalid("harness session workspace must be an absolute path")
    registered_at = now_rfc3339()
    hub.conn.execute(
        """INSERT INTO harness_session_registrations(
               harness, workspace, disk_session_id, leader_socket, registered_at
           ) VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(harness, workspace) DO UPDATE SET
               disk_session_id = excluded.disk_session_id,
               leader_socket = excluded.leader_socket,
               registered_at = excluded.registered_at,
               mode = 'observed',
               state = 'ready',
               managed_pid = NULL,
               writer_owner = NULL,
               writer_acquired_at = NULL""",
        (harness, workspace, disk_session_id, leader_socket, registered_at),
    )
    return {"harness": harness, "workspace": workspace, "disk_session_id": disk_session_id,
            "leader_socket": leader_socket, "registered_at": registered_at, "mode": "observed",
            "state": "ready", "managed_pid": None, "writer_owner": None, "writer_acquired_at": None,
            "pid_alive": None}


def register_managed_harness_session(hub: Hub, harness: str, workspace: str, disk_session_id: str,
                                     managed_pid: int) -> dict:
    """A session control owns: managed, ready, with its worker pid."""
    registration = register_harness_session(hub, harness, workspace, disk_session_id, None)
    hub.conn.execute(
        "UPDATE harness_session_registrations SET mode = 'managed', state = 'ready', managed_pid = ?"
        " WHERE harness = ? AND workspace = ?",
        (managed_pid, trim(harness), trim(workspace)),
    )
    registration.update(mode="managed", managed_pid=managed_pid)
    reconcile_pids([registration])
    return registration


def register_managed_harness_session_with_state(hub: Hub, harness: str, workspace: str, disk_session_id: str,
                                                managed_pid: int | None, state: str) -> dict:
    """Managed, with an explicit state and an optional pid (Claude Channel liveness is not a pid)."""
    if state not in STATES:
        raise ValueError(f"unknown harness session state {state!r}")
    registration = register_harness_session(hub, harness, workspace, disk_session_id, None)
    hub.conn.execute(
        "UPDATE harness_session_registrations SET mode = 'managed', state = ?, managed_pid = ?"
        " WHERE harness = ? AND workspace = ?",
        (state, managed_pid, trim(harness), trim(workspace)),
    )
    registration.update(mode="managed", state=state, managed_pid=managed_pid)
    reconcile_pids([registration])
    return registration


def mark_harness_session_stopped(hub: Hub, harness: str, workspace: str) -> dict | None:
    """Clear the pid and writer lease and stamp ``stopped``; None when no row exists."""
    changed = hub.conn.execute(
        "UPDATE harness_session_registrations SET state = 'stopped', managed_pid = NULL,"
        " writer_owner = NULL, writer_acquired_at = NULL WHERE harness = ? AND workspace = ?",
        (trim(harness), trim(workspace)),
    ).rowcount
    if changed == 0:
        return None
    return get_harness_session(hub, harness, workspace)


def finish_managed_harness_process(hub: Hub, harness: str, workspace: str, pid: int, succeeded: bool) -> bool:
    """Record the end of the exact worker control launched: ``queued`` on success, else
    ``unavailable``. The pid guard keeps an older reaper from clearing a newer run."""
    state = "queued" if succeeded else "unavailable"
    changed = hub.conn.execute(
        "UPDATE harness_session_registrations SET state = ?, managed_pid = NULL,"
        " writer_owner = NULL, writer_acquired_at = NULL"
        " WHERE harness = ? AND workspace = ? AND mode = 'managed' AND managed_pid = ?",
        (state, trim(harness), trim(workspace), pid),
    ).rowcount
    return changed == 1


def update_managed_harness_disk_session_id(hub: Hub, harness: str, workspace: str, disk_session_id: str) -> None:
    """Set the provider's session id on a managed row and clear its pid; mode and lease stay."""
    disk_session_id = trim(disk_session_id)
    if not disk_session_id:
        raise invalid("managed harness disk session id must not be empty")
    changed = hub.conn.execute(
        "UPDATE harness_session_registrations SET disk_session_id = ?, managed_pid = NULL"
        " WHERE harness = ? AND workspace = ? AND mode = 'managed'",
        (disk_session_id, trim(harness), trim(workspace)),
    ).rowcount
    if changed == 0:
        raise not_found(f"managed {harness} harness session at {workspace}")


def acquire_harness_writer(hub: Hub, harness: str, workspace: str, owner: str) -> None:
    """Take the only writer lease of a managed session; a held lease is never stolen."""
    owner = trim(owner)
    if not owner:
        raise invalid("harness writer owner must not be empty")
    changed = hub.conn.execute(
        "UPDATE harness_session_registrations SET writer_owner = ?, writer_acquired_at = ?, state = 'busy'"
        " WHERE harness = ? AND workspace = ? AND mode = 'managed' AND writer_owner IS NULL",
        (owner, now_rfc3339(), harness, workspace),
    ).rowcount
    if changed == 1:
        return
    session = get_harness_session(hub, harness, workspace)
    if session is None:
        raise not_found(f"{harness} harness session at {workspace}")
    if session["mode"] != "managed":
        raise invalid("cannot acquire a writer for an observed harness session")
    held = session["writer_owner"]
    raise invalid("harness session already has an active writer" + (f" ({held})" if held is not None else ""))


def release_harness_writer(hub: Hub, harness: str, workspace: str, owner: str, next_state: str) -> None:
    if next_state not in STATES:
        raise ValueError(f"unknown harness session state {next_state!r}")
    changed = hub.conn.execute(
        "UPDATE harness_session_registrations SET writer_owner = NULL, writer_acquired_at = NULL, state = ?"
        " WHERE harness = ? AND workspace = ? AND writer_owner = ?",
        (next_state, harness, workspace, trim(owner)),
    ).rowcount
    if changed != 1:
        raise invalid("harness writer lease is not held by this owner")
