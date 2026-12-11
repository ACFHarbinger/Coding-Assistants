"""Runtime budget helpers for in-process LLM calls (``agent/budget.rs``, ``platform.md`` P10).

Opens the hub per decision, as Rust does. Errors are the message strings Rust returns.
"""

from __future__ import annotations

import threading
from pathlib import Path

from src.agents.store import StoreError, open_hub, slice_stamp
from src.agents.store.budgets import (
    DEFAULT_PROVIDER_CALL_UNITS,
    gate_provider_call,
    get_budget,
    pause_for_budget,
    record_shutdown,
)
from src.agents.store.jsontext import f64_display

COMPLETED = "Provider call completed and its output was captured."
MISSING = "Remaining workflow roles and further provider calls."


class BudgetStop(Exception):
    """A provider call the budget refused; ``str()`` is Rust's message."""


class BudgetContext:
    def __init__(self, task: str, home: Path | str | None = None) -> None:
        self.task = task
        self.task_id: str | None = None
        self.work_session_id: str | None = None
        self.home = home

    @classmethod
    def open(cls, task: str) -> BudgetContext:
        return cls(task)

    def _stamp(self, agent_id: str) -> dict:
        return slice_stamp.registered(self.task_id, self.work_session_id, agent_id)

    def _store(self):
        try:
            return open_hub(self.home)
        except StoreError as err:
            raise BudgetStop(f"budget gate could not open HubStore: {err}") from err

    def gate(self, agent_id: str) -> dict:
        with self._store() as hub:
            try:
                return gate_provider_call(hub, agent_id, DEFAULT_PROVIDER_CALL_UNITS, self._stamp(agent_id),
                                          self.task, COMPLETED, MISSING, None)
            except StoreError as err:
                raise BudgetStop(str(err)) from err

    def deny_unless_allowed(self, agent_id: str) -> None:
        """Raise ``BudgetStop`` unless the call is unmetered or reserved."""
        gate = self.gate(agent_id)
        if gate["decision"] == "stopped":
            raise BudgetStop(stop_message(agent_id, gate["status"], gate.get("handoff") is not None))

    def _budget(self, agent_id: str) -> dict | None:
        try:
            with open_hub(self.home) as hub:
                return get_budget(hub, agent_id)
        except StoreError:
            return None

    def is_paused(self, agent_id: str) -> bool:
        status = self._budget(agent_id)
        return status is not None and status["paused"]

    def write_exhaustion_handoff(self, agent_id: str, completed: str) -> None:
        try:
            with open_hub(self.home) as hub:
                status = get_budget(hub, agent_id)
                if status is None or not status["paused"]:
                    return
                pause_for_budget(hub, agent_id, None, self.task, completed, MISSING, None)
        except StoreError:
            pass

    def handoff_if_paused(self, agent_id: str, completed: str) -> None:
        """After a successful turn: if that call used the last unit, write the C6 handoff and
        stop the remaining roles."""
        if not self.is_paused(agent_id):
            return
        self.write_exhaustion_handoff(agent_id, completed)
        status = self._budget(agent_id)
        if status is None:
            raise BudgetStop(f"agent {agent_id} is budget-paused")
        raise BudgetStop(stop_message(agent_id, status, True))

    def shutdown(self, agent_id: str, reason: str) -> None:
        try:
            with open_hub(self.home) as hub:
                record_shutdown(hub, agent_id, None, self.task, reason, None)
        except StoreError:
            pass

    def shutdown_if_cancelled(self, agent_id: str, token: threading.Event, error: str) -> None:
        if token.is_set():
            self.shutdown(agent_id, error)


def stop_message(agent_id: str, status: dict, wrote_handoff: bool) -> str:
    spent, limit = f64_display(status["spent_units"]), f64_display(status["limit_units"])
    if wrote_handoff:
        return f"agent {agent_id} reached its budget ({spent}/{limit} units); handoff written"
    return f"agent {agent_id} is budget-paused ({spent}/{limit} units); resume_agent required"
