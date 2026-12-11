"""Workflow tasks (``store/tasks/``): create, advance, parallel stages, retry, cancel.

A task is a list of steps grouped into stages (``tasks_steps.workflow_stages``). Advancing
dispatches the next stage: each step becomes a ``handoff`` message to its agent plus a wake.
A parallel stage first stamps a ``system`` watermark message, then wakes up to
``max_parallel`` members and queues the rest. ``tasks_subflow`` runs steps that name a child
task (``sub_task_id``); ``guardrails`` screens what is sent and accepted back;
``tasks_handoff`` applies ``context_filter`` and audits ``handoff_metadata``; ``tasks_branch``
routes a stage with a ``branch``.

Not ported (refused with 501 rather than skipped): remote ``peer`` steps (TCP delegation and the
pairing secret; ``crates/hub/src/peer.rs``). Branch criteria need Schedule's gate evaluator, which a
serving control installs (``src.agents.seam_wiring``).
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field

from src.agents.store import sync_lock
from src.agents.store.agents import upsert_agent
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.messages import send_message
from src.agents.store.oversight import sweep_oversight_exceptions
from src.agents.store import guardrails, tasks_branch
from src.agents.store.tasks_handoff import (
    PreparedHandoff,
    prepare_handoff,
    record_handoff_audit,
    validate_step_handoff,
)
from src.agents.store.tasks_steps import (
    INTERRUPTED,
    IN_PROGRESS,
    U32_MAX,
    after_local_dispatch,
    handoff_label,
    is_terminal,
    parse_status,
    step_dispatch_body,
    steps_from_json,
    steps_json,
    sub_task_ref,
    try_status,
    workflow_stages,
)
from src.agents.store.text import trim
from src.agents.store.wakes import request_wake
from src.shared.errors import JobError

NOT_PORTED = 501
_COLUMNS = (
    "id, title, workspace_path, status, step_index, steps_json, created_at, updated_at, last_message_id,"
    " attempts_json, open_agents_json, pending_agents_json, max_parallel, require_human_approval,"
    " output_watermark_id"
)


PEER_HINT = (
    "there is no CA route or command for it yet (Rust: crates/hub/src/peer.rs); clear the step's"
    " `peer` to run it on a local agent"
)


def not_ported(what: str) -> JobError:
    return JobError(f"{what} is not ported to CA control yet: {PEER_HINT}", NOT_PORTED)


# ---------------------------------------------------------------------------- records


def _json_or(text: object, default: object, check) -> object:
    try:
        value = json.loads(text) if isinstance(text, str) else None
    except ValueError:
        return default
    return value if check(value) else default


def _is_attempts(value: object) -> bool:
    return isinstance(value, dict) and all(
        isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= U32_MAX for v in value.values()
    )


def _is_names(value: object) -> bool:
    return isinstance(value, list) and all(isinstance(v, str) for v in value)


def _record(row: tuple) -> dict:
    """``map_task_row``: unreadable JSON columns fall back to their defaults."""
    max_parallel = row[12] if isinstance(row[12], int) else 4
    approval = row[13] if isinstance(row[13], int) else 1
    return {
        "id": row[0],
        "title": row[1],
        "workspace_path": row[2],
        "status": row[3],
        "step_index": row[4],
        "steps": steps_from_json(row[5]),
        "created_at": row[6],
        "updated_at": row[7],
        "last_message_id": row[8],
        "output_watermark_id": row[14],
        "attempts": _json_or(row[9], {}, _is_attempts),
        "open_agents": _json_or(row[10], [], _is_names),
        "pending_agents": _json_or(row[11], [], _is_names),
        "max_parallel": max(max_parallel, 1),
        "require_human_approval": approval > 0,
    }


def get_task(hub: Hub, task_id: str) -> dict | None:
    row = hub.conn.execute(f"SELECT {_COLUMNS} FROM tasks WHERE id = ?", (task_id,)).fetchone()
    return None if row is None else _record(row)


def must_get_task(hub: Hub, task_id: str) -> dict:
    task = get_task(hub, task_id)
    if task is None:
        raise not_found(task_id)
    return task


def list_tasks(hub: Hub, status: str | None = None) -> list[dict]:
    """The 100 most recently updated tasks, optionally of one status."""
    if status is None:
        rows = hub.conn.execute(f"SELECT {_COLUMNS} FROM tasks WHERE 1=1 ORDER BY updated_at DESC LIMIT 100")
    else:
        rows = hub.conn.execute(
            f"SELECT {_COLUMNS} FROM tasks WHERE 1=1 AND status = ? ORDER BY updated_at DESC LIMIT 100",
            (parse_status(status),),
        )
    return [_record(r) for r in rows.fetchall()]


def _refuse_unported_step(step: dict, index: int) -> None:
    if trim(step.get("peer") or ""):
        raise not_ported(f"step {index}: remote peer dispatch")


def create_task(
    hub: Hub,
    title: str,
    workspace_path: str | None,
    steps: list[dict],
    max_parallel: int = 4,
    require_human_approval: bool = True,
) -> dict:
    """``create_task_with_parallel``: a pending task; every step agent joins the roster."""
    sync_lock.ensure_mutable(hub.data_dir)
    if not trim(title):
        raise invalid("task title must not be empty")
    if not steps:
        raise invalid("task needs at least one workflow step")
    max_parallel = max(max_parallel, 1)
    for i, step in enumerate(steps):
        if not trim(step["agent"]):
            raise invalid(f"step {i}: agent required")
        if not trim(step["instruction"]):
            raise invalid(f"step {i}: instruction required")
        validate_step_handoff(step, i)
        upsert_agent(hub, step["agent"], step["agent"])
    tasks_branch.validate_branches(steps, workflow_stages(steps), workspace_path)
    # After every refusal Rust makes (its roster upserts stay, as in Rust).
    for i, step in enumerate(steps):
        _refuse_unported_step(step, i)
    task_id = str(uuid.uuid4())
    now = now_rfc3339()
    hub.conn.execute(
        "INSERT INTO tasks(id, title, workspace_path, status, step_index, steps_json, created_at, updated_at,"
        " last_message_id, output_watermark_id, attempts_json, open_agents_json, pending_agents_json,"
        " max_parallel, require_human_approval)"
        " VALUES (?, ?, ?, 'pending', 0, ?, ?, ?, NULL, NULL, '{}', '[]', '[]', ?, ?)",
        (task_id, title, workspace_path, steps_json(steps), now, now, max_parallel, 1 if require_human_approval else 0),
    )
    return must_get_task(hub, task_id)


# ---------------------------------------------------------------------------- runtime state


def persist_task_runtime(
    hub: Hub,
    task_id: str,
    status: str,
    stage_index: int,
    last_message_id: str | None,
    output_watermark_id: str | None,
    attempts: dict,
    open_agents: list[str],
    pending_agents: list[str],
) -> None:
    """Store a task's runtime fields; a terminal status releases parents waiting on it."""
    from src.agents.store import tasks_subflow as sub

    now = now_rfc3339()
    if last_message_id == sub.SUB_DISPATCH_TOKEN:
        last_message_id = None
    if output_watermark_id == sub.SUB_DISPATCH_TOKEN:
        output_watermark_id = None
    open_agents, pending_agents = sub.adjusted_sub_wait_sets(hub, task_id, status, stage_index, open_agents, pending_agents)
    hub.conn.execute(
        "UPDATE tasks SET status = ?, step_index = ?, updated_at = ?, last_message_id = ?,"
        " output_watermark_id = ?, attempts_json = ?, open_agents_json = ?, pending_agents_json = ? WHERE id = ?",
        (
            status,
            stage_index,
            now,
            last_message_id,
            output_watermark_id,
            to_compact(attempts),
            to_compact(open_agents),
            to_compact(pending_agents),
            task_id,
        ),
    )
    if is_terminal(status):
        sub.reconcile_after_terminal(hub, task_id)


