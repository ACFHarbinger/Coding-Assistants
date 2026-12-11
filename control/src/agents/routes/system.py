"""System family: the host resource snapshot (``commands/system/mod.rs``).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``system_snapshot`` | ``GET /ca/system/snapshot`` | overseer |

Overseer-only: it runs ``nvidia-smi`` and lists every process on the host.
"""

from __future__ import annotations

from collections.abc import Callable

from src.agents import system
from src.agents.routes import OVERSEER, Route
from src.shared.request import Request

# Tests replace this with fake ``/proc`` and runner sources.
sources_factory: Callable[[], system.Sources] = system.Sources


def snapshot(request: Request) -> dict:
    del request
    return system.system_snapshot(sources_factory())


ROUTES: tuple[Route, ...] = (
    Route("GET", "/ca/system/snapshot", OVERSEER, snapshot),
)
