"""Store functions the CLI calls that no lane has ported to Python yet.

Each is a module attribute a later lane (or a test) replaces. Until then the command fails with
``not ported yet: <name>``, status 501, and nothing is written.

| Seam | Rust |
| --- | --- |
| ``append_bus_entry``, ``list_bus_entries`` | ``hub/src/store/bus_entries.rs`` |
| ``record_review_finding``, ``record_review_finding_corrected`` | ``store/scorecard/review.rs`` |
| ``add_guardrail``, ``set_guardrail_enabled``, ``remove_guardrail`` | ``store/guardrails.rs`` |
"""

from __future__ import annotations

from typing import Callable

from src.shared.errors import JobError


def _not_ported(name: str) -> Callable[..., object]:
    def missing(*_args: object, **_kwargs: object) -> object:
        raise JobError(f"not ported yet: {name}", 501)
    missing.__name__ = name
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
