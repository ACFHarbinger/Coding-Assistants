"""Qwen Code capture (``src-tauri/src/harness/qwen.rs``, ``bridge/qwen.rs``).

Reads ``~/.qwen/projects/<workspace with / as ->/chats/<uuid>.jsonl`` (Claude Code's format):
``type == "assistant"`` text parts, blank parts dropped, joined with a blank line. Spend is the
session's line in ``usage_record.jsonl``, recorded first even when the chat log is missing.
"""

from __future__ import annotations

from pathlib import Path

from src.agents.harness.capture import files
from src.agents.harness.capture.common import record_texts
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.harness.capture.dirnames import qwen_dir_name
from src.agents.providers import values as v
from src.agents.providers.spend.qwen import record_qwen_session_usage
from src.agents.store.hub import Hub
from src.agents.store.text import trim

TAIL_LINES = 200


def qwen_session_log_path(cx: Capture, projects_dir: str, workspace: str, session_id: str) -> str | None:
    disk_id = cx.seams.qwen_disk_session_id(session_id)
    if disk_id is None:
        disk_id = trim(session_id)
    if not disk_id:
        return None
    log = files.join(projects_dir, qwen_dir_name(workspace), "chats", f"{disk_id}.jsonl")
    return log if files.is_file(log) else None


def latest_session_log(cx: Capture, projects_dir: str, workspace: str, session_id: str | None) -> str | None:
    if session_id is None:
        return None
    found = qwen_session_log_path(cx, projects_dir, workspace, session_id)
    if found is not None:
        return found
    stripped = cx.seams.qwen_disk_session_id(session_id)
    if stripped is not None:
        return qwen_session_log_path(cx, projects_dir, workspace, stripped)
    return None


def recent_assistant_texts(path: str, tail_lines: int) -> list[str]:
    texts = []
    for value in files.tail_values(path, tail_lines):
        if v.as_str(v.get(value, "type")) != "assistant":
            continue
        parts = v.get(v.get(value, "message"), "parts")
        if not isinstance(parts, list):
            continue
        chunks = [t for t in (v.as_str(v.get(part, "text")) for part in parts) if t is not None and trim(t)]
        text = "\n\n".join(chunks)
        if trim(text):
            texts.append(text)
    return texts


def capture_qwen_session(hub: Hub, cx: Capture, workspace: str, qwen_session_id: str | None,
                         hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "qwen", workspace, qwen_session_id)
    if session_id is None:
        return outcome()
    return capture_with_usage(cx.qwen_projects(), hub, cx, files.canonicalize(workspace), session_id,
                              hub_session_id, cx.qwen_usage_record())


def capture_with_usage(projects_dir: str, hub: Hub, cx: Capture, workspace: str, qwen_session_id: str | None,
                       hub_session_id: str | None, usage_path: str) -> dict:
    if qwen_session_id is not None and trim(qwen_session_id):
        session_id = trim(qwen_session_id)
        disk_id = cx.seams.qwen_disk_session_id(session_id)
        record_qwen_session_usage(hub, Path(usage_path), disk_id if disk_id is not None else session_id,
                                  hub_session_id)
    path = latest_session_log(cx, projects_dir, workspace, qwen_session_id)
    if path is None:
        return outcome()
    texts = recent_assistant_texts(path, TAIL_LINES)
    captured = record_texts(hub, "qwen", "qwen", hub_session_id, texts, workspace)
    return outcome(True, len(texts), captured)
