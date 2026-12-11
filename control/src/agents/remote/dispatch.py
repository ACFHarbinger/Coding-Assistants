"""Map a parsed inbound command onto hub store writes (``crates/hub/src/remote/dispatch.rs``).

The writes are the store functions Rust's ``HubStore`` methods became: ``wakes.set_wake_status``
(``set_wake_status_via``), ``messages.send_message_to_team`` and ``send_session_message``,
``workspaces.get_work_session`` and ``wakes.list_wakes``. Store errors become the reply text,
as Rust's ``error.to_string()``.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.agents.remote.binding import BindingStore
from src.agents.remote.command import (
    Approve,
    Help,
    InboundValue,
    Reject,
    Send,
    Start,
    Unknown,
    Wakes,
    parse_inbound,
)
from src.agents.store import StoreError
from src.agents.store import messages, wakes, workspaces
from src.agents.store.hub import Hub


@dataclass(frozen=True)
class ChatUser:
    """Telegram (or Telegram-shaped) sender identity."""

    user_id: int
    chat_id: int
    username: str | None


@dataclass(frozen=True)
class Silent:
    pass


@dataclass(frozen=True)
class Text:
    text: str


class Reply:
    """Reply sent back to the chat. ``Reply.Silent`` is for strangers."""

    Silent = Silent()
    Text = Text


ReplyValue = Silent | Text

# Command summary sent on /help or malformed input (all chat platforms).
HELP = (
    "/start <code> — pair this chat to the Hub\n"
    "/approve <wake-id> — approve a pending wake\n"
    "/reject <wake-id> — reject a pending wake\n"
    "/send <text> — post to the team\n"
    "/send <session-id> <text> — post to a work session\n"
    "/wakes — list pending wakes\n"
    "/help"
)


def wake_notice(wake: dict) -> str:
    """The text pushed to bound chats for a newly seen pending wake."""
    wake_id = wake["id"]
    return f"wake {wake_id} for {wake['target_agent']} — /approve {wake_id} or /reject {wake_id}"


def error_text(err: Exception) -> str:
    """``HubError``'s Display; a raw sqlite error reads ``sqlite: <message>`` as rusqlite's does."""
    return f"sqlite: {err}" if isinstance(err, sqlite3.Error) else str(err)


def handle_inbound(hub: Hub, bindings: BindingStore, from_user: ChatUser, text: str) -> ReplyValue:
    """Handle one inbound line. Unbound senders get silence except ``/start``."""
    inbound = parse_inbound(text)
    if isinstance(inbound, Start):
        return _redeem(bindings, from_user, inbound.code)
    if not bindings.is_bound(from_user.user_id):
        return Reply.Silent
    return apply_authenticated(hub, "telegram", inbound)


def apply_authenticated(hub: Hub, via: str, inbound: InboundValue) -> ReplyValue:
    """Apply an authorized, non-pairing command. ``via`` labels the wake-resolution audit row
    and must be a channel ``wakes.set_wake_status`` accepts."""
    if isinstance(inbound, Approve):
        return _resolve_wake(hub, inbound.wake_id, wakes.DELIVERED, via)
    if isinstance(inbound, Reject):
        return _resolve_wake(hub, inbound.wake_id, wakes.CANCELLED, via)
    if isinstance(inbound, Send):
        return _send(hub, inbound.session_id, inbound.body)
    if isinstance(inbound, Wakes):
        return _list_wakes(hub)
    assert isinstance(inbound, (Start, Help, Unknown))
    return Text(HELP)


def _redeem(bindings: BindingStore, from_user: ChatUser, code: str | None) -> ReplyValue:
    if code is None:
        return Text("send /start <code> from `ca telegram pair`")
    try:
        bindings.redeem(from_user.user_id, from_user.chat_id, from_user.username, code)
    except (StoreError, sqlite3.Error) as err:
        return Text(error_text(err))
    return Text("paired. /help for commands.")


def _resolve_wake(hub: Hub, wake_id: str, status: str, via: str) -> ReplyValue:
    try:
        wakes.set_wake_status(hub, wake_id, status, via)
    except (StoreError, sqlite3.Error) as err:
        return Text(error_text(err))
    return Text(f"{wake_id} → {status}")


def _send(hub: Hub, session_id: str | None, body: str) -> ReplyValue:
    try:
        if session_id is not None:
            session = workspaces.get_work_session(hub, session_id)
            if session is None:
                return Text(f"work session {session_id} not found")
            recipients = [m for m in session["member_ids"] if m not in ("human", "system")]
            rows = messages.send_session_message(hub, "human", session_id, recipients, body)
        else:
            rows = messages.send_message_to_team(hub, "human", "message", body)
    except (StoreError, sqlite3.Error) as err:
        return Text(error_text(err))
    return Text(f"sent ({len(rows)})")


def _list_wakes(hub: Hub) -> ReplyValue:
    try:
        pending = wakes.list_wakes(hub, None, True)
    except (StoreError, sqlite3.Error) as err:
        return Text(error_text(err))
    if not pending:
        return Text("no pending wakes")
    return Text("\n".join(f"{w['id']} {w['target_agent']} {w['reason'] or ''}" for w in pending))
