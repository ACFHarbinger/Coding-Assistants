"""Scheduled Goals: types, JSON columns and CRUD (``crates/hub/src/store/schedule``).

| Rust | Here |
| --- | --- |
| ``types.rs`` | ``target_from_json``, ``criterion_from_json``, ``budget_from_json``, ``task_dict`` |
| ``time.rs`` | ``parse_utc``, ``to_rfc3339``, ``normalize_rfc3339``, ``seconds_between``, ... |
| ``crud.rs`` | ``create_scheduled_task``, ``list_``/``get_``/``cancel_scheduled_task``, ``due_scheduled_tasks`` |
| ``handoff.rs`` | ``schedule_handoff`` (filters) and ``create_scheduled_task`` here (one commit) |

The tick, dispatch and gates are ``schedule_tick`` and ``schedule_gate``. A task is a dict
in ``ScheduledTask``'s serde shape: ``handoff_metadata`` and ``context_filter`` are left out
when unset. JSON columns are written in serde's struct field order so Rust reads them back.
"""

from __future__ import annotations

import json
import math
import uuid

from src.agents.store import audit, sync_lock
from src.agents.store.agents import list_agents
from src.agents.store.clock import Rfc3339Error, now_ns, parse_rfc3339
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import string_text, to_compact
from src.agents.store.text import is_absolute, trim

DEFAULT_RESPONSE_TIMEOUT_SECS = 3600
STATUSES = ("scheduled", "active", "paused", "completed", "cancelled", "failed")
TERMINAL = ("completed", "cancelled", "failed")
COMBINATORS = ("all", "any")
U32_MAX = 2**32 - 1
U64_MAX = 2**64 - 1
I64_MIN, I64_MAX = -(2**63), 2**63 - 1

SELECT_COLUMNS = (
    "id, name, instruction, target_json, workspace, fire_at, repeat_interval_secs, "
    "response_timeout_secs, gate_criteria_json, gate_combinator, budget_json, max_attempts, "
    "deadline, status, created_by, created_at, updated_at, last_fired_at, next_fire_at, "
    "token_baseline_json, attempts, handoff_metadata_json, context_filter"
)
_ROW_FIELDS = tuple(c.strip() for c in SELECT_COLUMNS.split(","))

# ---------------------------------------------------------------------------- time.rs

_NS = 1_000_000_000


def parse_utc(label: str, value: str) -> int:
    """UTC nanoseconds of an RFC 3339 instant; ``Invalid`` with Rust's text otherwise."""
    try:
        return parse_rfc3339(value)
    except Rfc3339Error:
        raise invalid(f"{label} must be an RFC3339 timestamp") from None


def _civil(days: int) -> tuple[int, int, int]:
    """Days since 1970-01-01 -> (year, month, day), proleptic Gregorian, any year."""
    days += 719468
    era = (days if days >= 0 else days - 146096) // 146097
    doe = days - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    day = doy - (153 * mp + 2) // 5 + 1
    month = mp + 3 if mp < 10 else mp - 9
    return yoe + era * 400 + (month <= 2), month, day


def to_rfc3339(ns: int) -> str:
    """``to_rfc3339_opts(SecondsFormat::Millis, true)``: milliseconds (truncated) and ``Z``."""
    seconds, rest = divmod(ns, _NS)
    days, secs = divmod(seconds, 86400)
    year, month, day = _civil(days)
    year_text = f"{year:04d}" if 0 <= year <= 9999 else f"{year:+05d}"
    hh, mm, ss = secs // 3600, secs % 3600 // 60, secs % 60
    return f"{year_text}-{month:02d}-{day:02d}T{hh:02d}:{mm:02d}:{ss:02d}.{rest // 1_000_000:03d}Z"


def now_utc_rfc3339() -> str:
    return to_rfc3339(now_ns())


def normalize_rfc3339(label: str, value: str) -> str:
    return to_rfc3339(parse_utc(label, value))


