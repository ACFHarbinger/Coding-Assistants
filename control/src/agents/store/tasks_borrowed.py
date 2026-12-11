"""Store queries the workflow family needs from families other lanes own.

Each ``_borrowed_*`` function is a minimal private port of one Rust function, kept here until
the owning lane's module exists; the lead folds them into that module later.

| Function | Rust source | Owner |
| --- | --- | --- |
| ``_borrowed_get_wake_policy`` / ``_borrowed_set_wake_policy`` | ``policies/mod.rs`` | wake policy |
| ``_borrowed_send_message`` | ``messages/send.rs`` ``send_message_with_context`` | P6 messaging |
| ``_borrowed_get_message_created_at`` | ``messages/queries.rs`` ``get_message`` | P6 messaging |
| ``_borrowed_request_wake`` | ``messages/wakes.rs`` ``request_wake`` | P6 wakes |
| ``_borrowed_sweep_oversight_exceptions`` | ``agents/oversight/mod.rs`` | P7 part 2 |
| ``_borrowed_list_work_sessions`` | ``agents/mod.rs`` ``list_work_sessions`` | P4 workspaces |
| ``_borrowed_list_pending_gate_approvals`` | ``roles/gate.rs`` | P7 part 2 |
| ``_borrowed_has_guardrails`` | ``store/guardrails.rs`` ``effective_guardrails`` | guardrails |
"""

from __future__ import annotations

import json
import uuid
from decimal import Decimal

from src.agents.store import sync_lock
from src.agents.store.agents import upsert_agent
from src.agents.store.audit import record_audit_event, set_audit_status
from src.agents.store.clock import now_ns, now_rfc3339
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact, to_fixture_text
from src.agents.store.oversight import OP_EXCEPTION, OVERSIGHT_ROOT, exception_facts, lapse_reason
from src.agents.store.text import trim
from src.agents.store.workspaces import get_work_session

DEFAULT_WAKE_POLICY = {"default_requires_human_gate": True, "allow_auto_wake": True}


