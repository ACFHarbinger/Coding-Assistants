"""Discord Bot REST transport (``crates/hub/src/remote/discord.rs``): outbound polling of
channel history, the pairing allow-list, ``/approve`` ``/reject`` ``/send`` ``/wakes``, and
silence for unknown senders. Commands are plain channel messages, not registered Discord
slash commands.

The REST calls take ``api`` (default ``API``) so tests can point them at a fake server on
127.0.0.1; ``send_message`` also takes ``sleep`` for its one 429 retry, and the batch functions
take ``send``. ``DiscordTransport`` bundles both calls for the runner. Failures raise
``ApiError.RateLimited`` (with Discord's ``retry_after``) or ``ApiError.Failed``.
"""

from __future__ import annotations

import math
import sqlite3
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass

from src.agents import secret, serde_json
from src.agents.remote import _typed as t
from src.agents.remote._http import RemoteError, TransportError, fetch
from src.agents.remote.command import Start, parse_inbound
from src.agents.remote.discord_binding import BindingStore
from src.agents.remote.dispatch import Reply, ReplyValue, Text, apply_authenticated, error_text, wake_notice
from src.agents.secret import SecretString
from src.agents.store import StoreError, wakes
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

API = "https://discord.com/api/v10"
TOKEN_KEY = "DISCORD_BOT_TOKEN"
MAX_MESSAGE_CHARS = 1900  # Discord refuses content over 2000 chars; leave headroom
DEFAULT_RETRY = 5.0  # seconds, when a 429 body has no usable retry_after
MAX_RETRY = 86_400.0 * 365  # Duration::from_secs_f64 panics past u64 seconds; cap the wait instead
FETCH_TIMEOUT = 20.0
SEND_TIMEOUT = 15.0

__all__ = [
    "API", "ApiError", "BindingStore", "DiscordTransport", "DiscordUser", "MessageBatch", "fetch_messages", "handle_inbound",
    "parse_messages", "process_channel_messages", "push_new_wakes", "resolve_bot_token", "send_message",
    "truncate",
]


@dataclass(frozen=True)
class DiscordUser:
    """Discord sender identity in a guild channel. Snowflake ids are u64."""

    user_id: int
    channel_id: int
    username: str | None


class ApiError(RemoteError):
    """Failure of one REST call: ``ApiError.RateLimited`` or ``ApiError.Failed``."""


class RateLimited(ApiError):
    def __init__(self, wait: float) -> None:
        super().__init__(f"discord rate limited for {_duration_debug(wait)}")
        self.wait = wait


class Failed(ApiError):
    pass


ApiError.RateLimited = RateLimited  # type: ignore[attr-defined]
ApiError.Failed = Failed  # type: ignore[attr-defined]


def _duration_debug(seconds: float) -> str:
    """Close to ``Duration``'s ``Debug`` (``5s``, ``10ms``, ``1.5s``)."""
    if seconds >= 1 or seconds == 0:
        return f"{seconds:g}s"
    if seconds >= 1e-3:
        return f"{seconds * 1e3:g}ms"
    return f"{seconds * 1e6:g}µs"


def resolve_bot_token(resolve: Callable[[str], SecretString | None] | None = None) -> SecretString | None:
    """The bot token: the vault wins, the environment is the fallback. Never log the value."""
    return (resolve or secret.resolve)(TOKEN_KEY)


# send_message's shape; tests and the runner pass their own (another api, an interruptible sleep).
Send = Callable[[str, int, str], None]

# One polled batch: inbound (message_id, sender, text) rows, oldest first, plus the newest
# snowflake seen, for advancing the channel cursor.
MessageBatch = tuple[list[tuple[int, DiscordUser, str]], int | None]


