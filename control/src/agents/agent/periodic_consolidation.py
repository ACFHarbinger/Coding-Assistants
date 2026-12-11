"""Opportunistic end-of-task memory consolidation (``agent/periodic_consolidation.rs``).

Despite the Rust file name this is no timer: the orchestrator calls ``maybe_consolidate`` once
a task's last role finishes, with that role's model config. It is opt-in, needs at least
``min_clusters`` clusters, and has a per-workspace cooldown. It never fails the task: a
provider or store failure is a skip.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

from src.agents.agent import llm_seam
from src.agents.memory import consolidation
from src.agents.store import open_hub
from src.agents.store.memory_consolidation import consolidation_clusters

U64_MAX = 2**64 - 1

# Monotonic seconds; tests replace it.
CLOCK: Callable[[], float] = time.monotonic

_LAST_ATTEMPT: dict[str, float] = {}
_LOCK = threading.Lock()


def gate_allows_attempt(enabled: bool, min_clusters: int, cluster_count: int, last_attempt: float | None,
                        cooldown: float, now: float) -> bool:
    return (enabled and min_clusters > 0 and cluster_count >= min_clusters
            and (last_attempt is None or now - last_attempt >= cooldown))


def _cluster_count() -> int:
    try:
        with open_hub() as hub:
            return len(consolidation_clusters(hub))
    except Exception:  # noqa: BLE001 — Rust's unwrap_or_default
        return 0


def maybe_consolidate(model_config: dict, workspace: str, enabled: bool, min_clusters: int,
                      cooldown_minutes: int) -> None:
    if not enabled or min_clusters == 0:
        return
    cooldown = float(min(cooldown_minutes * 60, U64_MAX))
    with _LOCK:
        last_attempt = _LAST_ATTEMPT.get(workspace)
    if last_attempt is not None and CLOCK() - last_attempt < cooldown:
        return
    cluster_count = _cluster_count()
    if not gate_allows_attempt(enabled, min_clusters, cluster_count, last_attempt, cooldown, CLOCK()):
        return
    with _LOCK:
        _LAST_ATTEMPT[workspace] = CLOCK()
    try:
        consolidation.consolidate(model_config, workspace, summarizer=llm_seam.summarizer)
    except Exception:  # noqa: BLE001 — `let _ =` in Rust
        pass


def reset() -> None:
    """Forget every attempt (tests)."""
    with _LOCK:
        _LAST_ATTEMPT.clear()
