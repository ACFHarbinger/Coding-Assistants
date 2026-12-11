"""Agent spend budgets and the provider-call gate (``policies/mod.rs``, ``budget_gate.rs``).

Units are caller-defined; the store only compares totals. A budget pauses once spend reaches
its limit, and a paused agent gets no wakes until a human calls ``resume_agent``. The
exhaustion and shutdown flows write a Markdown handoff under ``markdown/handoffs/`` and send a
handoff message, as Rust does.
"""

from __future__ import annotations

import math
from pathlib import Path

from src.agents.store.agents import upsert_agent
from src.agents.store.audit import record_audit_event
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.tasks_borrowed import _borrowed_send_message, rust_f64
from src.agents.store.text import trim

DEFAULT_PROVIDER_CALL_UNITS = 1.0
ATTRIBUTIONS = ("registered", "observed", "external", "inferred")

_SELECT = "SELECT agent_id, limit_units, spent_units, paused, updated_at FROM agent_budgets"


def _status(row: tuple) -> dict:
    return {
        "agent_id": row[0],
        "limit_units": float(row[1]),
        "spent_units": float(row[2]),
        "paused": row[3] != 0,
        "updated_at": row[4],
    }


def get_budget(hub: Hub, agent_id: str) -> dict | None:
    row = hub.conn.execute(f"{_SELECT} WHERE agent_id = ?", (agent_id,)).fetchone()
    return None if row is None else _status(row)


def _must_get(hub: Hub, agent_id: str) -> dict:
    found = get_budget(hub, agent_id)
    if found is None:
        raise not_found(agent_id)
    return found


def set_agent_budget(hub: Hub, agent_id: str, limit_units: float) -> dict:
    """Set or reset a budget: spend goes back to 0 and any pause clears."""
    if limit_units <= 0.0:  # as Rust: NaN is not refused here (JSON cannot carry one)
        raise invalid("limit_units must be > 0")
    upsert_agent(hub, agent_id, agent_id)
    hub.conn.execute(
        "INSERT INTO agent_budgets(agent_id, limit_units, spent_units, paused, updated_at)"
        " VALUES (?, ?, 0, 0, ?) ON CONFLICT(agent_id) DO UPDATE SET"
        " limit_units = excluded.limit_units, spent_units = 0, paused = 0,"
        " updated_at = excluded.updated_at",
        (agent_id, float(limit_units), now_rfc3339()),
    )
    return _must_get(hub, agent_id)


def record_budget_usage(hub: Hub, agent_id: str, amount: float) -> dict:
    """Add spend after the fact; pauses at the limit but writes no handoff."""
    budget = get_budget(hub, agent_id)
    if budget is None:
        raise not_found(f"no budget set for {agent_id}")
    spent = budget["spent_units"] + float(amount)
    paused = budget["paused"] or spent >= budget["limit_units"]
    hub.conn.execute(
        "UPDATE agent_budgets SET spent_units = ?, paused = ?, updated_at = ? WHERE agent_id = ?",
        (spent, 1 if paused else 0, now_rfc3339(), agent_id),
    )
    return _must_get(hub, agent_id)


def _check_amount(amount: float) -> None:
    if not math.isfinite(amount) or amount <= 0.0:
        raise invalid("budget amount must be finite and > 0")


def try_consume_budget(hub: Hub, agent_id: str, amount: float) -> dict:
    """Reserve spend before a call; a reservation past the limit pauses and is refused."""
    amount = float(amount)
    _check_amount(amount)
    budget = get_budget(hub, agent_id)
    if budget is None:
        raise not_found(f"no budget set for {agent_id}")
    if budget["paused"]:
        raise invalid(f"{agent_id} budget is paused")
    next_spent = budget["spent_units"] + amount
    if next_spent > budget["limit_units"]:
        hub.conn.execute(
            "UPDATE agent_budgets SET paused = 1, updated_at = ? WHERE agent_id = ?",
            (now_rfc3339(), agent_id),
        )
        raise invalid(
            f"budget exceeded for {agent_id}: {rust_f64(next_spent)}/{rust_f64(budget['limit_units'])} units"
        )
    hub.conn.execute(
        "UPDATE agent_budgets SET spent_units = ?, paused = ?, updated_at = ? WHERE agent_id = ?",
        (next_spent, 1 if next_spent >= budget["limit_units"] else 0, now_rfc3339(), agent_id),
    )
    return _must_get(hub, agent_id)


