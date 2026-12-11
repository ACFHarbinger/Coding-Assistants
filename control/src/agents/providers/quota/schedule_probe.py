"""Classify a provider quota for the schedule poller (``commands/quota/schedule_probe.rs``).

A measured percent window is the only hard stop. ``unavailable``, empty windows, balance-only
and local-usage-only rows are unknowns and never pause a task.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QuotaProbeState:
    """``kind`` is ``available``, ``exhausted`` (label, remaining) or ``unavailable`` (reason)."""

    kind: str
    window_label: str | None = None
    remaining_percent: int | None = None
    reason: str | None = None


AVAILABLE = QuotaProbeState("available")


def classify_quota(quota: dict) -> QuotaProbeState:
    if quota["status"] != "ok":
        reason = quota.get("detail")
        return QuotaProbeState("unavailable", reason=reason if reason is not None
                               else f"quota status is {quota['status']}")
    if not quota["windows"]:
        reason = quota.get("detail")
        return QuotaProbeState("unavailable", reason=reason if reason is not None
                               else "no session/weekly percent window to enforce")
    for window in quota["windows"]:
        if window["remaining_percent"] <= 0:
            return QuotaProbeState("exhausted", window["label"], window["remaining_percent"])
    return AVAILABLE


def target_quota_state(states: list[QuotaProbeState]) -> QuotaProbeState:
    """Exhausted wins; any available proceeds; else the first unknown reason."""
    for state in states:
        if state.kind == "exhausted":
            return state
    if any(state.kind == "available" for state in states):
        return AVAILABLE
    reason = next((state.reason for state in states if state.kind == "unavailable"), None)
    return QuotaProbeState("unavailable", reason=reason if reason is not None else "no live quota measurement")
