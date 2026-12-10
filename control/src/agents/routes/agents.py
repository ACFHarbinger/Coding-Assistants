"""Agents store routes, ``/ca/agents`` (plan §5 row "agents (store)", 6 commands).

| Tauri command | Route |
| --- | --- |
| ``hub_init`` | ``POST /ca/agents/init`` |
| ``hub_get_data_dir`` | ``GET /ca/agents/data-dir`` |
| ``hub_list_agents`` | ``GET /ca/agents`` |
| ``hub_set_agent_display_name`` | ``PATCH /ca/agents/display-name`` ``{agent_id, display_name}`` |
| ``hub_set_agent_role`` | ``PATCH /ca/agents/role`` ``{agent_id, role}`` |
| ``hub_upsert_agent_card`` | ``POST /ca/agents/card`` ``{agent, card}`` |

Bodies are the commands' Rust argument names. The agent id travels in the body, not the
path, because ids may hold a ``/`` (``cross/claude``). Renames and role changes publish
``hub:agents-changed`` (payload ``None``) after they succeed, as the Tauri commands did.
"""

from __future__ import annotations

from src.agents import events
from src.agents.routes import ANY, Route
from src.agents.store import StoreError, agents, open_hub
from src.shared.errors import JobError
from src.shared.request import Request

AGENTS_CHANGED = "hub:agents-changed"


def _body(request: Request) -> dict:
    body = request.body
    if not isinstance(body, dict):
        raise JobError("request body must be a JSON object")
    return body


def _text(body: dict, key: str, *, optional: bool = False) -> str | None:
    value = body.get(key)
    if value is None and optional:
        return None
    if not isinstance(value, str):
        raise JobError(f"{key} must be a string" + (" or null" if optional else ""))
    return value


def _data_dir() -> str:
    try:
        with open_hub() as hub:
            return str(hub.data_dir)
    except StoreError as err:
        raise err.job_error() from err


def hub_init(_request: Request) -> str:
    """Open (creating it if needed) the hub and return its data directory."""
    return _data_dir()


def hub_get_data_dir(_request: Request) -> str:
    return _data_dir()


def hub_list_agents(_request: Request) -> list[dict]:
    try:
        with open_hub() as hub:
            return agents.list_agents(hub)
    except StoreError as err:
        raise err.job_error() from err


def hub_set_agent_display_name(request: Request) -> dict:
    agent_id = _text(_body(request), "agent_id")
    display_name = _text(_body(request), "display_name")
    try:
        with open_hub() as hub:
            updated = agents.set_agent_display_name(hub, agent_id, display_name)
    except StoreError as err:
        raise err.job_error() from err
    events.publish(AGENTS_CHANGED, None)
    return updated


def hub_set_agent_role(request: Request) -> dict:
    agent_id = _text(_body(request), "agent_id")
    role = _text(_body(request), "role", optional=True)
    try:
        with open_hub() as hub:
            updated = agents.set_agent_role(hub, agent_id, role)
    except StoreError as err:
        raise err.job_error() from err
    events.publish(AGENTS_CHANGED, None)
    return updated


def hub_upsert_agent_card(request: Request) -> None:
    body = _body(request)
    agent_id = _text(body, "agent")
    try:
        card = agents.agent_card(body.get("card"))
        with open_hub() as hub:
            agents.upsert_agent_card(hub, agent_id, card)
    except StoreError as err:
        raise err.job_error() from err
    return None


ROUTES = (
    Route("POST", "/ca/agents/init", ANY, hub_init),
    Route("GET", "/ca/agents/data-dir", ANY, hub_get_data_dir),
    Route("GET", "/ca/agents", ANY, hub_list_agents),
    Route("PATCH", "/ca/agents/display-name", ANY, hub_set_agent_display_name),
    Route("PATCH", "/ca/agents/role", ANY, hub_set_agent_role),
    Route("POST", "/ca/agents/card", ANY, hub_upsert_agent_card),
)
