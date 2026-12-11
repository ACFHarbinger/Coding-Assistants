"""Tagged (goal and wake) sends: ``store/messages/{mod,goal}.rs``, the role gate in
``store/roles/gate.rs`` and the ``tagged.send`` audit row (``policies/slice_stamp.rs``).

A goal (``is_task``) goes only to agents present on the team (and in the session, if one is
named). A wake may enroll a new agent, unless settings forbid it, and then files a wake
request. Every recipient gets one ``tagged_send_outcomes`` row; each send writes one
``tagged.send`` audit row. ``send_tagged_message_gated`` is the entry point: a sender over
its role's daily quota or recipient limit gets a pending gate approval instead.

Wakes, wake policy, budgets and roles belong to other lanes (P6 part 2, P7). The
``_borrowed_*`` functions are the minimum this module reads or writes of them.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import UTC, datetime
from decimal import Decimal

from src.agents.settings.store import SettingsStore
from src.agents.store import audit, sync_lock
from src.agents.store.agents import list_agents, upsert_agent
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact, to_fixture_text
from src.agents.store.messages import reserve_recipient_subject, send_message
from src.agents.store.sessions import add_work_session_member, get_work_session, is_session_member
from src.agents.store.team import is_team_member, set_team_member
from src.agents.store.text import _WHITE_SPACE, trim

_OUTCOME_FIELDS = (
    "id", "subject", "from_agent", "to_agent", "is_task", "is_wake", "accepted", "enrolled",
    "wake_requested", "reason", "policy_decision", "message_id", "created_at",
)
_BOOL_FIELDS = frozenset({"is_task", "is_wake", "accepted", "enrolled", "wake_requested"})


def _trim_start(text: str) -> str:
    """``str::trim_start``."""
    return text.lstrip(_WHITE_SPACE)


# ---------------------------------------------------------------------------- goal body


def goal_delivery_body(body: str) -> str:
    """The body a goal recipient gets: ``/goal [GOAL] <words>``, keeping a ``[WAKE]`` marker."""
    text = trim(body)
    wake = False
    if text.startswith("[WAKE]"):
        wake, text = True, _trim_start(text[len("[WAKE]"):])
    if text.startswith("/goal"):
        rest = text[len("/goal"):]
        if not rest or rest[0] in _WHITE_SPACE:
            text = _trim_start(rest)
    if text.startswith("[GOAL]"):
        text = _trim_start(text[len("[GOAL]"):])
    if text.startswith("[WAKE]"):
        wake, text = True, _trim_start(text[len("[WAKE]"):])
    words = trim(text)
    marker = "/goal [GOAL] [WAKE]" if wake else "/goal [GOAL]"
    return f"{marker} {words}" if words else marker


# ---------------------------------------------------------------------------- outcomes


def _outcome(row: tuple) -> dict:
    record = dict(zip(_OUTCOME_FIELDS, row))
    for key in _BOOL_FIELDS:
        record[key] = record[key] != 0
    return record


def record_send_outcome(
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
    row = (
        str(uuid.uuid4()), subject, from_agent, to_agent, int(is_task), int(is_wake), int(accepted),
        int(enrolled), int(wake_requested), reason, policy_decision, message_id, now_rfc3339(),
    )
    hub.conn.execute(
        """INSERT INTO tagged_send_outcomes(
                id, subject, from_agent, to_agent, is_task, is_wake,
                accepted, enrolled, wake_requested, reason, policy_decision,
                message_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        row,
    )
    return _outcome(row)


def list_tagged_send_outcomes(hub: Hub, subject: str) -> list[dict]:
    rows = hub.conn.execute(
        """SELECT id, subject, from_agent, to_agent, is_task, is_wake,
                   accepted, enrolled, wake_requested, reason,
                   COALESCE(policy_decision, ''), message_id, created_at
            FROM tagged_send_outcomes
            WHERE subject = ?
            ORDER BY created_at""",
        (subject,),
    )
    return [_outcome(row) for row in rows]


