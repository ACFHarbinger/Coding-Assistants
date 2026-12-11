"""Mistral Vibe capture (``src-tauri/src/harness/vibe.rs``, ``bridge/vibe.rs``).

Reads ``<$VIBE_HOME or ~/.vibe>/logs/session/session_<date>_<time>_<id>/messages.jsonl``. The
id may be the directory name or the ``meta.json`` ``session_id`` (or ``managed-<uuid>``).
Assistant ``content`` is captured unless ``injected`` is true, recorded as agent ``mistral``.
An unregistered workspace registers the ``meta.json`` session id (else the directory name).
Spend is the ``meta.json`` snapshot.
"""

from __future__ import annotations

from pathlib import Path

from src.agents.harness.capture import files
from src.agents.harness.capture.common import record_texts
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.providers import values as v
from src.agents.providers.spend.vibe import record_vibe_session_spend
from src.agents.store.hub import Hub
from src.agents.store.text import trim


TAIL_LINES = 200


def vibe_session_log_path(sessions_root: str, session_id: str) -> str | None:
    session_id = trim(session_id)
    if not session_id:
        return None
    log = files.join(sessions_root, session_id, "messages.jsonl")
    return log if files.is_file(log) else None


def _meta(session_dir: str) -> object:
    try:
        with open(files.join(session_dir, "meta.json"), "rb") as handle:
            raw = handle.read()
    except (OSError, ValueError):
        return None
    try:
        return v.loads_bytes(raw)
    except ValueError:
        return None


def vibe_session_id(session_dir: str) -> str | None:
    """``meta.json``'s ``session_id``, trimmed, when not blank."""
    text = v.as_str(v.get(_meta(session_dir), "session_id"))
    if text is None:
        return None
    return trim(text) or None


def latest_session_log(cx: Capture, sessions_root: str, session_id: str | None) -> str | None:
    if session_id is None:
        return None
    found = vibe_session_log_path(sessions_root, session_id)
    if found is not None:
        return found
    for path in files.entries(sessions_root):
        if not files.is_dir(path):
            continue
        messages = files.join(path, "messages.jsonl")
        if not files.is_file(messages):
            continue
        meta_id = vibe_session_id(path)
        if meta_id is not None and (meta_id == session_id or cx.seams.vibe_disk_session_id(session_id) == meta_id):
            return messages
    return None


def recent_assistant_texts(path: str, tail_lines: int) -> list[str]:
    texts = []
    for value in files.tail_values(path, tail_lines):
        if v.as_str(v.get(value, "role")) != "assistant":
            continue
        if v.as_bool(v.get(value, "injected")):
            continue
        text = v.as_str(v.get(value, "content"))
        if text is not None and trim(text):
            texts.append(text)
    return texts


def capture_vibe_session(hub: Hub, cx: Capture, workspace: str, vibe_session_id_: str | None,
                         hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "vibe", workspace, vibe_session_id_)
    if session_id is None:
        return outcome()
    return capture_vibe_session_from(cx.vibe_sessions(), hub, cx, files.canonicalize(workspace),
                                     session_id, hub_session_id)


def capture_vibe_session_from(sessions_root: str, hub: Hub, cx: Capture, workspace: str,
                              session_id: str | None, hub_session_id: str | None) -> dict:
    path = latest_session_log(cx, sessions_root, session_id)
    if path is None:
        return outcome()
    key = files.lossy(workspace)
    if cx.seams.get_harness_session(hub, "vibe", key) is None:
        session_dir = files.parent(path) or ""
        disk_id = vibe_session_id(session_dir)
        if disk_id is None:
            name = files.file_name(session_dir)
            disk_id = files.lossy(name) if name is not None else ""
        cx.seams.register_harness_session(hub, "vibe", key, disk_id, None)
    texts = recent_assistant_texts(path, TAIL_LINES)
    captured = record_texts(hub, "vibe", "mistral", hub_session_id, texts, workspace)
    record_vibe_session_spend(hub, Path(path), session_id, hub_session_id)
    return outcome(True, len(texts), captured)
