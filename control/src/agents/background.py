"""Background loops that run while control is up.

The only loop is the in-app Scheduled Goals poller (``commands/hub/schedule_poller.rs``,
S6 / #355). Every ``SCHEDULE_POLLER_INTERVAL`` it runs ``store.schedule_tick.tick_in_app``:
due tasks whose live quota is spent are paused, then the shared tick runs. A tick still in
flight makes the next one a no-op. Tick errors are ignored, as Rust ignores them.

Memory consolidation is not a loop: Rust runs it at the end of a task
(``agent/periodic_consolidation.py``).

``start()`` and ``stop()`` are idempotent. The poller keeps the data root it started with and
skips a tick when that directory is gone, so it never falls back to another root. The quota
probe is ``routes.schedule.QUOTA_PROBE``, read at each tick, so the manual tick and the poller
use the same one.
"""

from __future__ import annotations

import atexit
import threading
from collections.abc import Callable
from pathlib import Path

from src.agents import paths
from src.agents.store import open_hub
from src.agents.store import schedule_tick
from src.agents.store.clock import now_rfc3339

SCHEDULE_POLLER_INTERVAL = 15.0  # seconds; slower than the 1.5 s capture poll

# Skip overlapping ticks: some quota adapters block for tens of seconds.
_TICK_IN_FLIGHT = threading.Lock()


def default_probe(agent_id: str) -> dict:
    """The probe ``POST /ca/schedule/tick`` uses (lane P9 installs the live one there)."""
    from src.agents.routes import schedule

    return schedule.QUOTA_PROBE(agent_id)


def poller_tick_live(root: Path, now: Callable[[], str] = now_rfc3339,
                     probe: schedule_tick.QuotaProbe = default_probe) -> dict:
    """One tick on ``root``'s hub. An empty summary when a tick is already running or ``root``
    is gone."""
    if not _TICK_IN_FLIGHT.acquire(blocking=False):
        return {"outcomes": []}
    try:
        if not Path(root).is_dir():
            return {"outcomes": []}
        with open_hub(root) as hub:
            return schedule_tick.tick_in_app(hub, now(), probe)
    finally:
        _TICK_IN_FLIGHT.release()


class Poller:
    """``run_poller_loop_with``: sleep, then tick, until stopped.

    ``wait(seconds)`` is the clock: it returns True when the loop should stop. The default
    waits on the stop event; tests pass their own."""

    def __init__(self, tick: Callable[[], object], interval: float = SCHEDULE_POLLER_INTERVAL,
                 wait: Callable[[float], bool] | None = None) -> None:
        self.tick = tick
        self.interval = interval
        self._stop = threading.Event()
        self._wait = wait or self._stop.wait
        self._thread: threading.Thread | None = None

    def run(self) -> None:
        while True:
            if self._wait(self.interval) or self._stop.is_set():
                break
            try:
                self.tick()
            except Exception:  # noqa: BLE001 — `let _ =` in Rust
                pass
            if self._stop.is_set():
                break

    def start(self) -> None:
        self._thread = threading.Thread(target=self.run, name="ca-schedule-poller", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout)

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()


_POLLER: Poller | None = None
_LOCK = threading.Lock()


def start() -> bool:
    """Start the loops once; True when this call started them."""
    global _POLLER
    with _LOCK:
        if _POLLER is not None:
            return False
        root = paths.data_root()
        _POLLER = Poller(lambda: poller_tick_live(root))
        _POLLER.start()
        return True


def stop() -> None:
    """Stop the loops (safe to call when they never started)."""
    global _POLLER
    with _LOCK:
        poller, _POLLER = _POLLER, None
    if poller is not None:
        poller.stop()


def running() -> bool:
    with _LOCK:
        return _POLLER is not None


atexit.register(stop)
