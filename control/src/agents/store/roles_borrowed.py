"""Store code the role gate needs that other lanes own, ported here until they land.

Each function is a faithful port of the Rust it names, kept private (``_borrowed_*``) so
the lead can replace it with the owning lane's version. Approving a gated send delivers it
through ``send_tagged_message``; rejecting sends the sender a ``send_message`` notice.

| Python | Rust | Owner |
| --- | --- | --- |
| ``_borrowed_send_message`` | ``messages/send.rs`` ``send_message`` | P6 messages |
| ``_borrowed_send_tagged_message`` | ``messages/mod.rs`` ``send_tagged_message`` | P6 messages |
| ``_borrowed_goal_delivery_body`` | ``messages/goal.rs`` | P6 messages |
| ``_borrowed_reserve_recipient_subject`` | ``messages/queries.rs`` | P6 messages |
| ``_borrowed_request_wake`` | ``messages/wakes.rs`` ``request_wake`` | P6 messages |
| ``_borrowed_get_wake_policy`` | ``policies/mod.rs`` ``get_wake_policy`` | P7 policy |
| ``_borrowed_budget`` | ``policies/mod.rs`` ``get_budget`` | P7 workflow |
| ``_borrowed_record_tagged_send_audit`` | ``policies/slice_stamp.rs`` | P6 audit |
| ``_borrowed_record_send_outcome`` | ``messages/mod.rs`` ``record_send_outcome`` | P6 messages |
| ``_borrowed_enroll_wake_recipient`` | ``messages/mod.rs`` ``enroll_wake_recipient`` | P6 messages |
| ``_borrowed_wake_denial_policy`` | ``messages/wakes.rs`` ``wake_denial_policy`` | P6 messages |
| ``_borrowed_is_team_member`` | ``messages/mod.rs`` ``is_team_member`` | P6 messages |
| ``_borrowed_is_session_member`` | ``messages/mod.rs`` ``is_session_member`` | P6 messages |
| ``_borrowed_get_message`` | ``messages/queries.rs`` ``get_message`` | P6 messages |
| ``_borrowed_set_team_member`` | ``agents/mod.rs`` ``set_team_member`` | P4 agents |
| ``_borrowed_add_work_session_member`` | ``agents/mod.rs`` ``add_work_session_member`` | P4 agents |
"""

from __future__ import annotations

import json
import math
import sqlite3
import uuid
from decimal import Decimal

from src.agents.settings.store import SettingsStore
from src.agents.store import sync_lock
from src.agents.store.agents import list_agents, upsert_agent
from src.agents.store.audit import record_audit_event
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact, to_fixture_text
from src.agents.store.text import trim
from src.agents.store.workspaces import get_work_session

RECIPIENT_SUBJECT_MAX_ATTEMPTS = 8


def _trim_start(text: str) -> str:
    """``str::trim_start``: drop leading Unicode white space."""
    core = trim(text)
    return text[text.find(core):] if core else ""


def _starts_with_whitespace(text: str) -> bool:
    return bool(text) and not trim(text[0])


