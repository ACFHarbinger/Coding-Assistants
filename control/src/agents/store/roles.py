"""Permission roles (``crates/hub/src/store/roles``): definitions, assignments, provider
defaults, effective permissions, and the send gate with its human-approval queue.

| Python | Rust |
| --- | --- |
| ``upsert_role`` ... ``list_agent_roles`` | ``roles/crud.rs`` |
| ``resolve_role_for_provider`` ... ``effective_agent_permissions`` | ``roles/defaults.rs`` |
| ``gate_quota_used_today`` ... ``resolve_gate_approval`` | ``roles/gate.rs`` |

The seeds (``cto`` and the starter roles) stay in ``seed.py``. Functions take an open
``Hub`` and return serde-shaped dicts. None of these writes is audited or sync-locked in
Rust except the message sends an approval makes; neither is added here.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime

from src.agents.store import roles_borrowed as borrowed
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

CTO_ROLE_ID = "cto"

ROLE_COLUMNS = (
    "id, display_name, is_builtin, daily_ungated_quota, max_broadcast_recipients, "
    "can_archive_messages, can_update_agent_roles, can_allocate_tasks, responsibilities_json, "
    "created_at, updated_at"
)
_ROLE_COLUMNS_R = ", ".join(f"r.{c}" for c in ROLE_COLUMNS.split(", "))

PENDING_COLUMNS = (
    "id, subject, from_agent, to_agents_json, is_task, is_wake, body, "
    "workspace_path, task_id, session_id, reason, status, created_at, resolved_at"
)


def _string_list(text: str) -> list[str]:
    """``serde_json::from_str::<Vec<String>>(text).unwrap_or_default()``."""
    try:
        value = json.loads(text)
    except (TypeError, ValueError):
        return []
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return value
    return []


def _role(row: tuple) -> dict:
    return {
        "id": row[0],
        "display_name": row[1],
        "is_builtin": row[2] != 0,
        "daily_ungated_quota": row[3],
        "max_broadcast_recipients": row[4],
        "can_archive_messages": row[5] != 0,
        "can_update_agent_roles": row[6] != 0,
        "can_allocate_tasks": row[7] != 0,
        "responsibilities": _string_list(row[8]),
        "created_at": row[9],
        "updated_at": row[10],
    }


# ---------------------------------------------------------------------------- crud.rs


def upsert_role(
    hub: Hub,
    role_id: str,
    display_name: str,
    daily_ungated_quota: int | None,
    max_broadcast_recipients: int | None,
    can_archive_messages: bool,
    can_update_agent_roles: bool,
    can_allocate_tasks: bool,
    responsibilities: list[str],
) -> dict:
    """Create or update a non-builtin role. ``cto`` and builtin roles are refused."""
    role_id = trim(role_id)
    display_name = trim(display_name)
    if not role_id or not display_name:
        raise invalid("role id and display_name must not be empty")
    if role_id == CTO_ROLE_ID:
        raise invalid("the cto role is protected and cannot be created or edited directly")
    existing = get_role(hub, role_id)
    if existing is not None and existing["is_builtin"]:
        raise invalid(f"role {role_id} is builtin and cannot be edited")
    now = now_rfc3339()
    hub.conn.execute(
        """INSERT INTO roles(
                id, display_name, is_builtin, daily_ungated_quota, max_broadcast_recipients,
                can_archive_messages, can_update_agent_roles, can_allocate_tasks,
                responsibilities_json, created_at, updated_at
            ) VALUES (?1, ?2, 0, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?9)
            ON CONFLICT(id) DO UPDATE SET
                display_name = excluded.display_name,
                daily_ungated_quota = excluded.daily_ungated_quota,
                max_broadcast_recipients = excluded.max_broadcast_recipients,
                can_archive_messages = excluded.can_archive_messages,
                can_update_agent_roles = excluded.can_update_agent_roles,
                can_allocate_tasks = excluded.can_allocate_tasks,
                responsibilities_json = excluded.responsibilities_json,
                updated_at = excluded.updated_at""",
        (
            role_id,
            display_name,
            daily_ungated_quota,
            max_broadcast_recipients,
            int(can_archive_messages),
            int(can_update_agent_roles),
            int(can_allocate_tasks),
            to_compact(list(responsibilities)),
            now,
        ),
    )
    role = get_role(hub, role_id)
    if role is None:
        raise not_found(role_id)
    return role


def get_role(hub: Hub, role_id: str) -> dict | None:
    row = hub.conn.execute(f"SELECT {ROLE_COLUMNS} FROM roles WHERE id = ?", (role_id,)).fetchone()
    return None if row is None else _role(row)


def list_roles(hub: Hub) -> list[dict]:
    rows = hub.conn.execute(f"SELECT {ROLE_COLUMNS} FROM roles ORDER BY display_name").fetchall()
    return [_role(row) for row in rows]


def delete_role(hub: Hub, role_id: str) -> None:
    """Refuse a builtin role or one still assigned to any agent (unassign first)."""
    role = get_role(hub, role_id)
    if role is None:
        raise not_found(role_id)
    if role["is_builtin"]:
        raise invalid(f"role {role_id} is builtin and cannot be deleted")
    assignees = hub.conn.execute(
        "SELECT COUNT(*) FROM agent_role_assignments WHERE role_id = ?", (role_id,)
    ).fetchone()[0]
    if assignees > 0:
        raise invalid(f"role {role_id} is still assigned to {assignees} agent(s); unassign first")
    hub.conn.execute("DELETE FROM roles WHERE id = ?", (role_id,))
    hub.conn.execute("DELETE FROM role_provider_defaults WHERE role_id = ?", (role_id,))


def assign_agent_role(hub: Hub, agent_id: str, role_id: str) -> None:
    if get_role(hub, role_id) is None:
        raise not_found(role_id)
    hub.conn.execute(
        "INSERT OR IGNORE INTO agent_role_assignments(agent_id, role_id, assigned_at) VALUES (?, ?, ?)",
        (agent_id, role_id, now_rfc3339()),
    )


def unassign_agent_role(hub: Hub, agent_id: str, role_id: str) -> None:
    """``human`` always keeps ``cto``."""
    if agent_id == "human" and role_id == CTO_ROLE_ID:
        raise invalid("the cto role cannot be unassigned from human")
    hub.conn.execute(
        "DELETE FROM agent_role_assignments WHERE agent_id = ? AND role_id = ?", (agent_id, role_id)
    )


def list_agent_roles(hub: Hub, agent_id: str) -> list[dict]:
    rows = hub.conn.execute(
        f"SELECT {_ROLE_COLUMNS_R} FROM roles r "
        "JOIN agent_role_assignments a ON a.role_id = r.id "
        "WHERE a.agent_id = ? ORDER BY r.display_name",
        (agent_id,),
    ).fetchall()
    return [_role(row) for row in rows]


# ---------------------------------------------------------------------------- defaults.rs


def _provider_default(hub: Hub, provider: str, workspace_path: str | None) -> str | None:
    row = hub.conn.execute(
        "SELECT role_id FROM role_provider_defaults WHERE provider = ? AND workspace_path = ?",
        (provider, workspace_path or ""),
    ).fetchone()
    return None if row is None else row[0]


def resolve_role_for_provider(hub: Hub, provider: str, workspace_path: str | None) -> dict | None:
    """The workspace default for ``provider``, else its global default, else None."""
    if workspace_path:
        role_id = _provider_default(hub, provider, workspace_path)
        if role_id is not None:
            return get_role(hub, role_id)
    role_id = _provider_default(hub, provider, None)
    if role_id is not None:
        return get_role(hub, role_id)
    return None


def set_role_provider_default(hub: Hub, provider: str, workspace_path: str | None, role_id: str) -> None:
    """``workspace_path`` None sets the global default."""
    if get_role(hub, role_id) is None:
        raise not_found(role_id)
    hub.conn.execute(
        "INSERT INTO role_provider_defaults(provider, workspace_path, role_id) VALUES (?, ?, ?) "
        "ON CONFLICT(provider, workspace_path) DO UPDATE SET role_id = excluded.role_id",
        (provider, workspace_path or "", role_id),
    )


def list_role_provider_defaults(hub: Hub) -> list[dict]:
    rows = hub.conn.execute(
        "SELECT provider, workspace_path, role_id FROM role_provider_defaults ORDER BY provider, workspace_path"
    ).fetchall()
    return [{"provider": r[0], "workspace_path": r[1], "role_id": r[2]} for r in rows]


def _merge_limit(a: int | None, b: int | None) -> int | None:
    """None (unlimited) wins; otherwise the higher."""
    if a is None or b is None:
        return None
    return max(a, b)


def effective_agent_permissions(hub: Hub, agent_id: str, workspace_path: str | None) -> dict:
    """The union of the agent's roles, or its provider default; with neither, unlimited."""
    roles = list_agent_roles(hub, agent_id)
    if not roles:
        default = resolve_role_for_provider(hub, agent_id, workspace_path)
        if default is not None:
            roles.append(default)
    if not roles:
        return {
            "agent_id": agent_id,
            "roles": [],
            "daily_ungated_quota": None,
            "max_broadcast_recipients": None,
            "can_archive_messages": False,
            "can_update_agent_roles": False,
            "can_allocate_tasks": False,
            "responsibilities": [],
        }
    quota: int | None = 0
    recipients: int | None = 0
    archive = update = allocate = False
    responsibilities: list[str] = []
    for role in roles:
        quota = _merge_limit(quota, role["daily_ungated_quota"])
        recipients = _merge_limit(recipients, role["max_broadcast_recipients"])
        archive |= role["can_archive_messages"]
        update |= role["can_update_agent_roles"]
        allocate |= role["can_allocate_tasks"]
        for item in role["responsibilities"]:
            if item not in responsibilities:
                responsibilities.append(item)
    return {
        "agent_id": agent_id,
        "roles": roles,
        "daily_ungated_quota": quota,
        "max_broadcast_recipients": recipients,
        "can_archive_messages": archive,
        "can_update_agent_roles": update,
        "can_allocate_tasks": allocate,
        "responsibilities": responsibilities,
    }


