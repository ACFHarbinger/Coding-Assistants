"""``ca shutdown`` (``command/shutdown.rs``)."""

from __future__ import annotations

from src.agents.cli.output import print_pretty
from src.agents.store import budgets


def run(hub, _home, action, io) -> None:
    _name, m = action
    print_pretty(io.stdout, budgets.record_shutdown(hub, m.get("agent"), m.get("task"), m.get("objective"),
                                                    m.get("reason"), m.get("delegate_to")))
