"""Start and stop hooks: what a family runs when control starts serving and when it stops.

A family registers at import (``on_start(fn)``, ``on_stop(fn)``); the server imports every
family when it builds its route table, so their hooks are known before it serves. The server
runs ``run_starts()`` once it is bound (``serve()`` and the ``serve`` command) and
``run_stops()`` when it shuts down or closes. ``run_stops()`` also runs at exit.

Hooks take no arguments. A stop hook must be safe to call when nothing runs, and more than
once. A hook that raises is reported on stderr and the others still run.

Listeners are process-wide: closing any server that ran its starts stops them all.
"""

from __future__ import annotations

import atexit
import sys
import threading
import traceback
from collections.abc import Callable

Hook = Callable[[], object]

_lock = threading.Lock()
_starts: list[Hook] = []
_stops: list[Hook] = []


def on_start(fn: Hook) -> Hook:
    """Run ``fn`` when control starts serving. Registering the same function twice is a no-op."""
    with _lock:
        if fn not in _starts:
            _starts.append(fn)
    return fn


def on_stop(fn: Hook) -> Hook:
    """Run ``fn`` when control stops (shutdown, close or exit). Stops run newest first."""
    with _lock:
        if fn not in _stops:
            _stops.append(fn)
    return fn


def forget(fn: Hook) -> None:
    """Drop ``fn`` from both lists (tests register their own hooks and remove them after)."""
    with _lock:
        for hooks in (_starts, _stops):
            if fn in hooks:
                hooks.remove(fn)


def _run(hooks: list[Hook]) -> None:
    for fn in hooks:
        try:
            fn()
        except Exception:  # noqa: BLE001 — one broken hook must not keep the rest from running
            traceback.print_exc(file=sys.stderr)


def run_starts() -> None:
    with _lock:
        hooks = list(_starts)
    _run(hooks)


def run_stops() -> None:
    with _lock:
        hooks = list(reversed(_stops))
    _run(hooks)


def _stop_loaded(module: str, name: str) -> Hook:
    """A stop hook for a module this file does not own: calls ``module.name()`` only if the
    module was imported (if it never ran, there is nothing to stop)."""

    def stop() -> None:
        found = sys.modules.get(module)
        if found is not None:
            getattr(found, name)()

    stop.__name__ = f"stop_{module.rsplit('.', 1)[-1]}"
    return stop


# The orchestrator's background loops and the remote runners register here until their owners
# call on_stop themselves (both still keep their own atexit).
on_stop(_stop_loaded("src.agents.background", "stop"))
on_stop(_stop_loaded("src.agents.remote.runner", "stop_all"))

atexit.register(run_stops)
