"""Kimi Code CLI capture (``bridge/kimi_wire.rs``, ``src-tauri/src/harness/kimi.rs``).

A session directory holds one wire log per agent, ``agents/<name>/wire.jsonl`` (``main`` plus
one per swarm subagent; the legacy layout is a single ``wire.jsonl``). Assistant text comes
from ``content.part`` text loop events and non-injected assistant messages; an event's own
``agentId`` overrides the log's agent. ``main`` records as ``kimi``, others as
``kimi-<worker>``. Spend is the main wire's ``usage.record`` lines.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from src.agents.harness.capture import files
from src.agents.harness.capture.context import Capture, outcome, resolve_capture_session_id
from src.agents.harness.capture.record import record_harness_capture
from src.agents.harness.kimi_spawn import kimi_disk_session_id
from src.agents.providers import values as v
from src.agents.providers.spend.kimi import kimi_measured_turns
from src.agents.providers.spend.turns import record_harness_turn_usage
from src.agents.store.hub import Hub
from src.agents.store.text import trim

TAIL_LINES = 200
SPEND_TAIL_LINES = 2000


@dataclass(frozen=True)
class KimiWireCapture:
    agent: str
    text: str


def _wire_in(directory: str) -> str | None:
    wire = files.join(directory, "agents", "main", "wire.jsonl")
    if files.is_file(wire):
        return wire
    legacy = files.join(directory, "wire.jsonl")
    return legacy if files.is_file(legacy) else None


def _state_id(directory: str) -> str | None:
    try:
        with open(files.join(directory, "state.json"), "rb") as handle:
            raw = handle.read()
    except (OSError, ValueError):
        return None
    try:
        return v.as_str(v.get(v.loads_bytes(raw), "id"))
    except ValueError:
        return None


def _strip(text: str, prefix: str) -> str | None:
    """``str::strip_prefix``."""
    return text[len(prefix):] if text.startswith(prefix) else None


def kimi_session_log_path(sessions_root: str, session_id: str) -> str | None:
    """The session's main wire: ``<wd>/<id>/``, ``<wd>/session_<id>/`` or a ``state.json`` match."""
    disk_id = kimi_disk_session_id(session_id)
    if disk_id is None or not files.is_dir(sessions_root):
        return None
    for wd in files.entries(sessions_root):
        if not files.is_dir(wd):
            continue
        for candidate in (files.join(wd, disk_id), files.join(wd, f"session_{disk_id}")):
            found = _wire_in(candidate)
            if found is not None:
                return found
        for sub in files.entries(wd):
            if not files.is_dir(sub):
                continue
            ident = _state_id(sub)
            if ident is None:
                continue
            if ident == disk_id or _strip(ident, "session_") == disk_id or _strip(disk_id, "session_") == ident:
                found = _wire_in(sub)
                if found is not None:
                    return found
    return None


def kimi_session_wire_logs(main_wire: str) -> list[tuple[str, str]]:
    """Every agent wire of the session, ``main`` first, then the siblings by name."""
    main_dir = files.parent(main_wire)
    agents_dir = None
    if main_dir is not None and files.file_name(main_dir) == "main":
        up = files.parent(main_dir)
        if up is not None and files.file_name(up) == "agents" and files.is_dir(up):
            agents_dir = up
    logs = [("main", main_wire)]
    if agents_dir is None:
        return logs
    siblings = []
    for directory in files.entries(agents_dir):
        if not files.is_dir(directory):
            continue
        name = files.file_name(directory)
        if name is None:
            continue
        name = files.lossy(name)
        if name == "main":
            continue
        wire = files.join(directory, "wire.jsonl")
        if files.is_file(wire):
            siblings.append((name, wire))
    siblings.sort(key=lambda item: item[0].encode("utf-8"))
    return logs + siblings


