"""Tagged (goal and wake) sends: ``store/messages/{mod,goal}.rs`` and the ``tagged.send``
audit row (``policies/slice_stamp.rs``).

A goal (``is_task``) goes only to agents present on the team (and in the session, if one is
named). A wake may enroll a new agent, unless settings forbid it, and then files a wake
request. Every recipient gets one ``tagged_send_outcomes`` row; each send writes one
``tagged.send`` audit row. The role gate in front of this send, ``send_tagged_message_gated``,
is ``store.roles`` (``roles/gate.rs``).
"""

from __future__ import annotations

import sqlite3
import uuid

from src.agents.settings.store import SettingsStore
from src.agents.store import slice_stamp
from src.agents.store.agents import list_agents, upsert_agent
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.messages import reserve_recipient_subject, send_message
from src.agents.store.sessions import add_work_session_member, get_work_session, is_session_member
from src.agents.store.team import is_team_member, set_team_member
from src.agents.store.text import _WHITE_SPACE, trim
from src.agents.store.wakes import request_wake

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
                request_wake(hub, recipient, f"tagged send: {subject}", message["id"], False)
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
        slice_stamp.record_tagged_send_audit(hub, from_agent, subject, workspace_path, task_id, session_id, len(outcomes))
    except (StoreError, sqlite3.Error):
        pass  # Rust ignores this result
    return outcomes