# ---------------------------------------------------------------------------- wake correlation


def _attempt_handoff_ids(hub: Hub, task_id: str, stage_index: int, stage_count: int, attempt: int) -> list[str]:
    like = f"[{stage_index + 1}/{max(stage_count, 1)}/a{attempt}/%"
    rows = hub.conn.execute(
        "SELECT id FROM messages WHERE task_id = ? AND kind = 'handoff' AND subject LIKE ?", (task_id, like)
    )
    return [r[0] for r in rows.fetchall()]


def _latest_wake_for_message(hub: Hub, message_id: str) -> tuple[str, int] | None:
    row = hub.conn.execute(
        "SELECT status, requires_human_gate FROM wake_requests WHERE message_id = ? ORDER BY created_at DESC LIMIT 1",
        (message_id,),
    ).fetchone()
    return None if row is None else (row[0], row[1])


def aggregate_wait_status(hub: Hub, task: dict, stage_index: int, attempt: int) -> str:
    """The waiting state of one attempt, from its handoffs' gated wakes only."""
    stage_count = len(workflow_stages(task["steps"]))
    any_cancelled = False
    any_pending_gate = False
    for message_id in _attempt_handoff_ids(hub, task["id"], stage_index, stage_count, attempt):
        found = _latest_wake_for_message(hub, message_id)
        if found is None or found[1] == 0:
            continue
        if found[0] == "cancelled":
            any_cancelled = True
        elif found[0] == "pending":
            any_pending_gate = True
    if any_pending_gate:
        return after_local_dispatch(task["require_human_approval"], True)
    return "failed" if any_cancelled else "running"