def seconds_between(earlier: str, later: str) -> int:
    """Whole seconds from ``earlier`` to ``later``, truncated toward zero (chrono)."""
    diff = parse_utc("later", later) - parse_utc("earlier", earlier)
    return diff // _NS if diff >= 0 else -((-diff) // _NS)


def add_seconds(ts: str, secs: int) -> str:
    return to_rfc3339(parse_utc("timestamp", ts) + secs * _NS)


def instant_le(left: str, right: str) -> bool:
    return parse_utc("left", left) <= parse_utc("right", right)


# ---------------------------------------------------------------------------- JSON shapes


def struct_json(value: object) -> str:
    """Compact JSON that keeps dict order: serde's output for a struct (field order)."""
    if isinstance(value, dict):
        return "{" + ",".join(f"{string_text(k)}:{struct_json(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(struct_json(v) for v in value) + "]"
    return to_compact(value)


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _finite_f64(value: object) -> float | None:
    """The ``f64`` serde reads for a JSON number, or ``None`` where serde refuses it.

    serde_json has no NaN or Infinity and refuses a literal past the f64 range
    ("number out of range"); Python's ``json.loads`` accepts all three.
    """
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def _uint(value: object, label: str, top: int = U64_MAX) -> int:
    if not _is_int(value) or not 0 <= value <= top:
        raise invalid(f"{label} must be a whole number from 0 to {top}")
    return value


