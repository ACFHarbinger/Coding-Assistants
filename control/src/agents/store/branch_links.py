"""Saved branch -> issue links per workspace (``store/branch_links.rs``)."""

from __future__ import annotations

from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute, trim


def list_branch_issue_links(hub: Hub, workspace: str) -> dict[str, int]:
    """``{branch: issue}`` for ``workspace`` (exact text), sorted by branch."""
    rows = hub.conn.execute(
        "SELECT branch, issue_number FROM branch_issue_links WHERE workspace = ? ORDER BY branch", (workspace,)
    ).fetchall()
    links = {branch: issue for branch, issue in rows if isinstance(branch, str) and isinstance(issue, int)}
    return dict(sorted(links.items(), key=lambda pair: pair[0].encode("utf-8")))


def set_branch_issue_link(hub: Hub, workspace: str, branch: str, issue_number: int | None) -> None:
    """Link ``branch`` to an issue, or unlink it with ``None``. Both names are trimmed."""
    workspace = trim(workspace)
    branch = trim(branch)
    if not workspace or not is_absolute(workspace):
        raise invalid("workspace must be an absolute path")
    if not branch or "\0" in branch:
        raise invalid("branch name is required")
    if issue_number is None:
        hub.conn.execute("DELETE FROM branch_issue_links WHERE workspace = ? AND branch = ?", (workspace, branch))
    elif issue_number > 0:
        hub.conn.execute(
            "INSERT INTO branch_issue_links(workspace, branch, issue_number, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(workspace, branch) DO UPDATE SET issue_number = excluded.issue_number, "
            "updated_at = excluded.updated_at",
            (workspace, branch, issue_number, now_rfc3339()),
        )
    else:
        raise invalid("issue number must be positive")
