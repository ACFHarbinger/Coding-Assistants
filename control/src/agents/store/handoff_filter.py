"""Opt-in prior-context filters for handoff seeding (``store/handoff_filter.rs``).

A context filter is a comma-separated list applied left to right: ``strip_tools``,
``cap:<n>`` (1..=10000 lines) and ``summarize`` (a deterministic digest, no model). Workflow
steps (``tasks_handoff``) and schedules (``schedule_handoff``) both use it. ``handoff_metadata``
(``reason`` / ``priority``) is audit-only and never picks the recipient.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from src.agents.serde_json import loads as serde_loads
from src.agents.store.errors import invalid
from src.agents.store.text import rust_lines, trim

_GRAMMAR = "context_filter must be strip_tools, cap:<n>, summarize, or a comma-separated list"
_TOOL_PREFIXES = ("tool:", "tool_call", "function_call", "[tool]", "tool result:")
_TOOL_NEEDLES = ('"tool_calls"', '"tool_use"', '"tool_result"', '"function_call"', '"function_calls"')
_TOOL_TYPES = frozenset({
    "tool_use", "tool_result", "function_call", "function_call_output", "VIEW_FILE", "LIST_DIR",
    "RUN_COMMAND", "REPLACE_FILE_CONTENT", "WRITE_TO_FILE", "MULTI_REPLACE_FILE_CONTENT",
    "READ_URL_CONTENT", "SEARCH_WEB", "GREP_SEARCH", "INVOKE_SUBAGENT",
})
_USIZE = re.compile(r"\+?[0-9]+")  # str::parse::<usize>


# ---------------------------------------------------------------------------- validation


def parse_steps(spec: str) -> list[tuple[str, int]]:
    if not spec:
        raise invalid(_GRAMMAR)
    steps = []
    for raw in spec.split(","):
        token = trim(raw)
        if not token:
            raise invalid("context_filter has an empty step")
        if token in ("strip_tools", "summarize"):
            steps.append((token, 0))
        elif token.startswith("cap:"):
            digits = token[4:]
            if not _USIZE.fullmatch(digits) or int(digits) >= 2**64:
                raise invalid(f"context_filter cap must be a positive integer, got {token}")
            n = int(digits)
            if n == 0 or n > 10_000:
                raise invalid("context_filter cap must be from 1 to 10000")
            steps.append(("cap", n))
        else:
            raise invalid(f"unknown context_filter step '{token}' (expected strip_tools, cap:<n>, summarize)")
    return steps


def validate_context_filter(spec: str) -> None:
    parse_steps(trim(spec))


def validate_handoff_metadata(value: object) -> None:
    """Only ``reason`` (non-blank string) and ``priority`` (number or non-blank string)."""
    if not isinstance(value, dict):
        raise invalid("handoff_metadata must be a JSON object with reason and/or priority")
    if not value:
        raise invalid("handoff_metadata must include reason and/or priority")
    for key in sorted(value):  # serde_json's Map is a BTreeMap
        item = value[key]
        if key == "reason":
            if not isinstance(item, str) or not trim(item):
                raise invalid("handoff_metadata.reason must be a non-empty string")
        elif key == "priority":
            number = (isinstance(item, int) and not isinstance(item, bool)) or (
                isinstance(item, float) and math.isfinite(item)  # serde_json never yields NaN or inf
            )
            if not number and not (isinstance(item, str) and trim(item)):
                raise invalid("handoff_metadata.priority must be a string or number")
        else:
            raise invalid(f"handoff_metadata key '{key}' is not reason or priority")


# ---------------------------------------------------------------------------- filtering


@dataclass
class PriorLine:
    """One prior-context line; attribution stays in ``prefix`` until render.

    ``strip`` is False for the advance note, which ``strip_tools`` never drops.
    """

    text: str
    prefix: str | None = None
    strip: bool = True


def render_prior_lines(lines: list[PriorLine]) -> str:
    return "\n".join(f"{line.prefix}{line.text}" if line.prefix is not None else line.text for line in lines)


def _ascii_lower(text: str) -> str:
    """``str::to_ascii_lowercase``."""
    return "".join(c.lower() if "A" <= c <= "Z" else c for c in text)


def is_tool_noise(line: str) -> bool:
    trimmed = trim(line)
    if not trimmed:
        return False
    lower = _ascii_lower(trimmed)
    if lower.startswith(_TOOL_PREFIXES) or any(needle in lower for needle in _TOOL_NEEDLES):
        return True
    try:
        value = serde_loads(trimmed)  # serde refuses NaN, 1e400, lone surrogates, deep nesting
    except ValueError:
        return False
    if not isinstance(value, dict):
        return False
    if any(key in value for key in ("tool_calls", "tool_use", "tool_result", "function_call")):
        return True
    kind = value.get("type")
    return isinstance(kind, str) and kind in _TOOL_TYPES


def _clip(line: str) -> str:
    text = trim(line)
    return text if len(text) <= 160 else text[:160] + "…"


def summarize(text: str) -> str:
    """Line and char counts, first and last line."""
    trimmed = trim(text)
    if not trimmed:
        return ""
    lines = [line for line in rust_lines(trimmed) if trim(line)]
    first = _clip(lines[0] if lines else "")
    last = _clip(lines[-1] if lines else "")
    return f"{len(lines)} lines, {len(trimmed)} chars\nfirst: {first}\nlast: {last}"


def filter_attributed_prior(lines: list[PriorLine], spec: str) -> str:
    """Apply the filter steps to raw lines, then render them with attribution."""
    for kind, n in parse_steps(trim(spec)):
        if kind == "strip_tools":
            lines = [line for line in lines if not line.strip or not is_tool_noise(line.text)]
        elif kind == "cap":
            if len(lines) > n:
                lines = lines[len(lines) - n:]
        else:
            lines = [PriorLine(text, None, True) for text in rust_lines(summarize(render_prior_lines(lines)))]
    return render_prior_lines(lines)
