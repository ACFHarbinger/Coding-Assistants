"""Telegram Bot API transport (``crates/hub/src/remote/telegram.rs``). Outbound long-poll
only: no webhook, no listen port.

``get_updates`` and ``send_message`` take ``api`` (default ``API``) so tests can point them at
a fake server on 127.0.0.1. The token is used only to build the URL and never appears in an
error. Failures raise ``RemoteError`` with Rust's text.
"""

from __future__ import annotations

from src.agents import serde_json
from src.agents.remote import _typed as t
from src.agents.remote._http import RemoteError, TransportError, fetch
from src.agents.remote.dispatch import ChatUser
from src.agents.store.jsontext import to_compact

API = "https://api.telegram.org"
GET_UPDATES_TIMEOUT = 40.0
SEND_TIMEOUT = 15.0
POLL_SECONDS = 30

Inbound = list[tuple[ChatUser, str]]


def _api_response(value: object, result) -> tuple[bool, str | None, object]:
    """``ApiResponse<T>``: ``ok``, ``description`` and the typed ``result``."""
    obj = t.struct(value, "ApiResponse")
    ok = t.boolean(t.required(obj, "ok"))
    description = t.opt_string(obj.get("description"))
    raw = obj.get("result")
    return ok, description, None if raw is None else result(raw)


def _updates(value: object) -> list[tuple[int, tuple[ChatUser, str] | None]]:
    """``Vec<Update>`` as ``(update_id, private text or None)``."""
    out = []
    for item in t.sequence(value):
        update = t.struct(item, "Update")
        update_id = t.i64(t.required(update, "update_id"))
        message = update.get("message")
        row = None
        if message is not None:
            message = t.struct(message, "Message")
            sender = message.get("from")
            if sender is not None:
                sender = t.struct(sender, "User")
                sender = (t.i64(t.required(sender, "id")), t.opt_string(sender.get("username")))
            chat = t.struct(t.required(message, "chat"), "Chat")
            chat_id = t.i64(t.required(chat, "id"))
            kind = t.string(t.required(chat, "type"))
            text = t.opt_string(message.get("text"))
            if kind == "private" and sender is not None and text is not None:
                row = (ChatUser(sender[0], chat_id, sender[1]), text)
        out.append((update_id, row))
    return out


def parse_updates(body: str | bytes) -> tuple[int, Inbound]:
    """Inbound private-chat texts plus the next ``getUpdates`` offset."""
    try:
        value = serde_json.loads_bytes(body) if isinstance(body, bytes) else serde_json.loads(body)
        ok, description, updates = _api_response(value, _updates)
    except ValueError as err:
        raise RemoteError(f"telegram json: {err}") from None
    if not ok:
        raise RemoteError(description if description is not None else "telegram api error")
    updates = updates or []
    next_offset = max((update_id + 1 for update_id, _ in updates), default=0)
    return next_offset, [row for _, row in updates if row is not None]


def _text(raw: bytes, what: str) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise RemoteError(f"{what} body: stream did not contain valid UTF-8") from None


def get_updates(token: str, offset: int, api: str = API) -> tuple[int, Inbound]:
    """Long-poll ``getUpdates``."""
    url = (f"{api}/bot{token}/getUpdates?offset={offset}&timeout={POLL_SECONDS}"
           "&allowed_updates=%5B%22message%22%5D")
    try:
        status, raw = fetch("GET", url, GET_UPDATES_TIMEOUT)
    except TransportError as err:
        raise RemoteError(f"telegram getUpdates: {err}") from None
    if not 200 <= status < 300:
        raise RemoteError(f"telegram getUpdates: http status: {status}")
    return parse_updates(_text(raw, "telegram getUpdates"))


def send_message(token: str, chat_id: int, text: str, api: str = API) -> None:
    """Send a chat reply."""
    body = to_compact({"chat_id": chat_id, "text": text}).encode("utf-8")
    try:
        status, raw = fetch("POST", f"{api}/bot{token}/sendMessage", SEND_TIMEOUT,
                            {"Content-Type": "application/json"}, body)
    except TransportError as err:
        raise RemoteError(f"telegram sendMessage: {err}") from None
    if not 200 <= status < 300:
        raise RemoteError(f"telegram sendMessage: http status: {status}")
    try:
        ok, description, _ = _api_response(serde_json.loads(_text(raw, "telegram sendMessage")), lambda v: v)
    except ValueError as err:
        raise RemoteError(f"telegram sendMessage json: {err}") from None
    if not ok:
        raise RemoteError(description if description is not None else "telegram sendMessage failed")


class TelegramTransport:
    """The live transport. Tests pass their own object with the same two methods."""

    def __init__(self, api: str = API) -> None:
        self.api = api

    def get_updates(self, token: str, offset: int) -> tuple[int, Inbound]:
        return get_updates(token, offset, self.api)

    def send_message(self, token: str, chat_id: int, text: str) -> None:
        send_message(token, chat_id, text, self.api)