def apply_wake_resolution_to_task(hub: Hub, message_id: str | None, wake_status: str) -> None:
    """Recompute a waiting task when a wake on one of its current handoffs resolves.

    For the wakes lane (``set_wake_status_via`` calls it after a pending wake resolves).
    """
    message_id = trim(message_id) if message_id is not None else ""
    if not message_id or wake_status == "pending":
        return
    row = hub.conn.execute("SELECT task_id FROM messages WHERE id = ?", (message_id,)).fetchone()
    if row is None or not row[0]:
        return
    task = get_task(hub, row[0])
    if task is None or try_status(task["status"]) not in INTERRUPTED:
        return
    stages = workflow_stages(task["steps"])
    if not 0 <= task["step_index"] < len(stages):
        return
    attempt = task["attempts"].get(str(task["step_index"]), 1)
    if message_id not in _attempt_handoff_ids(hub, task["id"], task["step_index"], len(stages), attempt):
        return
    following = aggregate_wait_status(hub, task, task["step_index"], attempt)
    now = now_rfc3339()
    if following == "failed":
        changed = hub.conn.execute(
            "UPDATE tasks SET status = ?, updated_at = ?, open_agents_json = '[]', pending_agents_json = '[]'"
            " WHERE id = ? AND status = ?",
            (following, now, task["id"], task["status"]),
        ).rowcount
        if changed > 0:
            from src.agents.store import tasks_subflow as sub

            sub.reconcile_after_terminal(hub, task["id"])
    elif following != task["status"]:
        hub.conn.execute(
            "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ? AND status = ?",
            (following, now, task["id"], task["status"]),
        )


# ---------------------------------------------------------------------------- dispatch


def _enforce_input_guardrails(hub: Hub, task_id: str, task: dict, body: str) -> None:
    """Input guardrails run before anything is sent: a trip leaves no message and no wake."""
    guardrails.enforce_guardrails(hub, guardrails.INPUT, task["workspace_path"], "task", task_id, body)


def _stage_agents(task: dict, stages: list[list[int]]) -> list[str]:
    current = max(task["step_index"], 0)
    return [task["steps"][i]["agent"] for i in stages[current]] if current < len(stages) else []


def dispatch_prepared_step(
    hub: Hub,
    task_id: str,
    task: dict,
    step: dict,
    from_agent: str,
    note: str | None,
    label: str,
    prepared: PreparedHandoff,
) -> str:
    """Screen, audit and send one step's handoff, then wake its agent; returns the message id."""
    from src.agents.store import tasks_subflow as sub

    child_id = sub_task_ref(step)
    if child_id is not None:
        return sub.begin_sub_workflow(hub, task_id, child_id)
    _enforce_input_guardrails(hub, task_id, task, prepared.body)
    # Refused before the handoff audit, so a refused dispatch writes nothing.
    if trim(step.get("peer") or ""):
        raise not_ported("remote peer dispatch")
    record_handoff_audit(hub, task, step, label, prepared)
    message = send_message(
        hub,
        from_agent,
        step["agent"],
        "handoff",
        prepared.body,
        f"[{label}] {task['title']}",
        task["workspace_path"],
        task_id,
        step_dispatch_body(step, note),
    )
    request_wake(hub, step["agent"], f"task {task_id} {label}", message["id"], task["require_human_approval"])
    return message["id"]


