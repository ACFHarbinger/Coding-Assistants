"""The disturb/quiet poll split (``hub/src/bridge/channels/claude/events.rs``).

Only a wake or a task-tagged message from an enrolled team member is worth interrupting a
live session for; ``poll_channel_events`` drains those for the push loop. Everything else
from an enrolled sender stays ``pending`` until ``poll_quiet_channel_events`` (the
``check_inbox`` tool) drains it. Both ack what they return, so a restarted bridge does not
replay history. Messages from unenrolled senders are never returned.
"""

from __future__ import annotations

from dataclasses import dataclass

import control_path  # noqa: F401  (puts CA control on sys.path)
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.messages import poll_messages, set_message_status
from src.agents.store.team import list_team_members

CLAUDE_AGENT_ID = "claude"
SESSION_SUBJECT_PREFIX = "channel:session:"


@dataclass(frozen=True)
class ChannelEvent:
    message_id: str
    from_agent: str
    session_id: str | None
    kind: str
    task_id: str | None
    body: str


def is_disturbing(kind: str, task_id: str | None) -> bool:
    """An explicit wake, or any task-tagged send."""
    return kind == "wake" or task_id is not None


def session_id_from_subject(subject: str | None) -> str | None:
    """``channel:session:<id>:...`` -> ``<id>``."""
    if subject is None or not subject.startswith(SESSION_SUBJECT_PREFIX):
        return None
    return subject[len(SESSION_SUBJECT_PREFIX):].split(":")[0]


def to_channel_event(message: dict) -> ChannelEvent:
    return ChannelEvent(
        message_id=message["id"],
        from_agent=message["from_agent"],
        session_id=session_id_from_subject(message["subject"]),
        kind=message["kind"],
        task_id=message["task_id"],
        body=message["body"],
    )


def _ack_message(hub: Hub, message_id: str) -> dict | None:
    """``HubStore::ack_message``: None when the row has gone."""
    try:
        return set_message_status(hub, message_id, "acked")
    except StoreError as err:
        if err.kind == "not_found":
            return None
        raise


def _drain(hub: Hub, disturbing: bool) -> list[ChannelEvent]:
    enrolled = {agent["id"] for agent in list_team_members(hub)}
    pending = poll_messages(hub, CLAUDE_AGENT_ID, mark_acked=False)
    ids = [
        message["id"]
        for message in pending
        if message["from_agent"] in enrolled
        and is_disturbing(message["kind"], message["task_id"]) == disturbing
    ]
    events = []
    for message_id in ids:
        acked = _ack_message(hub, message_id)
        if acked is not None:
            events.append(to_channel_event(acked))
    return events


def poll_channel_events(hub: Hub) -> list[ChannelEvent]:
    """Drain and ack the wakes and task-tagged sends from enrolled members."""
    return _drain(hub, disturbing=True)


def poll_quiet_channel_events(hub: Hub) -> list[ChannelEvent]:
    """Drain and ack the plain traffic from enrolled members (``check_inbox``)."""
    return _drain(hub, disturbing=False)
