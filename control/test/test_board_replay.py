"""Replays the ``board`` family of ``store_work/_script.json`` through the board and branch routes.

As in the recorder, ``gh`` is never called: listing the board takes the "GitHub project
unavailable" branch with the script's ``github_error`` text, and ``hub_set_branch_issue``
is compared on its store half (the saved links; the git and ``gh`` half is replaced).
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

import golden_support as g
from src.agents import github
from src.agents.github import project
from src.agents.routes import branches as branch_routes
from src.agents.store import StoreError, open_hub
from src.agents.store import board as store
from src.shared.errors import JobError
from src.shared.request import Request
from test_schedule_replay import compare_family, route

FAMILY = "board"
COMMANDS = {
    "hub_list_project_board": ("GET", "/ca/board"),
    "hub_create_internal_board_card": ("POST", "/ca/board/cards"),
    "hub_move_board_card": ("POST", "/ca/board/cards/move"),
    "hub_set_board_overlay": ("PATCH", "/ca/board/overlay"),
    "hub_set_branch_issue": ("PATCH", "/ca/branches/issue"),
}


class FixtureGhError(StoreError):
    """The recorder formats ``github_error`` as is, without ``HubError``'s prefix."""

    def __str__(self) -> str:
        return self.message


def no_gh(args: list[str]) -> str:
    raise AssertionError(f"gh called: {args}")


class BoardFamilyReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        for key in ("CA_GH_PROJECT_OWNER", "CA_GH_PROJECT_NUMBER", "CA_GH_ISSUE_REPO"):
            os.environ.pop(key, None)
        self.published: list[tuple[str, object]] = []
        publish = mock.patch("src.agents.events.publish", side_effect=lambda t, p: self.published.append((t, p)) or 0)
        publish.start()
        self.addCleanup(publish.stop)
        gh = mock.patch.object(github, "GH", no_gh)
        gh.start()
        self.addCleanup(gh.stop)

    def _prepare(self, cx: g.ReplayContext) -> None:
        os.environ["CA_HOME"] = str(cx.home)

    def dispatch(self, cx: g.ReplayContext, cmd: str, payload: dict) -> object:
        if cmd == "setup.save_github_board_cache":
            with open_hub() as hub:
                store.save_github_board_cache(hub, project.board_from_json(payload["board"]))
            return None
        if cmd not in COMMANDS:
            raise g.NotPorted(cmd)
        method, path = COMMANDS[cmd]
        query, body, patches = {}, payload, []
        if cmd == "hub_list_project_board":
            body = None
            if payload["workspace"] is not None:
                query = {"workspace": [payload["workspace"]]}
            failure = FixtureGhError("invalid", payload["github_error"])
            patches.append(mock.patch.object(project, "list_project_board", side_effect=failure))
        if cmd == "hub_set_branch_issue":
            patches.append(mock.patch.object(branch_routes.branches, "list_workspace_branches",
                                             side_effect=lambda _workspace, overrides: overrides))
        for p in patches:
            p.start()
        try:
            return route(method, path).call(Request(args=(), query=query, json=body))
        except JobError as err:
            raise g.CommandError(str(err)) from err
        finally:
            for p in patches:
                p.stop()

    def test_board_family_matches_fixtures_byte_for_byte(self) -> None:
        result = g.StoreWorkReplay(self.dispatch).run(FAMILY, prepare=self._prepare)
        self.assertEqual(compare_family(self, FAMILY, result, set(COMMANDS)), 21)
        self.assertEqual(self.published, [])


if __name__ == "__main__":
    unittest.main()