def dispatch_step(hub: Hub, task_id: str, task: dict, step: dict, from_agent: str, note: str | None, label: str) -> str:
    from src.agents.store import tasks_subflow as sub

    child_id = sub_task_ref(step)
    if child_id is not None:
        return sub.begin_sub_workflow(hub, task_id, child_id)
    prepared = prepare_handoff(hub, task_id, step, note)
    return dispatch_prepared_step(hub, task_id, task, step, from_agent, note, label, prepared)


@dataclass
class _Window:
    """A parallel stage's mutable dispatch state."""

    last_handoff: str | None
    open: list[str] = field(default_factory=list)
    pending: list[str] = field(default_factory=list)


def _preflight_stage_inputs(
    hub: Hub, task_id: str, task: dict, idxs: list[int], note: str | None
) -> list[PreparedHandoff]:
    """Prepare and screen every member before a parallel stage stamps its watermark."""
    prepared = []
    for si in idxs:
        step = task["steps"][si]
        handoff = prepare_handoff(hub, task_id, step, note)
        _enforce_input_guardrails(hub, task_id, task, handoff.body)
        if sub_task_ref(step) is None and trim(step.get("peer") or ""):
            raise not_ported("remote peer dispatch")
        prepared.append(handoff)
    return prepared


def _dispatch_and_persist(
    hub: Hub,
    task_id: str,
    task: dict,
    step: dict,
    from_agent: str,
    note: str | None,
    label: str,
    stage_index: int,
    window: _Window,
    watermark: str | None,
    attempts: dict,
    prepared: PreparedHandoff,
) -> None:
    """Send one member and persist that send in the same operation."""
    window.last_handoff = dispatch_prepared_step(hub, task_id, task, step, from_agent, note, label, prepared)
    window.pending = [name for name in window.pending if name != step["agent"]]
    if step["agent"] not in window.open:
        window.open.append(step["agent"])
    status = aggregate_wait_status(hub, task, stage_index, attempts.get(str(stage_index), 1))
    if status == "failed":
        window.open.clear()
        window.pending.clear()
    persist_task_runtime(
        hub, task_id, status, stage_index, window.last_handoff, watermark, attempts, window.open, window.pending
    )


def _fill_parallel_window(
    hub: Hub, task_id: str, task: dict, from_agent: str, note: str | None, window: _Window, watermark: str | None
) -> None:
    """Dispatch queued members into free slots; the attempt and watermark stay as they are."""
    stage_index = task["step_index"]
    stages = workflow_stages(task["steps"])
    if not 0 <= stage_index < len(stages):
        raise invalid("invalid stage index")
    idxs = stages[stage_index]
    attempt = task["attempts"].get(str(stage_index), 1)
    available = max(task["max_parallel"] - len(window.open), 0)
    queued = []
    for agent in window.pending[:available]:
        found = next((i for i in idxs if task["steps"][i]["agent"] == agent), None)
        if found is None:
            raise invalid(f"pending agent '{agent}' not in stage")
        queued.append(found)
    prepared = _preflight_stage_inputs(hub, task_id, task, queued, note)
    for si, handoff in zip(queued, prepared):
        step = task["steps"][si]
        label = handoff_label(stage_index, len(stages), attempt, step["agent"])
        _dispatch_and_persist(
            hub, task_id, task, step, from_agent, note, label, stage_index, window, watermark, task["attempts"], handoff
        )


def _stamp_stage_watermark(hub: Hub, task_id: str, workspace: str | None, stage_label: str) -> str:
    message = send_message(
        hub, "system", "system", "system", f"stage {stage_label} output watermark", f"[{stage_label}]", workspace, task_id
    )
    return message["id"]


