"""Git branches and their issues, ``/ca/branches`` (plan §5 row "GitHub board and branches", 2 of 6).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_list_git_branches`` | ``GET /ca/branches?workspace=`` | OVERSEER |
| ``hub_set_branch_issue`` | ``PATCH /ca/branches/issue`` ``{workspace, branch, issue_number}`` | OVERSEER |

Both run ``git`` in the workspace and ``gh issue view`` for titles, so both are OVERSEER.
``issue_number: null`` removes a saved link. Both answer with the workspace's ``BranchList``.
"""

from __future__ import annotations

from src.agents.github import branches
from src.agents.routes import OVERSEER, Route
from src.agents.store import StoreError, open_hub
from src.agents.store import branch_links
from src.shared.errors import JobError
from src.shared.request import Request


def _require_absolute(workspace: object) -> str:
    if not isinstance(workspace, str):
        raise JobError("workspace must be a string")
    if not workspace.startswith("/"):
        raise JobError("workspace must be an absolute path")
    return workspace


def hub_list_git_branches(request: Request) -> dict:
    workspace = _require_absolute(request.q("workspace", None))
    try:
        with open_hub() as hub:
            overrides = branch_links.list_branch_issue_links(hub, workspace)
        return branches.list_workspace_branches(workspace, overrides)
    except StoreError as err:
        raise err.job_error() from err


def hub_set_branch_issue(request: Request) -> dict:
    body = request.body if isinstance(request.json, dict) or request.json is None else None
    if body is None:
        raise JobError("request body must be a JSON object")
    workspace = _require_absolute(body.get("workspace"))
    branch, issue = body.get("branch"), body.get("issue_number")
    if not isinstance(branch, str):
        raise JobError("branch must be a string")
    if issue is not None and (isinstance(issue, bool) or not isinstance(issue, int) or not -(2**63) <= issue < 2**63):
        raise JobError("issue_number must be an integer or null")
    try:
        with open_hub() as hub:
            branch_links.set_branch_issue_link(hub, workspace, branch, issue)
            overrides = branch_links.list_branch_issue_links(hub, workspace)
        return branches.list_workspace_branches(workspace, overrides)
    except StoreError as err:
        raise err.job_error() from err


ROUTES = (
    Route("GET", "/ca/branches", OVERSEER, hub_list_git_branches),
    Route("PATCH", "/ca/branches/issue", OVERSEER, hub_set_branch_issue),
)