def kimi_capture_agent_id(wire_agent: str) -> str:
    """``kimi`` for ``main``; ``kimi-<name>`` with the name lower-cased and reduced to
    ``[a-z0-9_-]`` (others become ``-``, outer ``-`` trimmed); ``kimi-subagent`` if nothing is left."""
    if wire_agent == "main":
        return "kimi"
    sanitized = "".join(c.lower() if (c.isascii() and c.isalnum()) or c in "-_" else "-" for c in wire_agent)
    sanitized = sanitized.strip("-")
    return f"kimi-{sanitized}" if sanitized else "kimi-subagent"


def _assistant_text(value: object) -> str | None:
    event_type = v.as_str(v.get(value, "type")) or ""
    if event_type == "context.append_loop_event":
        event = v.get(value, "event")
        if event is None or v.as_str(v.get(event, "type")) != "content.part":
            return None
        part = v.get(event, "part")
        if part is None or v.as_str(v.get(part, "type")) != "text":
            return None
        text = v.as_str(v.get(part, "text"))
        return text if text is not None and trim(text) else None
    if event_type == "context.append_message":
        message = v.get(value, "message")
        if message is None:
            return None
        role = v.as_str(v.get(message, "role")) or ""
        kind = v.as_str(v.get(v.get(message, "origin"), "kind")) or ""
        if role != "assistant" or kind == "injected":
            return None
        content = v.get(message, "content")
        if isinstance(content, str):
            return content if trim(content) else None
        if isinstance(content, list):
            texts = [t for t in (v.as_str(v.get(item, "text")) for item in content
                                 if v.as_str(v.get(item, "type")) == "text") if t is not None and trim(t)]
            return "\n".join(texts) if texts else None
    return None


def recent_kimi_wire_texts(path: str, tail_lines: int, wire_agent: str) -> list[KimiWireCapture]:
    captures = []
    for value in files.tail_values(path, tail_lines):
        text = _assistant_text(value)
        if text is None:
            continue
        agent = v.as_str(v.get(value, "agentId"))
        agent = trim(agent) if agent is not None else ""
        captures.append(KimiWireCapture(agent or wire_agent, text))
    return captures


def capture_kimi_wires(sessions_root: str, hub: Hub, cx: Capture, workspace: str,
                       kimi_session_id: str | None, hub_session_id: str | None) -> dict:
    """``hub::capture_kimi_session_from``: text from every wire of the session."""
    session_id = kimi_session_id or ""
    main_wire = kimi_session_log_path(sessions_root, session_id)
    if main_wire is None:
        return outcome()
    key = files.lossy(workspace)
    if cx.seams.get_harness_session(hub, "kimi", key) is None:
        cx.seams.register_harness_session(hub, "kimi", key, session_id, None)
    scanned = 0
    captured = []
    for wire_agent, wire in kimi_session_wire_logs(main_wire):
        for capture in recent_kimi_wire_texts(wire, TAIL_LINES, wire_agent):
            scanned += 1
            record = record_harness_capture(hub, "kimi", kimi_capture_agent_id(capture.agent), hub_session_id,
                                            capture.text, key)
            if record is not None:
                captured.append(record)
    return outcome(True, scanned, captured)


def capture_kimi_session(hub: Hub, cx: Capture, workspace: str, kimi_session_id: str | None,
                         hub_session_id: str | None) -> dict:
    session_id = resolve_capture_session_id(hub, cx, "kimi", workspace, kimi_session_id)
    if session_id is None:
        return outcome()
    return capture_kimi_session_from(cx.kimi_sessions(), hub, cx, files.canonicalize(workspace),
                                     session_id, hub_session_id)


def capture_kimi_session_from(sessions_root: str, hub: Hub, cx: Capture, workspace: str,
                              kimi_session_id: str | None, hub_session_id: str | None) -> dict:
    """Text from every wire, then the main wire's spend (``src-tauri`` ``kimi.rs``)."""
    result = capture_kimi_wires(sessions_root, hub, cx, workspace, kimi_session_id, hub_session_id)
    if result["transcript_found"]:
        session_id = kimi_session_id or ""
        path = kimi_session_log_path(sessions_root, session_id)
        if path is not None:
            for turn in kimi_measured_turns(Path(path), SPEND_TAIL_LINES, session_id):
                record_harness_turn_usage(hub, hub_session_id, turn)
    return result
