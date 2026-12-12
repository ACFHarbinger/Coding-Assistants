"""Agent task runs, ``/ca/run`` (plan §5 row "task run / cancel / input", 3 commands).

| Tauri command | Route |
| --- | --- |
| ``run_agent_task`` | ``POST /ca/run`` ``{config, task, task_id?}`` -> ``{task_id, result}`` |
| ``cancel_task`` | ``POST /ca/run/cancel`` ``{task_id}`` -> null |
| ``submit_user_input`` | ``POST /ca/run/input`` ``{task_id, input}`` -> null |

All three are OVERSEER: a run makes provider calls, may start a CLI and writes workspace files.
``POST /ca/run`` holds the request until the task ends, as the command did; pass your own
``task_id`` to cancel it or answer its questions from another request while it runs. Progress
is on ``/ca/events``: ``task-lifecycle`` (``started``, ``finished``, ``failed``, ``cancelled``),
``agent-event`` and ``agent-memory-recall``.

A refused start (bad id, sync lock) is 400 or 409; a task that fails is 400 with the task's
error, after its ``failed`` event, or 501 when it failed on a part of the port that is not
wired yet (``not ported yet: ...``). As in Rust, a cancel does not wake a task that waits for
input (ASK_USER, or the ASK_AGENT authorization): it ends at the next input, so the request
and its task id stay held until then.

The body of ``POST /ca/run`` may be up to 4 MiB: it carries the whole MCP config and the task
text, which Tauri did not limit.

Control has no startup hook for families yet, so the first call to any of these routes starts
the background loops (``src.agents.background``). They stop at exit.
"""

from __future__ import annotations

from src.agents import background, seam_wiring  # noqa: F401  (importing it registers the start and stop hooks)
from src.agents.agent import commands
from src.agents.agent.types import ConfigError, parse_agent_config
from src.agents.routes import OVERSEER, Route
from src.agents.routes._body import body_of, opt_text_arg, text_arg
from src.agents.store.sync_lock import LOCKED_MESSAGE
from src.shared.errors import JobError
from src.shared.request import Request


def _start_loops() -> None:
    background.start()


def _refusal(err: commands.RunError) -> JobError:
    message = str(err)
    if err.status is not None:
        return JobError(message, err.status)
    conflict = message == LOCKED_MESSAGE or message.endswith("is already active")
    return JobError(message, 409 if conflict else 400)


def run_agent_task(request: Request) -> dict:
    _start_loops()
    body = body_of(request)
    try:
        config = parse_agent_config(body.get("config"))
    except ConfigError as err:
        raise JobError(str(err)) from err
    task = text_arg(body, "task")
    task_id = opt_text_arg(body, "task_id")
    try:
        return commands.run_agent_task(config, task, task_id)
    except commands.RunError as err:
        raise _refusal(err) from err


def cancel_task(request: Request) -> None:
    _start_loops()
    body = body_of(request)
    commands.cancel_task(text_arg(body, "task_id"))


def submit_user_input(request: Request) -> None:
    _start_loops()
    body = body_of(request)
    task_id = text_arg(body, "task_id")
    text = text_arg(body, "input")
    try:
        commands.submit_user_input(task_id, text)
    except commands.RunError as err:
        raise JobError(str(err), 404 if commands.TASKS.get(task_id) is None else 409) from err


BODY_LIMITS = {("POST", "/ca/run"): 4 * 1024 * 1024}

ROUTES = (
    Route("POST", "/ca/run", OVERSEER, run_agent_task),
    Route("POST", "/ca/run/cancel", OVERSEER, cancel_task),
    Route("POST", "/ca/run/input", OVERSEER, submit_user_input),
)
