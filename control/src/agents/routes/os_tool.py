"""OS tool routes, ``/ca/os-tool`` (plan §5 row "os tool", 2 commands).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_run_os_tool`` | ``POST /ca/os-tool/run`` ``{program, args, cwd, workspace?, stamp?}`` | OVERSEER |
| ``hub_approve_os_tool`` | ``POST /ca/os-tool/approve`` ``{audit_id}`` | OVERSEER |

Both may run a process, so both need the overseer (plan §5). ``cwd`` (and ``workspace`` when
given) must be absolute before anything is decided. The sandbox strictness is the effective
``orchestration.sandbox_strictness`` for ``workspace``. ``stamp`` is a ``SliceStamp``:
``{task_id?, work_session_id?, agent?, attribution?}``, with ``attribution`` one of
``registered``, ``observed``, ``external``, ``inferred`` or ``unknown`` (the default). The
answer is an ``OsToolResult``; see ``os_tool/__init__.py``.
"""

from __future__ import annotations

from src.agents import os_tool
from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.store.text import is_absolute, trim
from src.shared.errors import JobError
from src.shared.request import Request

ATTRIBUTIONS = ("registered", "observed", "external", "inferred", "unknown")
TIMEOUT = os_tool.DEFAULT_TIMEOUT


def require_absolute(path: str, label: str) -> None:
    if not trim(path) or not is_absolute(path):
        raise JobError(f"{label} must be an absolute path")


def _args(body: dict) -> list[str]:
    value = body.get("args")
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise JobError("args must be a list of strings")
    return value


def stamp_arg(value: object) -> dict | None:
    """``Option<SliceStamp>`` as serde reads it: no trimming; unknown keys ignored."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise JobError("stamp must be an object or null")
    stamp = {key: b.opt_text_arg(value, key, "stamp.") for key in ("task_id", "work_session_id", "agent")}
    attribution = value.get("attribution", "unknown")
    if attribution not in ATTRIBUTIONS:
        raise JobError("stamp.attribution must be one of " + ", ".join(ATTRIBUTIONS))
    stamp["attribution"] = attribution
    return stamp


def hub_run_os_tool(request: Request) -> dict:
    body = b.body_of(request)
    program = b.text_arg(body, "program")
    args = _args(body)
    cwd = b.text_arg(body, "cwd")
    workspace = b.opt_text_arg(body, "workspace")
    stamp = stamp_arg(body.get("stamp"))
    require_absolute(cwd, "cwd")
    if workspace is not None:
        require_absolute(workspace, "workspace")
    strictness = os_tool.effective_strictness(workspace)
    tool = {"program": program, "args": args, "cwd": cwd, "workspace": workspace}
    return b.with_hub(lambda hub: os_tool.submit(hub, tool, strictness, TIMEOUT, stamp))


def hub_approve_os_tool(request: Request) -> dict:
    audit_id = b.text_arg(b.body_of(request), "audit_id")
    return b.with_hub(lambda hub: os_tool.approve(hub, audit_id, TIMEOUT))


ROUTES = (
    Route("POST", "/ca/os-tool/run", OVERSEER, hub_run_os_tool),
    Route("POST", "/ca/os-tool/approve", OVERSEER, hub_approve_os_tool),
)