def tagged_send_counts(hub: Hub) -> dict:
    """Accepted sends only. A send that is both a goal and a wake counts once in ``tasks``."""
    row = hub.conn.execute(
        """SELECT
                COALESCE(SUM(CASE WHEN accepted != 0 AND (is_task != 0 OR is_wake != 0) THEN 1 ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN accepted != 0 AND is_wake != 0 THEN 1 ELSE 0 END), 0),
                COALESCE(SUM(CASE WHEN accepted != 0 AND is_task != 0 THEN 1 ELSE 0 END), 0)
            FROM tagged_send_outcomes"""
    ).fetchone()
    return {"tasks": row[0], "wakes": row[1], "goals": row[2]}


# ---------------------------------------------------------------------------- the send


def _is_currently_present(hub: Hub, agent_id: str, session_id: str | None) -> bool:
    """Enrolled on the team, and a member of the session when one is named."""
    if not is_team_member(hub, agent_id):
        return False
    return session_id is None or is_session_member(hub, session_id, agent_id)


def _enroll_wake_recipient(hub: Hub, recipient: str, session_id: str | None) -> bool:
    enrolled = False
    if not is_team_member(hub, recipient):
        upsert_agent(hub, recipient, recipient)
        set_team_member(hub, recipient, True)
        enrolled = True
    if session_id is not None and not is_session_member(hub, session_id, recipient):
        if not any(agent["id"] == recipient for agent in list_agents(hub)):
            upsert_agent(hub, recipient, recipient)
        add_work_session_member(hub, session_id, recipient)
        enrolled = True
    return enrolled


def _auto_enrollment_allowed(hub: Hub, workspace_path: str | None) -> bool:
    settings = SettingsStore.open(hub.data_dir / "settings.toml")
    return settings.effective(workspace_path).orchestration.auto_enrollment_allowed


def _store_error(exc: BaseException) -> StoreError:
    """What a Rust ``?`` would have turned this into."""
    if isinstance(exc, StoreError):
        return exc
    if isinstance(exc, sqlite3.Error):
        return StoreError("sqlite", str(exc))
    assert isinstance(exc, OSError)
    return StoreError("io", f"{exc.strerror} (os error {exc.errno})" if exc.errno else str(exc))


def send_tagged_message(
    hub: Hub,
    from_agent: str,
    to: list[str],
    is_task: bool,
    is_wake: bool,
    body: str,
    subject: str | None = None,
    workspace_path: str | None = None,
    task_id: str | None = None,
    session_id: str | None = None,
) -> list[dict]:
    """The ungated send (C11). Duplicates, ``system`` and the sender are dropped first."""
    if not trim(body):
        raise invalid("message body must not be empty")
    if is_task:
        body = goal_delivery_body(body)
    if not is_task and not is_wake:
        raise invalid("send_tagged_message requires at least one of task/wake")
    if subject is None:
        subject = f"tagged:{uuid.uuid4()}"
    recipients: list[str] = []
    for agent_id in to:
        if agent_id not in ("system", from_agent) and agent_id not in recipients:
            recipients.append(agent_id)
    if not recipients:
        raise invalid("send_tagged_message requires at least one recipient")
    if session_id is not None and get_work_session(hub, session_id) is None:
        raise not_found(f"work session {session_id} does not exist")
    subject = reserve_recipient_subject(hub, subject, session_id, recipients)
    auto_enrollment_allowed = _auto_enrollment_allowed(hub, workspace_path)

    outcomes: list[dict] = []
    for recipient in recipients:
        present = _is_currently_present(hub, recipient, session_id)
        if is_task and not present:
            outcomes.append(record_send_outcome(
                hub, subject, from_agent, recipient, is_task, is_wake, False, False, False,
                "task target is not a current team/session member", "task_refused_not_present", None,
            ))
            continue
        if is_wake and not is_team_member(hub, recipient) and not auto_enrollment_allowed:
            outcomes.append(record_send_outcome(
                hub, subject, from_agent, recipient, is_task, is_wake, False, False, False,
                "auto-enrollment is disabled by orchestration policy",
                "wake_refused_auto_enrollment_disabled", None,
            ))
            continue
        enrolled = _enroll_wake_recipient(hub, recipient, session_id) if is_wake else False
        kind = "wake" if is_wake else "message"
        message = send_message(hub, from_agent, recipient, kind, body, subject, workspace_path, task_id)
        wake_requested = False
        reason = None
        policy_decision = "wake_enrolled" if enrolled else "accepted"
        if is_wake:
            try:
                _borrowed_request_wake(hub, recipient, f"tagged send: {subject}", message["id"], False)
                wake_requested = True
            except (StoreError, sqlite3.Error, OSError) as exc:
                error = _store_error(exc)
                reason = f"wake request denied: {error}"
                policy_decision = "wake_denied_budget" if "budget-paused" in str(error) else "wake_denied_policy"
        outcomes.append(record_send_outcome(
            hub, subject, from_agent, recipient, is_task, is_wake, True, enrolled, wake_requested,
            reason, policy_decision, message["id"],
        ))

    try:
        record_tagged_send_audit(hub, from_agent, subject, workspace_path, task_id, session_id, len(outcomes))
    except (StoreError, sqlite3.Error):
        pass  # Rust ignores this result
    return outcomes


