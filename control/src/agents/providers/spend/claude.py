"""Claude Code transcript spend (``harness/spend.rs``).

Assistant entries of a session transcript, newest ``tail_lines``: text blocks are the reply;
``input_tokens`` prompt, ``output_tokens`` completion, cache read + creation cache (absent
when both are zero). A tool- or thinking-only response still counts when it reports usage.
"""

from __future__ import annotations

from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.spend.turns import (
    HarnessTurnUsage, file_stem, nonblank_str, read_text, tail_start, u32_field,
)
from src.agents.store.text import trim


def _message_id(line: object, raw: str) -> str:
    found = nonblank_str(v.get(v.get(line, "message"), "id"))
    if found is None:
        found = nonblank_str(v.get(line, "uuid"))
    return found if found is not None else v.stable_line_id(raw)


def _session(path: Path, line: object) -> str:
    found = nonblank_str(v.get(line, "sessionId"))
    if found is not None:
        return found
    stem = file_stem(path)
    return stem if stem is not None else "unknown"


def claude_recent_assistant_turns(path: Path, tail_lines: int) -> list[HarnessTurnUsage]:
    raw = read_text(path)
    if raw is None:
        return []
    lines = v.rust_lines(raw)
    turns = []
    for line in lines[tail_start(len(lines), tail_lines):]:
        line = trim(line)
        if not line:
            continue
        try:
            value = v.loads(line)
        except ValueError:
            continue
        if v.as_str(v.get(value, "type")) != "assistant":
            continue
        message = v.get(value, "message")
        if message is None:
            continue
        content = v.get(message, "content")
        if not isinstance(content, list):
            continue
        text = "\n\n".join(t for t in (v.as_str(v.get(item, "text")) for item in content
                                       if v.as_str(v.get(item, "type")) == "text") if t is not None)
        usage = v.get(message, "usage")
        prompt = u32_field(usage, "input_tokens") if usage is not None else None
        completion = u32_field(usage, "output_tokens") if usage is not None else None
        cache = None
        if usage is not None:
            read = u32_field(usage, "cache_read_input_tokens") or 0
            creation = u32_field(usage, "cache_creation_input_tokens") or 0
            if read > 0 or creation > 0:
                cache = (read + creation) & v.U32_MAX  # u32 add (wraps in release builds)
        measured = prompt is not None or completion is not None or cache is not None
        if not trim(text) and not measured:
            continue
        turns.append(HarnessTurnUsage(
            "claude", "claude", text, v.as_str(v.get(message, "model")), prompt, completion, cache,
            f"{_session(path, value)}:{_message_id(value, line)}"))
    return turns
