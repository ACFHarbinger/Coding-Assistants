"""The CA event stream (plan §5, D2): what the Tauri app emitted as events.

Lane P2 replaces this body with the ring buffer behind ``GET /ca/events?after=<seq>``.
The signature is the contract: other lanes call ``publish`` and nothing else.

Topics keep the Tauri event names: ``agent-event``, ``agent-memory-recall``,
``task-lifecycle``, ``hub:agents-changed``.
"""

from __future__ import annotations


def publish(topic: str, payload: object) -> int:
    """Record one event and return its sequence number (0 until P2 lands)."""
    del topic, payload
    return 0
