"""Where later memory tiers attach to T1 (D8 design, write path steps 2 and 3). Not built here.

* **Observers.** ``add_observer(fn)`` registers ``fn(events)``. After each ingest commits, every
  observer gets the events that batch added, in source order. T3 salience (stream each event
  through an agent's net) and the consolidation pass (propose T2 changes) are meant to be
  observers. None is registered by default. An observer that raises is logged to stderr and does
  not undo the ingest, which has already committed.
* **Resolving cues.** T2 entries and T3 cues cite T1 by event key; ``store.get_event`` and
  ``GET /ca/episodic/event?key=`` resolve them.
* **Consolidation and the approval queue** are out of scope (design phases 2 to 4):
  ``consolidate`` refuses with 501 until a lane builds it.
"""

from __future__ import annotations

import sys
import threading
from collections.abc import Callable

from src.shared.errors import JobError

Observer = Callable[[list[dict]], None]

_observers: list[Observer] = []
_lock = threading.Lock()


def add_observer(observer: Observer) -> None:
    with _lock:
        _observers.append(observer)


def remove_observer(observer: Observer) -> None:
    with _lock:
        if observer in _observers:
            _observers.remove(observer)


def notify(events: list[dict]) -> None:
    """Hand a committed batch to every observer."""
    if not events:
        return
    with _lock:
        current = list(_observers)
    for observer in current:
        try:
            observer([dict(event) for event in events])
        except Exception as exc:  # noqa: BLE001 - an observer must not fail the ingest
            print(f"episodic observer {getattr(observer, '__name__', observer)!r} failed: {exc}", file=sys.stderr)


def consolidate(*_args: object, **_kwargs: object) -> None:
    """T1 to T2 consolidation (design phase 4)."""
    raise JobError("not ported yet: episodic consolidation", 501)