def activate_stage(hub: Hub, task_id: str, task: dict, stage_index: int, from_agent: str, note: str | None) -> dict:
    """Dispatch one stage and bump its attempt counter."""
    stages = workflow_stages(task["steps"])
    idxs = stages[stage_index]
    attempts = dict(task["attempts"])
    key = str(stage_index)
    attempts[key] = attempts.get(key, 0) + 1
    attempt = attempts[key]
    if len(idxs) == 1:
        step = task["steps"][idxs[0]]
        message_id = dispatch_step(
            hub, task_id, task, step, from_agent, note, handoff_label(stage_index, len(stages), attempt, step["agent"])
        )
        window = _Window(message_id)
        watermark: str | None = message_id
    else:
        prepared = _preflight_stage_inputs(hub, task_id, task, idxs, note)
        watermark = _stamp_stage_watermark(hub, task_id, task["workspace_path"], f"{stage_index + 1}/{len(stages)}")
        window = _Window(None, [], [task["steps"][i]["agent"] for i in idxs])
        wake_now = idxs[: min(task["max_parallel"], len(idxs))]
        for si, handoff in zip(wake_now, prepared):
            step = task["steps"][si]
            label = handoff_label(stage_index, len(stages), attempt, step["agent"])
            _dispatch_and_persist(
                hub, task_id, task, step, from_agent, note, label, stage_index, window, watermark, attempts, handoff
            )
    status = aggregate_wait_status(hub, task, stage_index, attempt)
    persist_task_runtime(
        hub, task_id, status, stage_index, window.last_handoff, watermark, attempts, window.open, window.pending
    )
    return must_get_task(hub, task_id)


# ---------------------------------------------------------------------------- lifecycle


def _finish_task(hub: Hub, task_id: str, task: dict, status: str) -> dict:
    persist_task_runtime(
        hub, task_id, status, task["step_index"], task["last_message_id"], task["output_watermark_id"],
        task["attempts"], [], [],
    )
    sweep_oversight_exceptions(hub)
    return must_get_task(hub, task_id)


def advance_task(hub: Hub, task_id: str, from_agent: str | None, note: str | None) -> dict:
    """Start a pending task, or move a running one to its next stage (or finish it)."""
    from src.agents.store import tasks_subflow as sub

    task = must_get_task(hub, task_id)
    status = parse_status(task["status"])
    if status in ("done", "cancelled", "failed"):
        raise invalid(f"task is already {task['status']}")
    if status in INTERRUPTED:
        raise invalid("approval gates are still unresolved")
    sub.reconcile_sub_workflow_wait(hub, task_id)
    task = must_get_task(hub, task_id)
    status = parse_status(task["status"])
    if status in ("done", "cancelled", "failed"):
        raise invalid(f"task is already {task['status']}")
    if task["open_agents"]:
        raise invalid(f"parallel stage still open for agents: {', '.join(task['open_agents'])}")
    if task["pending_agents"]:
        raise invalid(f"parallel stage still has queued agents: {', '.join(task['pending_agents'])}")
    stages = workflow_stages(task["steps"])
    if not stages:
        raise invalid("task has no steps")
    if status != "pending":
        # Output guardrails screen the stage's replies and the note before the workflow acts.
        guardrails.enforce_stage_output_guardrails(hub, task, _stage_agents(task, stages), note)
        decision, value = tasks_branch.decide_next_stage(hub, task, stages)
        if decision == "complete":
            return _finish_task(hub, task_id, task, "done")
        if decision == "fail":
            return _finish_task(hub, task_id, task, "failed")
        next_stage = value
    else:
        next_stage = 0
    return activate_stage(hub, task_id, task, next_stage, from_agent if from_agent is not None else "human", note)


