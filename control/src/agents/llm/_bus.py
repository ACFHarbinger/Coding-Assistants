"""Where the LLM clients publish (not a Rust module).

Rust passed ``&InProcessBus`` and emitted ``AgentEvent {source, event_type, content}`` on
``TOPIC_AGENT_EVENT``. Here ``bus`` is ``None`` (the control event stream,
``src.agents.events.publish``), an object with ``publish(topic, payload)`` (an ``EventLog``),
or a callable ``(topic, payload)``.
"""

from __future__ import annotations

from src.agents import events

TOPIC_AGENT_EVENT = "agent-event"


def emit(bus: object, topic: str, payload: object) -> None:
    if bus is None:
        events.publish(topic, payload)
        return
    publish = getattr(bus, "publish", None)
    if callable(publish):
        publish(topic, payload)
    elif callable(bus):
        bus(topic, payload)
    else:
        raise TypeError("bus must be None, have publish(topic, payload), or be callable")


def agent_event(bus: object, source: str, event_type: str, content: str) -> None:
    """One ``AgentEvent`` on ``agent-event``."""
    emit(bus, TOPIC_AGENT_EVENT, {"source": source, "event_type": event_type, "content": content})
