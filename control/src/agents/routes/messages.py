"""Chat message routes, ``/ca/messages`` (plan §5 rows "messaging" and "goal counts").

| Tauri command | Route |
| --- | --- |
| ``hub_list_messages`` | ``GET /ca/messages?to=&status=`` |
| ``hub_send_message`` | ``POST /ca/messages`` ``{from, to, kind?, subject?, workspace?, task?, body}`` |
| ``hub_tagged_send_counts`` | ``GET /ca/messages/counts`` |
| ``hub_poll_messages`` | ``POST /ca/messages/poll`` ``{to, mark_acked?}`` |
| ``hub_list_read_markers`` | ``GET /ca/messages/read?scope=`` |
| ``hub_mark_read`` | ``POST /ca/messages/read`` ``{agent, scope}`` |
| ``hub_list_tagged_send_outcomes`` | ``GET /ca/messages/tagged?subject=`` |
| ``hub_send_tagged_message`` | ``POST /ca/messages/tagged`` ``{from, to: [..], is_task, is_wake, subject?, workspace?, task?, session_id?, body}`` |
| ``hub_update_message`` | ``PATCH /ca/messages/{id}`` ``{body}`` |
| ``hub_delete_message`` | ``DELETE /ca/messages/{id}`` |
| ``hub_set_message_status`` | ``PATCH /ca/messages/{id}/status`` ``{status}`` |
| ``hub_list_message_memories`` | ``GET /ca/messages/{id}/memories`` |

Bodies are the commands' Rust names in snake_case; the ``args`` structs of the three sends are
given flat, not wrapped in ``args``. Agent ids travel in the body or query. Message ids are
UUIDs, so they go in the path. ``to: "team"`` fans a send out to the team and answers with the
first row. Edits and deletes apply to every copy of a broadcast, and only to messages sent by
``human``, as in the Tauri commands. None of these commands published an event in Rust, so
none is published here.

The ``channels``, ``sessions`` and ``team`` route modules share the body helpers below.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from src.agents.routes import ANY, Route
from src.agents.store import StoreError, open_hub
from src.agents.store import messages, roles, tagged
from src.agents.store.hub import Hub
from src.shared.errors import JobError
from src.shared.request import Request

T = TypeVar("T")

# A chat send carries pasted text; Rust set no size limit. This one is ours (1 MiB).
SEND_BODY_LIMIT = 1024 * 1024
USIZE_MAX = 2**64 - 1

# ---------------------------------------------------------------------------- shared helpers


def with_hub(work: Callable[[Hub], T]) -> T:
    """Run ``work`` on one open hub; a store error becomes the refused request."""
    try:
        with open_hub() as hub:
            return work(hub)
    except StoreError as err:
        raise err.job_error() from err


def body_of(request: Request) -> dict:
    body = request.json
    if body is None:
        return {}
    if not isinstance(body, dict):
        raise JobError("request body must be a JSON object")
    return body


def text(body: dict, key: str) -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise JobError(f"{key} must be a string")
    return value


def opt_text(body: dict, key: str) -> str | None:
    value = body.get(key)
    if value is not None and not isinstance(value, str):
        raise JobError(f"{key} must be a string or null")
    return value


def flag(body: dict, key: str) -> bool:
    value = body.get(key)
    if not isinstance(value, bool):
        raise JobError(f"{key} must be true or false")
    return value


def opt_flag(body: dict, key: str) -> bool | None:
    value = body.get(key)
    if value is not None and not isinstance(value, bool):
        raise JobError(f"{key} must be true, false or null")
    return value


def text_list(body: dict, key: str, *, optional: bool = False) -> list[str] | None:
    value = body.get(key)
    if value is None and optional:
        return None
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise JobError(f"{key} must be a list of strings" + (" or null" if optional else ""))
    return value


def query_text(request: Request, key: str) -> str:
    value = request.q(key, None)
    if value is None:
        raise JobError(f"{key} is required")
    return value


def query_count(request: Request, key: str) -> int | None:
    """An optional whole number (a Rust ``usize``) from the query."""
    raw = request.q(key, None)
    if raw is None:
        return None
    if not raw.isascii() or not raw.isdigit() or len(raw) > 20 or int(raw) > USIZE_MAX:
        raise JobError(f"{key} must be a whole number")
    return int(raw)


# ---------------------------------------------------------------------------- sends


def hub_send_message(request: Request) -> dict:
    body = body_of(request)
    sender, to, content = text(body, "from"), text(body, "to"), text(body, "body")
    kind, subject = opt_text(body, "kind"), opt_text(body, "subject")
    workspace, task = opt_text(body, "workspace"), opt_text(body, "task")

    def send(hub: Hub) -> dict:
        parsed = messages.parse_kind(kind if kind is not None else "message")
        if messages.requires_tagged_send(parsed):
            raise JobError(
                "wake messages must use hub_send_tagged_message so enrollment and policy are recorded"
            )
        if to == "team":
            rows = messages.send_message_to_team(hub, sender, parsed, content, subject, workspace, task)
            if not rows:
                raise JobError("team message produced no recipient records", 500)
            return rows[0]
        return messages.send_message(hub, sender, to, parsed, content, subject, workspace, task)

    return with_hub(send)


def hub_send_tagged_message(request: Request) -> list[dict]:
    body = body_of(request)
    args = (
        text(body, "from"),
        text_list(body, "to"),
        flag(body, "is_task"),
        flag(body, "is_wake"),
        text(body, "body"),
        opt_text(body, "subject"),
        opt_text(body, "workspace"),
        opt_text(body, "task"),
        opt_text(body, "session_id"),
    )
    return with_hub(lambda hub: roles.send_tagged_message_gated(hub, *args))


def hub_list_tagged_send_outcomes(request: Request) -> list[dict]:
    subject = query_text(request, "subject")
    return with_hub(lambda hub: tagged.list_tagged_send_outcomes(hub, subject))


def hub_tagged_send_counts(_request: Request) -> dict:
    return with_hub(tagged.tagged_send_counts)


# ---------------------------------------------------------------------------- reads


def hub_list_messages(request: Request) -> list[dict]:
    to, status = request.q("to", None), request.q("status", None)

    def read(hub: Hub) -> list[dict]:
        return messages.list_messages(hub, to, messages.parse_status(status) if status is not None else None)

    return with_hub(read)


def hub_poll_messages(request: Request) -> list[dict]:
    body = body_of(request)
    to, mark_acked = text(body, "to"), opt_flag(body, "mark_acked")
    return with_hub(lambda hub: messages.poll_messages(hub, to, True if mark_acked is None else mark_acked))


def hub_mark_read(request: Request) -> dict:
    body = body_of(request)
    agent, scope = text(body, "agent"), text(body, "scope")
    return with_hub(lambda hub: messages.mark_read(hub, agent, scope))


def hub_list_read_markers(request: Request) -> list[dict]:
    scope = query_text(request, "scope")
    return with_hub(lambda hub: messages.list_read_markers(hub, scope))


def hub_list_message_memories(request: Request) -> list[dict]:
    message_id = request.args[0] or ""
    return with_hub(lambda hub: messages.list_message_memories(hub, message_id))


# ---------------------------------------------------------------------------- status and edits


def hub_set_message_status(request: Request) -> dict:
    message_id, status = request.args[0] or "", text(body_of(request), "status")
    return with_hub(lambda hub: messages.set_message_status(hub, message_id, messages.parse_status(status)))


def _require_human_authored(hub: Hub, message_id: str) -> None:
    """CA-106: only Harbinger (``human``) may edit or delete a chat post."""
    message = messages.get_message(hub, message_id)
    if message is None:
        raise JobError(f"message not found: {message_id}", 404)
    if message["from_agent"] != "human":
        raise JobError("only Harbinger may edit or delete a chat message", 403)


def hub_update_message(request: Request) -> list[dict]:
    message_id, content = request.args[0] or "", text(body_of(request), "body")

    def update(hub: Hub) -> list[dict]:
        _require_human_authored(hub, message_id)
        return messages.update_broadcast(hub, message_id, content)

    return with_hub(update)


def hub_delete_message(request: Request) -> int:
    message_id = request.args[0] or ""

    def delete(hub: Hub) -> int:
        _require_human_authored(hub, message_id)
        return messages.delete_broadcast(hub, message_id)

    return with_hub(delete)


# Literal paths come before the {id} rows: the first matching row answers.
ROUTES = (
    Route("GET", "/ca/messages", ANY, hub_list_messages),
    Route("POST", "/ca/messages", ANY, hub_send_message),
    Route("GET", "/ca/messages/counts", ANY, hub_tagged_send_counts),
    Route("POST", "/ca/messages/poll", ANY, hub_poll_messages),
    Route("GET", "/ca/messages/read", ANY, hub_list_read_markers),
    Route("POST", "/ca/messages/read", ANY, hub_mark_read),
    Route("GET", "/ca/messages/tagged", ANY, hub_list_tagged_send_outcomes),
    Route("POST", "/ca/messages/tagged", ANY, hub_send_tagged_message),
    Route("PATCH", "/ca/messages/{id}", ANY, hub_update_message),
    Route("DELETE", "/ca/messages/{id}", ANY, hub_delete_message),
    Route("PATCH", "/ca/messages/{id}/status", ANY, hub_set_message_status),
    Route("GET", "/ca/messages/{id}/memories", ANY, hub_list_message_memories),
)

BODY_LIMITS = {
    ("POST", "/ca/messages"): SEND_BODY_LIMIT,
    ("POST", "/ca/messages/tagged"): SEND_BODY_LIMIT,
    ("PATCH", "/ca/messages/{id}"): SEND_BODY_LIMIT,
}
