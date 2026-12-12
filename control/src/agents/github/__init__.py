"""GitHub (``gh``) and git helpers for the board and branches (``crates/hub/src/github``).

Explicit argv, never a shell. Every ``gh`` call goes through ``GH`` (default ``run_gh``), so
tests replace it with recorded responses and nothing reaches the network. ``git`` runs for
real, against the workspace a route names.

| Module | Rust |
| --- | --- |
| ``project`` | ``github/project.rs``: the Project v2 board, card moves |
| ``branches`` | ``github/branches.rs``: local and remote branches, issue titles |
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable

from src.agents.store.errors import invalid

GH_TIMEOUT = 25.0


class GhFailed(Exception):
    """``run_gh``'s ``Err(String)``."""


def run_gh(args: list[str]) -> str:
    """``gh <args>``; stdout on success, ``GhFailed`` with Rust's text otherwise."""
    try:
        done = subprocess.run(["gh", *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=GH_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise GhFailed("gh timed out") from None
    except OSError as error:
        raise GhFailed(f"gh unavailable: {error.strerror} (os error {error.errno})") from None
    if done.returncode != 0:
        stderr = done.stderr.decode("utf-8", errors="replace").strip()
        raise GhFailed(f"gh failed: {stderr[:240]}")
    return done.stdout.decode("utf-8", errors="replace")


# The gh transport every helper uses. Tests replace it.
GH: Callable[[list[str]], str] = run_gh


def gh_text(args: list[str]) -> str:
    """``run_gh`` with its error as ``StoreError`` invalid (``map_err(HubError::Invalid)``)."""
    try:
        return GH(list(args))
    except GhFailed as error:
        raise invalid(str(error)) from None


def gh_json(args: list[str]) -> object:
    stdout = gh_text(args)
    try:
        return json.loads(stdout)
    except ValueError as error:
        raise invalid(f"gh JSON parse failed: {error}") from None


def list_issue_branches(workspace: str) -> list[tuple[str, int]]:
    """Local and remote-tracking branches named ``agent/<name>-<issue>``, with the issue."""
    from src.agents.github.project import parse_agent_issue_branch

    if not workspace.startswith("/"):
        return []
    try:
        done = subprocess.run(
            ["git", "-C", workspace, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes"],
            stdin=subprocess.DEVNULL, capture_output=True,
        )
    except OSError:
        return []
    out = []
    for line in done.stdout.decode("utf-8", errors="replace").split("\n"):
        name = line.strip()
        issue = parse_agent_issue_branch(name)
        if issue is not None:
            out.append((name, issue))
    return out
