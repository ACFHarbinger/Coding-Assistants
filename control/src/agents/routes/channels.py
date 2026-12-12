"""Chat channel routes, ``/ca/channels`` (plan §5 row "messaging").

| Tauri command | Route |
| --- | --- |
| ``hub_list_channels`` | ``GET /ca/channels`` |
| ``hub_create_channel`` | ``POST /ca/channels`` ``{name, topic?}`` |
| ``hub_delete_channel`` | ``DELETE /ca/channels?id=`` |
| ``hub_list_channel_messages`` | ``GET /ca/channels/messages?channel=&limit=`` |

A channel id is slugged before use (``#Design Review`` deletes ``design-review``), so it goes
in the query, where it is percent-decoded, not in the path. ``limit`` defaults to 100 and is
clamped to 1..200.
"""

from __future__ import annotations

from src.agents.routes import ANY, Route
from src.agents.routes.messages import body_of, opt_text, query_count, query_text, text, with_hub
from src.agents.store import channels, messages
from src.shared.request import Request

DEFAULT_CHANNEL_LIMIT = 100


def hub_list_channels(_request: Request) -> list[dict]:
    return with_hub(channels.list_channels)


def hub_create_channel(request: Request) -> dict:
    body = body_of(request)
    name, topic = text(body, "name"), opt_text(body, "topic")
    return with_hub(lambda hub: channels.create_channel(hub, name, topic))


def hub_delete_channel(request: Request) -> None:
    channel_id = query_text(request, "id")
    with_hub(lambda hub: channels.delete_channel(hub, channel_id))
    return None


def hub_list_channel_messages(request: Request) -> list[dict]:
    channel, limit = query_text(request, "channel"), query_count(request, "limit")
    count = DEFAULT_CHANNEL_LIMIT if limit is None else limit
    return with_hub(lambda hub: messages.list_channel_messages(hub, channel, count))


ROUTES = (
    Route("GET", "/ca/channels", ANY, hub_list_channels),
    Route("POST", "/ca/channels", ANY, hub_create_channel),
    Route("DELETE", "/ca/channels", ANY, hub_delete_channel),
    Route("GET", "/ca/channels/messages", ANY, hub_list_channel_messages),
)