def rust_f64(value: float) -> str:
    """Rust ``format!("{}", f64)``: shortest round-trip digits, never an exponent."""
    value = float(value)
    if value != value:
        return "NaN"
    if value in (float("inf"), float("-inf")):
        return "inf" if value > 0 else "-inf"
    text = format(Decimal(repr(value)), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


# ---------------------------------------------------------------------------- wake policy


def _borrowed_get_wake_policy(hub: Hub) -> dict:
    """``get_wake_policy``: the ``meta.wake_policy`` JSON, or the default (gate every wake)."""
    row = hub.conn.execute("SELECT value FROM meta WHERE key = 'wake_policy'").fetchone()
    if row is None:
        return dict(DEFAULT_WAKE_POLICY)
    try:
        value = json.loads(row[0])
    except ValueError as err:
        raise invalid(f"wake_policy JSON corrupt: {err}") from err
    if not isinstance(value, dict):
        raise invalid("wake_policy JSON corrupt: expected an object")
    for key in ("default_requires_human_gate", "allow_auto_wake"):
        if not isinstance(value.get(key), bool):
            raise invalid(f"wake_policy JSON corrupt: missing field `{key}`")
    return {key: value[key] for key in ("default_requires_human_gate", "allow_auto_wake")}


def _borrowed_set_wake_policy(hub: Hub, policy: dict) -> None:
    """``set_wake_policy``: serde field order, compact."""
    text = (
        '{"default_requires_human_gate":' + to_compact(bool(policy["default_requires_human_gate"]))
        + ',"allow_auto_wake":' + to_compact(bool(policy["allow_auto_wake"])) + "}"
    )
    hub.conn.execute(
        "INSERT INTO meta(key, value) VALUES ('wake_policy', ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (text,),
    )


# ---------------------------------------------------------------------------- messages


def _borrowed_send_message(
    hub: Hub,
    from_agent: str,
    to_agent: str,
    kind: str,
    body: str,
    subject: str | None,
    workspace_path: str | None,
    task_id: str | None,
    context_body: str | None = None,
) -> dict:
    """``send_message_with_context``: one pending message row. Returns its id and created_at."""
    sync_lock.ensure_mutable(hub.data_dir)
    if not trim(body):
        raise invalid("message body must not be empty")
    upsert_agent(hub, from_agent, from_agent)
    upsert_agent(hub, to_agent, to_agent)
    message_id = str(uuid.uuid4())
    now = now_rfc3339()
    hub.conn.execute(
        "INSERT INTO messages(id, from_agent, to_agent, workspace_path, task_id, kind, status,"
        " subject, body, created_at, acked_at, context_body)"
        " VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, NULL, ?)",
        (message_id, from_agent, to_agent, workspace_path, task_id, kind, subject, body, now, context_body),
    )
    return {"id": message_id, "created_at": now}


def _borrowed_get_message_created_at(hub: Hub, message_id: str) -> str | None:
    row = hub.conn.execute("SELECT created_at FROM messages WHERE id = ?", (message_id,)).fetchone()
    return None if row is None else row[0]


# ---------------------------------------------------------------------------- wakes


def _borrowed_request_wake(
    hub: Hub,
    target_agent: str,
    reason: str | None,
    message_id: str | None,
    requires_human_gate: bool,
) -> dict:
    """``request_wake``: refused for a budget-paused agent; deduped while one is pending."""
    from src.agents.store.budgets import get_budget  # budgets imports this module

    sync_lock.ensure_mutable(hub.data_dir)
    upsert_agent(hub, target_agent, target_agent)
    budget = get_budget(hub, target_agent)
    if budget is not None and budget["paused"]:
        raise invalid(
            f"{target_agent} is budget-paused ({rust_f64(budget['spent_units'])}/"
            f"{rust_f64(budget['limit_units'])} units spent); "
            "resume_agent() required before new wakes are allowed"
        )
    policy = _borrowed_get_wake_policy(hub)
    if policy["default_requires_human_gate"]:
        requires_human_gate = True
    if not requires_human_gate and not policy["allow_auto_wake"]:
        raise invalid("wake policy forbids auto-wake without human gate")
    row = hub.conn.execute(
        "SELECT id, target_agent, message_id, reason, status, requires_human_gate, created_at"
        " FROM wake_requests WHERE target_agent = ? AND status = 'pending'"
        " AND message_id IS ? AND reason IS ? ORDER BY created_at DESC LIMIT 1",
        (target_agent, message_id, reason),
    ).fetchone()
    if row is not None:
        return {
            "id": row[0],
            "target_agent": row[1],
            "message_id": row[2],
            "reason": row[3],
            "status": row[4],
            "requires_human_gate": row[5] != 0,
            "created_at": row[6],
        }
    wake_id = str(uuid.uuid4())
    now = now_rfc3339()
    hub.conn.execute(
        "INSERT INTO wake_requests(id, target_agent, message_id, reason, status,"
        " requires_human_gate, created_at) VALUES (?, ?, ?, ?, 'pending', ?, ?)",
        (wake_id, target_agent, message_id, reason, 1 if requires_human_gate else 0, now),
    )
    record = {
        "id": wake_id,
        "target_agent": target_agent,
        "message_id": message_id,
        "reason": reason,
        "requires_human_gate": requires_human_gate,
        "created_at": now,
        "status": "pending",
    }
    # serde_json::to_string_pretty of a json! object: sorted keys, no trailing newline.
    (hub.data_dir / "wake" / f"{wake_id}.json").write_text(to_fixture_text(record)[:-1], encoding="utf-8")
    return record


# ---------------------------------------------------------------------------- oversight


def _borrowed_sweep_oversight_exceptions(hub: Hub) -> int:
    """``sweep_oversight_exceptions``: write an ``expire`` row for every lapsed grant."""
    sync_lock.ensure_mutable(hub.data_dir)
    facts = exception_facts(hub)
    closed = {f.grant_id for f in facts if f.action in ("revoke", "expire")}
    now = now_ns()
    written = 0
    for fact in facts:
        if fact.action != "grant" or fact.grant_id in closed:
            continue
        reason = lapse_reason(hub, fact, now)
        if reason is None:
            continue
        body = to_compact({
            "action": "expire",
            "grant_id": fact.grant_id,
            "agent": fact.agent,
            "from": fact.from_role,
            "to": fact.to_role,
            "scope": {"task_id": fact.task_id, "issue": fact.issue, "branch": fact.branch},
            "granted_by": "human",
            "started_at": fact.started_at,
            "expires_at": fact.expires_at,
            "reason": reason,
            "actor": "human",
            "grants_p5": False,
            "grants_vault": False,
            "grants_network": False,
            "authorizes_self_review": False,
        })
        event = record_audit_event(hub, OVERSIGHT_ROOT, f"agent.{fact.agent}", OP_EXCEPTION, body)
        set_audit_status(hub.conn, event["id"], "approved")
        closed.add(fact.grant_id)
        written += 1
    return written


# ---------------------------------------------------------------------------- sessions, gates


def _borrowed_list_work_sessions(hub: Hub) -> list[dict]:
    """``list_work_sessions``: newest first, with members."""
    ids = [r[0] for r in hub.conn.execute("SELECT id FROM work_sessions ORDER BY created_at DESC")]
    return [s for s in (get_work_session(hub, i) for i in ids) if s is not None]


def _borrowed_list_pending_gate_approvals(hub: Hub, status: str | None) -> list[dict]:
    """``list_pending_gate_approvals``: newest first; ``to_agents`` falls back to []."""
    columns = (
        "id, subject, from_agent, to_agents_json, is_task, is_wake, body, workspace_path,"
        " task_id, session_id, reason, status, created_at, resolved_at"
    )
    if status is None:
        rows = hub.conn.execute(f"SELECT {columns} FROM pending_gate_approvals ORDER BY created_at DESC")
    else:
        rows = hub.conn.execute(
            f"SELECT {columns} FROM pending_gate_approvals WHERE status = ? ORDER BY created_at DESC",
            (status,),
        )
    out = []
    for r in rows.fetchall():
        try:
            to_agents = json.loads(r[3])
        except ValueError:
            to_agents = []
        if not isinstance(to_agents, list) or not all(isinstance(a, str) for a in to_agents):
            to_agents = []
        out.append({
            "id": r[0], "subject": r[1], "from_agent": r[2], "to_agents": to_agents,
            "is_task": r[4] != 0, "is_wake": r[5] != 0, "body": r[6], "workspace_path": r[7],
            "task_id": r[8], "session_id": r[9], "reason": r[10], "status": r[11],
            "created_at": r[12], "resolved_at": r[13],
        })
    return out


# ---------------------------------------------------------------------------- guardrails


def _borrowed_has_guardrails(hub: Hub, stage: str, workspace: str | None) -> bool:
    """True when ``effective_guardrails(stage, workspace)`` would be non-empty.

    Hub-wide rules always apply; an unscoped subject sees only hub-wide rules.
    """
    # GuardrailStage::parse falls back to input for an unknown stage string.
    stage_sql = "lower(trim(stage)) = 'output'" if stage == "output" else "lower(trim(stage)) != 'output'"
    workspace = trim(workspace) if workspace is not None else None
    if not workspace:
        row = hub.conn.execute(
            f"SELECT 1 FROM guardrail_rules WHERE enabled > 0 AND workspace_path IS NULL AND {stage_sql} LIMIT 1"
        ).fetchone()
    else:
        row = hub.conn.execute(
            "SELECT 1 FROM guardrail_rules WHERE enabled > 0"
            f" AND (workspace_path IS NULL OR workspace_path = ?) AND {stage_sql} LIMIT 1",
            (workspace,),
        ).fetchone()
    return row is not None
