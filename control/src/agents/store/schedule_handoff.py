"""Handoff options on a schedule (``schedule/handoff.rs``).

A schedule may carry ``handoff_metadata`` (audit-only) and a ``context_filter``. The filter
grammar is ``store.handoff_filter``; the prior context and its rendering are the workflow
ones (``tasks_handoff.prior_lines`` / ``render_filtered``), as in Rust.
"""

from __future__ import annotations

from src.agents.store import audit
from src.agents.store.handoff_filter import (
    filter_attributed_prior, validate_context_filter, validate_handoff_metadata,
)
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.tasks_handoff import prior_lines, render_filtered
from src.agents.store.text import trim


def validate_schedule_handoff_options(metadata: object, context_filter: str | None) -> None:
    """Refuse bad options before the row exists. Blank filter text means no filter."""
    if metadata is not None:
        validate_handoff_metadata(metadata)
    spec = None if context_filter is None else trim(context_filter)
    if spec:
        validate_context_filter(spec)


def schedule_detail(instruction: str, body: str) -> str:
    """The text a dispatch body adds after ``<instruction>\n\n---\n``; empty without it."""
    prefix = f"{instruction}\n\n---\n"
    return body[len(prefix):] if body.startswith(prefix) else ""


def schedule_handoff_body(hub: Hub, task: dict, body: str) -> str:
    """``body`` filtered when the schedule opted in; otherwise unchanged."""
    spec = trim(task.get("context_filter") or "")
    if not spec:
        return body
    validate_context_filter(spec)
    detail = schedule_detail(task["instruction"], body)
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
