"""Slash-command parser for the chat remote clients (``crates/hub/src/remote/command.rs``).

``parse_inbound`` turns one chat line into an ``Inbound`` value. Rust's enum variants are the
classes ``Inbound.Start``, ``Inbound.Approve``, ... (frozen dataclasses, compared by value).
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.store.text import trim


@dataclass(frozen=True)
class Start:
    code: str | None


@dataclass(frozen=True)
class Approve:
    wake_id: str


@dataclass(frozen=True)
class Reject:
    wake_id: str


@dataclass(frozen=True)
class Send:
    session_id: str | None
    body: str


@dataclass(frozen=True)
class Wakes:
    pass


@dataclass(frozen=True)
class Help:
    pass


@dataclass(frozen=True)
class Unknown:
    text: str


class Inbound:
    """A parsed inbound chat line. Unknown text stays ``Inbound.Unknown``."""

    Start = Start
    Approve = Approve
    Reject = Reject
    Send = Send
    Wakes = Wakes
    Help = Help
    Unknown = Unknown


InboundValue = Start | Approve | Reject | Send | Wakes | Help | Unknown


def _is_whitespace(c: str) -> bool:
    """``char::is_whitespace``."""
    return not trim(c)


def _split_once_whitespace(text: str) -> tuple[str, str] | None:
    """``str::split_once(char::is_whitespace)``."""
    for index, c in enumerate(text):
        if _is_whitespace(c):
            return text[:index], text[index + 1:]
    return None


def parse_inbound(text: str) -> InboundValue:
    """Parse a Telegram (or Telegram-shaped) message body."""
    text = trim(text)
    if not text:
        return Unknown("")
    command, rest = _split_command(text)
    if command == "/start":
        return Start(_nonempty(rest))
    if command in ("/approve", "/reject"):
        wake_id = _nonempty(rest)
        if wake_id is None:
            return Help()
        return Approve(wake_id) if command == "/approve" else Reject(wake_id)
    if command == "/send":
        return _parse_send(rest)
    if command == "/wakes":
        return Wakes()
    if command == "/help":
        return Help()
    return Unknown(text)


def _split_command(text: str) -> tuple[str, str]:
    split = _split_once_whitespace(text)
    raw, rest = (split[0], trim(split[1])) if split is not None else (text, "")
    command = raw.split("@", 1)[0]
    return command, rest


def _parse_send(rest: str) -> InboundValue:
    rest = trim(rest)
    if not rest:
        return Help()
    split = _split_once_whitespace(rest)
    if split is not None and _looks_like_session_id(split[0]):
        return Send(split[0], trim(split[1]))
    return Send(None, rest)


def _looks_like_session_id(token: str) -> bool:
    return (
        len(token) == 36
        and all(c in "0123456789abcdefABCDEF-" for c in token)
        and all(token[i] == "-" for i in (8, 13, 18, 23))
    )


def _nonempty(value: str) -> str | None:
    value = trim(value)
    return value or None
