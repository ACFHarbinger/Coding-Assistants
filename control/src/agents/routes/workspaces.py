"""Saved workspace routes, ``/ca/workspaces`` (plan §5 row "workspaces", 3 commands).

| Tauri command | Route |
| --- | --- |
| ``hub_list_workspaces`` | ``GET /ca/workspaces`` |
| ``hub_save_workspace`` | ``POST /ca/workspaces`` ``{id?, name, path, link_session_id?}`` |
| ``hub_delete_workspace`` | ``DELETE /ca/workspaces/{id}`` |

Saving creates or updates (by ``id``, else by ``path``), so it answers 200 with the record.
A leading ``~`` in ``path`` expands to ``$HOME`` first, as the Tauri command did.
"""

from __future__ import annotations

import os

from src.agents.routes import ANY, Route
from src.agents.store import StoreError, open_hub, workspaces
from src.shared.errors import JobError
from src.shared.request import Request


def expand_tilde(path: str) -> str:
    """``core::workspace::expand_tilde``: ``~`` and ``~/...`` only, when ``HOME`` is set."""
    home = os.environ.get("HOME")
    if home is not None:
        if path.startswith("~/"):
            return os.path.join(home, path[2:])  # PathBuf::join: an absolute rest replaces home
        if path == "~":
            return home
    return path


def _opt_text(body: dict, key: str) -> str | None:
    value = body.get(key)
    if value is not None and not isinstance(value, str):
        raise JobError(f"{key} must be a string or null")
    return value


def hub_list_workspaces(_request: Request) -> list[dict]:
    try:
        with open_hub() as hub:
            return workspaces.list_workspaces(hub)
    except StoreError as err:
        raise err.job_error() from err


def hub_save_workspace(request: Request) -> dict:
    body = request.body
    if not isinstance(body, dict):
        raise JobError("request body must be a JSON object")
    for key in ("name", "path"):
        if not isinstance(body.get(key), str):
            raise JobError(f"{key} must be a string")
    try:
        with open_hub() as hub:
            return workspaces.save_workspace(
                hub,
                _opt_text(body, "id"),
                body["name"],
                expand_tilde(body["path"]),
                _opt_text(body, "link_session_id"),
            )
    except StoreError as err:
        raise err.job_error() from err


def hub_delete_workspace(request: Request) -> None:
    try:
        with open_hub() as hub:
            workspaces.delete_workspace(hub, request.args[0] or "")
    except StoreError as err:
        raise err.job_error() from err
    return None


ROUTES = (
    Route("GET", "/ca/workspaces", ANY, hub_list_workspaces),
    Route("POST", "/ca/workspaces", ANY, hub_save_workspace),
    Route("DELETE", "/ca/workspaces/{id}", ANY, hub_delete_workspace),
)