def complete_parallel_member(hub: Hub, task_id: str, agent: str, note: str | None) -> dict:
    """Mark one agent finished in the current parallel stage and refill the window."""
    task = must_get_task(hub, task_id)
    status = try_status(task["status"]) or "pending"
    if status in INTERRUPTED:
        raise invalid("approval gates are still unresolved")
    if status not in IN_PROGRESS:
        raise invalid("task is not running")
    if not task["open_agents"] and not task["pending_agents"]:
        raise invalid("no open parallel stage (use advance_task for sequential steps)")
    if agent not in task["open_agents"]:
        raise invalid(f"agent '{agent}' is not in the open parallel set")
    guardrails.enforce_stage_output_guardrails(hub, task, [agent], note)
    window = _Window(task["last_message_id"], [a for a in task["open_agents"] if a != agent], list(task["pending_agents"]))
    watermark = task["output_watermark_id"]
    stage_index = task["step_index"]
    attempts = dict(task["attempts"])
    attempt = attempts.get(str(stage_index), 1)
    # The completion is stored before the refill, so a failed refill keeps it.
    persist_task_runtime(hub, task_id, "running", stage_index, window.last_handoff, watermark, attempts, window.open, window.pending)
    _fill_parallel_window(hub, task_id, task, agent, note, window, watermark)
    final = aggregate_wait_status(hub, task, stage_index, attempt)
    if final == "failed":
        window.open.clear()
        window.pending.clear()
    persist_task_runtime(hub, task_id, final, stage_index, window.last_handoff, watermark, attempts, window.open, window.pending)
    return must_get_task(hub, task_id)


def retry_task(hub: Hub, task_id: str, from_agent: str | None, note: str | None) -> dict:
    """Dispatch queued members, or re-dispatch the current stage within ``max_retries``."""
    task = must_get_task(hub, task_id)
    if try_status(task["status"]) not in IN_PROGRESS:
        raise invalid("can only retry a running task")
    stages = workflow_stages(task["steps"])
    stage_index = task["step_index"]
    if not 0 <= stage_index < len(stages):
        raise invalid("invalid stage index")
    idxs = stages[stage_index]
    sender = from_agent if from_agent is not None else "human"
    if task["pending_agents"]:
        window_full = len(task["open_agents"]) >= task["max_parallel"]
        nothing_completed_yet = len(task["open_agents"]) + len(task["pending_agents"]) == len(idxs)
        if not window_full or not nothing_completed_yet:
            if window_full:
                raise invalid("parallel window is full; complete an open member to wake queued agents")
            window = _Window(task["last_message_id"], list(task["open_agents"]), list(task["pending_agents"]))
            _fill_parallel_window(hub, task_id, task, sender, note, window, task["output_watermark_id"])
            attempt = task["attempts"].get(str(stage_index), 1)
            status = aggregate_wait_status(hub, task, stage_index, attempt)
            if status == "failed":
                window.open.clear()
                window.pending.clear()
            persist_task_runtime(
                hub, task_id, status, stage_index, window.last_handoff, task["output_watermark_id"],
                task["attempts"], window.open, window.pending,
            )
            return must_get_task(hub, task_id)
    max_retries = max((task["steps"][i]["max_retries"] for i in idxs), default=0)
    attempts = task["attempts"].get(str(stage_index), 1)
    if attempts > max_retries:
        persist_task_runtime(
            hub, task_id, "failed", stage_index, task["last_message_id"], task["output_watermark_id"],
            task["attempts"], [], [],
        )
        raise invalid(
            f"max_retries ({max_retries}) exhausted for stage {stage_index} (attempts={attempts}); task marked failed"
        )
    persist_task_runtime(
        hub, task_id, "running", stage_index, task["last_message_id"], task["output_watermark_id"],
        task["attempts"], [], [],
    )
    task = must_get_task(hub, task_id)
    return activate_stage(hub, task_id, task, task["step_index"], sender, note if note is not None else "retry")


def cancel_task(hub: Hub, task_id: str) -> dict:
    from src.agents.store import tasks_subflow as sub

    changed = hub.conn.execute(
        "UPDATE tasks SET status = 'cancelled', updated_at = ?, open_agents_json = '[]',"
        " pending_agents_json = '[]' WHERE id = ?",
        (now_rfc3339(), task_id),
    ).rowcount
    if changed == 0:
        raise not_found(task_id)
    sub.reconcile_after_terminal(hub, task_id)
    return must_get_task(hub, task_id)
