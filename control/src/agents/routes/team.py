"""Team roster routes, ``/ca/team`` (plan §5 row "messaging").

| Tauri command | Route |
| --- | --- |
| ``hub_list_team_members`` | ``GET /ca/team`` |
| ``hub_set_team_member`` | ``PATCH /ca/team`` ``{id, enrolled}`` |

The agent id travels in the body, because ids may hold a ``/``. Rust published no event for
an enrollment change, so none is published here.
"""

from __future__ import annotations

from src.agents.routes import ANY, Route
from src.agents.routes.messages import body_of, flag, text, with_hub
from src.agents.store import team
from src.shared.request import Request


def hub_list_team_members(_request: Request) -> list[dict]:
    return with_hub(team.list_team_members)


def hub_set_team_member(request: Request) -> dict:
    body = body_of(request)
    agent_id, enrolled = text(body, "id"), flag(body, "enrolled")
    return with_hub(lambda hub: team.set_team_member(hub, agent_id, enrolled))


ROUTES = (
    Route("GET", "/ca/team", ANY, hub_list_team_members),
    Route("PATCH", "/ca/team", ANY, hub_set_team_member),
)
