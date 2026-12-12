"""``ca schedule`` (``command/schedule.rs``): a thin wrapper over the schedule store.

Dispatch, gates, budget and wake policy all live in the store; the CLI only validates flags.
Headless ``tick`` enforces the in-hub credit allowance only, never live provider quota (S5c).
"""

from __future__ import annotations

import math
from pathlib import PurePosixPath

from src.agents.cli.errors import CliError
from src.agents.cli.output import print_pretty, println
from src.agents.cli.serde_errors import SerdeError, check_gate_criteria, check_json
from src.agents.store import audit, schedule, schedule_tick
from src.agents.store.clock import Rfc3339Error, now_rfc3339, parse_rfc3339

STATUSES = ("scheduled", "active", "paused", "completed", "cancelled", "failed")

QUOTA_NOTE_CREATE = (
    "note: --stop-on-quota-exhausted needs the in-app poller (S6); headless `ca schedule tick` only enforces "
    "the in-hub credit allowance, never live provider quota (S5c bridges that gap)"
)
QUOTA_NOTE_TICK = (
    "note: live provider-quota windows are NOT checked by headless tick — only the in-hub credit allowance is "
    "enforced here (S5c bridges that gap); quota-based pauses require the in-app poller (S6)"
)


def _rfc3339(flag: str, value: str) -> None:
    try:
        parse_rfc3339(value)
    except Rfc3339Error as err:
        raise CliError(f'{flag} must be an RFC3339 timestamp, got "{value}"', str(err)) from None


def _f64_display(value: float) -> str:
    from src.agents.store.jsontext import f64_display

    return f64_display(value)


def validate_create(m) -> None:
    """``validate_create``: the flag checks, in Rust's order, before the store's own."""
    if not m.get("name").strip():
        raise CliError("--name must not be empty")
    if not m.get("instruction").strip():
        raise CliError("--instruction must not be empty")
    workspace = m.get("workspace")
    if not PurePosixPath(workspace).is_absolute():
        raise CliError(f'--workspace must be an absolute path, got "{workspace}"')
    _rfc3339("--fire-at", m.get("fire_at"))
    if m.get("deadline") is not None:
        _rfc3339("--deadline", m.get("deadline"))
    repeat = m.get("repeat_interval_secs")
    if repeat is not None and repeat <= 0:
        raise CliError(f"--repeat-interval-secs must be positive, got {repeat}")
    timeout = m.get("response_timeout_secs")
    if timeout <= 0:
        raise CliError(f"--response-timeout-secs must be positive, got {timeout}")
    allowance = m.get("credit_allowance")
    if allowance is not None and (not math.isfinite(allowance) or allowance < 0.0):
        raise CliError(f"--credit-allowance must be a non-negative finite number, got {_f64_display(allowance)}")
    if m.get("max_attempts") == 0:
        raise CliError("--max-attempts must be at least 1 — it is a mandatory stop condition")
    if not m.get("created_by").strip():
        raise CliError("--created-by must not be empty")


def parse_target(raw: str) -> dict:
    raw = raw.strip()
    if not raw:
        raise CliError('--target must not be empty (an agent id, or "team")')
    if raw.lower() == "team" and raw.isascii():
        return {"kind": "team"}
    return {"kind": "agent", "agent_id": raw}


def parse_combinator(raw: str) -> str:
    if raw not in ("all", "any"):
        raise CliError(f'--gate-combinator must be "all" or "any", got "{raw}"')
    return raw


def create(hub, m) -> dict:
    try:
        raw_criteria = check_gate_criteria(m.get("gate_criteria"))
    except SerdeError as err:
        raise CliError("--gate-criteria must be a JSON array of GateCriterion objects", str(err)) from None
    criteria = schedule.criteria_from_json(raw_criteria)
    metadata = None
    if m.get("handoff_metadata") is not None:
        try:
            metadata = check_json(m.get("handoff_metadata"))
        except SerdeError as err:
            raise CliError("--handoff-metadata must be a JSON object", str(err)) from None
    validate_create(m)
    target = parse_target(m.get("target"))
    combinator = parse_combinator(m.get("gate_combinator"))
    budget = {"credit_allowance": m.get("credit_allowance"), "credit_spent": 0.0,
              "stop_on_quota_exhausted": bool(m.get("stop_on_quota_exhausted"))}
    return schedule.create_scheduled_task(
        hub, m.get("name"), m.get("instruction"), target, m.get("workspace"), m.get("fire_at"),
        m.get("repeat_interval_secs"), m.get("response_timeout_secs"), criteria, combinator, budget,
        m.get("max_attempts"), m.get("deadline"), m.get("created_by"), metadata, m.get("context_filter"))


def run(hub, _home, action, io) -> None:
    name, m = action
    out = io.stdout
    if name == "list":
        tasks = schedule.list_scheduled_tasks(hub)
        status = m.get("status")
        if status is not None:
            if status not in STATUSES:
                raise CliError(f'unknown --status "{status}" (expected one of: scheduled, active, paused, '
                               "completed, cancelled, failed)")
            tasks = [t for t in tasks if t["status"] == status]
        print_pretty(out, tasks)
    elif name == "create":
        task = create(hub, m)
        if m.get("stop_on_quota_exhausted"):
            println(io.stderr, QUOTA_NOTE_CREATE)
        print_pretty(out, task)
    elif name == "get":
        task = schedule.get_scheduled_task(hub, m.get("id"))
        if task is None:
            raise CliError(f"scheduled task not found: {m.get('id')}")
        print_pretty(out, task)
    elif name == "cancel":
        print_pretty(out, schedule.cancel_scheduled_task(hub, m.get("id")))
    elif name == "tick":
        now = m.get("now")
        if now is not None:
            _rfc3339("--now", now)
        else:
            now = now_rfc3339()
        print_pretty(out, schedule_tick.tick_scheduled_tasks(hub, now))
        if any(t["status"] not in schedule.TERMINAL and t["budget"]["stop_on_quota_exhausted"]
               for t in schedule.list_scheduled_tasks(hub)):
            println(io.stderr, QUOTA_NOTE_TICK)
        pending = sum(1 for e in audit.list_audit_events(hub.conn, True) if e["operation"] == "os_tool.proposed")
        if pending > 0:
            println(io.stderr, f"note: {pending} os_tool proposal(s) pending approval — unmet gate criteria cannot "
                               "pass until resolved; review with `ca tool pending`, approve with `ca tool approve`")
