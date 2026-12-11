"""Review findings and owner corrections on the audit chain (``store/scorecard/review.rs``, T7).

``record_review_finding`` writes one ``review.finding`` row; an identical earlier finding is
returned instead, so a retry never counts twice. ``record_review_finding_corrected`` writes a
``review.finding_corrected`` row that points at the finding; only the owner may write one.
The reviewer signature that reads these rows is ``scorecard.reviewer_signature``.
"""

from __future__ import annotations

import sqlite3

from src.agents.serde_json import loads as serde_loads
from src.agents.settings.text import rust_debug
from src.agents.store import slice_stamp
from src.agents.store.audit import get_audit_event, record_audit_event
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.scorecard import REVIEW_FINDING_CORRECTED_OP, REVIEW_FINDING_OP
from src.agents.store.scorecard import slice_stamp as read_slice_stamp
from src.agents.store.scorecard import string_field
from src.agents.store.text import trim

# The only actor allowed to correct a finding's classification.
REVIEW_CORRECTION_OWNER = "human"
FINDING_ORIGINS = ("implementation_defect", "changed_requirement", "clarification", "reviewer_preference")
FINDING_SEVERITIES = ("blocking", "major", "minor", "note")


def _debug_list(items: tuple[str, ...]) -> str:
    """``{:?}`` of a ``&[&str]``."""
    return "[" + ", ".join(rust_debug(item) for item in items) + "]"


def same_finding(value: object, finding: dict) -> bool:
    """``same_finding``: the content key of a recorded finding.

    As Rust, the expected task id is compared untrimmed and the note trimmed, so a blank or
    padded task id never matches a stored one.
    """
    def opt_eq(key: str, expected: str | None) -> bool:
        return string_field(value, key) == expected if expected is not None else string_field(value, key) is None

    note = finding.get("note")
    return (
        string_field(value, "reviewer") == trim(finding["reviewer"])
        and string_field(value, "severity") == finding["severity"]
        and string_field(value, "origin") == finding["origin"]
        and opt_eq("task_id", finding.get("task_id"))
        and opt_eq("note", None if note is None else trim(note))
    )


def _enrolled(hub: Hub, reviewer: str) -> bool:
    """``query_row(..).ok()``: any error reads as not enrolled."""
    try:
        row = hub.conn.execute("SELECT id FROM agents WHERE id = ?", (reviewer,)).fetchone()
    except sqlite3.Error:
        return False
    return row is not None and isinstance(row[0], str)


def record_review_finding(hub: Hub, finding: dict) -> dict:
    """Record one classified finding; returns the ``AuditEvent``.

    ``finding`` has the ``ReviewFinding`` fields: ``reviewer``, ``task_id`` (optional),
    ``severity``, ``origin`` and ``note`` (optional). The reviewer must be an agent in the roster.
    """
    reviewer = trim(finding["reviewer"])
    if not reviewer:
        raise invalid("reviewer is required")
    severity, origin = finding["severity"], finding["origin"]
    if severity not in FINDING_SEVERITIES:
        raise invalid(f"unknown severity {rust_debug(severity)} (expected one of {_debug_list(FINDING_SEVERITIES)})")
    if origin not in FINDING_ORIGINS:
        raise invalid(f"unknown origin {rust_debug(origin)} (expected one of {_debug_list(FINDING_ORIGINS)})")
    if not _enrolled(hub, reviewer):
        raise invalid(f"reviewer {rust_debug(reviewer)} is not an enrolled roster agent")

    rows = hub.conn.execute(
        "SELECT id, process_json FROM audit_events WHERE operation = ? ORDER BY rowid DESC", (REVIEW_FINDING_OP,)
    ).fetchall()
    for event_id, raw in rows:
        if not isinstance(event_id, str) or not isinstance(raw, str):
            continue  # rusqlite's get::<String> fails; `rows.flatten()` skips the row
        try:
            value = serde_loads(raw)
        except ValueError:
            continue
        if same_finding(value, finding):
            return get_audit_event(hub.conn, event_id)

    stamp = slice_stamp.registered(finding.get("task_id"), None, reviewer)
    process: dict = {"kind": REVIEW_FINDING_OP, "reviewer": reviewer, "severity": severity, "origin": origin}
    note = finding.get("note")
    if note is not None and trim(note):
        process["note"] = trim(note)
    return slice_stamp.record_stamped_audit(hub, hub.data_dir, REVIEW_FINDING_OP, process, stamp)


def record_review_finding_corrected(hub: Hub, actor: str, finding_id: str, corrected_by: str, reason: str) -> dict:
    """The owner corrects a finding's classification; the finding's row stays on the chain."""
    if trim(actor) != REVIEW_CORRECTION_OWNER:
        raise invalid("only the owner can correct a review finding")
    finding = get_audit_event(hub.conn, finding_id)
    if finding["operation"] != REVIEW_FINDING_OP:
        raise invalid(f"audit event {finding_id} is not a review finding")
    corrected_by = trim(corrected_by)
    if not corrected_by or not trim(reason):
        raise invalid("corrected_by and reason are required")
    meta = read_slice_stamp(finding["process_json"])
    process = {
        "kind": REVIEW_FINDING_CORRECTED_OP,
        "finding_id": finding_id,
        "original_reviewer": meta["agent"],
        "corrected_by": corrected_by,
        "reason": trim(reason),
    }
    root = str(hub.data_dir)
    return record_audit_event(hub, root, root, REVIEW_FINDING_CORRECTED_OP, to_compact(process))
