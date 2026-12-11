"""Muse Spark chat completion over HTTP (``src-tauri/src/client/muse_http.rs``).

The cancel token is the same flag as the other HTTP completions. A token that is already set
never opens a socket; one set while the call is in flight (connecting included) stops it within
a poll and closes the connection, as Rust's ``with_cancel`` race does. The assistant
text is published (``agent-event`` ``response``) only after a finished call that is still not
cancelled. Transport failures are ``Muse (meta) unavailable: Model API request failed (...)``
and are never retried.
"""

from __future__ import annotations

from src.agents.llm._bus import agent_event
from src.agents.llm._wire import Exchange, WireError, is_cancelled, response_text
from src.agents.llm.http.complete import json_bytes
from src.agents.llm.providers import (
    MUSE_REQUEST_TIMEOUT_SECS,
    muse_chat_completions_url,
    muse_request_body,
    muse_response_text,
    muse_unavailable_request,
)
from src.agents.providers.values import status_text
from src.shared.errors import JobError

CANCEL_POLL = 0.05
CANCELLED = "Task cancelled"


def _cancelled() -> JobError:
    return JobError(CANCELLED, 409)


def muse_chat_request(api_key: str, model: str, prompt: str, token: object) -> str:
    return muse_chat_request_to(muse_chat_completions_url(), api_key, model, prompt,
                                float(MUSE_REQUEST_TIMEOUT_SECS), token)


def muse_chat_request_to(url: str, api_key: str, model: str, prompt: str, timeout: float,
                         token: object) -> str:
    if is_cancelled(token):
        raise _cancelled()
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}
    try:
        with Exchange(url, "POST", headers, json_bytes(muse_request_body(model, prompt)),
                      timeout, token) as exchange:
            if is_cancelled(token):
                raise _cancelled()
            status = exchange.status
            content_type = exchange.header("Content-Type")
            raw = exchange.read()
    except WireError as error:
        if error.cancelled:
            raise _cancelled() from None
        raise JobError(muse_unavailable_request(error.display()), 503) from None
    if is_cancelled(token):
        raise _cancelled()
    body = response_text(raw, content_type)  # reqwest Response::text
    if not 200 <= status <= 299:
        raise JobError(f"Muse Model API returned {status_text(status)}: {body}", 502)
    return muse_response_text(body)


def _publish_response(bus: object, source: str, output: str) -> None:
    agent_event(bus, source, "response", output)


def muse_chat_turn(api_key: str, model: str, prompt: str, bus: object, source: str,
                   token: object) -> str:
    output = muse_chat_request(api_key, model, prompt, token)
    if is_cancelled(token):
        raise _cancelled()
    _publish_response(bus, source, output)
    return output


def muse_chat_turn_to(url: str, api_key: str, model: str, prompt: str, timeout: float, bus: object,
                      source: str, token: object) -> str:
    """``muse_chat_turn`` against another URL and timeout (Rust keeps it for tests)."""
    output = muse_chat_request_to(url, api_key, model, prompt, timeout, token)
    if is_cancelled(token):
        raise _cancelled()
    _publish_response(bus, source, output)
    return output
