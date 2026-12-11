"""Claude Code capture (``src-tauri/src/harness/claude.rs``).

Reads ``~/.claude/projects/<workspace with / as ->/<session>.jsonl``. Only assistant text
blocks become captures (not ``thinking`` or ``tool_use``); every turn that reports usage also
records spend once, keyed by the transcript message.
"""

from __future__ import annotations

from pathlib import Path

from src.agents.harness.capture import files
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.harness.capture.dirnames import claude_dir_name
from src.agents.harness.capture.record import record_harness_capture
from src.agents.providers import values as v
from src.agents.providers.spend.claude import claude_recent_assistant_turns
from src.agents.providers.spend.turns import record_harness_turn_usage
from src.agents.store.hub import Hub
from src.agents.store.text import trim

TAIL_LINES = 500


def latest_transcript_path(projects_dir: str, workspace: str, session_id: str | None) -> str | None:
    """``<session_id>.jsonl`` when it exists, else the newest ``*.jsonl`` of the workspace."""
    directory = files.join(projects_dir, claude_dir_name(workspace))
    if session_id is not None:
        candidate = files.join(directory, f"{session_id}.jsonl")
        if files.is_file(candidate):
            return candidate
    return files.newest(
        (stamp, path) for path in files.entries(directory)
        if v.extension(path) == "jsonl"
        for stamp in (files.mtime(path),) if stamp is not None)


def capture_claude_session(hub: Hub, cx: Capture, workspace: str, disk_session_id: str | None,
                           hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "claude", workspace, disk_session_id)
    if session_id is None:
        return outcome()
    return capture_claude_session_from(cx.claude_projects(), hub, cx, workspace, session_id, hub_session_id)


def capture_claude_session_from(projects_dir: str, hub: Hub, cx: Capture, workspace: str,
                                disk_session_id: str | None, hub_session_id: str | None) -> dict:
    path = latest_transcript_path(projects_dir, workspace, disk_session_id)
    if path is None:
        return outcome()
    turns = claude_recent_assistant_turns(Path(path), TAIL_LINES)
    captured = []
    for turn in turns:
        if trim(turn.text):
            record = record_harness_capture(hub, "claude", "claude", hub_session_id, turn.text,
                                            files.lossy(workspace))
            if record is not None:
                captured.append(record)
        record_harness_turn_usage(hub, hub_session_id, turn)
    return outcome(True, len(turns), captured)
