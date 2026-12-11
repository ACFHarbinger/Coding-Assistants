"""Endpoint family, link rows: attach a role to an OpenAI-compatible service that already runs.

| Tauri command | Route |
| --- | --- |
| ``endpoint_link_connect(endpoint)`` | ``POST /ca/endpoint/connect`` |
| ``endpoint_link_disconnect(endpoint)`` | ``POST /ca/endpoint/disconnect`` |
| ``endpoint_link_health(endpoint, endpoint_state)`` | ``GET /ca/endpoint/health?endpoint=&endpoint_state=`` |

All OVERSEER: connect and disconnect change where a role sends prompts, and health sends the
saved key to the address. Connect and disconnect answer ``{endpoint, state, owns_process}``
(a bad address is 400 with ``ENDPOINT_URL_ERROR``); health answers ``{kind, status, message}``.
Each row also wires the LLM client's attached-endpoint seam (``endpoint_link.install``).

These rows sit beside ``routes/endpoint.py`` (the credential rows) rather than in it, so that
family's pinned row list stays as it is.
"""

from __future__ import annotations

from src.agents import endpoint_link
from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.shared.errors import JobError
from src.shared.request import Request


def endpoint_link_connect(request: Request) -> dict:
    endpoint_link.install()
    return endpoint_link.connect_endpoint(b.text(b.body(request), "endpoint"))


def endpoint_link_disconnect(request: Request) -> dict:
    endpoint_link.install()
    return endpoint_link.disconnect_endpoint(b.text(b.body(request), "endpoint"))


def endpoint_link_health(request: Request) -> dict:
    value = b.query_text(request, "endpoint")
    if value is None:
        raise JobError("endpoint must be a string")
    state = b.query_text(request, "endpoint_state")
    if state not in endpoint_link.ENDPOINT_STATES:
        raise JobError("endpoint_state must be connected or disconnected")
    endpoint_link.install()
    return endpoint_link.check_endpoint_health(value, state)


ROUTES: tuple[Route, ...] = (
    Route("POST", "/ca/endpoint/connect", OVERSEER, endpoint_link_connect),
    Route("POST", "/ca/endpoint/disconnect", OVERSEER, endpoint_link_disconnect),
    Route("GET", "/ca/endpoint/health", OVERSEER, endpoint_link_health),
)
