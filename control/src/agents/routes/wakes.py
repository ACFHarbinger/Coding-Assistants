"""Wake routes, ``/ca/wakes`` (plan §5 row "messaging", the wake commands).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_request_wake`` | ``POST /ca/wakes`` ``{target, reason?, message_id?, human_gate?}`` | ANY |
| ``hub_request_team_wakes`` | ``POST /ca/wakes/team`` ``{from, reason?, message_id?, human_gate?}`` | ANY |
| ``hub_list_wakes`` | ``GET /ca/wakes?target=&pending_only=`` | ANY |
| ``hub_resolve_wake`` | ``POST /ca/wakes/{id}/resolve`` ``{status}`` | OVERSEER |
| ``hub_get_wake_policy`` | ``GET /ca/wakes/policy`` | ANY |
| ``hub_set_wake_policy`` | ``PUT /ca/wakes/policy`` ``{policy: {default_requires_human_gate, allow_auto_wake}}`` | OVERSEER |

Resolving a human-gated wake is the human decision the gate waits for (its audit row says
``actor_agent: human``), and the policy decides which wakes need one, so both are OVERSEER.
A request may ask for a gate but never skip one the policy forces. None of these commands
emitted a Tauri event.
"""

from __future__ import annotations

from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes import _p6_body as b
from src.agents.store import wakes
from src.shared.errors import JobError
from src.shared.request import Request


def _request_args(data: dict) -> tuple[str | None, str | None, bool]:
    return b.opt_text(data, "reason"), b.opt_text(data, "message_id"), bool(b.opt_bool(data, "human_gate"))


def hub_request_wake(request: Request) -> dict:
    data = b.body(request)
    target = b.text(data, "target")
    reason, message_id, gate = _request_args(data)
    return b.with_hub(lambda hub: wakes.request_wake(hub, target, reason, message_id, gate))


def hub_request_team_wakes(request: Request) -> list[dict]:
    data = b.body(request)
    sender = b.text(data, "from")
    reason, message_id, gate = _request_args(data)
    return b.with_hub(lambda hub: wakes.request_team_wakes(hub, sender, reason, message_id, gate))


def hub_list_wakes(request: Request) -> list[dict]:
    target = b.query_text(request, "target")
    pending_only = bool(b.query_bool(request, "pending_only"))
    return b.with_hub(lambda hub: wakes.list_wakes(hub, target, pending_only))


def hub_resolve_wake(request: Request) -> None:
    wake_id = request.args[0]
    status = b.text(b.body(request), "status")
    if status not in wakes.STATUSES:
        raise JobError(f"unknown wake status: {status}")
    b.with_hub(lambda hub: wakes.set_wake_status(hub, wake_id, status))
    return None


def hub_get_wake_policy(_request: Request) -> dict:
    return b.with_hub(wakes.get_wake_policy)


def policy_arg(value: object) -> dict:
    """The ``policy`` argument: an object with both boolean fields (extra keys ignored)."""
    if not isinstance(value, dict):
        raise JobError("policy must be an object")
    for key in wakes.POLICY_FIELDS:
        if not isinstance(value.get(key), bool):
            raise JobError(f"policy.{key} must be a boolean")
    return {key: value[key] for key in wakes.POLICY_FIELDS}


def hub_set_wake_policy(request: Request) -> dict:
    policy = policy_arg(b.body(request).get("policy"))
    return b.with_hub(lambda hub: wakes.set_wake_policy(hub, policy))


ROUTES = (
    Route("POST", "/ca/wakes", ANY, hub_request_wake),
    Route("POST", "/ca/wakes/team", ANY, hub_request_team_wakes),
    Route("GET", "/ca/wakes", ANY, hub_list_wakes),
    Route("POST", "/ca/wakes/{id}/resolve", OVERSEER, hub_resolve_wake),
    Route("GET", "/ca/wakes/policy", ANY, hub_get_wake_policy),
    Route("PUT", "/ca/wakes/policy", OVERSEER, hub_set_wake_policy),
)
