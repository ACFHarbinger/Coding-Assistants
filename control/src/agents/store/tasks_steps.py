"""Workflow steps, task statuses and stages (``store/models/mod.rs``, ``tasks/mod.rs``).

A step is a dict in ``WorkflowStep``'s serde field order; ``branch`` is present only when set
(``skip_serializing_if``) and is normalised by ``tasks_branch.parse_branch``. Consecutive steps sharing a non-blank ``parallel_group`` form one
parallel stage; every other step is a stage of its own.
"""

from __future__ import annotations

import json

from src.agents.store.errors import invalid
from src.agents.store.jsontext import string_text, to_compact
from src.agents.store.tasks_branch import BranchError, branch_json, parse_branch
from src.agents.store.tasks_serde import SerdeError, serde_value
from src.agents.store.text import trim
from src.shared.errors import JobError

STATUSES = ("pending", "running", "done", "cancelled", "failed", "input_required", "auth_required")
TERMINAL = frozenset({"done", "cancelled", "failed"})
IN_PROGRESS = frozenset({"running", "input_required", "auth_required"})
INTERRUPTED = frozenset({"input_required", "auth_required"})
_ALIASES = {"input-required": "input_required", "auth-required": "auth_required"}

U32_MAX = 2**32 - 1
_OPTIONAL_TEXT = ("role", "parallel_group", "peer", "sub_task_id", "context_filter")


class StepError(ValueError):
    """A step that serde would refuse to deserialize."""


def parse_status(text: str) -> str:
    """``TaskStatus::parse``: the canonical name, or ``invalid argument: unknown task status``."""
    if text in STATUSES:
        return text
    if text in _ALIASES:
        return _ALIASES[text]
    raise invalid(f"unknown task status: {text}")


def try_status(text: str) -> str | None:
    try:
        return parse_status(text)
    except Exception:
        return None


def is_terminal(status: str) -> bool:
    return try_status(status) in TERMINAL


def after_local_dispatch(task_requires_approval: bool, wake_requires_gate: bool) -> str:
    """``TaskStatus::after_local_dispatch``."""
    if not wake_requires_gate:
        return "running"
    return "input_required" if task_requires_approval else "auth_required"


def parse_step(value: object, where: str = "step") -> dict:
    """``WorkflowStep`` from JSON, refusing what serde refuses (unknown keys are ignored)."""
    if not isinstance(value, dict):
        raise StepError(f"{where} must be an object")
    for key in ("agent", "instruction"):
        if key not in value:
            raise StepError(f"{where}: missing field `{key}`")
        if not isinstance(value[key], str):
            raise StepError(f"{where}.{key} must be a string")
    for key in _OPTIONAL_TEXT:
        if value.get(key) is not None and not isinstance(value[key], str):
            raise StepError(f"{where}.{key} must be a string or null")
    retries = value.get("max_retries", 0)
    if isinstance(retries, bool) or not isinstance(retries, int) or not 0 <= retries <= U32_MAX:
        raise StepError(f"{where}.max_retries must be an integer from 0 to {U32_MAX}")
    branch = value.get("branch")
    if branch is not None:
        try:
            branch = parse_branch(branch, f"{where}.branch")
        except BranchError as err:
            raise StepError(str(err)) from err
    step = {
        "agent": value["agent"],
        "role": value.get("role"),
        "instruction": value["instruction"],
        "max_retries": retries,
        "parallel_group": value.get("parallel_group"),
        "peer": value.get("peer"),
    }
    if branch is not None:
        step["branch"] = branch
    step["sub_task_id"] = value.get("sub_task_id")
    try:  # a serde_json Value: integers past u64 / i64 are f64, NaN and inf are refused
        step["handoff_metadata"] = serde_value(value.get("handoff_metadata"))
    except SerdeError as err:
        raise StepError(f"{where}.handoff_metadata: {err}") from err
    step["context_filter"] = value.get("context_filter")
    return step


def parse_steps_arg(value: object) -> list[dict]:
    """The ``steps`` of a create request; a bad step is a 400 naming it."""
    if not isinstance(value, list):
        raise JobError("args.steps must be a list")
    try:
        return [parse_step(item, f"args.steps[{i}]") for i, item in enumerate(value)]
    except StepError as err:
        raise JobError(str(err)) from err


def steps_from_json(text: str) -> list[dict]:
    """Stored ``steps_json``; anything serde could not read gives no steps (``unwrap_or_default``)."""
    try:
        value = json.loads(text)
        if not isinstance(value, list):
            return []
        return [parse_step(item) for item in value]
    except (ValueError, StepError):
        return []


def steps_json(steps: list[dict]) -> str:
    """``serde_json::to_string(&steps)``: struct field order, compact."""
    return "[" + ",".join(
        "{" + ",".join(f"{string_text(k)}:{_field_json(k, v)}" for k, v in step.items()) + "}" for step in steps
    ) + "]"


def _field_json(key: str, value: object) -> str:
    # A branch is a typed struct (field order); handoff_metadata is a serde_json Value (sorted).
    return branch_json(value) if key == "branch" else to_compact(value)


def workflow_stages(steps: list[dict]) -> list[list[int]]:
    """``HubStore::workflow_stages``: indexes of the steps in each stage."""
    stages: list[list[int]] = []
    i = 0
    while i < len(steps):
        group = steps[i]["parallel_group"]
        if group is None or not trim(group):
            stages.append([i])
            i += 1
            continue
        members = [i]
        j = i + 1
        while j < len(steps) and steps[j]["parallel_group"] == group:
            members.append(j)
            j += 1
        stages.append(members)
        i = j
    return stages


def sub_task_ref(step: dict) -> str | None:
    """The trimmed ``sub_task_id`` when the step runs a child task."""
    value = step.get("sub_task_id")
    if value is None:
        return None
    return trim(value) or None


def step_dispatch_body(step: dict, note: str | None) -> str:
    if note is not None:
        return f"{step['instruction']}\n\n---\nPrior note: {note}"
    return step["instruction"]


def handoff_label(stage_index: int, stage_count: int, attempt: int, agent: str) -> str:
    """``{stage}/{count}/a{attempt}/{agent}``, shared by initial and queued members."""
    return f"{stage_index + 1}/{max(stage_count, 1)}/a{attempt}/{agent}"
