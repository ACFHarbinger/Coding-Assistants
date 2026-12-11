"""Scheduled goals and the schedule trigger, ``/ca/schedule`` (plan §5 row "schedule", 8 commands).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_schedule_list`` | ``GET /ca/schedule/tasks`` | ANY |
| ``hub_schedule_create`` | ``POST /ca/schedule/tasks`` ``{args, caller_agent_id}`` | ANY |
| ``hub_schedule_get`` | ``GET /ca/schedule/tasks/{id}`` | ANY |
| ``hub_schedule_cancel`` | ``POST /ca/schedule/tasks/{id}/cancel`` | ANY |
| ``hub_schedule_tick`` | ``POST /ca/schedule/tick`` | OVERSEER |
| ``settings_schedule_trigger_status`` | ``GET /ca/schedule/trigger`` | OVERSEER |
| ``settings_schedule_trigger_install`` | ``POST /ca/schedule/trigger/install`` ``{ca_bin?, interval_minutes, workspace}`` | OVERSEER |
| ``settings_schedule_trigger_remove`` | ``POST /ca/schedule/trigger/remove`` | OVERSEER |

``args`` is ``ScheduleCreateArgs`` (snake_case, serde defaults). A blank or missing
``caller_agent_id`` records the task as created by ``human``. The tick uses the wall clock;
a gate command can run a process, so it is OVERSEER. The trigger routes run ``systemctl
--user`` and write the user's unit files. No route emits an event (Tauri emitted none).
"""

from __future__ import annotations

from src.agents import schedule_trigger
from src.agents.routes import ANY, OVERSEER, Route
from src.agents.store import StoreError, open_hub
from src.agents.store import schedule as store
from src.agents.store import schedule_tick
from src.agents.store.clock import now_rfc3339
from src.agents.store.text import trim
from src.shared.errors import JobError
from src.shared.request import Request

# The live quota probe the tick pauses with (lane P9 replaces it).
QUOTA_PROBE: schedule_tick.QuotaProbe = schedule_tick.unported_quota_probe


def _now() -> str:
    """``chrono::Utc::now().to_rfc3339()``."""
    return now_rfc3339()


def _body(request: Request) -> dict:
    if request.json is not None and not isinstance(request.json, dict):
        raise JobError("request body must be a JSON object")
    return request.body


def _store(call):
    """Run ``call(hub)`` on a fresh hub; a store error becomes the refused request."""
    try:
        with open_hub() as hub:
            return call(hub)
    except StoreError as err:
        raise err.job_error() from err


def hub_schedule_list(_request: Request) -> list[dict]:
    return _store(store.list_scheduled_tasks)


def hub_schedule_create(request: Request) -> dict:
    body = _body(request)
    caller = body.get("caller_agent_id")
    if caller is not None and not isinstance(caller, str):
        raise JobError("caller_agent_id must be a string or null")
    created_by = caller if caller is not None and trim(caller) else "human"
    if "args" not in body:
        raise JobError("args is required")
    try:
        args = store.create_args_from_json(body["args"])
    except StoreError as err:
        raise err.job_error() from err
    return _store(lambda hub: store.create_scheduled_task(hub, created_by=created_by, **args))


def hub_schedule_get(request: Request) -> dict | None:
    return _store(lambda hub: store.get_scheduled_task(hub, request.args[0] or ""))


def hub_schedule_cancel(request: Request) -> dict:
    return _store(lambda hub: store.cancel_scheduled_task(hub, request.args[0] or ""))


def hub_schedule_tick(_request: Request) -> dict:
    """Manual "run now": live-quota pauses, then the hub tick at the current time."""
    return _store(lambda hub: schedule_tick.tick_in_app(hub, _now(), QUOTA_PROBE))


def _trigger(call):
    try:
        return call()
    except schedule_trigger.TriggerError as err:
        raise JobError(str(err)) from err


def settings_schedule_trigger_status(_request: Request) -> dict:
    return schedule_trigger.status()


def settings_schedule_trigger_install(request: Request) -> dict:
    body = _body(request)
    ca_bin, workspace, interval = body.get("ca_bin"), body.get("workspace"), body.get("interval_minutes")
    if ca_bin is not None and not isinstance(ca_bin, str):
        raise JobError("ca_bin must be a string or null")
    if not isinstance(workspace, str):
        raise JobError("workspace must be a string")
    if isinstance(interval, bool) or not isinstance(interval, int) or not 0 <= interval <= 2**32 - 1:
        raise JobError("interval_minutes must be a whole number from 0 to 4294967295")
    return _trigger(lambda: schedule_trigger.install(ca_bin, interval, workspace))


def settings_schedule_trigger_remove(_request: Request) -> dict:
    return _trigger(schedule_trigger.remove)


ROUTES = (
    Route("GET", "/ca/schedule/tasks", ANY, hub_schedule_list),
    Route("POST", "/ca/schedule/tasks", ANY, hub_schedule_create),
    Route("GET", "/ca/schedule/tasks/{id}", ANY, hub_schedule_get),
    Route("POST", "/ca/schedule/tasks/{id}/cancel", ANY, hub_schedule_cancel),
    Route("POST", "/ca/schedule/tick", OVERSEER, hub_schedule_tick),
    Route("GET", "/ca/schedule/trigger", OVERSEER, settings_schedule_trigger_status),
    Route("POST", "/ca/schedule/trigger/install", OVERSEER, settings_schedule_trigger_install),
    Route("POST", "/ca/schedule/trigger/remove", OVERSEER, settings_schedule_trigger_remove),
)