def record_tagged_send_audit(
    hub: Hub,
    from_agent: str,
    subject: str,
    workspace_path: str | None,
    task_id: str | None,
    session_id: str | None,
    recipient_count: int,
) -> dict:
    """One ``tagged.send`` row per send, stamped ``registered`` with its task, session and agent."""
    process: dict[str, object] = {
        "kind": "tagged.send",
        "subject": subject,
        "from_agent": from_agent,
        "recipient_count": recipient_count,
    }
    task_id, session_id, agent = (trim(v) or None if v is not None else None for v in (task_id, session_id, from_agent))
    if task_id:
        process["task_id"] = task_id
    if session_id:
        process["work_session_id"] = session_id
        process["session_id"] = session_id
    if agent:
        process["agent"] = agent
    process["attribution"] = "registered"
    root = workspace_path if workspace_path is not None else str(hub.data_dir)
    return audit.record_audit_event(hub, root, root, "tagged.send", to_compact(process))


# ---------------------------------------------------------------------------- the role gate


def send_tagged_message_gated(
    hub: Hub,
    from_agent: str,
    to: list[str],
    is_task: bool,
    is_wake: bool,
    body: str,
    subject: str | None = None,
    workspace_path: str | None = None,
    task_id: str | None = None,
    session_id: str | None = None,
) -> list[dict]:
    """The send behind ``hub_send_tagged_message``: role limits first, then the send.

    Within limits, one unit of the daily quota is used (when the sender has a quota) and the
    send goes through. Over a limit, nothing is sent: the send waits for a human as a pending
    gate approval, and each recipient gets an unaccepted ``gate_pending_role_limit`` outcome
    that is not stored.
    """
    recipients = sorted({agent_id for agent_id in to if agent_id not in ("system", from_agent)})
    quota, max_recipients = _borrowed_role_limits(hub, from_agent, workspace_path)
    reason = None
    if max_recipients is not None and len(recipients) > max_recipients:
        reason = (
            f"broadcast targets {len(recipients)} agents, exceeding {from_agent}'s role limit of {max_recipients}"
        )
    elif quota is not None and _borrowed_gate_quota_used_today(hub, from_agent) >= quota:
        reason = f"{from_agent}'s daily ungated task/wake quota ({quota}) is exhausted for today"
    if reason is None:
        if quota is not None:
            _borrowed_record_quota_usage(hub, from_agent)
        return send_tagged_message(
            hub, from_agent, to, is_task, is_wake, body, subject, workspace_path, task_id, session_id
        )
    if subject is None:
        subject = f"tagged:{uuid.uuid4()}"
    _borrowed_queue_gated_send(
        hub, subject, from_agent, recipients, is_task, is_wake, body, workspace_path, task_id, session_id, reason
    )
    now = now_rfc3339()
    return [
        {
            "id": str(uuid.uuid4()),
            "subject": subject,
            "from_agent": from_agent,
            "to_agent": to_agent,
            "is_task": is_task,
            "is_wake": is_wake,
            "accepted": False,
            "enrolled": False,
            "wake_requested": False,
            "reason": reason,
            "policy_decision": "gate_pending_role_limit",
            "message_id": None,
            "created_at": now,
        }
        for to_agent in recipients
    ]


