"""Endpoint family: attach a role to an OpenAI-compatible service that already runs, probe it,
and keep its API key.

| Tauri command | Route |
| --- | --- |
| ``endpoint_credential_status(endpoint)`` | ``GET /ca/endpoint/credential?endpoint=`` |
| ``endpoint_credential_set(endpoint, api_key)`` | ``POST /ca/endpoint/credential/set`` |
| ``endpoint_credential_clear(endpoint)`` | ``POST /ca/endpoint/credential/clear`` |
| ``endpoint_link_connect(endpoint)`` | ``POST /ca/endpoint/connect`` |
| ``endpoint_link_disconnect(endpoint)`` | ``POST /ca/endpoint/disconnect`` |
| ``endpoint_link_health(endpoint, endpoint_state)`` | ``GET /ca/endpoint/health?endpoint=&endpoint_state=`` |

All OVERSEER: the credential rows hold a key, connect and disconnect change where a role sends
prompts, and health sends the saved key to the address.

The credential rows answer ``{"is_set": bool}``; the key is never returned. A bad address is
400 with ``ENDPOINT_URL_ERROR``, a bad key 400, a store failure 500 with a fixed message that
never echoes the key. The address check is ``secret.endpoint_url``.

Connect and disconnect answer ``{endpoint, state, owns_process}`` (a bad address is 400 with
``ENDPOINT_URL_ERROR``); health answers ``{kind, status, message}``. Control wires the LLM
client's attached-endpoint seam when it starts (``endpoint_link.install`` is a lifecycle start
hook); the link rows wire it again, for a table built without ``serve``.
"""

from __future__ import annotations

from src.agents import endpoint_link
from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.secret import endpoint
from src.shared.errors import JobError
from src.shared.request import Request


def endpoint_credential_status(request: Request) -> dict:
    value = b.query_text(request, "endpoint")
    if value is None:
        raise JobError("endpoint must be a string")
    return endpoint.endpoint_credential_state(value)


def endpoint_credential_set(request: Request) -> dict:
    data = b.body(request)
    return endpoint.save_endpoint_api_key(b.text(data, "endpoint"), b.text(data, "api_key"))


def endpoint_credential_clear(request: Request) -> dict:
    return endpoint.clear_endpoint_api_key(b.text(b.body(request), "endpoint"))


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
    Route("GET", "/ca/endpoint/credential", OVERSEER, endpoint_credential_status),
    Route("POST", "/ca/endpoint/credential/set", OVERSEER, endpoint_credential_set),
    Route("POST", "/ca/endpoint/credential/clear", OVERSEER, endpoint_credential_clear),
    Route("POST", "/ca/endpoint/connect", OVERSEER, endpoint_link_connect),
    Route("POST", "/ca/endpoint/disconnect", OVERSEER, endpoint_link_disconnect),
    Route("GET", "/ca/endpoint/health", OVERSEER, endpoint_link_health),
)
