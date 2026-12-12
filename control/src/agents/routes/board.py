"""The Kanban board, ``/ca/board`` (plan §5 row "GitHub board and branches", 4 of 6 commands).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_list_project_board`` | ``GET /ca/board?workspace=`` | OVERSEER |
| ``hub_create_internal_board_card`` | ``POST /ca/board/cards`` ``{title, status?, assignees?, deadline?}`` | ANY |
| ``hub_move_board_card`` | ``POST /ca/board/cards/move`` ``{kind, id, url?, status}`` | OVERSEER |
| ``hub_set_board_overlay`` | ``PATCH /ca/board/overlay`` ``{kind?, id?, issue_number?, assignees?, deadline?}`` | ANY |

Listing runs ``gh project item-list`` (and ``git`` in ``workspace`` when it is absolute) and
moving a GitHub card runs ``gh project item-edit``, so both are OVERSEER (plan §5: a route
that runs a process). When ``gh`` fails the list falls back to the cached board, or to an
empty one, and says why in ``notice``. Overlays and internal cards are always merged in.
"""

from __future__ import annotations

from src.agents import github
from src.agents.github import project
from src.agents.routes import ANY, OVERSEER, Route
from src.agents.store import StoreError, open_hub
from src.agents.store import board as store
from src.shared.errors import JobError
from src.shared.request import Request


def _body(request: Request) -> dict:
    if request.json is not None and not isinstance(request.json, dict):
        raise JobError("request body must be a JSON object")
    return request.body


def _text(body: dict, key: str, *, optional: bool = False) -> str | None:
    value = body.get(key)
    if value is None and optional:
        return None
    if not isinstance(value, str):
        raise JobError(f"{key} must be a string" + (" or null" if optional else ""))
    return value


def _names(body: dict, key: str) -> list[str] | None:
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise JobError(f"{key} must be a list of strings or null")
    return value


def list_board(workspace: str | None) -> dict:
    """``hub_list_project_board``: live board (cached on success), else cache, else empty."""
    linked = github.list_issue_branches(workspace) if workspace and workspace.startswith("/") else []
    try:
        with open_hub() as hub:
            try:
                board = project.list_project_board(linked)
            except StoreError as error:
                try:
                    cached = store.load_github_board_cache(hub)
                except StoreError:
                    cached = None
                if cached is not None:
                    fetched_at, board = cached
                    board["notice"] = f"GitHub project unavailable ({error}). Showing cached board from {fetched_at}."
                else:
                    board = project.empty_project_board(
                        f"GitHub project unavailable ({error}). Showing Hub-only cards.")
            else:
                try:
                    store.save_github_board_cache(hub, board)
                except Exception:  # noqa: BLE001 - `let _ =`
                    pass
            store.apply_overlays(hub, board)
            store.merge_internal_cards(hub, board)
            return board
    except StoreError as err:
        raise err.job_error() from err


def hub_list_project_board(request: Request) -> dict:
    return list_board(request.q("workspace", None))


def hub_move_board_card(request: Request) -> None:
    body = _body(request)
    kind, card_id, status = _text(body, "kind"), _text(body, "id"), _text(body, "status")
    url = _text(body, "url", optional=True)
    if not status.strip():
        raise JobError("status is required")
    try:
        if kind == "internal":
            with open_hub() as hub:
                store.set_internal_board_status(hub, card_id, status)
            return None
        if url is None:
            raise JobError("github cards need an issue url")
        project.set_project_item_status(url, status)
    except StoreError as err:
        raise err.job_error() from err
    return None


def hub_create_internal_board_card(request: Request) -> dict:
    body = _body(request)
    title = _text(body, "title")
    status = _text(body, "status", optional=True)
    deadline = _text(body, "deadline", optional=True)
    assignees = _names(body, "assignees") or []
    try:
        with open_hub() as hub:
            return store.upsert_internal_board_card(hub, title, "Backlog" if status is None else status, assignees,
                                                    deadline)
    except StoreError as err:
        raise err.job_error() from err


def hub_set_board_overlay(request: Request) -> None:
    body = _body(request)
    kind, card_id = _text(body, "kind", optional=True), _text(body, "id", optional=True)
    deadline = _text(body, "deadline", optional=True)
    assignees = _names(body, "assignees")
    issue = body.get("issue_number")
    if issue is not None and (isinstance(issue, bool) or not isinstance(issue, int) or not -(2**63) <= issue < 2**63):
        raise JobError("issue_number must be an integer or null")
    try:
        with open_hub() as hub:
            if kind == "internal":
                if card_id is None:
                    raise JobError("internal cards need an id")
                store.set_internal_board_meta(hub, card_id, assignees, deadline)
                return None
            if issue is None:
                raise JobError("github cards need an issue number")
            store.set_board_overlay(hub, issue, assignees, deadline)
    except StoreError as err:
        raise err.job_error() from err
    return None


ROUTES = (
    Route("GET", "/ca/board", OVERSEER, hub_list_project_board),
    Route("POST", "/ca/board/cards", ANY, hub_create_internal_board_card),
    Route("POST", "/ca/board/cards/move", OVERSEER, hub_move_board_card),
    Route("PATCH", "/ca/board/overlay", ANY, hub_set_board_overlay),
)
