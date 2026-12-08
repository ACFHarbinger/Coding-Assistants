"""Settings HTTP adapter for cloud upload switches.

Provides:
- GET /settings/cloud: Read cloud settings (overseer only, partner 403)
- PUT /settings/cloud: Update cloud settings (overseer only, partner 403)

The handler checks:
- GET: requires the overseer role; partners get 403 (RP-15F)
- PUT: requires overseer role, partner gets 403
"""

from __future__ import annotations

from src.artlab.settings import get_cloud_settings_handler, put_cloud_settings_handler
from src.shared.errors import JobError


def handle(handler, method, path):
    """Handle settings routes.

    Args:
        handler: The request handler
        method: HTTP method
        path: The request path

    Returns:
        True if the request was handled, False otherwise
    """
    if path != "/settings/cloud":
        return False

    # Here, not at the top: the server package imports this module while it loads.
    from src.server.accounts import audit, require_role

    # Authentication is handled by handler.account being set in _dispatch
    # If not authenticated, it will fail before reaching here

    if method == "GET":
        # Reads are overseer-only too; partners get 403 like on PUT.
        if handler.account is None:
            handler._send(401, {"ok": False, "error": "Authentication required"})
            return True

        handler.privileged_action = f"{method} {path}"
        try:
            require_role(handler.account)
        except JobError:
            handler._send(403, {"ok": False, "error": "Overseer role required"})
            return True

        audit(handler.account["name"], handler.privileged_action, "attempt")

        status, body = get_cloud_settings_handler(handler)
        handler._send(status, body)
        return True

    if method == "PUT":
        # Write requires overseer role
        if handler.account is None:
            handler._send(401, {"ok": False, "error": "Authentication required"})
            return True

        # Check for overseer role
        handler.privileged_action = f"{method} {path}"
        try:
            require_role(handler.account)
        except JobError:
            handler._send(403, {"ok": False, "error": "Overseer role required"})
            return True

        audit(handler.account["name"], handler.privileged_action, "attempt")

        body = handler._read_json()
        status, response = put_cloud_settings_handler(handler, body)
        if status < 400:
            audit(handler.account["name"], handler.privileged_action, "success")
        handler._send(status, response)
        return True

    return False