def _string(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise invalid(f"{label} must be a string")
    return value


def target_from_json(value: object, label: str = "target") -> dict:
    """``ScheduleTarget``: ``{"kind": "agent", "agent_id"}`` or ``{"kind": "team"}``."""
    if not isinstance(value, dict):
        raise invalid(f"{label} must be an object")
    kind = value.get("kind")
    if kind == "agent":
        return {"kind": "agent", "agent_id": _string(value.get("agent_id"), f"{label}.agent_id")}
    if kind == "team":
        return {"kind": "team"}
    raise invalid(f"{label}.kind must be agent or team")


def check_from_json(value: object, label: str) -> object:
    """``GateCheck``: ``"exit_code_zero"`` or ``{"at_most": {"max": n}}``."""
    if value == "exit_code_zero":
        return "exit_code_zero"
    if isinstance(value, dict) and len(value) == 1 and isinstance(value.get("at_most"), dict):
        return {"at_most": {"max": _uint(value["at_most"].get("max"), f"{label}.at_most.max")}}
    raise invalid(f"{label} must be exit_code_zero or {{at_most: {{max}}}}")


def criterion_from_json(value: object, label: str = "gate criterion") -> dict:
    """``GateCriterion`` in serde's field order."""
    if not isinstance(value, dict):
        raise invalid(f"{label} must be an object")
    kind = value.get("kind")
    if kind == "command":
        args = value.get("args")
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            raise invalid(f"{label}.args must be a list of strings")
        return {
            "kind": "command",
            "program": _string(value.get("program"), f"{label}.program"),
            "args": list(args),
            "check": check_from_json(value.get("check"), f"{label}.check"),
        }
    if kind == "max_lines_per_file":
        globs = value.get("globs")
        if not isinstance(globs, list) or not all(isinstance(g, str) for g in globs):
            raise invalid(f"{label}.globs must be a list of strings")
        return {
            "kind": "max_lines_per_file",
            "max_lines": _uint(value.get("max_lines"), f"{label}.max_lines"),
            "globs": list(globs),
        }
    if kind == "min_tokens_written":
        return {"kind": "min_tokens_written", "min_tokens": _uint(value.get("min_tokens"), f"{label}.min_tokens")}
    raise invalid(f"{label}.kind must be command, max_lines_per_file or min_tokens_written")


def criteria_from_json(value: object, label: str = "gate_criteria") -> list[dict]:
    if not isinstance(value, list):
        raise invalid(f"{label} must be a list")
    return [criterion_from_json(item, f"{label}[{i}]") for i, item in enumerate(value)]


def budget_from_json(value: object, label: str = "budget") -> dict:
    """``BudgetPolicy`` with serde defaults; numbers become floats, as serde's ``f64``."""
    if not isinstance(value, dict):
        raise invalid(f"{label} must be an object")
    allowance = value.get("credit_allowance")
    allowance_f64 = None if allowance is None else _finite_f64(allowance)
    if allowance is not None and allowance_f64 is None:
        raise invalid(f"{label}.credit_allowance must be a finite number or null")
    spent = _finite_f64(value.get("credit_spent", 0.0))
    if spent is None:
        raise invalid(f"{label}.credit_spent must be a finite number")
    stop = value.get("stop_on_quota_exhausted", False)
    if not isinstance(stop, bool):
        raise invalid(f"{label}.stop_on_quota_exhausted must be a boolean")
    return {
        "credit_allowance": allowance_f64,
        "credit_spent": spent,
        "stop_on_quota_exhausted": stop,
    }


def baseline_from_json(value: object, label: str = "token_baseline") -> dict[str, int]:
    if not isinstance(value, dict) or not all(_is_int(v) and I64_MIN <= v <= I64_MAX for v in value.values()):
        raise invalid(f"{label} must map agent ids to integers")
    return dict(value)


def is_schedule_eligible_agent(agent_id: str) -> bool:
    """Standing-roster identities that can answer a dispatch: not ``system`` or ``human``."""
    return agent_id not in ("system", "human")


# ---------------------------------------------------------------------------- borrowed queries


def _borrowed_list_team_members(hub: Hub) -> list[dict]:
    """``list_team_members`` (agents store): the standing roster, in id order."""
    return [agent for agent in list_agents(hub) if agent["team_member"]]


def _borrowed_set_team_member(hub: Hub, agent_id: str, enrolled: bool) -> dict:
    """``set_team_member`` (agents store)."""
    changed = hub.conn.execute(
        "UPDATE agents SET team_member = ? WHERE id = ?", (1 if enrolled else 0, agent_id)
    ).rowcount
    if changed == 0:
        raise not_found(agent_id)
    found = next((a for a in list_agents(hub) if a["id"] == agent_id), None)
    if found is None:
        raise not_found(agent_id)
    return found


def _borrowed_list_agent_metrics(hub: Hub) -> list[dict]:
    """``list_agent_metrics`` (workflow store)."""
    rows = hub.conn.execute(
        "SELECT agent_id, lines_written, tokens_used, tokens_cached, provider_calls, output_chars, "
        "updated_at FROM agent_metrics ORDER BY agent_id"
    ).fetchall()
    keys = ("agent_id", "lines_written", "tokens_used", "tokens_cached", "provider_calls", "output_chars", "updated_at")
    return [dict(zip(keys, row)) for row in rows]


# ---------------------------------------------------------------------------- rows


def _decode_json(label: str, raw: object, parse) -> object:
    try:
        return parse(json.loads(raw))
    except (TypeError, ValueError, StoreError) as error:
        detail = error.message if isinstance(error, StoreError) else str(error)
        raise invalid(f"scheduled task {label} is corrupt: {detail}") from None


def decode_schedule(row: dict) -> dict:
    """``decode_schedule``: a row as a ``ScheduledTask`` dict, or ``Invalid`` if corrupt."""
    if row["status"] not in STATUSES:
        raise invalid(f"scheduled task status is corrupt: {row['status']}")
    # Rust decodes in field order: target, gate_criteria, gate_combinator, budget, token_baseline.
    target = _decode_json("target", row["target_json"], target_from_json)
    criteria = _decode_json("gate_criteria", row["gate_criteria_json"], criteria_from_json)
    if row["gate_combinator"] not in COMBINATORS:
        raise invalid(f"scheduled task gate_combinator is corrupt: {row['gate_combinator']}")
    task = {
        "id": row["id"],
        "name": row["name"],
        "instruction": row["instruction"],
        "target": target,
        "workspace": row["workspace"],
        "fire_at": row["fire_at"],
        "repeat_interval_secs": row["repeat_interval_secs"],
        "response_timeout_secs": row["response_timeout_secs"]
        if _is_int(row["response_timeout_secs"])
        else DEFAULT_RESPONSE_TIMEOUT_SECS,
        "gate_criteria": criteria,
        "gate_combinator": row["gate_combinator"],
        "budget": _decode_json("budget", row["budget_json"], budget_from_json),
        "max_attempts": row["max_attempts"] & U32_MAX,  # `as u32`
        "deadline": row["deadline"],
        "status": row["status"],
        "created_by": row["created_by"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "last_fired_at": row["last_fired_at"],
        "next_fire_at": row["next_fire_at"],
        "attempts": row["attempts"] & U32_MAX,
        "token_baseline": _decode_json("token_baseline", row["token_baseline_json"], baseline_from_json),
    }
    if row["handoff_metadata_json"] is not None:
        task["handoff_metadata"] = _decode_json("handoff_metadata", row["handoff_metadata_json"], lambda v: v)
    if row["context_filter"] is not None:
        task["context_filter"] = row["context_filter"]
    return task


def _rows(hub: Hub, sql: str, params: tuple = ()) -> list[dict]:
    return [dict(zip(_ROW_FIELDS, r)) for r in hub.conn.execute(sql, params).fetchall()]


def _quarantine(hub: Hub, row: dict, reason: str) -> None:
    """Fail a corrupt live row and audit it; errors are ignored, as in Rust."""
    try:
        hub.conn.execute(
            "UPDATE scheduled_tasks SET status = 'failed', next_fire_at = NULL, updated_at = ? "
            "WHERE id = ? AND status IN ('scheduled', 'active')",
            (now_utc_rfc3339(), row["id"]),
        )
    except Exception:  # noqa: BLE001 - `let _ =`
        pass
    try_audit(hub, row["workspace"], "schedule.quarantined", {"schedule_id": row["id"], "reason": reason})


def try_audit(hub: Hub, workspace: str, operation: str, payload: dict) -> None:
    """``let _ = self.record_audit_event(ws, ws, op, &json!(..).to_string(), None)``."""
    try:
        audit.record_audit_event(hub, str(workspace), str(workspace), operation, to_compact(payload))
    except Exception:  # noqa: BLE001 - Rust ignores the result
        pass


def get_scheduled_task(hub: Hub, schedule_id: str) -> dict | None:
    rows = _rows(hub, f"SELECT {SELECT_COLUMNS} FROM scheduled_tasks WHERE id = ?", (schedule_id,))
    if not rows:
        return None
    try:
        return decode_schedule(rows[0])
    except StoreError as error:
        _quarantine(hub, rows[0], str(error))
        raise


def _load(hub: Hub, sql: str) -> list[dict]:
    out = []
    for row in _rows(hub, sql):
        try:
            out.append(decode_schedule(row))
        except StoreError as error:
            _quarantine(hub, row, str(error))
    return out


def list_scheduled_tasks(hub: Hub) -> list[dict]:
    return _load(hub, f"SELECT {SELECT_COLUMNS} FROM scheduled_tasks ORDER BY created_at DESC")


def due_scheduled_tasks(hub: Hub, now: str) -> list[dict]:
    """Live tasks whose ``next_fire_at`` is at or before ``now`` (instants, not text)."""
    now = normalize_rfc3339("now", now)
    live = _load(
        hub,
        f"SELECT {SELECT_COLUMNS} FROM scheduled_tasks "
        "WHERE status IN ('scheduled', 'active') AND next_fire_at IS NOT NULL",
    )
    due = []
    for task in live:
        try:
            if instant_le(task["next_fire_at"], now):
                due.append(task)
        except StoreError:
            pass
    due.sort(key=lambda t: t["next_fire_at"])  # stable, like sort_by
    return due


def schedule_target_agent_ids(hub: Hub, target: dict) -> list[str]:
    if target["kind"] == "agent":
        return [target["agent_id"]]
    return [a["id"] for a in _borrowed_list_team_members(hub) if is_schedule_eligible_agent(a["id"])]


def _token_baseline(hub: Hub, target: dict) -> dict[str, int]:
    """Measured ``tokens_used`` per eligible target; missing metrics are left out."""
    metrics = _borrowed_list_agent_metrics(hub)
    baseline: dict[str, int] = {}
    for agent_id in schedule_target_agent_ids(hub, target):
        found = next((m for m in metrics if m["agent_id"] == agent_id), None)
        if found is not None:
            baseline[agent_id] = found["tokens_used"]
    return baseline


def create_scheduled_task(
    hub: Hub,
    name: str,
    instruction: str,
    target: dict,
    workspace: str,
    fire_at: str,
    repeat_interval_secs: int | None,
    response_timeout_secs: int,
    gate_criteria: list[dict],
    gate_combinator: str,
    budget: dict,
    max_attempts: int,
    deadline: str | None,
    created_by: str,
    handoff_metadata: object = None,
    context_filter: str | None = None,
) -> dict:
    """``create_scheduled_task_with_handoff``: validate, insert in one commit, audit."""
    from src.agents.store import schedule_handoff

    schedule_handoff.validate_schedule_handoff_options(handoff_metadata, context_filter)
    meta_json = None if handoff_metadata is None else to_compact(handoff_metadata)
    context_filter = None if context_filter is None else (trim(context_filter) or None)

    sync_lock.ensure_mutable(hub.data_dir)
    if not trim(name):
        raise invalid("schedule name must not be empty")
    if not trim(instruction):
        raise invalid("schedule instruction must not be empty")
    if not is_absolute(workspace):
        raise invalid("schedule workspace must be an absolute path")
    if target["kind"] == "agent" and not trim(target["agent_id"]):
        raise invalid("scheduled agent target must not be empty")
    fire_at = normalize_rfc3339("fire_at", fire_at)
    if deadline is not None:
        deadline = normalize_rfc3339("deadline", deadline)
    if max_attempts == 0:
        raise invalid(
            "max_attempts must be at least 1 — it is a mandatory stop condition, "
            "not an optional one (see roadmaps/schedule.md)"
        )
    if response_timeout_secs <= 0:
        raise invalid("response_timeout_secs must be positive")
    if repeat_interval_secs is not None and repeat_interval_secs <= 0:
        raise invalid("repeat_interval_secs must be positive when set")
    for criterion in gate_criteria:
        if criterion["kind"] == "command" and not trim(criterion["program"]):
            raise invalid("gate command program must not be empty")

    baseline = _token_baseline(hub, target)
    schedule_id = str(uuid.uuid4())
    now = now_utc_rfc3339()
    hub.conn.execute(
        "INSERT INTO scheduled_tasks(id, name, instruction, target_json, workspace, fire_at, "
        "repeat_interval_secs, response_timeout_secs, gate_criteria_json, gate_combinator, budget_json, "
        "max_attempts, deadline, status, created_by, created_at, updated_at, last_fired_at, next_fire_at, "
        "token_baseline_json, attempts, handoff_metadata_json, context_filter) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', ?, ?, ?, NULL, ?, ?, 0, ?, ?)",
        (
            schedule_id, name, instruction, struct_json(target), workspace, fire_at,
            repeat_interval_secs, response_timeout_secs, struct_json(gate_criteria), gate_combinator,
            struct_json(budget), max_attempts, deadline, created_by, now, now, fire_at,
            to_compact(dict(sorted(baseline.items()))), meta_json, context_filter,
        ),
    )
    task = get_scheduled_task(hub, schedule_id)
    if task is None:
        raise not_found(schedule_id)
    try_audit(hub, workspace, "schedule.created",
              {"schedule_id": schedule_id, "name": name, "max_attempts": max_attempts})
    return task


def cancel_scheduled_task(hub: Hub, schedule_id: str) -> dict:
    """Cancel a live or paused task; a terminal task comes back unchanged."""
    sync_lock.ensure_mutable(hub.data_dir)
    task = get_scheduled_task(hub, schedule_id)
    if task is None:
        raise not_found(schedule_id)
    if task["status"] in TERMINAL:
        return task
    changed = hub.conn.execute(
        "UPDATE scheduled_tasks SET status = 'cancelled', next_fire_at = NULL, updated_at = ? "
        "WHERE id = ? AND status IN ('scheduled', 'active', 'paused')",
        (now_utc_rfc3339(), schedule_id),
    ).rowcount
    if changed:
        try_audit(hub, task["workspace"], "schedule.cancelled", {"schedule_id": schedule_id})
    found = get_scheduled_task(hub, schedule_id)
    if found is None:
        raise not_found(schedule_id)
    return found


def transition_live_schedule(
    hub: Hub, schedule_id: str, status: str, next_fire_at: str | None, expected_attempts: int | None
) -> bool:
    """Compare-and-set on a live row; never matches ``paused``, so a pause cannot be undone."""
    sync_lock.ensure_mutable(hub.data_dir)
    sql = (
        "UPDATE scheduled_tasks SET status = ?, next_fire_at = ?, updated_at = ? "
        "WHERE id = ? AND status IN ('scheduled', 'active')"
    )
    params: tuple = (status, next_fire_at, now_utc_rfc3339(), schedule_id)
    if expected_attempts is not None:
        sql += " AND attempts = ?"
        params += (expected_attempts,)
    return hub.conn.execute(sql, params).rowcount > 0


# ---------------------------------------------------------------------------- request bodies


def create_args_from_json(args: object) -> dict:
    """``ScheduleCreateArgs`` with its serde defaults, as keyword arguments for create."""
    if not isinstance(args, dict):
        raise invalid("args must be an object")

    def opt(key: str, default: object) -> object:
        """``#[serde(default)]`` on a non-``Option`` field: absent takes the default, null is refused."""
        if key not in args:
            return default
        if args[key] is None:
            raise invalid(f"args.{key}: invalid type: null")
        return args[key]

    def i64(key: str, value: object) -> int:
        if not _is_int(value) or not I64_MIN <= value <= I64_MAX:
            raise invalid(f"args.{key} must be an integer")
        return value

    repeat = args.get("repeat_interval_secs")
    deadline = args.get("deadline")
    context_filter = args.get("context_filter")
    if deadline is not None and not isinstance(deadline, str):
        raise invalid("args.deadline must be a string or null")
    if context_filter is not None and not isinstance(context_filter, str):
        raise invalid("args.context_filter must be a string or null")
    if "max_attempts" not in args:
        raise invalid("args.max_attempts is required")
    return {
        "name": _string(args.get("name"), "args.name"),
        "instruction": _string(args.get("instruction"), "args.instruction"),
        "target": target_from_json(args.get("target"), "args.target"),
        "workspace": _string(args.get("workspace"), "args.workspace"),
        "fire_at": _string(args.get("fire_at"), "args.fire_at"),
        "repeat_interval_secs": None if repeat is None else i64("repeat_interval_secs", repeat),
        "response_timeout_secs": i64("response_timeout_secs", opt("response_timeout_secs", DEFAULT_RESPONSE_TIMEOUT_SECS)),
        "gate_criteria": criteria_from_json(opt("gate_criteria", []), "args.gate_criteria"),
        "gate_combinator": _combinator(opt("gate_combinator", "all")),
        "budget": budget_from_json(opt("budget", {}), "args.budget"),
        "max_attempts": _uint(args.get("max_attempts"), "args.max_attempts", U32_MAX),
        "deadline": deadline,
        "handoff_metadata": args.get("handoff_metadata"),
        "context_filter": context_filter,
    }


def _combinator(value: object) -> str:
    if value not in COMBINATORS:
        raise invalid("args.gate_combinator must be all or any")
    return value  # type: ignore[return-value]
