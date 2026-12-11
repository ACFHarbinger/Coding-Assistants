"""The schedule tick: dispatch, response, re-prompt (``schedule/tick.rs``, ``dispatch.rs``).

A dispatch claims the next attempt and writes an outbox row in one transaction, then sends.
Each recipient is claimed with ``INSERT OR IGNORE`` in the same transaction as its message,
so two drainers never send twice and a partial team fan-out resumes where it stopped.
"Responded" means a ``messages`` row from every target, with ``task_id`` = the schedule id,
created after the attempt fired. ``max_attempts`` caps new dispatches; ``deadline`` is a hard
stop. ``tick_in_app`` is the Tauri command's path: live-quota pauses, then the tick.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Callable
from decimal import Decimal

from src.agents.store import sync_lock
from src.agents.store.agents import upsert_agent
from src.agents.store.clock import Rfc3339Error, now_rfc3339, parse_rfc3339
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_fixture_text
from src.agents.store.schedule import (
    TERMINAL,
    add_seconds,
    due_scheduled_tasks,
    get_scheduled_task,
    instant_le,
    normalize_rfc3339,
    parse_utc,
    schedule_target_agent_ids,
    seconds_between,
    transition_live_schedule,
    try_audit,
)
from src.agents.store.schedule_gate import evaluate_gate_criteria
from src.agents.store.schedule_guardrails import schedule_output_trip, screen_content, trip_message
from src.agents.store.schedule_handoff import audit_schedule_handoff, schedule_handoff_body

_MESSAGE_KEYS = ("id", "from_agent", "to_agent", "workspace_path", "task_id", "kind", "status", "subject", "body",
                 "created_at", "acked_at")


def _outcome(task_id: str, action: str, detail: str) -> dict:
    return {"id": task_id, "action": action, "detail": detail}


class _Tx:
    """``BEGIN IMMEDIATE`` ... ``COMMIT``; rolled back if the block raises."""

    def __init__(self, hub: Hub) -> None:
        self.conn = hub.conn

    def __enter__(self) -> sqlite3.Connection:
        self.conn.execute("BEGIN IMMEDIATE")
        return self.conn

    def __exit__(self, exc_type, exc, tb) -> None:
        self.conn.execute("ROLLBACK" if exc_type else "COMMIT")


# ---------------------------------------------------------------------------- borrowed queries


def _rust_f64(value: float) -> str:
    """``f64`` Display: no exponent, no trailing ``.0``."""
    if value != value:
        return "NaN"
    if value in (float("inf"), float("-inf")):
        return "inf" if value > 0 else "-inf"
    text = format(Decimal(repr(float(value))), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _borrowed_get_message(hub: Hub, message_id: str) -> dict | None:
    """``get_message`` (messaging store)."""
    row = hub.conn.execute(f"SELECT {', '.join(_MESSAGE_KEYS)} FROM messages WHERE id = ?", (message_id,)).fetchone()
    return None if row is None else dict(zip(_MESSAGE_KEYS, row))


def _borrowed_get_wake_policy(hub: Hub) -> dict:
    """``get_wake_policy`` (policy store): ``meta.wake_policy`` or the default."""
    row = hub.conn.execute("SELECT value FROM meta WHERE key = 'wake_policy'").fetchone()
    if row is None:
        return {"default_requires_human_gate": True, "allow_auto_wake": True}
    try:
        policy = json.loads(row[0])
        if not isinstance(policy, dict):
            raise ValueError("expected an object")
        for key in ("default_requires_human_gate", "allow_auto_wake"):
            if not isinstance(policy.get(key), bool):
                raise ValueError(f"missing or bad field `{key}`")
    except (TypeError, ValueError) as error:
        raise invalid(f"wake_policy JSON corrupt: {error}") from None
    return policy


def _borrowed_request_wake(hub: Hub, target: str, reason: str | None, message_id: str | None,
                           requires_human_gate: bool) -> dict:
    """``request_wake`` (messaging store): one pending wake row plus its side-channel file."""
    sync_lock.ensure_mutable(hub.data_dir)
    upsert_agent(hub, target, target)
    budget = hub.conn.execute(
        "SELECT limit_units, spent_units, paused FROM agent_budgets WHERE agent_id = ?", (target,)).fetchone()
    if budget is not None and budget[2] != 0:
        raise invalid(f"{target} is budget-paused ({_rust_f64(budget[1])}/{_rust_f64(budget[0])} units spent); "
                      "resume_agent() required before new wakes are allowed")
    policy = _borrowed_get_wake_policy(hub)
    if policy["default_requires_human_gate"]:
        requires_human_gate = True
    if not requires_human_gate and not policy["allow_auto_wake"]:
        raise invalid("wake policy forbids auto-wake without human gate")
    keys = ("id", "target_agent", "message_id", "reason", "status", "requires_human_gate", "created_at")
    row = hub.conn.execute(
        f"SELECT {', '.join(keys)} FROM wake_requests WHERE target_agent = ? AND status = 'pending' "
        "AND message_id IS ? AND reason IS ? ORDER BY created_at DESC LIMIT 1",
        (target, message_id, reason),
    ).fetchone()
    if row is not None:
        wake = dict(zip(keys, row))
        wake["requires_human_gate"] = wake["requires_human_gate"] != 0
        return wake
    wake = {"id": str(uuid.uuid4()), "target_agent": target, "message_id": message_id, "reason": reason,
            "status": "pending", "requires_human_gate": requires_human_gate, "created_at": now_rfc3339()}
    hub.conn.execute(
        "INSERT INTO wake_requests(id, target_agent, message_id, reason, status, requires_human_gate, created_at) "
        "VALUES (?, ?, ?, ?, 'pending', ?, ?)",
        (wake["id"], target, message_id, reason, 1 if requires_human_gate else 0, wake["created_at"]),
    )
    try:
        with open(hub.data_dir / "wake" / f"{wake['id']}.json", "w", encoding="utf-8") as handle:
            handle.write(to_fixture_text(wake)[:-1])  # serde_json::to_string_pretty
    except OSError as error:
        raise StoreError("io", f"{error.strerror} (os error {error.errno})") from None
    return wake


# ---------------------------------------------------------------------------- dispatch.rs


def schedule_attempt_subject(name: str, attempt: int) -> str:
    return f"[schedule] {name}#{attempt}"


def claim_schedule_dispatch(hub: Hub, task: dict, now: str, body: str) -> int | None:
    """Claim the next attempt if this snapshot still owns it; None if a tick or cancel won."""
    sync_lock.ensure_mutable(hub.data_dir)
    with _Tx(hub) as conn:
        updated = conn.execute(
            "UPDATE scheduled_tasks SET attempts = attempts + 1, last_fired_at = ?1, next_fire_at = ?1, "
            "status = CASE WHEN status = 'scheduled' THEN 'active' ELSE status END, updated_at = ?1 "
            "WHERE id = ?2 AND status IN ('scheduled', 'active') AND attempts = ?3 AND attempts < max_attempts",
            (now, task["id"], task["attempts"]),
        ).rowcount
        if updated == 0:
            return None
        attempt = task["attempts"] + 1
        conn.execute(
            "INSERT INTO scheduled_dispatch_outbox(id, schedule_id, attempt, body, created_at, delivered_at) "
            "VALUES (?, ?, ?, ?, ?, NULL)",
            (str(uuid.uuid4()), task["id"], attempt, body, now),
        )
    return attempt


def _outbox_rows(hub: Hub, where: str, params: tuple) -> list[dict]:
    keys = ("id", "schedule_id", "attempt", "body", "delivered_at")
    rows = hub.conn.execute(
        f"SELECT id, schedule_id, attempt, body, delivered_at FROM scheduled_dispatch_outbox WHERE {where}", params
    ).fetchall()
    return [dict(zip(keys, row)) for row in rows]


def deliver_pending_schedule_outbox(hub: Hub, now: str) -> list[dict]:
    outcomes = []
    for row in _outbox_rows(hub, "delivered_at IS NULL ORDER BY created_at ASC", ()):
        outcome = _deliver_outbox_row(hub, row, now, True)
        if outcome is not None:
            outcomes.append(outcome)
    return outcomes


def deliver_claimed_attempt(hub: Hub, task: dict, attempt: int, now: str) -> None:
    rows = _outbox_rows(hub, "schedule_id = ? AND attempt = ?", (task["id"], attempt))
    if rows:
        _deliver_outbox_row(hub, rows[0], now, False)


def _mark_delivered(hub: Hub, outbox_id: str, now: str) -> None:
    hub.conn.execute(
        "UPDATE scheduled_dispatch_outbox SET delivered_at = ? WHERE id = ? AND delivered_at IS NULL", (now, outbox_id))


def _deliver_outbox_row(hub: Hub, row: dict, now: str, complete_one_shot: bool) -> dict | None:
    if row["delivered_at"] is not None:
        return None
    task = get_scheduled_task(hub, row["schedule_id"])
    if task is None:
        _mark_delivered(hub, row["id"], now)
        return None
    stopped = apply_schedule_stops(hub, task, now)
    if stopped is not None:
        _mark_delivered(hub, row["id"], now)
        return stopped
    sent = _deliver_live_outbox(hub, task, row, now)
    _mark_delivered(hub, row["id"], now)
    if complete_one_shot:
        completed = complete_recovered_one_shot(hub, task["id"])
        if completed is not None:
            return completed
    return _outcome(task["id"], "dispatched", f"outbox attempt {row['attempt']}") if sent else None


def _deliver_live_outbox(hub: Hub, task: dict, row: dict, now: str) -> bool:
    subject = schedule_attempt_subject(task["name"], row["attempt"])
    newly = []
    for agent_id in schedule_target_agent_ids(hub, task["target"]):
        claimed = _claim_and_insert_recipient(hub, task, row, agent_id, subject, now)
        if claimed is None:
            continue
        message, inserted = claimed
        _replay_schedule_wake(hub, message, task["id"])
        if inserted:
            try:
                audit_schedule_handoff(hub, task, agent_id)
            except Exception:  # noqa: BLE001 - `let _ =`
                pass
            newly.append(message)
    if newly:
        try_audit(hub, task["workspace"], "schedule.fired",
                  {"schedule_id": task["id"], "recipients": [m["to_agent"] for m in newly]})
    return bool(newly)


def _replay_schedule_wake(hub: Hub, message: dict, task_id: str) -> None:
    """A human-gated wake for a committed message, unless one already exists."""
    with _Tx(hub) as conn:
        live = conn.execute(
            "UPDATE scheduled_tasks SET updated_at = updated_at WHERE id = ? AND status IN ('scheduled', 'active')",
            (task_id,),
        ).rowcount
        if live == 0:
            return
        if conn.execute("SELECT EXISTS(SELECT 1 FROM wake_requests WHERE message_id = ?)", (message["id"],)).fetchone()[0]:
            return
        _borrowed_request_wake(hub, message["to_agent"], f"schedule {task_id}", message["id"], True)


def _claim_and_insert_recipient(hub: Hub, task: dict, row: dict, agent_id: str, subject: str,
                                now: str) -> tuple[dict, bool] | None:
    sync_lock.ensure_mutable(hub.data_dir)
    upsert_agent(hub, "system", "system")
    upsert_agent(hub, agent_id, agent_id)
    message_id = str(uuid.uuid4())
    existing: str | None = None
    with _Tx(hub) as conn:
        live = conn.execute(
            "UPDATE scheduled_tasks SET updated_at = updated_at WHERE id = ? AND status IN ('scheduled', 'active')",
            (task["id"],),
        ).rowcount
        if live == 0:
            return None
        claimed = conn.execute(
            "INSERT OR IGNORE INTO scheduled_dispatch_recipients(schedule_id, attempt, to_agent, claimed_at, message_id) "
            "VALUES (?, ?, ?, ?, ?)",
            (task["id"], row["attempt"], agent_id, now, message_id),
        ).rowcount
        if claimed == 0:
            found = conn.execute(
                "SELECT message_id FROM scheduled_dispatch_recipients WHERE schedule_id = ? AND attempt = ? "
                "AND to_agent = ?",
                (task["id"], row["attempt"], agent_id),
            ).fetchone()
            existing = None if found is None else found[0]
            message_id = ""
        else:
            conn.execute(
                "INSERT INTO messages(id, from_agent, to_agent, workspace_path, task_id, kind, status, subject, body, "
                "created_at, acked_at, context_body) VALUES (?, 'system', ?, ?, ?, 'handoff', 'pending', ?, ?, ?, NULL, ?)",
                (message_id, agent_id, task["workspace"], task["id"], subject, row["body"], now, task["instruction"]),
            )
    if not message_id:
        if existing is None:
            return None
        message = _borrowed_get_message(hub, existing)
        return None if message is None else (message, False)
    message = _borrowed_get_message(hub, message_id)
    if message is None:
        raise not_found(message_id)
    return message, True


# ---------------------------------------------------------------------------- tick.rs


def _finish(hub: Hub, task: dict, status: str, reason: str) -> dict:
    if not transition_live_schedule(hub, task["id"], status, None, task["attempts"]):
        return _outcome(task["id"], "noop", "lost race to cancel or another tick")
    operation = {"paused": "schedule.paused_budget", "completed": "schedule.completed"}.get(status, "schedule.failed")
    try_audit(hub, task["workspace"], operation, {"schedule_id": task["id"], "reason": reason})
    return _outcome(task["id"], status, reason)


def apply_schedule_stops(hub: Hub, task: dict, now: str) -> dict | None:
    """Paused and terminal rows never send; deadline and allowance finish the row first."""
    if task["status"] == "paused" or task["status"] in TERMINAL:
        return _outcome(task["id"], "noop", f"status is {task['status']}")
    if task["deadline"] is not None and instant_le(task["deadline"], now):
        return _finish(hub, task, "failed", "deadline reached")
    allowance = task["budget"]["credit_allowance"]
    if allowance is not None and task["budget"]["credit_spent"] >= allowance:
        return _finish(hub, task, "paused", "credit allowance exhausted")
    return None


def complete_recovered_one_shot(hub: Hub, schedule_id: str) -> dict | None:
    task = get_scheduled_task(hub, schedule_id)
    if task is None or task["repeat_interval_secs"] is not None or task["status"] != "active" or task["attempts"] == 0:
        return None
    delivered = hub.conn.execute(
        "SELECT EXISTS(SELECT 1 FROM scheduled_dispatch_outbox WHERE schedule_id = ? AND attempt = ? "
        "AND delivered_at IS NOT NULL)",
        (task["id"], task["attempts"]),
    ).fetchone()[0]
    return _finish(hub, task, "completed", "one-shot dispatched") if delivered else None


def _dispatch_prompt(hub: Hub, task: dict, now: str, body: str, detail: str) -> dict:
    body = schedule_handoff_body(hub, task, body)
    verdict = screen_content(hub, "input", task["workspace"], "schedule", task["id"], body)
    if verdict["trips"]:
        return _finish(hub, task, "failed", trip_message("input", verdict["trips"][0]))
    attempt = claim_schedule_dispatch(hub, task, now, body)
    if attempt is None:
        return _outcome(task["id"], "noop", "dispatch claim lost")
    deliver_claimed_attempt(hub, task, attempt, now)
    latest = get_scheduled_task(hub, task["id"])
    if latest is None:
        return _outcome(task["id"], "noop", "schedule disappeared after claim")
    if latest["status"] in TERMINAL or latest["status"] == "paused":
        return _outcome(task["id"], "noop", "stopped before delivery")
    if latest["repeat_interval_secs"] is None:
        return _finish(hub, latest, "completed", "one-shot dispatched")
    return _outcome(task["id"], "dispatched", detail)


def _wait(hub: Hub, task: dict, next_fire_at: str, detail: str) -> dict:
    if not transition_live_schedule(hub, task["id"], "active", next_fire_at, task["attempts"]):
        return _outcome(task["id"], "noop", "lost race to pause or cancel")
    return _outcome(task["id"], "waiting", detail)


def _reprompt_after_interval(hub: Hub, task: dict, now: str, last_fired: str, detail: str) -> dict:
    interval = task["repeat_interval_secs"]
    if interval is not None:
        next_allowed = add_seconds(last_fired, interval)
        if parse_utc("now", now) < parse_utc("next_allowed", next_allowed):
            return _wait(hub, task, next_allowed, f"waiting out repeat interval: {detail}")
    return _dispatch_prompt(hub, task, now, f"{task['instruction']}\n\n---\n{detail}", detail)


def _target_responded(hub: Hub, task: dict, agents: list[str], since: str) -> bool:
    """Quorum: every eligible target has a reply on this schedule after ``since``."""
    if not agents:
        return False
    since_ns = parse_utc("since", since)
    for agent_id in agents:
        rows = hub.conn.execute(
            "SELECT created_at FROM messages WHERE from_agent = ? AND task_id = ?", (agent_id, task["id"])).fetchall()
        replied = False
        for (created,) in rows:
            try:
                replied = replied or parse_rfc3339(created) > since_ns
            except (Rfc3339Error, TypeError):
                pass
        if not replied:
            return False
    return True


def _tick_active(hub: Hub, task: dict, now: str) -> dict:
    last_fired = task["last_fired_at"] or task["created_at"]
    agents = schedule_target_agent_ids(hub, task["target"])
    responded = _target_responded(hub, task, agents, last_fired)
    timed_out = seconds_between(last_fired, now) >= task["response_timeout_secs"]
    if not responded and not timed_out:
        return _wait(hub, task, now, "no response yet")
    exhausted = task["attempts"] >= task["max_attempts"]
    if responded:
        trip = schedule_output_trip(hub, task, agents, last_fired)
        if trip is not None:
            return _finish(hub, task, "failed", trip) if exhausted else _reprompt_after_interval(
                hub, task, now, last_fired, trip)
        gate = evaluate_gate_criteria(hub, task, schedule_target_agent_ids(hub, task["target"]))
        summary = "; ".join(o["detail"] for o in gate["outcomes"])
        if gate["passed"]:
            return _finish(hub, task, "completed", summary)
        if gate["pending"]:
            return _wait(hub, task, now, f"gate awaiting approval: {summary}")
        if exhausted:
            return _finish(hub, task, "failed", "max_attempts reached")
        return _reprompt_after_interval(hub, task, now, last_fired, summary)
    if exhausted:
        return _finish(hub, task, "failed", "max_attempts reached")
    note = f"No response received within {task['response_timeout_secs']}s; re-prompting."
    return _reprompt_after_interval(hub, task, now, last_fired, note)


def _tick_one(hub: Hub, task: dict, now: str) -> dict:
    stopped = apply_schedule_stops(hub, task, now)
    if stopped is not None:
        return stopped
    if task["repeat_interval_secs"] is None and task["status"] == "active":
        completed = complete_recovered_one_shot(hub, task["id"])
        if completed is not None:
            return completed
        return _outcome(task["id"], "waiting", "one-shot delivery pending")
    if task["status"] == "scheduled":
        return _dispatch_prompt(hub, task, now, task["instruction"], "first fire")
    if task["status"] == "active":
        return _tick_active(hub, task, now)
    return _outcome(task["id"], "noop", f"status is {task['status']}")


def tick_scheduled_tasks(hub: Hub, now: str) -> dict:
    """Process every task due at or before ``now`` (RFC 3339). Returns ``TickSummary``."""
    now = normalize_rfc3339("now", now)
    outcomes = deliver_pending_schedule_outbox(hub, now)
    for task in due_scheduled_tasks(hub, now):
        outcomes.append(_tick_one(hub, task, now))
    return {"outcomes": outcomes}


def pause_scheduled_task(hub: Hub, schedule_id: str, reason: str) -> dict:
    """Pause a live schedule (live quota exhausted); a no-op on a paused or terminal row."""
    task = get_scheduled_task(hub, schedule_id)
    if task is None:
        raise not_found(schedule_id)
    if task["status"] in TERMINAL or task["status"] == "paused":
        return _outcome(task["id"], "noop", f"status is {task['status']}")
    return _finish(hub, task, "paused", reason)


# ---------------------------------------------------------------------------- in-app tick


def classify_quota(quota: dict) -> dict:
    """``classify_quota`` (src-tauri quota/schedule_probe.rs) on a ``ProviderQuota`` dict."""
    detail = quota.get("detail")  # Some("") is kept, as Rust's unwrap_or_else does
    if quota.get("status") != "ok":
        return {"state": "unavailable",
                "reason": detail if detail is not None else f"quota status is {quota.get('status')}"}
    windows = quota.get("windows") or []
    if not windows:
        return {"state": "unavailable",
                "reason": detail if detail is not None else "no session/weekly percent window to enforce"}
    for window in windows:
        if window["remaining_percent"] <= 0:
            return {"state": "exhausted", "window_label": window["label"],
                    "remaining_percent": window["remaining_percent"]}
    return {"state": "available"}


def target_quota_state(states: list[dict]) -> dict:
    for state in states:
        if state["state"] == "exhausted":
            return state
    if any(state["state"] == "available" for state in states):
        return {"state": "available"}
    reason = next((s["reason"] for s in states if s["state"] == "unavailable"), "no live quota measurement")
    return {"state": "unavailable", "reason": reason}


QuotaProbe = Callable[[str], dict]


def unported_quota_probe(agent_id: str) -> dict:
    """The live quota probe is lane P9's. Until then every probe is unavailable (no pause)."""
    return {"agent_id": agent_id, "status": "unavailable", "detail": "live quota probe is not ported yet",
            "windows": []}


def tick_in_app(hub: Hub, now: str, probe: QuotaProbe = unported_quota_probe) -> dict:
    """Pause due ``stop_on_quota_exhausted`` tasks whose quota is spent, then tick."""
    outcomes = []
    cache: dict[str, dict] = {}
    for task in due_scheduled_tasks(hub, now):
        if not task["budget"]["stop_on_quota_exhausted"]:
            continue
        states = []
        for agent_id in schedule_target_agent_ids(hub, task["target"]):
            if agent_id not in cache:
                cache[agent_id] = probe(agent_id)
            states.append(classify_quota(cache[agent_id]))
        state = target_quota_state(states)
        if state["state"] == "exhausted":
            reason = f"live quota exhausted ({state['window_label']} remaining {state['remaining_percent']}%)"
            outcomes.append(pause_scheduled_task(hub, task["id"], reason))
    outcomes.extend(tick_scheduled_tasks(hub, now)["outcomes"])
    return {"outcomes": outcomes}