# ---------------------------------------------------------------------------- gate.rs


def _today() -> str:
    """The UTC calendar day, ``%Y-%m-%d``."""
    return datetime.now(UTC).strftime("%Y-%m-%d")


def gate_quota_used_today(hub: Hub, agent_id: str) -> int:
    row = hub.conn.execute(
        "SELECT ungated_sends_used FROM gate_quota_usage WHERE agent_id = ? AND usage_date = ?",
        (agent_id, _today()),
    ).fetchone()
    return 0 if row is None else row[0]


def _record_quota_usage(hub: Hub, agent_id: str) -> None:
    hub.conn.execute(
        "INSERT INTO gate_quota_usage(agent_id, usage_date, ungated_sends_used) VALUES (?, ?, 1) "
        "ON CONFLICT(agent_id, usage_date) DO UPDATE SET ungated_sends_used = ungated_sends_used + 1",
        (agent_id, _today()),
    )


def check_broadcast_gate(hub: Hub, from_agent: str, workspace_path: str | None, recipient_count: int) -> str | None:
    """None when the send may go now, else the reason it needs approval. Uses no quota."""
    effective = effective_agent_permissions(hub, from_agent, workspace_path)
    limit = effective["max_broadcast_recipients"]
    if limit is not None and recipient_count > limit:
        return f"broadcast targets {recipient_count} agents, exceeding {from_agent}'s role limit of {limit}"
    quota = effective["daily_ungated_quota"]
    if quota is not None and gate_quota_used_today(hub, from_agent) >= quota:
        return f"{from_agent}'s daily ungated task/wake quota ({quota}) is exhausted for today"
    return None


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
    """A task/wake send through the role gate.

    Allowed: one unit of quota (when the role has one), then the plain tagged send. Not
    allowed: a pending approval is queued and every recipient gets an unaccepted outcome.
    """
    recipients = sorted({r for r in to if r != "system" and r != from_agent})
    reason = check_broadcast_gate(hub, from_agent, workspace_path, len(recipients))
    if reason is None:
        if effective_agent_permissions(hub, from_agent, workspace_path)["daily_ungated_quota"] is not None:
            _record_quota_usage(hub, from_agent)
        return borrowed._borrowed_send_tagged_message(
            hub, from_agent, to, is_task, is_wake, body, subject, workspace_path, task_id, session_id
        )
    subject = subject if subject is not None else f"tagged:{uuid.uuid4()}"
    _queue_gated_send(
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


def _queue_gated_send(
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
) -> dict:
    approval_id = str(uuid.uuid4())
    hub.conn.execute(
        """INSERT INTO pending_gate_approvals(
                id, subject, from_agent, to_agents_json, is_task, is_wake, body,
                workspace_path, task_id, session_id, reason, status, created_at, resolved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, NULL)""",
        (
            approval_id,
            subject,
            from_agent,
            to_compact(list(to_agents)),
            int(is_task),
            int(is_wake),
            body,
            workspace_path,
            task_id,
            session_id,
            reason,
            now_rfc3339(),
        ),
    )
    found = get_pending_gate_approval(hub, approval_id)
    if found is None:
        raise not_found(approval_id)
    return found


def _pending(row: tuple) -> dict:
    return {
        "id": row[0],
        "subject": row[1],
        "from_agent": row[2],
        "to_agents": _string_list(row[3]),
        "is_task": row[4] != 0,
        "is_wake": row[5] != 0,
        "body": row[6],
        "workspace_path": row[7],
        "task_id": row[8],
        "session_id": row[9],
        "reason": row[10],
        "status": row[11],
        "created_at": row[12],
        "resolved_at": row[13],
    }


def get_pending_gate_approval(hub: Hub, approval_id: str) -> dict | None:
    row = hub.conn.execute(
        f"SELECT {PENDING_COLUMNS} FROM pending_gate_approvals WHERE id = ?", (approval_id,)
    ).fetchone()
    return None if row is None else _pending(row)


def list_pending_gate_approvals(hub: Hub, status: str | None = None) -> list[dict]:
    """Every gate approval, or those with ``status``; newest first."""
    if status is None:
        rows = hub.conn.execute(
            f"SELECT {PENDING_COLUMNS} FROM pending_gate_approvals ORDER BY created_at DESC"
        ).fetchall()
    else:
        rows = hub.conn.execute(
            f"SELECT {PENDING_COLUMNS} FROM pending_gate_approvals WHERE status = ? ORDER BY created_at DESC",
            (status,),
        ).fetchall()
    return [_pending(row) for row in rows]


def resolve_gate_approval(hub: Hub, approval_id: str, approve: bool) -> dict:
    """Approve (deliver the original send) or reject (tell the sender why).

    As in Rust, the status is stored before the send and there is no transaction, so a
    send that fails leaves the approval resolved and the error returned.
    """
    pending = get_pending_gate_approval(hub, approval_id)
    if pending is None:
        raise not_found(approval_id)
    if pending["status"] != "pending":
        raise invalid(f"gate approval {approval_id} was already {pending['status']}")
    status = "approved" if approve else "rejected"
    hub.conn.execute(
        "UPDATE pending_gate_approvals SET status = ?, resolved_at = ? WHERE id = ?",
        (status, now_rfc3339(), approval_id),
    )
    if approve:
        borrowed._borrowed_send_tagged_message(
            hub,
            pending["from_agent"],
            pending["to_agents"],
            pending["is_task"],
            pending["is_wake"],
            pending["body"],
            pending["subject"],
            pending["workspace_path"],
            pending["task_id"],
            pending["session_id"],
        )
    else:
        if pending["is_task"] and pending["is_wake"]:
            kind = "task+wake"
        elif pending["is_task"]:
            kind = "task"
        else:
            kind = "wake"
        notice = (
            f'Your {kind} send (subject "{pending["subject"]}") to {", ".join(pending["to_agents"])} '
            f"was rejected by the human approval gate: {pending['reason']}"
        )
        borrowed._borrowed_send_message(
            hub, "system", pending["from_agent"], "message", notice, None, pending["workspace_path"], None
        )
    found = get_pending_gate_approval(hub, approval_id)
    if found is None:
        raise not_found(approval_id)
    return found
