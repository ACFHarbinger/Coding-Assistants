"""Endpoint family, credential rows: the API key of an attached OpenAI-compatible service.

| Tauri command | Route |
| --- | --- |
| ``endpoint_credential_status(endpoint)`` | ``GET /ca/endpoint/credential?endpoint=`` |
| ``endpoint_credential_set(endpoint, api_key)`` | ``POST /ca/endpoint/credential/set`` |
| ``endpoint_credential_clear(endpoint)`` | ``POST /ca/endpoint/credential/clear`` |

All OVERSEER. Each answers ``{"is_set": bool}``; the key is never returned. A bad address is
400 with ``ENDPOINT_URL_ERROR``, a bad key 400, a store failure 500 with a fixed message that
never echoes the key. **Until the endpoint-link lane installs its URL validator
(``secret.endpoint.set_endpoint_validator``) every row answers 501.**
"""

from __future__ import annotations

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


ROUTES: tuple[Route, ...] = (
    Route("GET", "/ca/endpoint/credential", OVERSEER, endpoint_credential_status),
    Route("POST", "/ca/endpoint/credential/set", OVERSEER, endpoint_credential_set),
    Route("POST", "/ca/endpoint/credential/clear", OVERSEER, endpoint_credential_clear),
)
