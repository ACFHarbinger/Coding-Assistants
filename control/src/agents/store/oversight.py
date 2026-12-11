"""Standing oversight role and temporary swaps (``store/agents/oversight``, #342 / T2).

``agents.oversight_role`` is the standing role. A swap is an ``oversight.exception`` audit
row (grant, revoke or expire), not a table. ``list_agents`` reports each agent's
``effective_oversight_role``: the target role of the newest active grant for it, otherwise
its standing role. Advisory only: a row never grants tool, vault or network rights.

Owner-only writes take ``actor == "human"``; grants, revokes and graduation also accept a
standing lead once the owner has set the authority to ``delegated_lead``.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, replace

from src.agents.store import sync_lock
from src.agents.store.audit import (
    list_audit_events,
    record_audit_event,
    record_settings_audit_event,
    set_audit_status,
)
from src.agents.store.clock import Rfc3339Error, now_ns, now_rfc3339, parse_rfc3339, rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

OVERSIGHT_ROOT = "oversight"
OP_EXCEPTION = "oversight.exception"
OP_GRADUATED = "oversight.trial_graduated"
OP_AUTHORITY = "oversight.authority"
AUTHORITY_META = "oversight_exception_authority"
OWNER = "human"
ROLES = ("implementer", "reviewer", "lead", "observer", "trial")


@dataclass(frozen=True)
class ExceptionFact:
    action: str
    grant_id: str
    agent: str
    from_role: str
    to_role: str
    task_id: str | None
    issue: str | None
    branch: str | None
    granted_by: str
    started_at: str
    expires_at: str | None
    reason: str


def _str_at(value: object, *path: str) -> str | None:
    for key in path:
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value if isinstance(value, str) else None


def parse_exception(process_json: str) -> ExceptionFact | None:
    """``parse_exception``: None unless every required field is a string."""
    try:
        value = json.loads(process_json)
    except ValueError:
        return None
    required = ("action", "grant_id", "agent", "from", "to", "granted_by", "started_at", "reason")
    got = {key: _str_at(value, key) for key in required}
    if any(v is None for v in got.values()):
        return None
    return ExceptionFact(
        action=got["action"],
        grant_id=got["grant_id"],
        agent=got["agent"],
        from_role=got["from"],
        to_role=got["to"],
        task_id=_str_at(value, "scope", "task_id"),
        issue=_str_at(value, "scope", "issue"),
        branch=_str_at(value, "scope", "branch"),
        granted_by=got["granted_by"],
        started_at=got["started_at"],
        expires_at=_str_at(value, "expires_at"),
        reason=got["reason"],
    )


def exception_facts(hub: Hub) -> list[ExceptionFact]:
    facts = []
    for event in list_audit_events(hub.conn):
        if event["root_path"] == OVERSIGHT_ROOT and event["operation"] == OP_EXCEPTION:
            fact = parse_exception(event["process_json"])
            if fact is not None:
                facts.append(fact)
    return facts


def lapse_reason(hub: Hub, fact: ExceptionFact, now: int) -> str | None:
    """Why a grant no longer applies at ``now`` (UTC nanoseconds), or None."""
    if fact.expires_at is not None:
        try:
            when = parse_rfc3339(fact.expires_at)
        except Rfc3339Error as err:
            raise invalid(f"stored expires_at is invalid: {err}") from err
        if when <= now:
            return "deadline"
    if fact.task_id is not None and _borrowed_task_status(hub, fact.task_id) == "done":
        return "task completed"
    return None


def _borrowed_task_status(hub: Hub, task_id: str) -> str | None:
    """``get_task(id).status`` (lane P7 workflow owns tasks); None when there is no task."""
    row = hub.conn.execute("SELECT status FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return None if row is None else row[0]


def closed_ids(facts: list[ExceptionFact]) -> set[str]:
    return {f.grant_id for f in facts if f.action in ("revoke", "expire")}


def active_grants(hub: Hub, facts: list[ExceptionFact], now: int) -> list[ExceptionFact]:
    closed = closed_ids(facts)
    return [
        f
        for f in facts
        if f.action == "grant" and f.grant_id not in closed and lapse_reason(hub, f, now) is None
    ]


def standing_oversight_role(hub: Hub, agent_id: str) -> str | None:
    row = hub.conn.execute("SELECT oversight_role FROM agents WHERE id = ?", (agent_id,)).fetchone()
    if row is None:
        raise not_found(agent_id)
    return row[0]


def effective_oversight_roles(hub: Hub, agent_ids: list[str]) -> dict[str, str | None]:
    """``effective_oversight_role`` for several agents, reading the audit chain once."""
    active = active_grants(hub, exception_facts(hub), now_ns())
    roles: dict[str, str | None] = {}
    for agent_id in agent_ids:
        standing = standing_oversight_role(hub, agent_id)
        grant = next((f for f in reversed(active) if f.agent == agent_id), None)
        roles[agent_id] = grant.to_role if grant else standing
    return roles


def effective_oversight_role(hub: Hub, agent_id: str) -> str | None:
    return effective_oversight_roles(hub, [agent_id])[agent_id]


# ---------------------------------------------------------------------------- write side


def require_role(role: str) -> str:
    """``require_role``: one of the five oversight roles, trimmed."""
    cleaned = trim(role)
    if cleaned not in ROLES:
        raise invalid(
            f"oversight role must be implementer, reviewer, lead, observer, or trial (got {cleaned})"
        )
    return cleaned


def clean_oversight_role(role: str | None) -> str | None:
    """None or blank clears the role."""
    if role is None or not trim(role):
        return None
    return require_role(role)


def clean_reason(reason: str) -> str:
    reason = trim(reason)
    if not reason:
        raise invalid("oversight reason is required")
    if len(reason) > 500:
        raise invalid("oversight reason exceeds 500 characters")
    return reason


def _blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    return trim(value) or None


def clean_scope(scope: dict) -> dict:
    """At least one of task, issue or branch; issue and branch at most 200 characters."""
    cleaned = {key: _blank_to_none(scope.get(key)) for key in ("task_id", "issue", "branch")}
    if all(value is None for value in cleaned.values()):
        raise invalid("an oversight exception needs a task, issue, or branch scope")
    for label in ("issue", "branch"):
        if cleaned[label] is not None and len(cleaned[label]) > 200:
            raise invalid(f"oversight scope {label} exceeds 200 characters")
    return cleaned


def clean_expiry(expires_at: str | None, now: int) -> str | None:
    """A later RFC 3339 time, rewritten as UTC ``+00:00``; None or blank is no expiry."""
    raw = trim(expires_at) if expires_at is not None else ""
    if not raw:
        return None
    try:
        when = parse_rfc3339(raw)
    except Rfc3339Error as err:
        raise invalid(f"expires_at must be RFC3339: {err}") from err
    if when <= now:
        raise invalid("expires_at must be later than the grant")
    return rfc3339(when)


def _agent_record(hub: Hub, agent_id: str) -> dict:
    from src.agents.store.agents import get_agent  # agents imports this module

    return get_agent(hub, agent_id)


def _require_owner(actor: str) -> None:
    if actor != OWNER:
        raise invalid("only the owner can change this oversight setting; a lead cannot enable it")


def _grantor_allowed(hub: Hub, actor: str) -> None:
    if actor == OWNER:
        return
    if oversight_exception_authority(hub) != "delegated_lead":
        raise invalid("only the owner can grant oversight exceptions")
    if standing_oversight_role(hub, actor) != "lead":
        raise invalid("delegated exception authority requires a standing lead")


def _record_oversight_event(hub: Hub, path: str, operation: str, process_json: str) -> dict:
    """An oversight audit row, written then marked ``approved``."""
    event = record_audit_event(hub, OVERSIGHT_ROOT, path, operation, process_json, None)
    set_audit_status(hub.conn, event["id"], "approved")
    return {**event, "status": "approved"}


def _write_exception(hub: Hub, fact: ExceptionFact, actor: str) -> dict:
    body = {
        "action": fact.action,
        "grant_id": fact.grant_id,
        "agent": fact.agent,
        "from": fact.from_role,
        "to": fact.to_role,
        "scope": {"task_id": fact.task_id, "issue": fact.issue, "branch": fact.branch},
        "granted_by": fact.granted_by,
        "started_at": fact.started_at,
        "expires_at": fact.expires_at,
        "reason": fact.reason,
        "actor": actor,
        "grants_p5": False,
        "grants_vault": False,
        "grants_network": False,
        "authorizes_self_review": False,
    }
    return _record_oversight_event(hub, f"agent.{fact.agent}", OP_EXCEPTION, to_compact(body))


def set_oversight_role(hub: Hub, actor: str, agent_id: str, role: str | None) -> dict:
    """Owner only. A trial agent leaves trial only by graduating. Audited as a settings change."""
    _require_owner(actor)
    sync_lock.ensure_mutable(hub.data_dir)
    cleaned = clean_oversight_role(role)
    current = standing_oversight_role(hub, agent_id)
    if current == "trial" and cleaned != "trial":
        raise invalid("a trial agent leaves trial only through oversight.trial_graduated")
    if current == cleaned:
        return _agent_record(hub, agent_id)
    hub.conn.execute("UPDATE agents SET oversight_role = ? WHERE id = ?", (cleaned, agent_id))
    old = current if current is not None else "<none>"
    action = f"set_oversight_role:{old}->{cleaned}" if cleaned is not None else f"clear_oversight_role:{old}"
    record_settings_audit_event(hub, f"agent.{agent_id}.oversight_role", agent_id, action)
    return _agent_record(hub, agent_id)


def oversight_exception_authority(hub: Hub) -> str:
    """``owner`` (the default) or ``delegated_lead``."""
    row = hub.conn.execute("SELECT value FROM meta WHERE key = ?", (AUTHORITY_META,)).fetchone()
    raw = None if row is None else row[0]
    if raw is None or raw == "owner":
        return "owner"
    if raw == "delegated_lead":
        return "delegated_lead"
    raise invalid(f"unknown oversight exception authority: {raw}")


def set_oversight_exception_authority(hub: Hub, actor: str, delegated_lead: bool) -> None:
    """Owner only; an unchanged value writes nothing."""
    _require_owner(actor)
    sync_lock.ensure_mutable(hub.data_dir)
    target = "delegated_lead" if delegated_lead else "owner"
    current = oversight_exception_authority(hub)
    if current == target:
        return
    hub.conn.execute(
        "INSERT INTO meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (AUTHORITY_META, target),
    )
    body = to_compact({"actor": actor, "from": current, "to": target})
    _record_oversight_event(hub, "exception_authority", OP_AUTHORITY, body)


def grant_oversight_exception(hub: Hub, granted_by: str, request: dict) -> dict:
    """A scoped, optionally expiring swap to ``to_role``; returns its audit row.

    ``request`` is ``OversightExceptionRequest``: ``agent_id``, ``to_role``, ``scope``
    (``task_id``, ``issue``, ``branch``), ``expires_at`` and ``reason``.
    """
    _grantor_allowed(hub, granted_by)
    sweep_oversight_exceptions_at(hub, now_ns())
    to_role = require_role(request["to_role"])
    if to_role == "trial":
        raise invalid("an exception cannot assign the trial role")
    agent_id = request["agent_id"]
    if standing_oversight_role(hub, agent_id) == "trial":
        raise invalid("a trial agent cannot hold an oversight exception")
    scope = clean_scope(request["scope"])
    reason = clean_reason(request["reason"])
    expires_at = clean_expiry(request.get("expires_at"), now_ns())
    if scope["task_id"] is not None and _borrowed_task_status(hub, scope["task_id"]) is None:
        raise not_found(f"task {scope['task_id']}")
    from_role = effective_oversight_role(hub, agent_id)
    fact = ExceptionFact(
        action="grant",
        grant_id=str(uuid.uuid4()),
        agent=agent_id,
        from_role=from_role if from_role is not None else "<none>",
        to_role=to_role,
        task_id=scope["task_id"],
        issue=scope["issue"],
        branch=scope["branch"],
        granted_by=granted_by,
        started_at=now_rfc3339(),
        expires_at=expires_at,
        reason=reason,
    )
    return _write_exception(hub, fact, granted_by)


def revoke_oversight_exception(hub: Hub, actor: str, grant_id: str, reason: str) -> dict:
    """Close an active grant; returns the ``revoke`` audit row."""
    _grantor_allowed(hub, actor)
    reason = clean_reason(reason)
    sweep_oversight_exceptions_at(hub, now_ns())
    active = active_grants(hub, exception_facts(hub), now_ns())
    grant = next((f for f in active if f.grant_id == grant_id), None)
    if grant is None:
        raise not_found(f"oversight exception {grant_id}")
    revoked = replace(grant, action="revoke", reason=reason, granted_by=actor)
    return _write_exception(hub, revoked, actor)


def graduate_trial(hub: Hub, actor: str, agent_id: str, to_role: str, reason: str) -> dict:
    """Move a trial agent to a standing non-trial role, with an audit row."""
    _grantor_allowed(hub, actor)
    to_role = require_role(to_role)
    sync_lock.ensure_mutable(hub.data_dir)
    if to_role == "trial":
        raise invalid("graduation must assign a non-trial oversight role")
    reason = clean_reason(reason)
    if standing_oversight_role(hub, agent_id) != "trial":
        raise invalid("only a trial agent can graduate")
    hub.conn.execute("UPDATE agents SET oversight_role = ? WHERE id = ?", (to_role, agent_id))
    body = to_compact({"agent": agent_id, "granted_by": actor, "reason": reason, "to": to_role})
    _record_oversight_event(hub, f"agent.{agent_id}", OP_GRADUATED, body)
    return _agent_record(hub, agent_id)


def sweep_oversight_exceptions(hub: Hub) -> int:
    return sweep_oversight_exceptions_at(hub, now_ns())


def sweep_oversight_exceptions_at(hub: Hub, now: int) -> int:
    """Write an ``expire`` row for each open grant that has lapsed at ``now``; count them."""
    sync_lock.ensure_mutable(hub.data_dir)
    facts = exception_facts(hub)
    closed = closed_ids(facts)
    written = 0
    for fact in facts:
        if fact.action != "grant" or fact.grant_id in closed:
            continue
        why = lapse_reason(hub, fact, now)
        if why is None:
            continue
        expired = replace(fact, action="expire", reason=why, granted_by=OWNER)
        _write_exception(hub, expired, OWNER)
        closed.add(expired.grant_id)
        written += 1
    return written
