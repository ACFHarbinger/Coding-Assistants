"""``ca review`` (``command/review.rs``) over ``store.scorecard_review``."""

from __future__ import annotations

from src.agents.cli.output import print_pretty
from src.agents.store import scorecard_review


def run(hub, _home, action, io) -> None:
    name, m = action
    if name == "finding":
        finding = {"reviewer": m.get("reviewer"), "task_id": m.get("task"), "severity": m.get("severity"),
                   "origin": m.get("origin"), "note": m.get("note")}
        print_pretty(io.stdout, scorecard_review.record_review_finding(hub, finding))
    elif name == "correct":
        # The CLI runs as the local owner; the store enforces that corrections are owner-only.
        print_pretty(io.stdout, scorecard_review.record_review_finding_corrected(
            hub, "human", m.get("finding_id"), "human", m.get("reason")))
