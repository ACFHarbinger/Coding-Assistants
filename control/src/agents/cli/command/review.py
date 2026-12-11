"""``ca review`` (``command/review.rs``). The store side is a seam until it is ported."""

from __future__ import annotations

from src.agents.cli import seams
from src.agents.cli.output import print_pretty


def run(hub, _home, action, io) -> None:
    name, m = action
    if name == "finding":
        finding = {"reviewer": m.get("reviewer"), "task_id": m.get("task"), "severity": m.get("severity"),
                   "origin": m.get("origin"), "note": m.get("note")}
        print_pretty(io.stdout, seams.record_review_finding(hub, finding))
    elif name == "correct":
        # The CLI runs as the local owner; the store enforces that corrections are owner-only.
        print_pretty(io.stdout, seams.record_review_finding_corrected(hub, "human", m.get("finding_id"), "human",
                                                                      m.get("reason")))
