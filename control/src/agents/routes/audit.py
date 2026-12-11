"""Audit review routes, ``/ca/audit`` (plan §5 rows "messaging" and "settings").

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_list_audit_events`` | ``GET /ca/audit?pending_only=`` | OVERSEER |
| ``hub_approve_audit`` | ``POST /ca/audit/{id}/approve`` | OVERSEER |
| ``hub_quarantine_audit`` | ``POST /ca/audit/{id}/quarantine`` | OVERSEER |
| ``settings_list_audit_events`` | ``GET /ca/settings/audit-events`` | OVERSEER |

The audit chain is the overseer's record (plan §5), so reading it is OVERSEER too. A status
change is outside the hash and never breaks the chain; setting the same status again
succeeds. The settings list is the rows whose ``root_path`` is ``settings``.
"""

from __future__ import annotations

from src.agents.routes import OVERSEER, Route
from src.agents.routes import _p6_body as b
from src.agents.store import audit
from src.shared.request import Request


def hub_list_audit_events(request: Request) -> list[dict]:
    pending_only = bool(b.query_bool(request, "pending_only"))
    return b.with_hub(lambda hub: audit.list_audit_events(hub.conn, pending_only))


def _set_status(request: Request, status: str) -> None:
    event_id = request.args[0]
    b.with_hub(lambda hub: audit.set_audit_status(hub.conn, event_id, status))
    return None


def hub_approve_audit(request: Request) -> None:
    return _set_status(request, "approved")


def hub_quarantine_audit(request: Request) -> None:
    return _set_status(request, "quarantined")


def settings_list_audit_events(_request: Request) -> list[dict]:
    return b.with_hub(lambda hub: audit.list_settings_audit_events(hub.conn))


ROUTES = (
    Route("GET", "/ca/audit", OVERSEER, hub_list_audit_events),
    Route("POST", "/ca/audit/{id}/approve", OVERSEER, hub_approve_audit),
    Route("POST", "/ca/audit/{id}/quarantine", OVERSEER, hub_quarantine_audit),
    Route("GET", "/ca/settings/audit-events", OVERSEER, settings_list_audit_events),
)
