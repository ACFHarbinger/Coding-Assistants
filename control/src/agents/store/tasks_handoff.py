"""Handoff context filters and metadata (``store/handoff_filter.rs``, ``store/tasks/handoff.rs``).

Without ``context_filter`` a handoff body is the instruction plus the advance note. A filter
seeds a reduced "Prior context" section instead: the task's earlier non-system messages, then
the note, run through ``strip_tools``, ``cap:<n>`` and ``summarize`` left to right.
``handoff_metadata`` (``reason`` / ``priority``) is audit-only and never picks the recipient.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from src.agents.store.audit import record_audit_event
from src.agents.store.errors import StoreError, invalid
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.tasks_serde import serde_loads
from src.agents.store.tasks_steps import step_dispatch_body
from src.agents.store.text import trim

_FILTER_GRAMMAR = "context_filter must be strip_tools, cap:<n>, summarize, or a comma-separated list"
_PRIOR = "\n\n---\nPrior context:\n"
_REMOTE = "\n\n---\nRemote result ("
_TOOL_PREFIXES = ("tool:", "tool_call", "function_call", "[tool]", "tool result:")
_TOOL_NEEDLES = ('"tool_calls"', '"tool_use"', '"tool_result"', '"function_call"', '"function_calls"')
_TOOL_TYPES = frozenset({
    "tool_use", "tool_result", "function_call", "function_call_output", "VIEW_FILE", "LIST_DIR",
    "RUN_COMMAND", "REPLACE_FILE_CONTENT", "WRITE_TO_FILE", "MULTI_REPLACE_FILE_CONTENT",
    "READ_URL_CONTENT", "SEARCH_WEB", "GREP_SEARCH", "INVOKE_SUBAGENT",
})
_USIZE = re.compile(r"\+?[0-9]+")
SERDE_RECURSION_LIMIT = 128


def rust_lines(text: str) -> list[str]:
    """``str::lines``: split on ``\\n``; a ``\\r`` goes only with the ``\\n`` after it.

    A bare ``\\r`` ending the text stays on the last line (``"baz\\r"`` -> ``["baz\\r"]``).
    """
    if not text:
        return []
    parts = text.split("\n")
    if text.endswith("\n"):
        parts.pop()
        return [p[:-1] if p.endswith("\r") else p for p in parts]
    return [p[:-1] if p.endswith("\r") else p for p in parts[:-1]] + parts[-1:]




# ---------------------------------------------------------------------------- validation


def _parse_filter(spec: str) -> list[tuple[str, int]]:
    if not spec:
        raise invalid(_FILTER_GRAMMAR)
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
    _parse_filter(trim(spec))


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


def _prefix_step(index: int, err: StoreError) -> StoreError:
    return invalid(f"step {index}: {err.message}") if err.kind == "invalid" else err


def validate_step_handoff(step: dict, index: int) -> None:
    """At create: metadata, then filter, each refusal prefixed with the step index."""
    try:
        if step.get("handoff_metadata") is not None:
            validate_handoff_metadata(step["handoff_metadata"])
        if step.get("context_filter") is not None:
            validate_context_filter(step["context_filter"])
    except StoreError as err:
        raise _prefix_step(index, err) from err


# ---------------------------------------------------------------------------- filtering


@dataclass
class PriorLine:
    """One prior-context line; attribution stays in ``prefix`` until render."""

    text: str
    prefix: str | None
    strip: bool


def render_prior_lines(lines: list[PriorLine]) -> str:
    return "\n".join(f"{line.prefix}{line.text}" if line.prefix is not None else line.text for line in lines)


def _ascii_lower(text: str) -> str:
    return text.encode("utf-8").lower().decode("utf-8")


def is_tool_noise(line: str) -> bool:
    trimmed = trim(line)
    if not trimmed:
        return False
    lower = _ascii_lower(trimmed)
    if lower.startswith(_TOOL_PREFIXES) or any(needle in lower for needle in _TOOL_NEEDLES):
        return True
    if _too_deep(trimmed):
        return False
    try:
        value = serde_loads(trimmed)  # serde refuses NaN, 1e400 and lone surrogates: not noise
    except (ValueError, RecursionError):
        return False
    if not isinstance(value, dict):
        return False
    if any(key in value for key in ("tool_calls", "tool_use", "tool_result", "function_call")):
        return True
    kind = value.get("type")
    return isinstance(kind, str) and kind in _TOOL_TYPES


def _too_deep(text: str) -> bool:
    """serde_json refuses nesting 128 deep (its recursion limit); such a line is not noise."""
    depth, in_string, escaped = 0, False, False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        elif ch == '"':
            in_string = True
        elif ch in "[{":
            depth += 1
            if depth >= SERDE_RECURSION_LIMIT:
                return True
        elif ch in "]}":
            depth -= 1
    return False


def _clip(line: str) -> str:
    text = trim(line)
    return text if len(text) <= 160 else text[:160] + "…"


def summarize(text: str) -> str:
    """A deterministic digest: line and char counts, first and last line. No model."""
    trimmed = trim(text)
    if not trimmed:
        return ""
    lines = [line for line in rust_lines(trimmed) if trim(line)]
    first = _clip(lines[0] if lines else "")
    last = _clip(lines[-1] if lines else "")
    return f"{len(lines)} lines, {len(trimmed)} chars\nfirst: {first}\nlast: {last}"


def filter_attributed_prior(lines: list[PriorLine], spec: str) -> str:
    for kind, n in _parse_filter(trim(spec)):
        if kind == "strip_tools":
            lines = [line for line in lines if not line.strip or not is_tool_noise(line.text)]
        elif kind == "cap":
            if len(lines) > n:
                lines = lines[len(lines) - n:]
        else:
            lines = [PriorLine(text, None, True) for text in rust_lines(summarize(render_prior_lines(lines)))]
    return render_prior_lines(lines)


def render_filtered(instruction: str, filtered: str) -> str:
    return instruction if not trim(filtered) else f"{instruction}{_PRIOR}{filtered}"


def original_handoff_body(body: str) -> str:
    """For handoffs stored before ``context_body``: drop the seeded prior, keep a remote result."""
    if _PRIOR not in body:
        return body
    instruction, seeded = body.split(_PRIOR, 1)
    if _REMOTE in seeded:
        return f"{instruction}{_REMOTE}{seeded.rsplit(_REMOTE, 1)[1]}"
    return instruction


def prior_lines(hub: Hub, task_id: str, note: str | None) -> list[PriorLine]:
    rows = hub.conn.execute(
        "SELECT from_agent, to_agent, kind, body, context_body FROM messages"
        " WHERE task_id = ? AND kind != 'system' ORDER BY created_at ASC, rowid ASC",
        (task_id,),
    ).fetchall()
    lines: list[PriorLine] = []
    for from_agent, to_agent, kind, body, original in rows:
        if original is None:
            original = original_handoff_body(body) if kind == "handoff" else body
        for i, text in enumerate(rust_lines(original)):
            lines.append(PriorLine(text, f"{from_agent} -> {to_agent} ({kind}): " if i == 0 else None, True))
    if note is not None and trim(note):
        lines.extend(PriorLine(text, None, False) for text in rust_lines(f"note: {trim(note)}"))
    return lines


# ---------------------------------------------------------------------------- dispatch


@dataclass
class PreparedHandoff:
    body: str
    filtered: bool = False
    prior_before: int = 0
    prior_after: int = 0


def prepare_handoff(hub: Hub, task_id: str, step: dict, note: str | None) -> PreparedHandoff:
    spec = trim(step.get("context_filter") or "")
    if not spec:
        return PreparedHandoff(step_dispatch_body(step, note))
    validate_context_filter(spec)
    lines = prior_lines(hub, task_id, note)
    filtered = filter_attributed_prior(lines, spec)
    return PreparedHandoff(
        render_filtered(step["instruction"], filtered), True, len(render_prior_lines(lines)), len(filtered)
    )


def record_handoff_audit(hub: Hub, task: dict, step: dict, stage_label: str, prepared: PreparedHandoff) -> None:
    """Metadata and filter stats, never the instruction or prior text. Errors propagate."""
    root = task["workspace_path"] if task["workspace_path"] is not None else "."
    if step.get("handoff_metadata") is not None:
        validate_handoff_metadata(step["handoff_metadata"])
        body = {"task_id": task["id"], "to_agent": step["agent"], "stage": stage_label, "metadata": step["handoff_metadata"]}
        record_audit_event(hub, root, root, "handoff.metadata", to_compact(body))
    if prepared.filtered:
        body = {
            "task_id": task["id"],
            "to_agent": step["agent"],
            "stage": stage_label,
            "filter": step.get("context_filter"),
            "before_chars": prepared.prior_before,
            "after_chars": prepared.prior_after,
        }
        record_audit_event(hub, root, root, "handoff.context_filtered", to_compact(body))
