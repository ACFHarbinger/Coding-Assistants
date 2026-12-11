"""Oversight routes, ``/ca/oversight`` (plan §5 row "oversight", 5 commands).

| Tauri command | Route |
| --- | --- |
| ``hub_set_oversight_role`` | ``PATCH /ca/oversight/role`` ``{agent_id, role}`` |
| ``hub_set_oversight_exception_authority`` | ``PATCH /ca/oversight/authority`` ``{delegated_lead}`` |
| ``hub_grant_oversight_exception`` | ``POST /ca/oversight/exceptions`` ``{granted_by, request}`` |
| ``hub_revoke_oversight_exception`` | ``POST /ca/oversight/exceptions/revoke`` ``{actor, grant_id, reason}`` |
| ``hub_graduate_trial`` | ``POST /ca/oversight/graduate`` ``{actor, agent_id, to_role, reason}`` |

All OVERSEER (plan §5: oversight). As in the Tauri commands, the role and authority
setters act as ``human`` and take no actor, so a lead cannot point them at itself; grants,
revokes and graduation name their actor, and the store accepts a standing lead only after
the owner has delegated. ``request`` is ``OversightExceptionRequest``. No event is emitted.
"""

from __future__ import annotations

from src.agents.routes import OVERSEER, Route
from src.agents.routes.roles import flag, object_field, run, text
from src.agents.store import oversight
from src.shared.errors import JobError
from src.shared.request import Request

OWNER = oversight.OWNER


def _exception_request(body: dict) -> dict:
    """``OversightExceptionRequest``; missing optional fields are null, as serde reads them."""
    request = object_field(body, "request")
    scope = object_field(request, "scope")
    for key in ("task_id", "issue", "branch"):
        if scope.get(key) is not None and not isinstance(scope[key], str):
            raise JobError(f"request.scope.{key} must be a string or null")
    return {
        "agent_id": text(request, "agent_id"),
        "to_role": text(request, "to_role"),
        "scope": {key: scope.get(key) for key in ("task_id", "issue", "branch")},
        "expires_at": text(request, "expires_at", optional=True),
        "reason": text(request, "reason"),
    }


def hub_set_oversight_role(request: Request) -> dict:
    agent_id = text(request.body, "agent_id")
    role = text(request.body, "role", optional=True)
    return run(lambda hub: oversight.set_oversight_role(hub, OWNER, agent_id, role))


def hub_set_oversight_exception_authority(request: Request) -> None:
    delegated_lead = flag(request.body, "delegated_lead")
    run(lambda hub: oversight.set_oversight_exception_authority(hub, OWNER, delegated_lead))
    return None


def hub_grant_oversight_exception(request: Request) -> dict:
    granted_by = text(request.body, "granted_by")
    exception = _exception_request(request.body)
    return run(lambda hub: oversight.grant_oversight_exception(hub, granted_by, exception))


def hub_revoke_oversight_exception(request: Request) -> dict:
    body = request.body
    actor, grant_id, reason = text(body, "actor"), text(body, "grant_id"), text(body, "reason")
    return run(lambda hub: oversight.revoke_oversight_exception(hub, actor, grant_id, reason))


def hub_graduate_trial(request: Request) -> dict:
    body = request.body
    actor, agent_id = text(body, "actor"), text(body, "agent_id")
    to_role, reason = text(body, "to_role"), text(body, "reason")
    return run(lambda hub: oversight.graduate_trial(hub, actor, agent_id, to_role, reason))


ROUTES = (
    Route("PATCH", "/ca/oversight/role", OVERSEER, hub_set_oversight_role),
    Route("PATCH", "/ca/oversight/authority", OVERSEER, hub_set_oversight_exception_authority),
    Route("POST", "/ca/oversight/exceptions", OVERSEER, hub_grant_oversight_exception),
    Route("POST", "/ca/oversight/exceptions/revoke", OVERSEER, hub_revoke_oversight_exception),
    Route("POST", "/ca/oversight/graduate", OVERSEER, hub_graduate_trial),
)
