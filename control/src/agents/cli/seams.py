"""Store functions the CLI calls that no lane has ported to Python yet.

Each is a module attribute a test may replace. By default it looks for the function, by its Rust
name, in the store module that mirrors the Rust file (below), so a later store port is picked up
without touching the CLI. Until one exists the command fails with ``not ported yet: <name>``,
status 501, and nothing is written. No lane owns these ports yet (see the lane's upstream notes).

| Seam | Rust | Looked up in |
| --- | --- | --- |
| ``append_bus_entry``, ``list_bus_entries`` | ``hub/src/store/bus_entries.rs`` | ``store.bus_entries`` |
| ``record_review_finding``, ``record_review_finding_corrected`` | ``store/scorecard/review.rs`` | ``store.scorecard`` |
| ``add_guardrail``, ``set_guardrail_enabled``, ``remove_guardrail`` | ``store/guardrails.rs`` | ``store.guardrails`` |
"""

from __future__ import annotations

import importlib
from typing import Callable

from src.shared.errors import JobError

_HOMES = {
    "append_bus_entry": "src.agents.store.bus_entries",
    "list_bus_entries": "src.agents.store.bus_entries",
    "record_review_finding": "src.agents.store.scorecard",
    "record_review_finding_corrected": "src.agents.store.scorecard",
    "add_guardrail": "src.agents.store.guardrails",
    "set_guardrail_enabled": "src.agents.store.guardrails",
    "remove_guardrail": "src.agents.store.guardrails",
}


def ported(name: str) -> Callable[..., object] | None:
    """The store's own function for seam ``name``, or None while it is not ported."""
    try:
        module = importlib.import_module(_HOMES[name])
    except ModuleNotFoundError:
        return None
    found = getattr(module, name, None)
    return found if callable(found) else None


def pending(name: str) -> bool:
    """True while seam ``name`` still ends in ``not ported yet`` (not replaced, no store port)."""
    current = globals()[name]
    return getattr(current, "_seam_default", False) and ported(name) is None


def _not_ported(name: str) -> Callable[..., object]:
    def missing(*args: object, **kwargs: object) -> object:
        found = ported(name)
        if found is None:
            raise JobError(f"not ported yet: {name}", 501)
        return found(*args, **kwargs)
    missing.__name__ = name
    missing._seam_default = True  # type: ignore[attr-defined]
    return missing


# (hub, agent, topic, body, issue_ref, task_id) -> BusEntry dict
append_bus_entry: Callable[..., dict] = _not_ported("append_bus_entry")
# (hub, filter dict with agent/topic/since/issue_ref/task_id/limit) -> list[BusEntry dict]
list_bus_entries: Callable[..., list] = _not_ported("list_bus_entries")
# (hub, finding dict with reviewer/task_id/severity/origin/note) -> AuditEvent dict
record_review_finding: Callable[..., dict] = _not_ported("record_review_finding")
# (hub, actor, finding_id, corrected_by, reason) -> AuditEvent dict
record_review_finding_corrected: Callable[..., dict] = _not_ported("record_review_finding_corrected")
# (hub, name, workspace, stage, mode, spec dict) -> GuardrailRule dict
add_guardrail: Callable[..., dict] = _not_ported("add_guardrail")
# (hub, rule_id, enabled) -> GuardrailRule dict
set_guardrail_enabled: Callable[..., dict] = _not_ported("set_guardrail_enabled")
# (hub, rule_id) -> None
remove_guardrail: Callable[..., None] = _not_ported("remove_guardrail")
