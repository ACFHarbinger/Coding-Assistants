"""The CA event stream (plan §5, D2): what the Tauri app emitted as events.

A ring buffer in memory, read with ``GET /ca/events?after=<seq>`` (``routes/events.py``).
Other modules call ``publish`` and nothing else.

Topics keep the Tauri event names: ``agent-event``, ``agent-memory-recall``,
``task-lifecycle``, ``hub:agents-changed``.

Sequence numbers start at 1 and go up by 1. They restart when the process does, so every
reply carries ``boot``, an id drawn at random when the log is made.
"""

from __future__ import annotations

import json
import secrets
import threading
import time
from collections import deque
from datetime import UTC, datetime

CAPACITY = 1024


class CursorGone(Exception):
    """The cursor cannot be continued: events after it were dropped, or it is from another boot."""

    def __init__(self, reason: str, oldest: int, latest: int) -> None:
        super().__init__(reason)
        self.oldest = oldest
        self.latest = latest


class EventLog:
    """A thread-safe ring buffer of events."""

    def __init__(self, capacity: int = CAPACITY) -> None:
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
            raise ValueError("capacity must be a positive integer")
        self.boot = secrets.token_hex(8)
        self._cond = threading.Condition()
        self._events: deque[dict] = deque(maxlen=capacity)
        self._seq = 0

    def publish(self, topic: str, payload: object) -> int:
        if not isinstance(topic, str) or not topic:
            raise ValueError("topic must be a non-empty string")
        # A copy through JSON: a payload that cannot be sent fails here, not in every later read,
        # and a caller that changes its object afterwards does not change the event.
        payload = json.loads(json.dumps(payload))
        at = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        with self._cond:
            self._seq += 1
            self._events.append({"seq": self._seq, "topic": topic, "payload": payload, "at": at})
            self._cond.notify_all()
            return self._seq

    def latest(self) -> int:
        with self._cond:
            return self._seq

    def oldest(self) -> int:
        """The oldest retained seq; ``latest() + 1`` when nothing is retained."""
        with self._cond:
            return self._oldest()

    def _oldest(self) -> int:
        return self._events[0]["seq"] if self._events else self._seq + 1

    def _check(self, after: int) -> None:
        if after > self._seq:
            raise CursorGone("cursor is ahead of this server; it restarted", self._oldest(), self._seq)
        if after < self._oldest() - 1:
            raise CursorGone("events after the cursor were dropped", self._oldest(), self._seq)

    def since(self, after: int, wait: float = 0.0) -> list[dict]:
        """Events with seq > ``after``. If there are none, wait up to ``wait`` seconds for one."""
        deadline = time.monotonic() + max(0.0, wait)
        with self._cond:
            self._check(after)
            while self._seq <= after:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return []
                self._cond.wait(remaining)
            self._check(after)  # a burst while waiting can overrun a small buffer
            return [event for event in self._events if event["seq"] > after]


_LOG = EventLog()


def publish(topic: str, payload: object) -> int:
    """Record one event and return its sequence number."""
    return _LOG.publish(topic, payload)


def log() -> EventLog:
    """The process's event log."""
    return _LOG


def boot() -> str:
    """This process's boot id."""
    return _LOG.boot


def reset(capacity: int = CAPACITY) -> EventLog:
    """Start a new, empty log with a new boot id (tests use this to set the capacity)."""
    global _LOG
    _LOG = EventLog(capacity)
    return _LOG
