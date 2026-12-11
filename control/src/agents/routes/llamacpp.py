"""llama.cpp server jobs, ``/ca/llamacpp`` (plan §5 row "llama.cpp", 1 command).

| Tauri command | Route |
| --- | --- |
| ``launch_llamacpp_server`` | ``POST /ca/llamacpp/launch`` ``{session_id, model_path, port, workspace, program, args}`` |
| (none: the PTY used to show it) | ``GET /ca/llamacpp/jobs`` |
| (none: closing the PTY stopped it) | ``POST /ca/llamacpp/stop`` ``{session_id}`` |

The launch answers ``{sessionId, baseUrl}`` as Tauri did. ``rows`` and ``cols`` (the PTY size)
are accepted and ignored: the server runs as a job of control (plan §3), not in a terminal,
so it outlives the dashboard window. With no PTY to close, the two extra rows list and stop
the jobs. A job reports ``{sessionId, baseUrl, pid, running, exitCode, log}``.

All three run or stop a process, so all are OVERSEER.
"""

from __future__ import annotations

from src.agents import llamacpp
from src.agents.routes import OVERSEER, Route
from src.agents.routes._body import body_of, text_arg
from src.shared.errors import JobError
from src.shared.request import Request

I64 = (-(2**63), 2**63 - 1)


def _port(body: dict) -> int:
    value = body.get("port")
    if isinstance(value, bool) or not isinstance(value, int) or not I64[0] <= value <= I64[1]:
        raise JobError("port must be an integer")
    return value


def _args(body: dict) -> list[str]:
    value = body.get("args")
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise JobError("args must be an array of strings")
    return value


def launch_llamacpp_server(request: Request) -> dict:
    body = body_of(request)
    session_id = text_arg(body, "session_id")
    model_path = text_arg(body, "model_path")
    port = _port(body)
    workspace = text_arg(body, "workspace")
    program = text_arg(body, "program")
    args = _args(body)
    try:
        return llamacpp.launch_llamacpp_server(session_id, model_path, port, workspace, program, args)
    except llamacpp.LlamaError as err:
        raise JobError(str(err)) from err


def list_jobs(_request: Request) -> list[dict]:
    return llamacpp.list_jobs()


def stop_job(request: Request) -> dict:
    session_id = text_arg(body_of(request), "session_id")
    stopped = llamacpp.stop_job(session_id)
    if stopped is None:
        raise JobError(f"no llama.cpp job {session_id}", 404)
    return stopped


ROUTES = (
    Route("POST", "/ca/llamacpp/launch", OVERSEER, launch_llamacpp_server),
    Route("GET", "/ca/llamacpp/jobs", OVERSEER, list_jobs),
    Route("POST", "/ca/llamacpp/stop", OVERSEER, stop_job),
)
