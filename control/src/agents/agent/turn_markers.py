"""Classify one model turn after the write bridge (``agent/turn_markers.rs``).

The interactive loop applies this order and no other: ``[[ASK_USER]]`` wins even when another
marker is present, then a parsed ``[[SUBORCH:…]]`` (the caller says whether one parsed), then
``[[ASK_AGENT:…]]``. Anything else ends the turn.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.store.text import trim

ASK_USER = "[[ASK_USER]]"
ASK_AGENT = "[[ASK_AGENT:"


@dataclass(frozen=True)
class AskUser:
    question: str


@dataclass(frozen=True)
class Suborch:
    pass


@dataclass(frozen=True)
class AskAgentCall:
    role: str
    question: str


@dataclass(frozen=True)
class AskAgentMalformed:
    pass


@dataclass(frozen=True)
class Finished:
    pass


Continuation = AskUser | Suborch | AskAgentCall | AskAgentMalformed | Finished


def ask_user_question(response: str) -> str | None:
    pos = response.find(ASK_USER)
    if pos < 0:
        return None
    return trim(response[pos + len(ASK_USER):])


def ask_agent(response: str) -> AskAgentCall | AskAgentMalformed | None:
    pos = response.find(ASK_AGENT)
    if pos < 0:
        return None
    rest = response[pos + len(ASK_AGENT):]
    end = rest.find("]]")
    if end < 0:
        return AskAgentMalformed()
    return AskAgentCall(rest[:end], trim(rest[end + 2:]))


def continuation(response: str, has_suborch: bool) -> Continuation:
    """``has_suborch`` is ``suborch.parse(response) is not None``."""
    question = ask_user_question(response)
    if question is not None:
        return AskUser(question)
    if has_suborch:
        return Suborch()
    agent = ask_agent(response)
    if agent is not None:
        return agent
    return Finished()
