"""Handoff options on a schedule (``schedule/handoff.rs``) and the filters they use.

The filter grammar and ``prior_lines`` are ports of ``store/handoff_filter.rs`` and
``store/tasks/handoff.rs``, which workflow tasks share. They live here until a lane owns
them for both callers. A context filter is a comma-separated list applied left to right:
``strip_tools``, ``cap:<n>`` (1..=10000 lines) and ``summarize``. Metadata is audit-only.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from src.agents.store import audit
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

_GRAMMAR = "context_filter must be strip_tools, cap:<n>, summarize, or a comma-separated list"
_TOOL_TYPES = frozenset({
    "tool_use", "tool_result", "function_call", "function_call_output", "VIEW_FILE", "LIST_DIR",
    "RUN_COMMAND", "REPLACE_FILE_CONTENT", "WRITE_TO_FILE", "MULTI_REPLACE_FILE_CONTENT",
    "READ_URL_CONTENT", "SEARCH_WEB", "GREP_SEARCH", "INVOKE_SUBAGENT",
})
_NEEDLES = ('"tool_calls"', '"tool_use"', '"tool_result"', '"function_call"', '"function_calls"')
_PRIOR_MARK = "\n\n---\nPrior context:\n"


@dataclass
class PriorLine:
    """One prior-context line; ``prefix`` is the attribution, added at render time."""

    text: str
    prefix: str | None = None
    strip: bool = True  # stored message bodies are stripped; advance notes are not


def _parse_usize(text: str) -> int | None:
    """``str::parse::<usize>()``: an optional ``+`` then ASCII digits."""
    digits = text[1:] if text.startswith("+") else text
    if not digits or not all("0" <= c <= "9" for c in digits):
        return None
    value = int(digits)
    return value if value < 2**64 else None


def parse_steps(spec: str) -> list[tuple[str, int]]:
    if not spec:
        raise invalid(_GRAMMAR)
    steps: list[tuple[str, int]] = []
    for raw in spec.split(","):
        token = trim(raw)
        if not token:
            raise invalid("context_filter has an empty step")
        if token in ("strip_tools", "summarize"):
            steps.append((token, 0))
        elif token.startswith("cap:"):
            n = _parse_usize(token[4:])
            if n is None:
                raise invalid(f"context_filter cap must be a positive integer, got {token}")
            if n == 0 or n > 10_000:
                raise invalid("context_filter cap must be from 1 to 10000")
            steps.append(("cap", n))
        else:
            raise invalid(f"unknown context_filter step '{token}' (expected strip_tools, cap:<n>, summarize)")
    return steps


def validate_context_filter(spec: str) -> None:
    parse_steps(trim(spec))


def validate_handoff_metadata(value: object) -> None:
    """Only ``reason`` (non-empty string) and ``priority`` (string or number) are allowed."""
    if not isinstance(value, dict):
        raise invalid("handoff_metadata must be a JSON object with reason and/or priority")
    if not value:
        raise invalid("handoff_metadata must include reason and/or priority")
    for key in sorted(value):  # serde_json's Map iterates in key order
        item = value[key]
        if key == "reason":
            if not isinstance(item, str) or not trim(item):
                raise invalid("handoff_metadata.reason must be a non-empty string")
        elif key == "priority":
            number = isinstance(item, (int, float)) and not isinstance(item, bool)
            if not (number or (isinstance(item, str) and trim(item))):
                raise invalid("handoff_metadata.priority must be a string or number")
        else:
            raise invalid(f"handoff_metadata key '{key}' is not reason or priority")


def validate_schedule_handoff_options(metadata: object, context_filter: str | None) -> None:
    """Refuse bad options before the row exists. Blank filter text means no filter."""
    if metadata is not None:
        validate_handoff_metadata(metadata)
    spec = None if context_filter is None else trim(context_filter)
    if spec:
        validate_context_filter(spec)


def render_prior_lines(lines: list[PriorLine]) -> str:
    return "\n".join(f"{line.prefix}{line.text}" if line.prefix is not None else line.text for line in lines)


def _ascii_lower(text: str) -> str:
    return "".join(c.lower() if "A" <= c <= "Z" else c for c in text)


def is_tool_noise(line: str) -> bool:
    trimmed = trim(line)
    if not trimmed:
        return False
    lower = _ascii_lower(trimmed)
    if lower.startswith(("tool:", "tool_call", "function_call", "[tool]", "tool result:")):
        return True
    if any(needle in lower for needle in _NEEDLES):
        return True
    try:
        value = json.loads(trimmed)
    except ValueError:
        return False
    if not isinstance(value, dict):
        return False
    if any(key in value for key in ("tool_calls", "tool_use", "tool_result", "function_call")):
        return True
    kind = value.get("type")
    return isinstance(kind, str) and kind in _TOOL_TYPES


def _rust_lines(text: str) -> list[str]:
    """``str::lines``: split on ``\\n``, drop one trailing ``\\r`` per line and a final empty line."""
    if not text:
        return []
    parts = text.split("\n")
    if parts[-1] == "":
        parts.pop()
    return [p[:-1] if p.endswith("\r") else p for p in parts]


def _clip(line: str) -> str:
    chars = trim(line)
    return chars if len(chars) <= 160 else chars[:160] + "…"


def summarize(text: str) -> str:
    trimmed = trim(text)
    if not trimmed:
        return ""
    lines = [line for line in _rust_lines(trimmed) if trim(line)]
    first = _clip(lines[0] if lines else "")
    last = _clip(lines[-1] if lines else "")
    return f"{len(lines)} lines, {len(trimmed)} chars\nfirst: {first}\nlast: {last}"


def filter_attributed_prior(lines: list[PriorLine], spec: str) -> str:
    """Apply the filter steps to raw lines, then render them with attribution."""
    for step, n in parse_steps(trim(spec)):
        if step == "strip_tools":
            lines = [line for line in lines if not line.strip or not is_tool_noise(line.text)]
        elif step == "cap":
            if len(lines) > n:
                lines = lines[len(lines) - n:]
        else:
            lines = [PriorLine(text, None, True) for text in _rust_lines(summarize(render_prior_lines(lines)))]
    return render_prior_lines(lines)


def render_filtered(instruction: str, filtered: str) -> str:
    return instruction if not trim(filtered) else f"{instruction}{_PRIOR_MARK}{filtered}"


def original_handoff_body(body: str) -> str:
    """A handoff body without its rendered seed (handoffs from before ``context_body``)."""
    instruction, found, seeded = body.partition(_PRIOR_MARK)
    if not found:
        return body
    marker = "\n\n---\nRemote result ("
    if marker in seeded:
        return f"{instruction}{marker}{seeded.rsplit(marker, 1)[1]}"
    return instruction


def prior_lines(hub: Hub, task_id: str, note: str | None) -> list[PriorLine]:
    """Earlier non-system messages on ``task_id``, then the re-prompt note."""
    rows = hub.conn.execute(
        "SELECT from_agent, to_agent, kind, body, context_body FROM messages "
        "WHERE task_id = ? AND kind != 'system' ORDER BY created_at ASC, rowid ASC",
        (task_id,),
    ).fetchall()
    lines: list[PriorLine] = []
    for sender, recipient, kind, body, original in rows:
        if original is None:
            original = original_handoff_body(body) if kind == "handoff" else body
        for i, text in enumerate(_rust_lines(original)):
            lines.append(PriorLine(text, f"{sender} -> {recipient} ({kind}): " if i == 0 else None, True))
    note = None if note is None else trim(note)
    if note:
        lines.extend(PriorLine(text, None, False) for text in _rust_lines(f"note: {note}"))
    return lines


def _schedule_detail(instruction: str, body: str) -> str:
    prefix = f"{instruction}\n\n---\n"
    return body[len(prefix):] if body.startswith(prefix) else ""


def schedule_handoff_body(hub: Hub, task: dict, body: str) -> str:
    """``body`` filtered when the schedule opted in; otherwise unchanged."""
    spec = trim(task.get("context_filter") or "")
    if not spec:
        return body
    validate_context_filter(spec)
    detail = _schedule_detail(task["instruction"], body)
    lines = prior_lines(hub, task["id"], detail or None)
    return render_filtered(task["instruction"], filter_attributed_prior(lines, spec))


def audit_schedule_handoff(hub: Hub, task: dict, to_agent: str) -> None:
    """Audit-only rows for a dispatch that carries metadata or a filter."""
    spec = trim(task.get("context_filter") or "") or None
    meta = task.get("handoff_metadata")
    if meta is None and spec is None:
        return
    ws = task["workspace"]
    if meta is not None:
        validate_handoff_metadata(meta)
        audit.record_audit_event(hub, ws, ws, "handoff.metadata",
                                 to_compact({"schedule_id": task["id"], "to_agent": to_agent, "metadata": meta}))
    if spec is not None:
        audit.record_audit_event(hub, ws, ws, "handoff.context_filtered",
                                 to_compact({"schedule_id": task["id"], "to_agent": to_agent, "filter": spec}))
