"""Permission roles routes, ``/ca/roles`` (plan §5 row "roles", 13 commands).

| Tauri command | Route |
| --- | --- |
| ``hub_list_roles`` | ``GET /ca/roles`` |
| ``hub_upsert_role`` | ``POST /ca/roles`` ``{args: {id, displayName, ...}}`` |
| ``hub_delete_role`` | ``DELETE /ca/roles?id=`` |
| ``hub_get_role`` | ``GET /ca/roles/role?id=`` (``null`` when there is none) |
| ``hub_list_agent_roles`` | ``GET /ca/roles/agent?agent_id=`` |
| ``hub_assign_agent_role`` | ``POST /ca/roles/assign`` ``{agent_id, role_id}`` |
| ``hub_unassign_agent_role`` | ``POST /ca/roles/unassign`` ``{agent_id, role_id}`` |
| ``hub_effective_agent_permissions`` | ``GET /ca/roles/effective?agent_id=&workspace=`` |
| ``hub_gate_quota_used_today`` | ``GET /ca/roles/quota-used?agent_id=`` |
| ``hub_list_role_provider_defaults`` | ``GET /ca/roles/provider-defaults`` |
| ``hub_set_role_provider_default`` | ``POST /ca/roles/provider-defaults`` ``{provider, workspace, role_id}`` |
| ``hub_list_pending_gate_approvals`` | ``GET /ca/roles/gate-approvals?status=`` |
| ``hub_resolve_gate_approval`` | ``POST /ca/roles/gate-approvals/resolve`` ``{id, approve}`` |

Writes are OVERSEER (plan §5: roles). Bodies are the commands' Rust argument names;
``args`` keeps ``UpsertRoleArgs``'s camelCase serde shape. Role and agent ids travel in the
body or the query, never the path: neither is restricted to path-safe characters. A
blank query value counts as absent. None of these commands emitted a Tauri event.
"""

from __future__ import annotations

from collections.abc import Callable

from src.agents.routes import ANY, OVERSEER, Route
from src.agents.store import Hub, StoreError, open_hub, roles
from src.shared.errors import JobError
from src.shared.request import Request

I64_MIN, I64_MAX = -(2**63), 2**63 - 1


def run(work: Callable[[Hub], object]) -> object:
    """``work(hub)`` on a fresh hub; a store error becomes the refused request."""
    try:
        with open_hub() as hub:
            return work(hub)
    except StoreError as err:
        raise err.job_error() from err


def text(body: dict, key: str, *, optional: bool = False) -> str | None:
    value = body.get(key)
    if value is None and optional:
        return None
    if not isinstance(value, str):
        raise JobError(f"{key} must be a string" + (" or null" if optional else ""))
    return value


def flag(body: dict, key: str) -> bool:
    value = body.get(key)
    if not isinstance(value, bool):
        raise JobError(f"{key} must be true or false")
    return value


def object_field(body: dict, key: str) -> dict:
    value = body.get(key)
    if not isinstance(value, dict):
        raise JobError(f"{key} must be an object")
    return value


def query(request: Request, key: str, *, optional: bool = False) -> str | None:
    value = request.q(key, None)
    if value is None and not optional:
        raise JobError(f"query parameter {key} is required")
    return value


def _limit(args: dict, key: str) -> int | None:
    value = args.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not I64_MIN <= value <= I64_MAX:
        raise JobError(f"args.{key} must be an integer or null")
    return value


def _upsert_args(body: dict) -> dict:
    """``UpsertRoleArgs`` (camelCase); the two limits may be missing or null."""
    args = object_field(body, "args")
    responsibilities = args.get("responsibilities")
    if not isinstance(responsibilities, list) or not all(isinstance(r, str) for r in responsibilities):
        raise JobError("args.responsibilities must be a list of strings")
    for key in ("canArchiveMessages", "canUpdateAgentRoles", "canAllocateTasks"):
        if not isinstance(args.get(key), bool):
            raise JobError(f"args.{key} must be true or false")
    for key in ("id", "displayName"):
        if not isinstance(args.get(key), str):
            raise JobError(f"args.{key} must be a string")
    return {
        "role_id": args["id"],
        "display_name": args["displayName"],
        "daily_ungated_quota": _limit(args, "dailyUngatedQuota"),
        "max_broadcast_recipients": _limit(args, "maxBroadcastRecipients"),
        "can_archive_messages": args["canArchiveMessages"],
        "can_update_agent_roles": args["canUpdateAgentRoles"],
        "can_allocate_tasks": args["canAllocateTasks"],
        "responsibilities": list(responsibilities),
    }


