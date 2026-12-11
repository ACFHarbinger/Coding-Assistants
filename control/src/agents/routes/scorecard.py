"""Team scorecard routes, ``/ca/scorecard`` (plan §5 row "activity and scorecard").

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_get_scorecard`` with no caller (the owner view) | ``GET /ca/scorecard`` | OVERSEER |
| ``hub_get_scorecard`` with ``caller_agent_id`` | ``GET /ca/scorecard/agent?caller_agent_id=`` | ANY |

Rust treated a missing, blank or ``human`` caller as the owner, so any caller could claim the
owner view. Here the owner view needs the overseer, and the agent view refuses an owner-like
caller id. What an agent sees follows ``orchestration.scorecard_visibility`` in
``settings.toml``. Both views may write ``scorecard.disagreement`` audit rows (the agent view
too, unless visibility is ``owner_only``), as Rust's read did.
"""

from __future__ import annotations

from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes.tasks import with_hub
from src.agents.settings.store import SettingsStore
from src.agents.store import scorecard
from src.shared.errors import JobError
from src.shared.request import Request


def _visibility() -> str:
    return SettingsStore.open().snapshot.orchestration.scorecard_visibility


def hub_get_owner_scorecard(_request: Request) -> dict:
    visibility = _visibility()
    return with_hub(lambda hub: scorecard.get_scorecard(hub, None, visibility))


def hub_get_agent_scorecard(request: Request) -> dict:
    values = request.query.get("caller_agent_id")
    caller = values[0] if values else None
    if caller is None or scorecard.is_owner(caller):
        raise JobError("caller_agent_id must name an agent; the owner view is GET /ca/scorecard")
    visibility = _visibility()
    return with_hub(lambda hub: scorecard.get_scorecard(hub, caller, visibility))


ROUTES = (
    Route("GET", "/ca/scorecard", OVERSEER, hub_get_owner_scorecard),
    Route("GET", "/ca/scorecard/agent", ANY, hub_get_agent_scorecard),
)