def _f64_display(value: float) -> str:
    """Rust's ``{}`` for an f64: shortest digits, never an exponent, no ``.0`` on whole numbers."""
    if math.isnan(value):
        return "NaN"
    if math.isinf(value):
        return "inf" if value > 0 else "-inf"
    text = format(Decimal(repr(value)), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


# ---------------------------------------------------------------------------- P4 agents


def _borrowed_is_team_member(hub: Hub, agent_id: str) -> bool:
    row = hub.conn.execute("SELECT team_member FROM agents WHERE id = ?", (agent_id,)).fetchone()
    return row is not None and row[0] != 0


def _borrowed_is_session_member(hub: Hub, session_id: str, agent_id: str) -> bool:
    row = hub.conn.execute(
        "SELECT 1 FROM work_session_members WHERE session_id = ? AND agent_id = ?", (session_id, agent_id)
    ).fetchone()
    return row is not None


def _borrowed_set_team_member(hub: Hub, agent_id: str, enrolled: bool) -> dict:
    updated = hub.conn.execute(
        "UPDATE agents SET team_member = ? WHERE id = ?", (1 if enrolled else 0, agent_id)
    ).rowcount
    if updated == 0:
        raise not_found(agent_id)
    found = next((a for a in list_agents(hub) if a["id"] == agent_id), None)
    if found is None:
        raise not_found(agent_id)
    return found


def _borrowed_add_work_session_member(hub: Hub, session_id: str, agent_id: str) -> dict:
    if get_work_session(hub, session_id) is None:
        raise not_found(session_id)
    if not any(a["id"] == agent_id for a in list_agents(hub)):
        raise not_found(agent_id)
    hub.conn.execute(
        "INSERT OR IGNORE INTO work_session_members(session_id, agent_id, created_at) VALUES (?, ?, ?)",
        (session_id, agent_id, now_rfc3339()),
    )
    found = get_work_session(hub, session_id)
    if found is None:
        raise not_found(session_id)
    return found


# ---------------------------------------------------------------------------- P7 policy


def _borrowed_get_wake_policy(hub: Hub) -> dict:
    """``meta.wake_policy``, or the default (human gate on, auto-wake allowed)."""
    row = hub.conn.execute("SELECT value FROM meta WHERE key = 'wake_policy'").fetchone()
    if row is None:
        return {"default_requires_human_gate": True, "allow_auto_wake": True}
    try:
        value = json.loads(row[0])
    except (TypeError, ValueError) as err:
        raise invalid(f"wake_policy JSON corrupt: {err}") from err
    if not isinstance(value, dict):
        raise invalid("wake_policy JSON corrupt: expected struct WakePolicy")
    policy = {}
    for key in ("default_requires_human_gate", "allow_auto_wake"):
        if key not in value:
            raise invalid(f"wake_policy JSON corrupt: missing field `{key}`")
        if not isinstance(value[key], bool):
            raise invalid(f"wake_policy JSON corrupt: invalid type for `{key}`, expected a boolean")
        policy[key] = value[key]
    return policy


def _borrowed_budget(hub: Hub, agent_id: str) -> dict | None:
    row = hub.conn.execute(
        "SELECT agent_id, limit_units, spent_units, paused, updated_at FROM agent_budgets WHERE agent_id = ?",
        (agent_id,),
    ).fetchone()
    if row is None:
        return None
    return {
        "agent_id": row[0],
        "limit_units": float(row[1]),
        "spent_units": float(row[2]),
        "paused": row[3] != 0,
        "updated_at": row[4],
    }


# ---------------------------------------------------------------------------- P6 messages


def _borrowed_get_message(hub: Hub, message_id: str) -> dict | None:
    row = hub.conn.execute(
        "SELECT id, from_agent, to_agent, workspace_path, task_id, kind, status, subject, body, "
        "created_at, acked_at FROM messages WHERE id = ?",
        (message_id,),
    ).fetchone()
    if row is None:
        return None
    keys = (
        "id", "from_agent", "to_agent", "workspace_path", "task_id", "kind", "status",
        "subject", "body", "created_at", "acked_at",
    )
    return dict(zip(keys, row))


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
    """``send_message_with_context``: one pending message; both ends are upserted."""
    sync_lock.ensure_mutable(hub.data_dir)
    if not trim(body):
        raise invalid("message body must not be empty")
    upsert_agent(hub, from_agent, from_agent)
    upsert_agent(hub, to_agent, to_agent)
    message_id = str(uuid.uuid4())
    hub.conn.execute(
        """INSERT INTO messages(
                id, from_agent, to_agent, workspace_path, task_id,
                kind, status, subject, body, created_at, acked_at, context_body
            ) VALUES (?, ?, ?, ?, ?, ?, 'pending', ?, ?, ?, NULL, ?)""",
        (message_id, from_agent, to_agent, workspace_path, task_id, kind, subject, body, now_rfc3339(), context_body),
    )
    found = _borrowed_get_message(hub, message_id)
    if found is None:
        raise not_found(message_id)
    return found


def _borrowed_goal_delivery_body(body: str) -> str:
    """A goal's delivered text: ``/goal [GOAL]`` (plus ``[WAKE]``) and the words."""
    text = trim(body)
    wake = False
    if text.startswith("[WAKE]"):
        wake = True
        text = _trim_start(text[len("[WAKE]"):])
    if text.startswith("/goal"):
        rest = text[len("/goal"):]
        if not rest or _starts_with_whitespace(rest):
            text = _trim_start(rest)
    if text.startswith("[GOAL]"):
        text = _trim_start(text[len("[GOAL]"):])
    if text.startswith("[WAKE]"):
        wake = True
        text = _trim_start(text[len("[WAKE]"):])
    words = trim(text)
    marker = "/goal [GOAL] [WAKE]" if wake else "/goal [GOAL]"
    return f"{marker} {words}" if words else marker


def _borrowed_reserve_recipient_subject(
    hub: Hub, base_subject: str, session_id: str | None, recipients: list[str]
) -> str:
    """Insert the fan-out's recipient set; on a subject clash, retry with a UUID suffix."""
    recipient_ids_json = to_compact(list(recipients))
    subject = base_subject
    for _ in range(RECIPIENT_SUBJECT_MAX_ATTEMPTS):
        try:
            hub.conn.execute(
                "INSERT INTO message_recipient_sets(subject, session_id, recipient_ids_json, created_at) "
                "VALUES (?, ?, ?, ?)",
                (subject, session_id, recipient_ids_json, now_rfc3339()),
            )
            return subject
        except sqlite3.IntegrityError:
            subject = f"{base_subject}:{uuid.uuid4()}"
    raise invalid(f"could not record a distinct recipient set for subject {base_subject}")


def _borrowed_request_wake(
    hub: Hub, target_agent: str, reason: str | None, message_id: str | None, requires_human_gate: bool
) -> dict:
    """A pending wake row plus its ``wake/<id>.json`` side-channel file; repeats are merged."""
    sync_lock.ensure_mutable(hub.data_dir)
    upsert_agent(hub, target_agent, target_agent)
    budget = _borrowed_budget(hub, target_agent)
    if budget is not None and budget["paused"]:
        raise invalid(
            f"{target_agent} is budget-paused ({_f64_display(budget['spent_units'])}/"
            f"{_f64_display(budget['limit_units'])} units spent); "
            "resume_agent() required before new wakes are allowed"
        )
    policy = _borrowed_get_wake_policy(hub)
    if policy["default_requires_human_gate"]:
        requires_human_gate = True
    if not requires_human_gate and not policy["allow_auto_wake"]:
        raise invalid("wake policy forbids auto-wake without human gate")
    row = hub.conn.execute(
        """SELECT id, target_agent, message_id, reason, status, requires_human_gate, created_at
            FROM wake_requests
            WHERE target_agent = ? AND status = 'pending' AND message_id IS ? AND reason IS ?
            ORDER BY created_at DESC LIMIT 1""",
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
        "INSERT INTO wake_requests(id, target_agent, message_id, reason, status, requires_human_gate, created_at) "
        "VALUES (?, ?, ?, ?, 'pending', ?, ?)",
        (wake_id, target_agent, message_id, reason, 1 if requires_human_gate else 0, now),
    )
    payload = {
        "id": wake_id,
        "target_agent": target_agent,
        "message_id": message_id,
        "reason": reason,
        "requires_human_gate": requires_human_gate,
        "created_at": now,
        "status": "pending",
    }
    try:
        # serde_json::to_string_pretty: the fixture layout without its trailing newline.
        (hub.data_dir / "wake" / f"{wake_id}.json").write_text(to_fixture_text(payload)[:-1], encoding="utf-8")
    except OSError as err:
        raise StoreError("io", str(err)) from err
    return {
        "id": wake_id,
        "target_agent": target_agent,
        "message_id": message_id,
        "reason": reason,
        "status": "pending",
        "requires_human_gate": requires_human_gate,
        "created_at": now,
    }


def _borrowed_wake_denial_policy(error: Exception) -> str:
    return "wake_denied_budget" if "budget-paused" in str(error) else "wake_denied_policy"


def _borrowed_record_send_outcome(
    hub: Hub,
    subject: str,
    from_agent: str,
    to_agent: str,
    is_task: bool,
    is_wake: bool,
    accepted: bool,
    enrolled: bool,
    wake_requested: bool,
    reason: str | None,
    policy_decision: str,
    message_id: str | None,
) -> dict:
    outcome = {
        "id": str(uuid.uuid4()),
        "subject": subject,
        "from_agent": from_agent,
        "to_agent": to_agent,
        "is_task": is_task,
        "is_wake": is_wake,
        "accepted": accepted,
        "enrolled": enrolled,
        "wake_requested": wake_requested,
        "reason": reason,
        "policy_decision": policy_decision,
        "message_id": message_id,
        "created_at": now_rfc3339(),
    }
    hub.conn.execute(
        """INSERT INTO tagged_send_outcomes(
                id, subject, from_agent, to_agent, is_task, is_wake,
                accepted, enrolled, wake_requested, reason, policy_decision,
                message_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            outcome["id"], subject, from_agent, to_agent, int(is_task), int(is_wake),
            int(accepted), int(enrolled), int(wake_requested), reason, policy_decision,
            message_id, outcome["created_at"],
        ),
    )
    return outcome


def _borrowed_enroll_wake_recipient(hub: Hub, recipient: str, session_id: str | None) -> bool:
    enrolled = False
    if not _borrowed_is_team_member(hub, recipient):
        upsert_agent(hub, recipient, recipient)
        _borrowed_set_team_member(hub, recipient, True)
        enrolled = True
    if session_id is not None and not _borrowed_is_session_member(hub, session_id, recipient):
        if not any(a["id"] == recipient for a in list_agents(hub)):
            upsert_agent(hub, recipient, recipient)
        _borrowed_add_work_session_member(hub, session_id, recipient)
        enrolled = True
    return enrolled


def _borrowed_record_tagged_send_audit(
    hub: Hub,
    from_agent: str,
    subject: str,
    workspace_path: str | None,
    task_id: str | None,
    session_id: str | None,
    recipient_count: int,
) -> dict:
    """One ``tagged.send`` audit row per send, with a registered slice stamp."""
    process: dict[str, object] = {
        "kind": "tagged.send",
        "subject": subject,
        "from_agent": from_agent,
        "recipient_count": recipient_count,
    }
    stamp_task = trim(task_id) if task_id is not None else ""
    stamp_session = trim(session_id) if session_id is not None else ""
    stamp_agent = trim(from_agent)
    if stamp_task:
        process["task_id"] = stamp_task
    if stamp_session:
        process["work_session_id"] = stamp_session
        process["session_id"] = stamp_session
    if stamp_agent:
        process["agent"] = stamp_agent
    process["attribution"] = "registered"
    root = workspace_path if workspace_path is not None else str(hub.data_dir)
    return record_audit_event(hub, root, root, "tagged.send", to_compact(process))


def _borrowed_send_tagged_message(
    hub: Hub,
    from_agent: str,
    to: list[str],
    is_task: bool,
    is_wake: bool,
    body: str,
    subject: str | None,
    workspace_path: str | None,
    task_id: str | None,
    session_id: str | None,
) -> list[dict]:
    """Task and wake semantics per recipient, one durable outcome row each (C11)."""
    if not trim(body):
        raise invalid("message body must not be empty")
    if is_task:
        body = _borrowed_goal_delivery_body(body)
    if not is_task and not is_wake:
        raise invalid("send_tagged_message requires at least one of task/wake")
    subject = subject if subject is not None else f"tagged:{uuid.uuid4()}"
    recipients: list[str] = []
    for agent_id in to:
        if agent_id != "system" and agent_id != from_agent and agent_id not in recipients:
            recipients.append(agent_id)
    if not recipients:
        raise invalid("send_tagged_message requires at least one recipient")
    if session_id is not None and get_work_session(hub, session_id) is None:
        raise not_found(f"work session {session_id} does not exist")
    subject = _borrowed_reserve_recipient_subject(hub, subject, session_id, recipients)
    settings = SettingsStore.open(hub.data_dir / "settings.toml")
    auto_enrollment_allowed = settings.effective(workspace_path).orchestration.auto_enrollment_allowed

    outcomes = []
    for recipient in recipients:
        present = _borrowed_is_team_member(hub, recipient) and (
            session_id is None or _borrowed_is_session_member(hub, session_id, recipient)
        )
        if is_task and not present:
            outcomes.append(_borrowed_record_send_outcome(
                hub, subject, from_agent, recipient, is_task, is_wake, False, False, False,
                "task target is not a current team/session member", "task_refused_not_present", None,
            ))
            continue
        if is_wake and not _borrowed_is_team_member(hub, recipient) and not auto_enrollment_allowed:
            outcomes.append(_borrowed_record_send_outcome(
                hub, subject, from_agent, recipient, is_task, is_wake, False, False, False,
                "auto-enrollment is disabled by orchestration policy",
                "wake_refused_auto_enrollment_disabled", None,
            ))
            continue
        enrolled = _borrowed_enroll_wake_recipient(hub, recipient, session_id) if is_wake else False
        message = _borrowed_send_message(
            hub, from_agent, recipient, "wake" if is_wake else "message", body, subject, workspace_path, task_id
        )
        wake_requested = False
        reason = None
        policy_decision = "wake_enrolled" if enrolled else "accepted"
        if is_wake:
            try:
                _borrowed_request_wake(hub, recipient, f"tagged send: {subject}", message["id"], False)
                wake_requested = True
            except (StoreError, sqlite3.Error) as err:
                error = err if isinstance(err, StoreError) else StoreError("sqlite", str(err))
                reason = f"wake request denied: {error}"
                policy_decision = _borrowed_wake_denial_policy(error)
        outcomes.append(_borrowed_record_send_outcome(
            hub, subject, from_agent, recipient, is_task, is_wake, True, enrolled, wake_requested,
            reason, policy_decision, message["id"],
        ))

    try:
        _borrowed_record_tagged_send_audit(hub, from_agent, subject, workspace_path, task_id, session_id, len(outcomes))
    except (StoreError, sqlite3.Error):
        pass  # Rust ignores this result (`let _ =`)
    return outcomes
