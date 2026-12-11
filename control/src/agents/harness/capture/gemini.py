"""Gemini / Antigravity CLI capture (``src-tauri/src/harness/gemini.rs``).

Reads ``~/.gemini/antigravity-cli/brain/<conversation>/.system_generated/logs/transcript.jsonl``.
Model steps with non-blank ``content`` are captured, except tool steps, steps with tool
calls and tool-output snippets. The text is trimmed.
"""

from __future__ import annotations

from src.agents.harness.capture import files
from src.agents.harness.capture.common import record_texts
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.providers import values as v
from src.agents.store.hub import Hub
from src.agents.store.text import trim

TAIL_LINES = 500
_LOG = (".system_generated", "logs", "transcript.jsonl")
_TOOL_STEPS = frozenset((
    "VIEW_FILE", "LIST_DIR", "RUN_COMMAND", "REPLACE_FILE_CONTENT", "WRITE_TO_FILE",
    "MULTI_REPLACE_FILE_CONTENT", "READ_URL_CONTENT", "SEARCH_WEB", "ASK_QUESTION",
    "DEFINE_SUBAGENT", "INVOKE_SUBAGENT", "MANAGE_SUBAGENTS", "MANAGE_TASK", "SCHEDULE",
    "SEND_MESSAGE", "GENERATE_IMAGE", "GREP_SEARCH",
))
_SKIP_PREFIXES = ("Created At:", "Completed At:", "File Path:", "<USER_REQUEST>", "{{ CHECKPOINT", "```json")


def latest_gemini_transcript_path(brain_dir: str, conversation_id: str | None) -> str | None:
    if conversation_id is not None:
        candidate = files.join(brain_dir, conversation_id, *_LOG)
        if files.is_file(candidate):
            return candidate

    def candidates():
        for directory in files.entries(brain_dir):
            log = files.join(directory, *_LOG)
            if files.is_file(log):
                stamp = files.mtime(log)
                if stamp is not None:
                    yield stamp, log

    return files.newest(candidates())


def recent_gemini_assistant_texts(path: str, tail_lines: int) -> list[str]:
    texts = []
    for value in files.tail_values(path, tail_lines):
        msg_type = v.as_str(v.get(value, "type"))
        source = v.as_str(v.get(value, "source"))
        if source != "MODEL" and msg_type != "PLANNER_RESPONSE":
            continue
        if msg_type in _TOOL_STEPS:
            continue
        calls = v.get(value, "tool_calls")
        if isinstance(calls, list) and calls:
            continue
        content = v.as_str(v.get(value, "content"))
        if content is None:
            continue
        trimmed = trim(content)
        if not trimmed:
            continue
        if trimmed.startswith(_SKIP_PREFIXES) or "The following code has been modified" in trimmed:
            continue
        texts.append(trimmed)
    return texts


def capture_gemini_session(hub: Hub, cx: Capture, workspace: str, gemini_session_id: str | None,
                           hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "gemini", workspace, gemini_session_id)
    if session_id is None:
        return outcome()
    return capture_gemini_session_from(cx.gemini_brain(), hub, cx, workspace, session_id, hub_session_id)


def capture_gemini_session_from(brain_dir: str, hub: Hub, cx: Capture, workspace: str,
                                gemini_session_id: str | None, hub_session_id: str | None) -> dict:
    path = latest_gemini_transcript_path(brain_dir, gemini_session_id)
    if path is None:
        return outcome()
    texts = recent_gemini_assistant_texts(path, TAIL_LINES)
    captured = record_texts(hub, "gemini", "gemini", hub_session_id, texts, workspace)
    return outcome(True, len(texts), captured)
