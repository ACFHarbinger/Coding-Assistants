"""Grok capture (``src-tauri/src/harness/grok.rs``).

Reads ``~/.grok/sessions/<percent-encoded workspace>/<session>/chat_history.jsonl``; only
``type: "assistant"`` string ``content`` is captured, untrimmed. Every poll that finds a
transcript (re)registers its session as observed, with the leader socket when one exists;
a failed registration is ignored, as in Rust.
"""

from __future__ import annotations

import os

from src.agents.harness.capture import files
from src.agents.harness.capture.common import record_texts
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.harness.capture.dirnames import grok_dir_name
from src.agents.providers import values as v
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.text import trim
from src.shared.errors import JobError

TAIL_LINES = 200


def latest_chat_history(sessions_root: str, workspace: str, grok_session_id: str | None) -> str | None:
    root = files.join(sessions_root, grok_dir_name(workspace))
    if grok_session_id is not None:
        candidate = files.join(root, grok_session_id, "chat_history.jsonl")
        if files.is_file(candidate):
            return candidate

    def candidates():
        for directory in files.entries(root):
            if not files.is_dir(directory):
                continue
            history = files.join(directory, "chat_history.jsonl")
            stamp = files.mtime(history)
            if stamp is not None:
                yield stamp, history

    return files.newest(candidates())


def recent_assistant_texts(path: str, tail_lines: int) -> list[str]:
    texts = []
    for value in files.tail_values(path, tail_lines):
        if v.as_str(v.get(value, "type")) != "assistant":
            continue
        text = v.as_str(v.get(value, "content"))
        if text is not None and trim(text):
            texts.append(text)
    return texts


def capture_grok_session(hub: Hub, cx: Capture, workspace: str, grok_session_id: str | None,
                         hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "grok", workspace, grok_session_id)
    if session_id is None:
        return outcome()
    return capture_grok_session_from(cx.grok_capture_sessions(), hub, cx, files.canonicalize(workspace),
                                     session_id, hub_session_id)


def capture_grok_session_from(sessions_root: str, hub: Hub, cx: Capture, workspace: str,
                              grok_session_id: str | None, hub_session_id: str | None) -> dict:
    path = latest_chat_history(sessions_root, workspace, grok_session_id)
    if path is None:
        return outcome()
    parent = files.parent(path)
    disk_session_id = files.file_name(parent) if parent is not None else None
    if disk_session_id is not None:
        socket = cx.grok_leader_socket()
        try:
            cx.seams.register_harness_session(hub, "grok", files.lossy(workspace), files.lossy(disk_session_id),
                                              socket if os.path.exists(socket) else None)
        except (StoreError, JobError):  # Rust: `let _ = store.register_harness_session(...)`
            pass
    texts = recent_assistant_texts(path, TAIL_LINES)
    captured = record_texts(hub, "grok", "grok", hub_session_id, texts, workspace)
    return outcome(True, len(texts), captured)
