"""Test fakes for the capture seams (``harness/capture/seams.py``), shared by the capture and
channel tests. No test cases here.

``fake_seams()`` stands in for code lane P8 part 1 has not ported yet: harness session rows
(SQL that follows ``store/agents/mod.rs`` and ``sessions.rs``), the muse/qwen/vibe disk ids
(``harness/*spawn.rs``) and the process table.
"""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from src.agents.harness.capture.context import Capture
from src.agents.harness.capture.seams import Seams
from src.agents.providers.deps import Deps
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid
from src.agents.store.text import trim

_FIELDS = ("harness", "workspace", "disk_session_id", "leader_socket", "registered_at", "mode", "state",
           "managed_pid", "writer_owner", "writer_acquired_at")
_UUID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}|[0-9a-fA-F]{32}")


def get_harness_session(hub, harness: str, workspace: str) -> dict | None:
    row = hub.conn.execute(
        f"SELECT {', '.join(_FIELDS)} FROM harness_session_registrations WHERE harness = ? AND workspace = ?",
        (harness, workspace)).fetchone()
    return None if row is None else dict(zip(_FIELDS, row))


def register_harness_session(hub, harness: str, workspace: str, disk_session_id: str,
                             leader_socket: str | None) -> dict:
    harness, workspace, disk_session_id = trim(harness), trim(workspace), trim(disk_session_id)
    if not harness or not workspace or not disk_session_id:
        raise invalid("harness session registration requires harness, absolute workspace, and disk session id")
    if not workspace.startswith("/"):
        raise invalid("harness session workspace must be an absolute path")
    hub.conn.execute(
        """INSERT INTO harness_session_registrations(
               harness, workspace, disk_session_id, leader_socket, registered_at
           ) VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(harness, workspace) DO UPDATE SET
               disk_session_id = excluded.disk_session_id, leader_socket = excluded.leader_socket,
               registered_at = excluded.registered_at, mode = 'observed', state = 'ready',
               managed_pid = NULL, writer_owner = NULL, writer_acquired_at = NULL""",
        (harness, workspace, disk_session_id, leader_socket, now_rfc3339()))
    return get_harness_session(hub, harness, workspace)


def register_managed_harness_session(hub, harness: str, workspace: str, disk_session_id: str,
                                     managed_pid: int) -> dict:
    register_harness_session(hub, harness, workspace, disk_session_id, None)
    hub.conn.execute(
        "UPDATE harness_session_registrations SET mode = 'managed', state = 'ready', managed_pid = ? "
        "WHERE harness = ? AND workspace = ?", (managed_pid, trim(harness), trim(workspace)))
    return get_harness_session(hub, trim(harness), trim(workspace))


def set_state(hub, harness: str, workspace: str, state: str) -> None:
    """``register_managed_harness_session_with_state``'s state, for the gate tests."""
    hub.conn.execute("UPDATE harness_session_registrations SET state = ? WHERE harness = ? AND workspace = ?",
                     (state, harness, workspace))


def managed_disk_session_id(session_id: str) -> str | None:
    """``muse_disk_session_id`` / ``qwen_disk_session_id`` / ``vibe_disk_session_id``."""
    trimmed = trim(session_id)
    if _UUID.fullmatch(trimmed):
        return trimmed
    trailing = trimmed.removeprefix("managed-")
    if trailing != trimmed and _UUID.fullmatch(trailing):
        return trailing
    return None


def fake_seams(processes: list[tuple[int, str]] | None = None) -> Seams:
    return Seams(
        get_harness_session=get_harness_session,
        register_harness_session=register_harness_session,
        register_managed_harness_session=register_managed_harness_session,
        muse_disk_session_id=managed_disk_session_id,
        qwen_disk_session_id=managed_disk_session_id,
        vibe_disk_session_id=managed_disk_session_id,
        list_process_lines=lambda: list(processes or []),
    )


def offline_capture(home: Path, env: dict | None = None, **deps_changes) -> Capture:
    """A ``Capture`` that reads only ``home`` and can reach no process or network."""
    return Capture(deps=Deps.offline(home, env=env, **deps_changes), seams=fake_seams())


def write_file(root: Path, rel: str, content: str, mtime: int | None = None) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if mtime is not None:
        os.utime(path, ns=(mtime * 1_000_000_000, mtime * 1_000_000_000))
    return path


def temp_dir(case) -> Path:  # noqa: ANN001
    tmp = tempfile.TemporaryDirectory(prefix="ca-capture-")
    case.addCleanup(tmp.cleanup)
    return Path(tmp.name)
