"""Activity routes, ``/ca/activity`` (plan §5 row "activity and scorecard").

| Tauri command | Route |
| --- | --- |
| ``hub_get_activity_view`` | ``GET /ca/activity?agent=&since=&until=&kind=&workspace_path=&limit=`` |
| ``hub_get_task_timeline`` | ``GET /ca/activity/timeline?task_id=`` |

The query holds the fields of Rust's ``ActivityFilter``; a missing field is ``None``. Both
routes only read the hub.
"""

from __future__ import annotations

from src.agents.routes import ANY, Route
from src.agents.routes.tasks import with_hub
from src.agents.store import activity
from src.shared.errors import JobError
from src.shared.request import Request

FILTER_TEXT = ("agent", "since", "until", "kind", "workspace_path")
USIZE_MAX = 2**64 - 1


def _one(request: Request, key: str) -> str | None:
    values = request.query.get(key)
    return values[0] if values else None


def activity_filter(request: Request) -> dict:
    """``ActivityFilter`` from the query string; ``limit`` must be a non-negative integer."""
    flt: dict = {key: _one(request, key) for key in FILTER_TEXT}
    limit = _one(request, "limit")
    if limit is not None:
        if not limit.isascii() or not limit.isdigit() or int(limit) > USIZE_MAX:
            raise JobError("limit must be a non-negative integer")
        flt["limit"] = int(limit)
    else:
        flt["limit"] = None
    return flt


def hub_get_activity_view(request: Request) -> list[dict]:
    flt = activity_filter(request)
    return with_hub(lambda hub: activity.get_activity_view(hub, flt))


def hub_get_task_timeline(request: Request) -> dict:
    task_id = _one(request, "task_id")
    if task_id is None:
        raise JobError("task_id is required")
    return with_hub(lambda hub: activity.get_task_timeline(hub, task_id))


ROUTES = (
    Route("GET", "/ca/activity", ANY, hub_get_activity_view),
    Route("GET", "/ca/activity/timeline", ANY, hub_get_task_timeline),
)
