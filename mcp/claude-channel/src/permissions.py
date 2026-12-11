"""The never-auto-approved permission relay (``channels/claude/permissions.rs``).

A ``permission_request`` from Claude Code is recorded as a ``pending`` row on the hub audit
chain (root ``claude_channel_permission``, path = the request id). Only
``resolve_permission_request``, an explicit human action, moves it to ``approved`` or
``quarantined``; the bridge relays a verdict only after that.
"""

from __future__ import annotations

import control_path  # noqa: F401  (puts CA control on sys.path)
from src.agents.store import audit
from src.agents.store.errors import invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

PERMISSION_ROOT = "claude_channel_permission"
PENDING, ALLOWED, DENIED = "pending", "allowed", "denied"


def record_permission_request(hub: Hub, request_id: str, tool_name: str, description: str,
                              input_preview: str) -> None:
    if not trim(request_id):
        raise invalid("permission request_id must not be empty")
    process_json = to_compact(
        {"tool_name": tool_name, "description": description, "input_preview": input_preview})
    audit.record_audit_event(hub, PERMISSION_ROOT, request_id, "request", process_json)


def _latest(hub: Hub, request_id: str, pending_only: bool) -> dict | None:
    """The last audit row for this request (``rfind`` over the chain)."""
    rows = audit.list_audit_events(hub.conn, pending_only)
    for event in reversed(rows):
        if event["root_path"] == PERMISSION_ROOT and event["path"] == request_id:
            return event
    return None


def verdict_from_status(status: str) -> str:
    return {"approved": ALLOWED, "quarantined": DENIED}.get(status, PENDING)


def get_permission_request(hub: Hub, request_id: str) -> str | None:
    """``pending``, ``allowed`` or ``denied``; None when no request was recorded."""
    event = _latest(hub, request_id, pending_only=False)
    return None if event is None else verdict_from_status(event["status"])


def resolve_permission_request(hub: Hub, request_id: str, allow: bool) -> str:
    """A human approves or denies a pending request. The bridge never calls this."""
    event = _latest(hub, request_id, pending_only=True)
    if event is None:
        raise not_found(f"pending Channel permission request {request_id}")
    status = "approved" if allow else "quarantined"
    audit.set_audit_status(hub.conn, event["id"], status)
    return verdict_from_status(status)
