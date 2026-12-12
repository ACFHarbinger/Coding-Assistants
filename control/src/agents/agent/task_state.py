"""Per-task runtime state (``agent/task_state.rs``, P2 / #331).

Concurrent tasks must not clobber each other's cancellation flag, user-input channel or MCP
configuration, so all three are keyed by task id.
"""

from __future__ import annotations

import itertools
import re
import shutil
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

CHANNEL_CLOSED = "channel closed"  # tokio's SendError Display
_TASK_ID = re.compile(r"[A-Za-z0-9_-]+")
_COUNTER = itertools.count()


class ChannelClosed(Exception):
    def __init__(self) -> None:
        super().__init__(CHANNEL_CLOSED)


class InputChannel:
    """``mpsc::channel(1)``: ``send`` waits for room, and fails once the receiver closed it.

    ``cancel`` is not in Rust: it wakes a ``recv`` that waits, and every later one, so a
    cancelled task stops waiting for input (see ``agent.orchestrator``)."""

    def __init__(self, capacity: int = 1) -> None:
        self._capacity = capacity
        self._items: list[str] = []
        self._closed = False
        self._cancelled = False
        self._cond = threading.Condition()

    def send(self, value: str) -> None:
        with self._cond:
            while not self._closed and len(self._items) >= self._capacity:
                self._cond.wait()
            if self._closed:
                raise ChannelClosed()
            self._items.append(value)
            self._cond.notify_all()

    def recv(self) -> str | None:
        """The next input; None once the channel is closed or cancelled and empty."""
        with self._cond:
            while not self._items and not self._closed and not self._cancelled:
                self._cond.wait()
            if not self._items:
                return None
            value = self._items.pop(0)
            self._cond.notify_all()
            return value

    def try_recv(self) -> str | None:
        with self._cond:
            if not self._items:
                return None
            value = self._items.pop(0)
            self._cond.notify_all()
            return value

    def cancel(self) -> None:
        """Wake the receiver for good: ``recv`` no longer waits. Sticky, so a cancel that lands
        before the task reaches its wait is not lost."""
        with self._cond:
            self._cancelled = True
            self._cond.notify_all()

    def close(self) -> None:
        """The receiver is gone (the task ended): later and waiting sends fail."""
        with self._cond:
            self._closed = True
            self._items.clear()
            self._cond.notify_all()


@dataclass
class TaskHandles:
    """Live handles for one running task."""

    cancellation: threading.Event = field(default_factory=threading.Event)
    inputs: InputChannel = field(default_factory=InputChannel)


class TaskRegistry:
    """Task-id-keyed handles."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._tasks: dict[str, TaskHandles] = {}

    def register(self, task_id: str, handles: TaskHandles) -> bool:
        """False when the id is already active: replacing it would let the first task's
        cleanup remove the second task's handles."""
        with self._lock:
            if task_id in self._tasks:
                return False
            self._tasks[task_id] = handles
            return True

    def get(self, task_id: str) -> TaskHandles | None:
        with self._lock:
            return self._tasks.get(task_id)

    def remove(self, task_id: str) -> None:
        with self._lock:
            self._tasks.pop(task_id, None)

    def __len__(self) -> int:
        with self._lock:
            return len(self._tasks)


def next_task_id() -> str:
    """A process-unique task id, ``task-<millis>-<counter>``."""
    return f"task-{time.time_ns() // 1_000_000}-{next(_COUNTER)}"


def is_valid_task_id(task_id: str) -> bool:
    """Caller-supplied ids are path-safe: ASCII letters, digits, ``-`` and ``_`` only."""
    return _TASK_ID.fullmatch(task_id) is not None


def task_mcp_file(hub_home: Path, task_id: str) -> Path:
    """``<hub_home>/mcp-tasks/<task_id>/mcp.json``."""
    return Path(hub_home) / "mcp-tasks" / task_id / "mcp.json"


def remove_task_mcp_dir(hub_home: Path, task_id: str) -> None:
    """Best effort: a stale dir is harmless and never fails the task."""
    shutil.rmtree(task_mcp_file(hub_home, task_id).parent, ignore_errors=True)


def lifecycle_event(task_id: str, status: str, detail: str | None = None) -> dict:
    """``TaskLifecycleEvent`` (topic ``task-lifecycle``)."""
    return {"task_id": task_id, "status": status, "detail": detail}
