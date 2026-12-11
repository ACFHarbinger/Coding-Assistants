"""Where the LLM clients publish (not a Rust module).

Rust passed ``&InProcessBus`` and emitted ``AgentEvent {source, event_type, content}`` on
``TOPIC_AGENT_EVENT``. Here ``bus`` is ``None`` (the control event stream,
``src.agents.events.publish``), an object with ``emit(topic, payload)`` or
``publish(topic, payload)`` (an ``EventLog``), or a callable ``(topic, payload)``.
"""

from __future__ import annotations

from src.agents import events

TOPIC_AGENT_EVENT = "agent-event"


def emit(bus: object, topic: str, payload: object) -> None:
    if bus is None:
        events.publish(topic, payload)
        return
    for name in ("emit", "publish"):
        method = getattr(bus, name, None)
        if callable(method):
            method(topic, payload)
            return
    if callable(bus):
        bus(topic, payload)
        return
    raise TypeError("bus must be None, have emit/publish(topic, payload), or be callable")


def agent_event(bus: object, source: str, event_type: str, content: str) -> None:
    """One ``AgentEvent`` on ``agent-event``."""
    emit(bus, TOPIC_AGENT_EVENT, {"source": source, "event_type": event_type, "content": content})