def _snowflake(value: object) -> int:
    """Snowflakes arrive as JSON strings; a bare number is accepted too."""
    if isinstance(value, str):
        # str::parse::<u64>: an optional '+', then ASCII digits.
        digits = value[1:] if value.startswith("+") else value
        if not digits or not digits.isascii() or not digits.isdigit():
            raise ValueError("invalid digit found in string" if digits else "cannot parse integer from empty string")
        number = int(digits)
        if number > t.U64[1]:
            raise ValueError("number too large to fit in target type")
        return number
    if isinstance(value, int) and not isinstance(value, bool):
        if not 0 <= value <= t.U64[1]:
            raise ValueError("snowflake out of range")
        return value
    if isinstance(value, float):
        raise ValueError("snowflake out of range")
    raise ValueError(f"not a snowflake: {to_compact(value)}")


def parse_messages(body: str | bytes, channel_id: int) -> MessageBatch:
    """Inbound channel texts (oldest first) plus the newest snowflake seen. Bot authors (this
    bot's own replies too) and blank texts are skipped."""
    try:
        value = serde_json.loads_bytes(body) if isinstance(body, bytes) else serde_json.loads(body)
        messages = []
        for item in t.sequence(value):
            message = t.struct(item, "Message")
            message_id = _snowflake(t.required(message, "id"))
            author = t.struct(t.required(message, "author"), "Author")
            author_id = _snowflake(t.required(author, "id"))
            username = t.opt_string(author.get("username"))
            bot = t.boolean(author["bot"]) if "bot" in author else False
            content = t.opt_string(message.get("content"))
            messages.append((message_id, author_id, username, bot, content))
    except ValueError as err:
        raise RemoteError(f"discord json: {err}") from None
    max_seen = max((m[0] for m in messages), default=None)
    rows = []
    for message_id, author_id, username, bot, content in messages:
        if bot or content is None:
            continue
        text = trim(content)
        if text:
            rows.append((message_id, DiscordUser(author_id, channel_id, username), text))
    rows.sort(key=lambda row: row[0])  # Discord answers newest first
    return rows, max_seen


def retry_after(raw: bytes) -> float:
    """Discord's ``retry_after`` (seconds, a float) from a 429 body, else ``DEFAULT_RETRY``."""
    try:
        value = serde_json.loads_bytes(raw)
    except ValueError:
        return DEFAULT_RETRY
    seconds = value.get("retry_after") if isinstance(value, dict) else None
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)):
        return DEFAULT_RETRY
    seconds = float(seconds)
    if not math.isfinite(seconds) or seconds < 0:
        return DEFAULT_RETRY
    return min(seconds, MAX_RETRY)


def _headers(token: str, json_body: bool = False) -> dict[str, str]:
    headers = {"Authorization": f"Bot {token}"}
    if json_body:
        headers["Content-Type"] = "application/json"
    return headers


