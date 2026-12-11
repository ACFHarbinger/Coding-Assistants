"""``run_agent_task``, ``submit_user_input`` and ``cancel_task`` (the ``src-tauri/src/lib.rs`` wrappers).

Plain functions, so the run routes and the port 5555 listener (lane P14, TCP ``StartTask``)
call the same code. Progress goes out on the ``task-lifecycle`` topic: ``started``, then
``finished`` or ``failed`` (with the error), and ``cancelled`` when a live task is cancelled.
"""

from __future__ import annotations

from src.agents import events, paths
from src.agents.agent import llm_seam
from src.agents.agent.orchestrator import AgentSystem
from src.agents.agent.task_state import (
    ChannelClosed,
    TaskHandles,
    TaskRegistry,
    is_valid_task_id,
    lifecycle_event,
    next_task_id,
    remove_task_mcp_dir,
)
from src.agents.agent.types import AgentConfig
from src.agents.store import sync_lock
from src.agents.store.text import trim
from src.shared.errors import JobError

TOPIC_TASK_LIFECYCLE = "task-lifecycle"
BAD_TASK_ID = "task_id must match [A-Za-z0-9_-]+"

TASKS = TaskRegistry()


class RunError(Exception):
    """``run_agent_task``'s ``Err(String)``. ``status`` is 501 when the task failed because a
    seam this port has not wired yet refused (``JobError`` 501, ``not ported yet: ...``)."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def _not_ported(err: BaseException | None) -> bool:
    """True when ``err`` or an exception it was raised ``from`` is a 501 ``JobError``."""
    seen: set[int] = set()
    while err is not None and id(err) not in seen:
        seen.add(id(err))
        if isinstance(err, JobError) and err.status == 501:
            return True
        err = err.__cause__
    return False


def _lifecycle(task_id: str, status: str, detail: str | None = None) -> None:
    events.publish(TOPIC_TASK_LIFECYCLE, lifecycle_event(task_id, status, detail))


def run_agent_task(config: AgentConfig, task: str, task_id: str | None = None,
                   client: llm_seam.Client | None = None) -> dict:
    """Run every role of ``config`` on ``task``; ``RunTaskOutcome`` ``{task_id, result}``.

    Blocks until the task ends. A blank ``task_id`` gets a fresh one."""
    wanted = trim(task_id) if task_id is not None else ""
    if wanted:
        if not is_valid_task_id(wanted):
            raise RunError(BAD_TASK_ID)
        task_id = wanted
    else:
        task_id = next_task_id()
    if sync_lock.is_held(paths.data_root()):
        raise RunError(sync_lock.LOCKED_MESSAGE)
    handles = TaskHandles()
    if not TASKS.register(task_id, handles):
        raise RunError(f"task_id '{task_id}' is already active")

    try:
        system = AgentSystem(config, client)
        _lifecycle(task_id, "started")
        try:
            result = system.run_task(task_id, task, handles.cancellation, handles.inputs)
        except Exception as err:  # noqa: BLE001 — every failure is the task's Err(String)
            error: str | None = llm_seam.error_text(err)
            status = 501 if _not_ported(err) else None
            result = ""
        else:
            error, status = None, None
    finally:
        handles.inputs.close()
        TASKS.remove(task_id)
        remove_task_mcp_dir(paths.data_root(), task_id)

    if error is not None:
        _lifecycle(task_id, "failed", error)
        raise RunError(error, status)
    _lifecycle(task_id, "finished")
    return {"task_id": task_id, "result": result}


def submit_user_input(task_id: str, input_text: str) -> None:
    """Send ``input_text`` to the task's next ASK_USER or ASK_AGENT wait."""
    handles = TASKS.get(task_id)
    if handles is None:
        raise RunError(f"No active task '{task_id}' waiting for input (it may have finished)")
    try:
        handles.inputs.send(input_text)
    except ChannelClosed as err:
        raise RunError(str(err)) from err


def cancel_task(task_id: str) -> None:
    """Idempotent: an unknown or finished id is already in the wanted state. Sets the token,
    publishes ``cancelled``, then wakes an input wait (not in Rust; see ``agent.orchestrator``),
    so a woken task's ``failed`` always follows ``cancelled``."""
    handles = TASKS.get(task_id)
    if handles is not None:
        handles.cancellation.set()
        _lifecycle(task_id, "cancelled")
        handles.inputs.cancel()