# ---------------------------------------------------------------------------- borrowed


def _today() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%d")


def _merge_limit(a: int | None, b: int | None) -> int | None:
    return None if a is None or b is None else max(a, b)


def _borrowed_role_limits(hub: Hub, agent_id: str, workspace_path: str | None) -> tuple[int | None, int | None]:
    """``effective_agent_permissions``' (daily_ungated_quota, max_broadcast_recipients) (lane P7).

    The union of the agent's assigned roles; with none, its provider default (workspace first,
    then global); with no role at all, unlimited.
    """
    conn = hub.conn
    limits = conn.execute(
        "SELECT r.daily_ungated_quota, r.max_broadcast_recipients FROM roles r"
        " JOIN agent_role_assignments a ON a.role_id = r.id WHERE a.agent_id = ? ORDER BY r.display_name",
        (agent_id,),
    ).fetchall()
    if not limits:
        role_id = None
        if workspace_path:
            row = conn.execute(
                "SELECT role_id FROM role_provider_defaults WHERE provider = ? AND workspace_path = ?",
                (agent_id, workspace_path),
            ).fetchone()
            role_id = row[0] if row else None
        if role_id is None:
            row = conn.execute(
                "SELECT role_id FROM role_provider_defaults WHERE provider = ? AND workspace_path = ?",
                (agent_id, ""),
            ).fetchone()
            role_id = row[0] if row else None
        if role_id is not None:
            limits = conn.execute(
                "SELECT daily_ungated_quota, max_broadcast_recipients FROM roles WHERE id = ?", (role_id,)
            ).fetchall()
    if not limits:
        return None, None
    quota: int | None = 0
    recipients: int | None = 0
    for role_quota, role_recipients in limits:
        quota = _merge_limit(quota, role_quota)
        recipients = _merge_limit(recipients, role_recipients)
    return quota, recipients


def _borrowed_gate_quota_used_today(hub: Hub, agent_id: str) -> int:
    """``gate_quota_used_today`` (lane P7)."""
    row = hub.conn.execute(
        "SELECT ungated_sends_used FROM gate_quota_usage WHERE agent_id = ? AND usage_date = ?",
        (agent_id, _today()),
    ).fetchone()
    return row[0] if row else 0


def _borrowed_record_quota_usage(hub: Hub, agent_id: str) -> None:
    """``record_quota_usage`` (lane P7)."""
    hub.conn.execute(
        "INSERT INTO gate_quota_usage(agent_id, usage_date, ungated_sends_used) VALUES (?, ?, 1)"
        " ON CONFLICT(agent_id, usage_date) DO UPDATE SET ungated_sends_used = ungated_sends_used + 1",
        (agent_id, _today()),
    )


def _borrowed_queue_gated_send(
    hub: Hub,
    subject: str,
    from_agent: str,
    to_agents: list[str],
    is_task: bool,
    is_wake: bool,
    body: str,
    workspace_path: str | None,
    task_id: str | None,
    session_id: str | None,
    reason: str,
) -> str:
    """``queue_gated_send`` (lane P7); returns the approval id."""
    approval_id = str(uuid.uuid4())
    hub.conn.execute(
        """INSERT INTO pending_gate_approvals(
                id, subject, from_agent, to_agents_json, is_task, is_wake, body,
                workspace_path, task_id, session_id, reason, status, created_at, resolved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, NULL)""",
        (approval_id, subject, from_agent, to_compact(list(to_agents)), int(is_task), int(is_wake), body,
         workspace_path, task_id, session_id, reason, now_rfc3339()),
    )
    return approval_id


