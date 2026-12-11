"""Meta Muse Code capture (``src-tauri/src/harness/muse.rs``, ``bridge/muse.rs``).

Reads ``<sessions root>/YYYY/MM/DD/<uuid>/session.jsonl``; only committed assistant text
(``runtime.session`` events of kind ``assistant_message_committed``) is captured. A Hub id
``managed-<uuid>`` resolves to the bare uuid's log. An unregistered workspace registers the
log's directory as an observed session; a managed registration is never touched.
"""

from __future__ import annotations

from src.agents.harness.capture import files
from src.agents.harness.capture.common import record_texts
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.providers import values as v
from src.agents.store.hub import Hub
from src.agents.store.text import trim

TAIL_LINES = 200
MAX_VISITED_DIRS = 2000


def _excluded(name: str) -> bool:
    return name.startswith(".") or name in ("tool-outputs", "subagent", "approval-review")


def muse_session_log_path(sessions_root: str, session_id: str) -> str | None:
    """``<session_id>/session.jsonl`` anywhere under the root, newest directories first.

    A depth-first walk of at most 2000 directories that skips dot, tool-output, subagent
    and approval-review trees (``bridge/muse.rs``).
    """
    session_id = trim(session_id)
    if not session_id:
        return None
    stack = [sessions_root]
    visited = 0
    while stack:
        directory = stack.pop()
        visited += 1
        if visited > MAX_VISITED_DIRS:
            return None
        if files.file_name(directory) == session_id:
            log = files.join(directory, "session.jsonl")
            if files.is_file(log):
                return log
        subdirs = []
        for path in files.entries(directory):
            if not files.is_dir(path):
                continue
            name = files.file_name(path)
            if name is not None and not v.has_surrogate(name) and _excluded(name):
                continue
            subdirs.append((files.mtime(path) or 0, path))
        subdirs.sort(key=lambda item: item[0])  # stable, as Rust's sort_by_key
        stack.extend(path for _, path in subdirs)
    return None


def latest_session_log(cx: Capture, sessions_root: str, session_id: str | None) -> str | None:
    if session_id is None:
        return None
    found = muse_session_log_path(sessions_root, session_id)
    if found is not None:
        return found
    disk_id = cx.seams.muse_disk_session_id(session_id)
    if disk_id is not None and disk_id != session_id:
        return muse_session_log_path(sessions_root, disk_id)
    return None


def recent_assistant_texts(path: str, tail_lines: int) -> list[str]:
    texts = []
    for value in files.tail_values(path, tail_lines):
        if v.as_str(v.get(value, "payload_type")) != "runtime.session":
            continue
        event = v.get(v.get(value, "payload"), "event")
        if event is None:
            continue
        if v.as_str(v.get(event, "kind")) != "assistant_message_committed":
            continue
        text = v.as_str(v.get(event, "text"))
        if text is not None and trim(text):
            texts.append(text)
    return texts


def capture_muse_session(hub: Hub, cx: Capture, workspace: str, muse_session_id: str | None,
                         hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "muse", workspace, muse_session_id)
    if session_id is None:
        return outcome()
    return capture_muse_session_from(cx.muse_sessions(), hub, cx, files.canonicalize(workspace),
                                     session_id, hub_session_id)


def capture_muse_session_from(sessions_root: str, hub: Hub, cx: Capture, workspace: str,
                              muse_session_id: str | None, hub_session_id: str | None) -> dict:
    path = latest_session_log(cx, sessions_root, muse_session_id)
    if path is None:
        return outcome()
    key = files.lossy(workspace)
    if cx.seams.get_harness_session(hub, "muse", key) is None:
        parent = files.parent(path)
        disk_session_id = files.file_name(parent) if parent is not None else None
        if disk_session_id is None:
            return outcome()
        cx.seams.register_harness_session(hub, "muse", key, files.lossy(disk_session_id), None)
    texts = recent_assistant_texts(path, TAIL_LINES)
    captured = record_texts(hub, "muse", "muse", hub_session_id, texts, workspace)
    return outcome(True, len(texts), captured)
