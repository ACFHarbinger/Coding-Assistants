"""Handoffs for workflow steps (``store/tasks/handoff.rs``).

Without ``context_filter`` a handoff body is the instruction plus the advance note. A filter
seeds a reduced "Prior context" section instead: the task's earlier non-system messages, then
the note, run through ``store.handoff_filter``. ``handoff_metadata`` is audit-only. Schedules
reuse ``prior_lines`` and ``render_filtered`` (``schedule_handoff``).
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.store.audit import record_audit_event
from src.agents.store.errors import StoreError, invalid
from src.agents.store.handoff_filter import (
    PriorLine, filter_attributed_prior, render_prior_lines, validate_context_filter, validate_handoff_metadata,
)
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.tasks_steps import step_dispatch_body
from src.agents.store.text import rust_lines, trim

_PRIOR = "\n\n---\nPrior context:\n"
_REMOTE = "\n\n---\nRemote result ("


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


# ---------------------------------------------------------------------------- prior context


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