def resume_agent(hub: Hub, agent_id: str) -> dict:
    """Clear a budget pause (an owner action)."""
    changed = hub.conn.execute(
        "UPDATE agent_budgets SET paused = 0, updated_at = ? WHERE agent_id = ?", (now_rfc3339(), agent_id)
    ).rowcount
    if changed == 0:
        raise not_found(agent_id)
    return _must_get(hub, agent_id)


def _handoff_path(hub: Hub, now: str, agent_id: str, suffix: str) -> Path:
    handoffs = hub.data_dir / "markdown" / "handoffs"
    try:
        handoffs.mkdir(parents=True, exist_ok=True)
    except OSError as err:
        raise StoreError("io", str(err)) from err
    stamp = now.replace(":", "-").replace(".", "-")
    return handoffs / f"{stamp}-{agent_id.replace('/', '__')}{suffix}.md"


def _write(path: Path, text: str) -> None:
    """``fs::write``; any failure, a NUL in the agent id included, is ``HubError::Io`` (500)."""
    try:
        path.write_text(text, encoding="utf-8")
    except (OSError, ValueError) as err:
        raise StoreError("io", str(err)) from err


def pause_for_budget(
    hub: Hub,
    agent_id: str,
    task_id: str | None,
    objective: str,
    completed: str,
    missing: str,
    delegate_to: str | None,
) -> dict:
    """Pause the agent, write the exhaustion summary and hand the work to ``delegate_to``."""
    if get_budget(hub, agent_id) is None:
        raise not_found(f"no budget set for {agent_id}")
    now = now_rfc3339()
    hub.conn.execute("UPDATE agent_budgets SET paused = 1, updated_at = ? WHERE agent_id = ?", (now, agent_id))
    status = _must_get(hub, agent_id)
    delegate = delegate_to if delegate_to is not None else "human"
    summary = (
        f"# Budget-exhaustion handoff: {agent_id}\n\n"
        f"Generated: {now}\n\n"
        f"- agent: `{agent_id}`\n"
        f"- task: `{task_id if task_id is not None else '-'}`\n"
        f"- spent: {rust_f64(status['spent_units'])} / {rust_f64(status['limit_units'])} units\n\n"
        f"## Objective\n\n{objective}\n\n"
        f"## Completed\n\n{completed}\n\n"
        f"## Missing / next steps\n\n{missing}\n\n"
        f"## Delegated to\n\n`{delegate}`\n"
    )
    path = _handoff_path(hub, now, agent_id, "")
    _write(path, summary)
    message = _borrowed_send_message(
        hub, agent_id, delegate, "handoff", summary, "budget exhausted: handoff", None, task_id
    )
    return {"status": status, "summary_path": str(path), "handoff_message_id": message["id"]}


def record_shutdown(
    hub: Hub,
    agent_id: str,
    task_id: str | None,
    objective: str,
    reason: str,
    delegate_to: str | None,
) -> dict:
    """Pause any budget, write a shutdown summary and hand the work on."""
    hub.conn.execute(
        "UPDATE agent_budgets SET paused = 1, updated_at = ? WHERE agent_id = ?", (now_rfc3339(), agent_id)
    )
    delegate = delegate_to if delegate_to is not None else "human"
    now = now_rfc3339()
    summary = (
        f"# Shutdown handoff: {agent_id}\n\nGenerated: {now}\n\n"
        f"- task: `{task_id if task_id is not None else '-'}`\n- delegated to: `{delegate}`\n"
        f"- reason: {reason}\n\n## Objective\n\n{objective}\n"
    )
    path = _handoff_path(hub, now, agent_id, "-shutdown")
    _write(path, summary)
    message = _borrowed_send_message(
        hub, agent_id, delegate, "handoff", summary, "shutdown: handoff required", None, task_id
    )
    return {"summary_path": str(path), "handoff_message_id": message["id"]}


