"""Cursor ``agent`` capture (``src-tauri/src/harness/cursor.rs``).

Reads ``~/.cursor/projects/<workspace slug>/agent-transcripts/<chat>/<chat>.jsonl``. Assistant
text parts are trimmed and joined with a newline (stream-json and transcript lines alike). An
unregistered workspace registers the chat it captured as an observed session.
"""

from __future__ import annotations

from src.agents.harness.capture import files
from src.agents.harness.capture.common import record_texts
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.harness.capture.dirnames import cursor_dir_name
from src.agents.providers import values as v
from src.agents.store.hub import Hub
from src.agents.store.text import trim

TAIL_LINES = 200


def agent_transcripts_dir(projects_dir: str, workspace: str) -> str:
    return files.join(projects_dir, cursor_dir_name(workspace), "agent-transcripts")


def latest_transcript_path(projects_dir: str, workspace: str, chat_id: str | None) -> str | None:
    """An explicit chat is used only if its transcript exists; otherwise the newest chat."""
    root = agent_transcripts_dir(projects_dir, workspace)
    if chat_id is not None:
        candidate = files.join(root, chat_id, f"{chat_id}.jsonl")
        return candidate if files.is_file(candidate) else None

    def candidates():
        for directory in files.entries(root):
            if not files.is_dir(directory):
                continue
            name = files.file_name(directory)
            if name is None:
                continue
            transcript = files.join(directory, f"{files.lossy(name)}.jsonl")
            if not files.is_file(transcript):
                continue
            stamp = files.mtime(transcript)
            if stamp is not None:
                yield stamp, transcript

    return files.newest(candidates())


def _text_parts(value: object) -> str | None:
    content = v.get(v.get(value, "message"), "content")
    if not isinstance(content, list):
        return None
    parts = []
    for item in content:
        if v.as_str(v.get(item, "type")) == "text":
            text = v.as_str(v.get(item, "text"))
            if text is not None and trim(text):
                parts.append(trim(text))
    return "\n".join(parts) if parts else None


def recent_assistant_texts(path: str, tail_lines: int) -> list[str]:
    texts = []
    for value in files.tail_values(path, tail_lines):
        if v.as_str(v.get(value, "type")) == "assistant":
            text = _text_parts(value)
            if text is not None:
                texts.append(text)
                continue
        if v.as_str(v.get(value, "role")) == "assistant":
            text = _text_parts(value)
            if text is not None:
                texts.append(text)
    return texts


def capture_cursor_session(hub: Hub, cx: Capture, workspace: str, cursor_session_id: str | None,
                           hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "cursor", workspace, cursor_session_id)
    if session_id is None:
        return outcome()
    return capture_cursor_session_from(cx.cursor_projects(), hub, cx, files.canonicalize(workspace),
                                       session_id, hub_session_id)


def capture_cursor_session_from(projects_dir: str, hub: Hub, cx: Capture, workspace: str,
                                cursor_session_id: str | None, hub_session_id: str | None) -> dict:
    path = latest_transcript_path(projects_dir, workspace, cursor_session_id)
    if path is None:
        return outcome()
    key = files.lossy(workspace)
    if cx.seams.get_harness_session(hub, "cursor", key) is None:
        parent = files.parent(path)
        disk_session_id = files.file_name(parent) if parent is not None else None
        if disk_session_id is None:
            return outcome()
        cx.seams.register_harness_session(hub, "cursor", key, files.lossy(disk_session_id), None)
    texts = recent_assistant_texts(path, TAIL_LINES)
    captured = record_texts(hub, "cursor", "cursor", hub_session_id, texts, workspace)
    return outcome(True, len(texts), captured)
