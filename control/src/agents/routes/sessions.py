"""Work-session routes, ``/ca/sessions`` (plan §5 row "messaging").

| Tauri command | Route |
| --- | --- |
| ``hub_list_work_sessions`` | ``GET /ca/sessions`` |
| ``hub_create_work_session`` | ``POST /ca/sessions`` ``{name, member_ids?, workspace_id?}`` |
| ``hub_add_work_session_member`` | ``POST /ca/sessions/members`` ``{session_id, agent_id}`` |
| ``hub_send_session_message`` | ``POST /ca/sessions/messages`` ``{from, session_id, to: [..], subject?, workspace?, task?, body}`` |

``member_ids`` null copies the current team; a list (even an empty one) is the whole roster.
A session post goes only to members of that session; its ``args`` struct is given flat.
"""

from __future__ import annotations

from src.agents.routes import ANY, Route
from src.agents.routes.messages import SEND_BODY_LIMIT, body_of, opt_text, text, text_list, with_hub
from src.agents.store import messages, sessions
from src.shared.request import Request


def hub_list_work_sessions(_request: Request) -> list[dict]:
    return with_hub(sessions.list_work_sessions)


def hub_create_work_session(request: Request) -> dict:
    body = body_of(request)
    name = text(body, "name")
    members = text_list(body, "member_ids", optional=True)
    workspace_id = opt_text(body, "workspace_id")
    return with_hub(lambda hub: sessions.create_work_session(hub, name, members, workspace_id))


def hub_add_work_session_member(request: Request) -> dict:
    body = body_of(request)
    session_id, agent_id = text(body, "session_id"), text(body, "agent_id")
    return with_hub(lambda hub: sessions.add_work_session_member(hub, session_id, agent_id))


def hub_send_session_message(request: Request) -> list[dict]:
    body = body_of(request)
    args = (
        text(body, "from"),
        text(body, "session_id"),
        text_list(body, "to"),
        text(body, "body"),
        opt_text(body, "subject"),
        opt_text(body, "workspace"),
        opt_text(body, "task"),
    )
    return with_hub(lambda hub: messages.send_session_message(hub, *args))


ROUTES = (
    Route("GET", "/ca/sessions", ANY, hub_list_work_sessions),
    Route("POST", "/ca/sessions", ANY, hub_create_work_session),
    Route("POST", "/ca/sessions/members", ANY, hub_add_work_session_member),
    Route("POST", "/ca/sessions/messages", ANY, hub_send_session_message),
)

BODY_LIMITS = {("POST", "/ca/sessions/messages"): SEND_BODY_LIMIT}