# ---------------------------------------------------------------------------- slice stamps


def _empty_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    return trim(value) or None


def registered_stamp(task_id: str | None, work_session_id: str | None, agent: str | None) -> dict:
    """``SliceStamp::registered``."""
    return {
        "task_id": _empty_to_none(task_id),
        "work_session_id": _empty_to_none(work_session_id),
        "agent": _empty_to_none(agent),
        "attribution": "registered",
    }


def parse_attribution(raw: str | None) -> str:
    """``Attribution::parse``: anything unknown or blank is ``unknown``."""
    value = trim(raw) if raw is not None else ""
    return value if value in ATTRIBUTIONS else "unknown"


def apply_stamp(stamp: dict, process: dict) -> dict:
    """``SliceStamp::apply``: ``session_id`` is written as an alias of ``work_session_id``."""
    out = dict(process)
    if stamp.get("task_id"):
        out["task_id"] = stamp["task_id"]
    if stamp.get("work_session_id"):
        out["work_session_id"] = stamp["work_session_id"]
        out["session_id"] = stamp["work_session_id"]
    if stamp.get("agent"):
        out["agent"] = stamp["agent"]
    out["attribution"] = stamp["attribution"]
    return out


def record_stamped_audit(hub: Hub, root: Path | str, operation: str, process: dict, stamp: dict) -> dict:
    return record_audit_event(hub, str(root), str(root), operation, to_compact(apply_stamp(stamp, process)))


def _gate_audit(hub: Hub, operation: str, agent_id: str, amount: float, status: dict, stamp: dict) -> None:
    """``record_budget_gate_audit``; best effort, as Rust ignores its result."""
    stamp = dict(stamp)
    if stamp.get("agent") is None:
        stamp["agent"] = agent_id
    process = {
        "kind": "budget_gate",
        "agent": agent_id,
        "amount": amount,
        "spent_units": status["spent_units"],
        "limit_units": status["limit_units"],
        "paused": status["paused"],
    }
    try:
        record_stamped_audit(hub, hub.data_dir, operation, process, stamp)
    except StoreError:
        pass


def gate_provider_call(
    hub: Hub,
    agent_id: str,
    amount: float,
    stamp: dict,
    objective: str,
    completed: str,
    missing: str,
    delegate_to: str | None,
) -> dict:
    """Decide whether a provider call may start (``ProviderCallGate``).

    No budget: ``unmetered``. Already paused: ``stopped`` without a handoff. A reservation
    that fits: ``reserved`` and a ``budget.reserved`` audit row. One that does not: pause,
    write the exhaustion handoff, ``stopped`` with it, and a ``budget.stopped`` row.
    """
    amount = float(amount)
    _check_amount(amount)
    existing = get_budget(hub, agent_id)
    if existing is None:
        return {"decision": "unmetered"}
    if existing["paused"]:
        return {"decision": "stopped", "status": existing}
    try:
        status = try_consume_budget(hub, agent_id, amount)
    except StoreError as err:
        if err.kind != "invalid":
            raise
    else:
        _gate_audit(hub, "budget.reserved", agent_id, amount, status, stamp)
        return {"decision": "reserved", "status": status}
    outcome = pause_for_budget(hub, agent_id, stamp.get("task_id"), objective, completed, missing, delegate_to)
    _gate_audit(hub, "budget.stopped", agent_id, amount, outcome["status"], stamp)
    return {"decision": "stopped", "status": outcome["status"], "handoff": outcome}