def hub_list_roles(_request: Request) -> list[dict]:
    return run(roles.list_roles)


def hub_upsert_role(request: Request) -> dict:
    args = _upsert_args(request.body)
    return run(lambda hub: roles.upsert_role(hub, **args))


def hub_delete_role(request: Request) -> None:
    role_id = query(request, "id")
    run(lambda hub: roles.delete_role(hub, role_id))
    return None


def hub_get_role(request: Request) -> dict | None:
    role_id = query(request, "id")
    return run(lambda hub: roles.get_role(hub, role_id))


def hub_list_agent_roles(request: Request) -> list[dict]:
    agent_id = query(request, "agent_id")
    return run(lambda hub: roles.list_agent_roles(hub, agent_id))


def hub_assign_agent_role(request: Request) -> None:
    agent_id, role_id = text(request.body, "agent_id"), text(request.body, "role_id")
    run(lambda hub: roles.assign_agent_role(hub, agent_id, role_id))
    return None


def hub_unassign_agent_role(request: Request) -> None:
    agent_id, role_id = text(request.body, "agent_id"), text(request.body, "role_id")
    run(lambda hub: roles.unassign_agent_role(hub, agent_id, role_id))
    return None


def hub_effective_agent_permissions(request: Request) -> dict:
    agent_id = query(request, "agent_id")
    workspace = query(request, "workspace", optional=True)
    return run(lambda hub: roles.effective_agent_permissions(hub, agent_id, workspace))


def hub_gate_quota_used_today(request: Request) -> int:
    agent_id = query(request, "agent_id")
    return run(lambda hub: roles.gate_quota_used_today(hub, agent_id))


def hub_list_role_provider_defaults(_request: Request) -> list[dict]:
    return run(roles.list_role_provider_defaults)


def hub_set_role_provider_default(request: Request) -> None:
    body = request.body
    provider = text(body, "provider")
    workspace = text(body, "workspace", optional=True)
    role_id = text(body, "role_id")
    run(lambda hub: roles.set_role_provider_default(hub, provider, workspace, role_id))
    return None


def hub_list_pending_gate_approvals(request: Request) -> list[dict]:
    status = query(request, "status", optional=True)
    return run(lambda hub: roles.list_pending_gate_approvals(hub, status))


def hub_resolve_gate_approval(request: Request) -> dict:
    approval_id, approve = text(request.body, "id"), flag(request.body, "approve")
    return run(lambda hub: roles.resolve_gate_approval(hub, approval_id, approve))


ROUTES = (
    Route("GET", "/ca/roles", ANY, hub_list_roles),
    Route("POST", "/ca/roles", OVERSEER, hub_upsert_role),
    Route("DELETE", "/ca/roles", OVERSEER, hub_delete_role),
    Route("GET", "/ca/roles/role", ANY, hub_get_role),
    Route("GET", "/ca/roles/agent", ANY, hub_list_agent_roles),
    Route("POST", "/ca/roles/assign", OVERSEER, hub_assign_agent_role),
    Route("POST", "/ca/roles/unassign", OVERSEER, hub_unassign_agent_role),
    Route("GET", "/ca/roles/effective", ANY, hub_effective_agent_permissions),
    Route("GET", "/ca/roles/quota-used", ANY, hub_gate_quota_used_today),
    Route("GET", "/ca/roles/provider-defaults", ANY, hub_list_role_provider_defaults),
    Route("POST", "/ca/roles/provider-defaults", OVERSEER, hub_set_role_provider_default),
    Route("GET", "/ca/roles/gate-approvals", ANY, hub_list_pending_gate_approvals),
    Route("POST", "/ca/roles/gate-approvals/resolve", OVERSEER, hub_resolve_gate_approval),
)
