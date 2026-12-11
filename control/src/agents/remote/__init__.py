"""Chat-platform remote clients, Telegram and Discord (``crates/hub/src/remote``, U25 / #319).

Bot tokens come from ``src.agents.secret`` (the vault wins, the environment is the fallback)
and are never logged or returned. Pairing state lives in ``<platform>_binding.json`` next to
``hub.db``. Inbound slash commands map onto hub store writes; unknown senders get silence.
Both transports poll outbound only: no webhook, no listen port.

| Module | Rust source |
| --- | --- |
| ``command`` | ``command.rs`` (``parse_inbound``, ``Inbound``) |
| ``dispatch`` | ``dispatch.rs`` (``handle_inbound``, ``apply_authenticated``, ``ChatUser``, ``Reply``) |
| ``binding`` | ``binding.rs`` (Telegram ``BindingStore``) |
| ``telegram`` | ``telegram.rs`` (``get_updates``, ``parse_updates``, ``send_message``) |
| ``discord_binding`` | ``discord_binding.rs`` (Discord ``BindingStore``, the cross-process lock) |
| ``discord`` | ``discord.rs`` |
| this file | ``mod.rs`` (``resolve_bot_token``, ``process_updates``) |
| ``runner`` | ``crates/cli/src/command/{telegram,discord}.rs``'s run loops, as control threads |

``ca telegram`` (lane P13) imports the names Rust's ``hub::remote`` exports from here, and
``ca discord`` imports ``src.agents.remote.discord``.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable

from src.agents import secret
from src.agents.remote._http import RemoteError
from src.agents.remote.binding import BindingStore
from src.agents.remote.command import Inbound, parse_inbound
from src.agents.remote.dispatch import ChatUser, Reply, Text, error_text, handle_inbound, wake_notice
from src.agents.remote.telegram import get_updates, parse_updates, send_message
from src.agents.secret import SecretString
from src.agents.store import StoreError, wakes
from src.agents.store.hub import Hub

TOKEN_KEY = "TELEGRAM_BOT_TOKEN"

# send_message's shape; the runner passes its transport's.
Send = Callable[[str, int, str], None]

__all__ = [
    "BindingStore", "ChatUser", "Inbound", "RemoteError", "Reply", "TOKEN_KEY", "get_updates", "handle_inbound",
    "parse_inbound", "parse_updates", "process_updates", "push_new_wakes", "resolve_bot_token", "send_message",
]


def resolve_bot_token(resolve: Callable[[str], SecretString | None] | None = None) -> SecretString | None:
    """The Telegram bot token: the vault wins, the environment is the fallback. Never log it."""
    return (resolve or secret.resolve)(TOKEN_KEY)


def process_updates(hub: Hub, bindings: BindingStore, token: str, inbound: list[tuple[ChatUser, str]],
                    send: Send | None = None) -> None:
    """Apply one inbound batch, then push newly seen pending wakes to bound chats.
    Raises ``RemoteError``."""
    send = send or send_message
    for user, text in inbound:
        reply = handle_inbound(hub, bindings, user, text)
        if isinstance(reply, Text):
            send(token, user.chat_id, reply.text)
    push_new_wakes(hub, bindings, token, send)


def push_new_wakes(hub: Hub, bindings: BindingStore, token: str, send: Send | None = None) -> None:
    send = send or send_message
    if not bindings.bound_users():
        return
    try:
        pending = wakes.list_wakes(hub, None, True)
    except (StoreError, sqlite3.Error) as err:
        raise RemoteError(error_text(err)) from None
    for wake in pending:
        if bindings.was_wake_notified(wake["id"]):
            continue
        for user in list(bindings.bound_users()):
            send(token, user.chat_id, wake_notice(wake))
        try:
            bindings.mark_wake_notified(wake["id"])
        except StoreError as err:
            raise RemoteError(str(err)) from None
