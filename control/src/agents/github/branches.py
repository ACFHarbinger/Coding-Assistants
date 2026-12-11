"""Local and remote-tracking branches with their issues (``github/branches.rs``).

``git`` lists the branches; ``gh issue view`` (through ``github.GH``) adds each issue's title,
state and URL. When ``gh`` fails for every issue the list keeps the branch data and says so
in ``notice``. A branch's issue is a saved override, else the number in ``agent/<name>-<n>``.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable

from src.agents import github
from src.agents.github.project import DEFAULT_ISSUE_REPO, parse_agent_issue_branch
from src.agents.store.errors import StoreError, invalid

FOR_EACH_REF_FORMAT = (
    "--format=%(refname)%01%(refname:short)%01%(objectname:short)%01%(committerdate:unix)%01%(contents:subject)"
)


class GitFailed(Exception):
    """``git_stdout``'s ``Err(String)``."""


def issue_repo() -> str:
    return os.environ.get("CA_GH_ISSUE_REPO", "").strip() or DEFAULT_ISSUE_REPO


def git_stdout(workspace: str, args: list[str]) -> str:
    try:
        done = subprocess.run(["git", "-C", workspace, *args], stdin=subprocess.DEVNULL, capture_output=True)
    except OSError as error:
        raise GitFailed(f"git unavailable: {error.strerror} (os error {error.errno})") from None
    if done.returncode != 0:
        stderr = done.stderr.decode("utf-8", errors="replace").strip()
        raise GitFailed(f"git failed: {stderr[:200]}")
    return done.stdout.decode("utf-8", errors="replace")


def _parse_i64(text: str) -> int | None:
    body = text[1:] if text[:1] in ("+", "-") else text
    if not body or not all("0" <= c <= "9" for c in body):
        return None
    value = int(text)
    return value if -(2**63) <= value < 2**63 else None


def _resolve_base(workspace: str) -> str | None:
    for candidate in ("main", "master", "origin/main", "origin/master"):
        try:
            git_stdout(workspace, ["rev-parse", "--verify", "--quiet", candidate])
            return candidate
        except GitFailed:
            continue
    return None


def _ahead_behind(workspace: str, base: str, branch: str) -> tuple[int, int]:
    if base == branch:
        return 0, 0
    try:
        raw = git_stdout(workspace, ["rev-list", "--left-right", "--count", f"{base}...{branch}"])
    except GitFailed:
        return 0, 0
    parts = raw.split()
    behind = (_parse_i64(parts[0]) if parts else None) or 0
    ahead = (_parse_i64(parts[1]) if len(parts) > 1 else None) or 0
    return ahead, behind


def _lines(text: str) -> list[str]:
    parts = text.split("\n")
    if parts and parts[-1] == "":
        parts.pop()
    return [p[:-1] if p.endswith("\r") else p for p in parts]


def collect_git_branches(workspace: str) -> list[dict]:
    """Every ``refs/heads`` and ``refs/remotes`` branch, newest commit first. No GitHub calls."""
    if not workspace.startswith("/"):
        raise invalid("workspace must be an absolute path")
    try:
        raw = git_stdout(workspace, ["for-each-ref", FOR_EACH_REF_FORMAT, "refs/heads", "refs/remotes"])
    except GitFailed as error:
        raise invalid(str(error)) from None
    base = _resolve_base(workspace)
    branches = []
    for line in _lines(raw):
        cols = line.split("\x01")
        if len(cols) < 2:
            continue
        refname, name = cols[0], cols[1]
        if not name or name.endswith("/HEAD") or name == "HEAD":
            continue
        ahead, behind = _ahead_behind(workspace, base, name) if base is not None else (0, 0)
        inferred = parse_agent_issue_branch(name)
        branches.append({
            "name": name,
            "kind": "remote" if refname.startswith("refs/remotes/") else "local",
            "tip": cols[2] if len(cols) > 2 else "",
            "committed_at": (_parse_i64(cols[3]) if len(cols) > 3 else None) or 0,
            "subject": cols[4] if len(cols) > 4 else "",
            "ahead": ahead,
            "behind": behind,
            "inferred_issue": inferred,
            "issue_number": inferred,
            "issue_title": None,
            "issue_state": None,
            "issue_url": None,
            "override_issue": False,
        })
    branches.sort(key=lambda b: b["name"])
    branches.sort(key=lambda b: b["committed_at"], reverse=True)
    return branches


def fetch_issue_meta(number: int) -> dict:
    """``{title, state, url}`` of one issue from ``gh issue view``."""
    value = github.gh_json(["issue", "view", str(number), "--repo", issue_repo(), "--json", "title,state,url"])
    get = value.get if isinstance(value, dict) else (lambda _key: None)
    title = get("title")
    title = title.strip() if isinstance(title, str) else ""
    if not title:
        raise invalid(f"issue #{number} has no title")
    state, url = get("state"), get("url")
    return {"title": title, "state": state if isinstance(state, str) else "OPEN",
            "url": url if isinstance(url, str) else ""}


def attach_issue_metadata(branches: list[dict], overrides: dict[str, int],
                          lookup: Callable[[int], dict]) -> dict:
    """``BranchList``: overrides applied, then issue titles where ``lookup`` succeeds."""
    for branch in branches:
        if branch["name"] in overrides:
            branch["issue_number"] = overrides[branch["name"]]
            branch["override_issue"] = True
    metas: dict[int, dict] = {}
    gh_error: str | None = None
    for number in sorted({b["issue_number"] for b in branches if b["issue_number"] is not None}):
        try:
            metas[number] = lookup(number)
        except StoreError as error:
            gh_error = gh_error or str(error)
    for branch in branches:
        meta = metas.get(branch["issue_number"]) if branch["issue_number"] is not None else None
        if meta is not None:
            branch["issue_title"], branch["issue_state"], branch["issue_url"] = meta["title"], meta["state"], meta["url"]
    notice = None
    if not metas and gh_error is not None:
        notice = f"GitHub issues unavailable ({gh_error}). Showing branch data only."
    return {"branches": branches, "notice": notice}


def list_workspace_branches(workspace: str, overrides: dict[str, int]) -> dict:
    return attach_issue_metadata(collect_git_branches(workspace), overrides, fetch_issue_meta)
