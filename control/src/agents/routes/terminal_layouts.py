"""Terminal grid layout routes, ``/ca/terminal-layouts`` (plan §5 row "terminal grid layouts").

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_list_terminal_grid_layouts`` | ``GET /ca/terminal-layouts`` | ANY |
| ``hub_save_terminal_grid_layout`` | ``POST /ca/terminal-layouts`` ``{name, layout, canvas?}`` | ANY |
| ``hub_load_terminal_grid_layout`` | ``GET /ca/terminal-layouts/layout?name`` | ANY |
| ``hub_delete_terminal_grid_layout`` | ``DELETE /ca/terminal-layouts/layout?name`` | ANY |
| ``hub_export_terminal_grid_layout`` | ``POST /ca/terminal-layouts/export`` ``{path, layout, canvas?}`` | OVERSEER |
| ``hub_import_terminal_grid_layout`` | ``POST /ca/terminal-layouts/import`` ``{path}`` | OVERSEER |

Names may hold spaces and dots, so they travel in the query, not the path. Named layouts stay
under the data root; export and import read or write a path the caller names, so they need the
overseer. A layout may be 256 KiB of compact JSON, so save and export take bodies up to 1 MiB.
The answers keep Tauri's camelCase (``savedAt``, ``paneCount``). See
``store/terminal_layouts.py``.
"""

from __future__ import annotations

from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.store import terminal_layouts as layouts
from src.shared.errors import JobError
from src.shared.request import Request

BASE = "/ca/terminal-layouts"
LAYOUT_BODY_LIMIT = 1024 * 1024
BODY_LIMITS = {("POST", BASE): LAYOUT_BODY_LIMIT, ("POST", f"{BASE}/export"): LAYOUT_BODY_LIMIT}


def _layout_and_canvas(body: dict) -> tuple[object, dict | None]:
    if "layout" not in body:
        raise JobError("layout is required")
    try:
        canvas = layouts.canvas_arg(body.get("canvas"))
    except layouts.LayoutFileError as err:
        raise JobError(str(err)) from err
    return body["layout"], canvas


def _name(request: Request) -> str:
    value = b.query_text(request, "name")
    return "" if value is None else value


def hub_list_terminal_grid_layouts(_request: Request) -> list[dict]:
    return layouts.list_layouts()


def hub_save_terminal_grid_layout(request: Request) -> dict:
    body = b.body_of(request)
    name = b.text_arg(body, "name")
    layout, canvas = _layout_and_canvas(body)
    return layouts.save_layout(name, layout, canvas)


def hub_load_terminal_grid_layout(request: Request) -> dict:
    return layouts.load_layout(_name(request))


def hub_delete_terminal_grid_layout(request: Request) -> None:
    layouts.delete_layout(_name(request))
    return None


def hub_export_terminal_grid_layout(request: Request) -> dict:
    body = b.body_of(request)
    path = b.text_arg(body, "path")
    layout, canvas = _layout_and_canvas(body)
    return layouts.export_layout(path, layout, canvas)


def hub_import_terminal_grid_layout(request: Request) -> dict:
    return layouts.import_layout(b.text_arg(b.body_of(request), "path"))


ROUTES = (
    Route("GET", BASE, ANY, hub_list_terminal_grid_layouts),
    Route("POST", BASE, ANY, hub_save_terminal_grid_layout),
    Route("GET", f"{BASE}/layout", ANY, hub_load_terminal_grid_layout),
    Route("DELETE", f"{BASE}/layout", ANY, hub_delete_terminal_grid_layout),
    Route("POST", f"{BASE}/export", OVERSEER, hub_export_terminal_grid_layout),
    Route("POST", f"{BASE}/import", OVERSEER, hub_import_terminal_grid_layout),
)
