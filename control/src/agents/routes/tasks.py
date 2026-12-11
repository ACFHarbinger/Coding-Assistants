"""Workflow task routes, ``/ca/tasks`` (plan §5 row "workflow tasks, budgets, metrics").

| Tauri command | Route |
| --- | --- |
| ``hub_create_task`` | ``POST /ca/tasks`` ``{args: {title, workspace, steps, max_parallel, require_human_approval}}`` |
| ``hub_list_tasks`` | ``GET /ca/tasks?status=`` |
| ``hub_get_task`` | ``GET /ca/tasks/{id}`` |
| ``hub_advance_task`` | ``POST /ca/tasks/advance`` ``{id, from, note}`` |
| ``hub_cancel_task`` | ``POST /ca/tasks/cancel`` ``{id}`` |
| ``hub_retry_task`` | ``POST /ca/tasks/retry`` ``{id, from, note}`` |
| ``hub_complete_parallel_member`` | ``POST /ca/tasks/complete-member`` ``{id, agent, note}`` |

Bodies are the commands' Rust argument names. ``max_parallel`` defaults to 4 and
``require_human_approval`` to true, as the Tauri command did. These commands publish no event:
``task-lifecycle`` belongs to ``run_agent_task`` and ``cancel_task`` (``/ca/run``), and
``lifecycle_event`` is its payload for that lane.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TypeVar

from src.agents import events
from src.agents.routes import ANY, Route
from src.agents.store import StoreError, open_hub
from src.agents.store import tasks
from src.agents.store.tasks_serde import SerdeError, serde_value
from src.agents.store.tasks_steps import U32_MAX, parse_steps_arg
from src.shared.errors import JobError
from src.shared.request import Request

TASK_LIFECYCLE = "task-lifecycle"
I64 = (-(2**63), 2**63 - 1)

T = TypeVar("T")


# ---------------------------------------------------------------------------- body helpers (shared by the workflow routes)


def body_of(request: Request) -> dict:
    """The JSON body as serde_json would read it: NaN, 1e400 and lone surrogates are a 400."""
    body = request.body
    if not isinstance(body, dict):
        raise JobError("request body must be a JSON object")
    try:
        return serde_value(body)  # type: ignore[return-value]
    except SerdeError as err:
        raise JobError(f"request body is not valid JSON: {err}") from err


def object_arg(body: dict, key: str) -> dict:
    value = body.get(key)
    if not isinstance(value, dict):
        raise JobError(f"{key} must be an object")
    return value


def text_arg(body: dict, key: str, where: str = "") -> str:
    value = body.get(key)
    if not isinstance(value, str):
        raise JobError(f"{where}{key} must be a string")
    return value


def opt_text_arg(body: dict, key: str, where: str = "") -> str | None:
    value = body.get(key)
    if value is not None and not isinstance(value, str):
        raise JobError(f"{where}{key} must be a string or null")
    return value


def number_arg(body: dict, key: str, where: str = "", optional: bool = False) -> float | None:
    value = body.get(key)
    if value is None and optional:
        return None
    refusal = JobError(f"{where}{key} must be a number" + (" or null" if optional else ""))
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise refusal
    try:
        number = float(value)  # an int past f64's range is out of range for serde too
    except OverflowError:
        raise refusal from None
    if not math.isfinite(number):
        raise refusal
    return number


def int_arg(body: dict, key: str, low: int, high: int, where: str = "", optional: bool = False) -> int | None:
    value = body.get(key)
    if value is None and optional:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise JobError(f"{where}{key} must be an integer from {low} to {high}" + (" or null" if optional else ""))
    return value


def with_hub(work: Callable[..., T]) -> T:
    """Run ``work(hub)`` on a fresh hub; a store error becomes the refusal Rust would give."""
    try:
        with open_hub() as hub:
            return work(hub)
    except StoreError as err:
        raise err.job_error() from err


def lifecycle_event(task_id: str, status: str, detail: str | None = None) -> int:
    """Publish ``task-lifecycle`` as ``run_agent_task`` / ``cancel_task`` do (``TaskLifecycleEvent``)."""
    return events.publish(TASK_LIFECYCLE, {"task_id": task_id, "status": status, "detail": detail})


# ---------------------------------------------------------------------------- routes


def hub_create_task(request: Request) -> dict:
    args = object_arg(body_of(request), "args")
    title = text_arg(args, "title", "args.")
    workspace = opt_text_arg(args, "workspace", "args.")
    steps = parse_steps_arg(args.get("steps"))
    max_parallel = int_arg(args, "max_parallel", 0, U32_MAX, "args.", optional=True)
    approval = args.get("require_human_approval")
    if approval is not None and not isinstance(approval, bool):
        raise JobError("args.require_human_approval must be a boolean or null")
    return with_hub(lambda hub: tasks.create_task(
        hub,
        title,
        workspace,
        steps,
        4 if max_parallel is None else max_parallel,
        True if approval is None else approval,
    ))


def hub_list_tasks(request: Request) -> list[dict]:
    status = request.query.get("status")
    return with_hub(lambda hub: tasks.list_tasks(hub, status[0] if status else None))


def hub_get_task(request: Request) -> dict:
    task_id = request.args[0] or ""
    found = with_hub(lambda hub: tasks.get_task(hub, task_id))
    if found is None:
        raise JobError(f"task not found: {task_id}", 404)
    return found


def _id_from_note(request: Request) -> tuple[str, str | None, str | None]:
    body = body_of(request)
    return text_arg(body, "id"), opt_text_arg(body, "from"), opt_text_arg(body, "note")


def hub_advance_task(request: Request) -> dict:
    task_id, sender, note = _id_from_note(request)
    return with_hub(lambda hub: tasks.advance_task(hub, task_id, sender, note))


def hub_retry_task(request: Request) -> dict:
    task_id, sender, note = _id_from_note(request)
    return with_hub(lambda hub: tasks.retry_task(hub, task_id, sender, note))


def hub_cancel_task(request: Request) -> dict:
    task_id = text_arg(body_of(request), "id")
    return with_hub(lambda hub: tasks.cancel_task(hub, task_id))


def hub_complete_parallel_member(request: Request) -> dict:
    body = body_of(request)
    task_id, agent, note = text_arg(body, "id"), text_arg(body, "agent"), opt_text_arg(body, "note")
    return with_hub(lambda hub: tasks.complete_parallel_member(hub, task_id, agent, note))


ROUTES = (
    Route("POST", "/ca/tasks", ANY, hub_create_task),
    Route("GET", "/ca/tasks", ANY, hub_list_tasks),
    Route("POST", "/ca/tasks/advance", ANY, hub_advance_task),
    Route("POST", "/ca/tasks/cancel", ANY, hub_cancel_task),
    Route("POST", "/ca/tasks/retry", ANY, hub_retry_task),
    Route("POST", "/ca/tasks/complete-member", ANY, hub_complete_parallel_member),
    Route("GET", "/ca/tasks/{id}", ANY, hub_get_task),
)