def fetch_messages(token: str, channel_id: int, after: int | None, api: str = API) -> MessageBatch:
    """Poll one channel's history after ``after`` (a message snowflake)."""
    suffix = f"&after={after}" if after is not None else ""
    url = f"{api}/channels/{channel_id}/messages?limit=100{suffix}"
    try:
        status, raw = fetch("GET", url, FETCH_TIMEOUT, _headers(token))
    except TransportError as err:
        raise Failed(f"discord get messages: {err}") from None
    if status == 429:
        raise RateLimited(retry_after(raw))
    if not 200 <= status < 300:
        raise Failed(f"discord get messages: http {status}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise Failed("discord get messages body: stream did not contain valid UTF-8") from None
    try:
        return parse_messages(text, channel_id)
    except RemoteError as err:
        raise Failed(str(err)) from None


def send_message(token: str, channel_id: int, text: str, api: str = API,
                 sleep: Callable[[float], object] = time.sleep) -> None:
    """Send a channel reply; after a first 429 wait Discord's ``retry_after`` and try once more."""
    url = f"{api}/channels/{channel_id}/messages"
    body = to_compact({"content": truncate(text)}).encode("utf-8")
    attempts = 0
    while True:
        attempts += 1
        try:
            status, raw = fetch("POST", url, SEND_TIMEOUT, _headers(token, True), body)
        except TransportError as err:
            raise Failed(f"discord create message: {err}") from None
        if status == 429 and attempts == 1:
            sleep(retry_after(raw))
            continue
        if 200 <= status < 300:
            return
        if status == 429:
            raise RateLimited(retry_after(raw))
        raise Failed(f"discord create message: http {status}")


def truncate(text: str) -> str:
    if len(text) <= MAX_MESSAGE_CHARS:
        return text
    return text[: MAX_MESSAGE_CHARS - 1] + "…"


def handle_inbound(hub: Hub, bindings: BindingStore, from_user: DiscordUser, text: str) -> ReplyValue:
    """Handle one inbound line. Reloads the bindings first, so an external unbind or pair
    counts before authorization; a failed reload is silence (fail closed)."""
    try:
        bindings.reload()
    except StoreError as err:
        print(f"discord binding reload failed: {err}", file=sys.stderr)
        return Reply.Silent
    return _handle_inbound_with_reloaded(hub, bindings, from_user, text)


def _handle_inbound_with_reloaded(hub: Hub, bindings: BindingStore, from_user: DiscordUser,
                                  text: str) -> ReplyValue:
    inbound = parse_inbound(text)
    if isinstance(inbound, Start):
        return _redeem(bindings, from_user, inbound.code)
    if not bindings.is_bound(from_user.user_id):
        return Reply.Silent
    return apply_authenticated(hub, "discord", inbound)


def _redeem(bindings: BindingStore, from_user: DiscordUser, code: str | None) -> ReplyValue:
    if code is None:
        return Text("post /start <code> from `ca discord pair` in this channel")
    try:
        bindings.redeem(from_user.user_id, from_user.channel_id, from_user.username, code)
    except StoreError as err:
        return Text(error_text(err))
    return Text("paired. /help for commands.")


def process_channel_messages(hub: Hub, bindings: BindingStore, token: str,
                             inbound: list[tuple[int, DiscordUser, str]], send: Send | None = None) -> None:
    """Apply one channel batch (already oldest first). The cursor is saved before each reply,
    so a failed delivery cannot run the command again after a restart. Raises ``RemoteError``."""
    for message_id, user, text in inbound:
        try:
            bindings.reload()
            reply = _handle_inbound_with_reloaded(hub, bindings, user, text)
            bindings.advance_cursor(user.channel_id, message_id)
        except (StoreError, sqlite3.Error) as err:
            raise RemoteError(error_text(err)) from None
        if isinstance(reply, Text):
            (send or send_message)(token, user.channel_id, reply.text)


def push_new_wakes(hub: Hub, bindings: BindingStore, token: str, send: Send | None = None) -> None:
    """Push newly seen pending wakes to every bound channel. Raises ``RemoteError``."""
    try:
        bindings.reload()
        if not bindings.bound_users():
            return
        for wake in wakes.list_wakes(hub, None, True):
            if bindings.was_wake_notified(wake["id"]):
                continue
            for user in list(bindings.bound_users()):
                (send or send_message)(token, user.channel_id, wake_notice(wake))
            bindings.mark_wake_notified(wake["id"])
    except (StoreError, sqlite3.Error) as err:
        raise RemoteError(error_text(err)) from None


class DiscordTransport:
    """The live transport. Tests pass their own object with the same two methods."""

    def __init__(self, api: str = API, sleep: Callable[[float], object] = time.sleep) -> None:
        self.api = api
        self.sleep = sleep

    def fetch_messages(self, token: str, channel_id: int, after: int | None) -> MessageBatch:
        return fetch_messages(token, channel_id, after, self.api)

    def send_message(self, token: str, channel_id: int, text: str) -> None:
        send_message(token, channel_id, text, self.api, self.sleep)
