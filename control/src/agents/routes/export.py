"""Export routes, ``/ca/export`` (plan §5 row "messaging").

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_export_markdown`` | ``POST /ca/export/markdown`` | OVERSEER |
| ``hub_export_markdown_git`` | ``POST /ca/export/markdown-git`` ``{message?}`` | OVERSEER |
| ``hub_data_dir`` | ``GET /ca/export/data-dir`` | ANY |

Both exports write ``<data dir>/markdown/shared_memory.md`` and refuse with
"export is disabled by orchestration policy" (400, a plain command error in Rust; 403 stays
for role refusals) while ``orchestration.export_enabled`` is false. The git export runs ``git`` (OVERSEER, plan §5) and commits only when that folder is
inside a work tree; otherwise ``committed`` is false and ``detail`` says why.
"""

from __future__ import annotations

from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes import _p6_body as b
from src.agents.store import exports
from src.shared.errors import JobError
from src.shared.request import Request


def _require_enabled() -> None:
    if not exports.export_enabled():
        raise JobError(exports.DISABLED)


def hub_export_markdown(_request: Request) -> str:
    _require_enabled()
    return b.with_hub(lambda hub: str(exports.export_markdown(hub)))


def hub_export_markdown_git(request: Request) -> dict:
    message = b.opt_text(b.body(request), "message")
    _require_enabled()
    return b.with_hub(lambda hub: exports.export_markdown_git(hub, None, message))


def hub_data_dir(_request: Request) -> str:
    return b.with_hub(lambda hub: str(hub.data_dir))


ROUTES = (
    Route("POST", "/ca/export/markdown", OVERSEER, hub_export_markdown),
    Route("POST", "/ca/export/markdown-git", OVERSEER, hub_export_markdown_git),
    Route("GET", "/ca/export/data-dir", ANY, hub_data_dir),
)
