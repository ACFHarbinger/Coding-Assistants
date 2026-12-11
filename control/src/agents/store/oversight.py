"""Effective oversight role, read side only (``store/agents/oversight``).

``list_agents`` reports each agent's ``effective_oversight_role``: the target role of the
newest unexpired ``oversight.exception`` grant for it, otherwise its standing
``oversight_role``. Lane P7 ports the writes (set role, grant, revoke, graduate, sweep).
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from src.agents.store.audit import list_audit_events
from src.agents.store.clock import Rfc3339Error, now_ns, parse_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub

OVERSIGHT_ROOT = "oversight"
OP_EXCEPTION = "oversight.exception"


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
    if fact.task_id is not None:
        row = hub.conn.execute("SELECT status FROM tasks WHERE id = ?", (fact.task_id,)).fetchone()
        if row is not None and row[0] == "done":
            return "task completed"
    return None


def active_grants(hub: Hub, facts: list[ExceptionFact], now: int) -> list[ExceptionFact]:
    closed = {f.grant_id for f in facts if f.action in ("revoke", "expire")}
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