def _f64_text(value: float) -> str:
    """Rust's ``Display`` for ``f64``: no exponent, no trailing ``.0``."""
    text = format(Decimal(repr(float(value))), "f")
    return text[:-2] if text.endswith(".0") else text


def _borrowed_wake_policy(hub: Hub) -> tuple[bool, bool]:
    """``get_wake_policy`` (lane P6 part 2): (default_requires_human_gate, allow_auto_wake)."""
    row = hub.conn.execute("SELECT value FROM meta WHERE key = 'wake_policy'").fetchone()
    if row is None:
        return True, True
    try:
        policy = json.loads(row[0])
    except (TypeError, ValueError) as exc:
        raise invalid(f"wake_policy JSON corrupt: {exc}") from exc
    if not isinstance(policy, dict):
        raise invalid("wake_policy JSON corrupt: expected struct WakePolicy")
    for key in ("default_requires_human_gate", "allow_auto_wake"):
        if key not in policy:
            raise invalid(f"wake_policy JSON corrupt: missing field `{key}`")
        if not isinstance(policy[key], bool):
            raise invalid(f"wake_policy JSON corrupt: invalid type for `{key}`, expected a boolean")
    return policy["default_requires_human_gate"], policy["allow_auto_wake"]


def _borrowed_request_wake(
    hub: Hub, target_agent: str, reason: str | None, message_id: str | None, requires_human_gate: bool
) -> dict:
    """``request_wake`` (lane P6 part 2): a pending wake row plus its ``wake/<id>.json`` file.

    A matching pending wake is returned instead of a second row.
    """
    sync_lock.ensure_mutable(hub.data_dir)
    upsert_agent(hub, target_agent, target_agent)
    budget = hub.conn.execute(
        "SELECT limit_units, spent_units, paused FROM agent_budgets WHERE agent_id = ?", (target_agent,)
    ).fetchone()
    if budget is not None and budget[2] != 0:
        raise invalid(
            f"{target_agent} is budget-paused ({_f64_text(budget[1])}/{_f64_text(budget[0])} units spent); "
            "resume_agent() required before new wakes are allowed"
        )
    default_gate, allow_auto_wake = _borrowed_wake_policy(hub)
    requires_human_gate = requires_human_gate or default_gate
    if not requires_human_gate and not allow_auto_wake:
        raise invalid("wake policy forbids auto-wake without human gate")
    fields = ("id", "target_agent", "message_id", "reason", "status", "requires_human_gate", "created_at")
    existing = hub.conn.execute(
        """SELECT id, target_agent, message_id, reason, status, requires_human_gate, created_at
            FROM wake_requests
            WHERE target_agent = ?
              AND status = 'pending'
              AND message_id IS ?
              AND reason IS ?
            ORDER BY created_at DESC
            LIMIT 1""",
        (target_agent, message_id, reason),
    ).fetchone()
    if existing is not None:
        record = dict(zip(fields, existing))
        record["requires_human_gate"] = record["requires_human_gate"] != 0
        return record
    record = {
        "id": str(uuid.uuid4()),
        "target_agent": target_agent,
        "message_id": message_id,
        "reason": reason,
        "status": "pending",
        "requires_human_gate": requires_human_gate,
        "created_at": now_rfc3339(),
    }
    hub.conn.execute(
        """INSERT INTO wake_requests(
                id, target_agent, message_id, reason, status, requires_human_gate, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
        tuple(int(record[f]) if f == "requires_human_gate" else record[f] for f in fields),
    )
    path = hub.data_dir / "wake" / f"{record['id']}.json"
    path.write_text(to_fixture_text(record)[:-1], encoding="utf-8")  # serde_json::to_string_pretty
    return record
