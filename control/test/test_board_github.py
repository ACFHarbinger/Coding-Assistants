"""Board store, GitHub project and branches (ports the Rust tests in ``store/board.rs``,
``store/branch_links.rs`` and ``github/{mod,project,branches}.rs``).

``gh`` never runs: ``github.GH`` is a recorder that answers from canned responses. ``git``
runs for real against a temp repository.
"""

from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import golden_support as g
from src.agents import github
from src.agents.github import branches, project
from src.agents.routes import board as board_routes
from src.agents.routes import branches as branch_routes
from src.agents.store import StoreError, open_hub
from src.agents.store import board as store
from src.agents.store import branch_links
from src.shared.errors import JobError
from src.shared.request import Request


class FakeGh:
    """Answers ``gh`` argv prefixes with canned stdout, or raises ``GhFailed``."""

    def __init__(self, answers: dict[tuple[str, ...], object]) -> None:
        self.answers = answers
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str]) -> str:
        self.calls.append(list(args))
        for prefix, answer in self.answers.items():
            if tuple(args[: len(prefix)]) == prefix:
                if isinstance(answer, Exception):
                    raise answer
                return answer  # type: ignore[return-value]
        raise github.GhFailed("gh failed: unexpected call")


class GhCase(g.TempCaHome, unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        for key in ("CA_GH_PROJECT_OWNER", "CA_GH_PROJECT_NUMBER", "CA_GH_ISSUE_REPO"):
            os.environ.pop(key, None)
        self.gh = FakeGh({})
        patch = mock.patch.object(github, "GH", self.gh)
        patch.start()
        self.addCleanup(patch.stop)
        refuse = mock.patch.object(github, "run_gh", side_effect=AssertionError("real gh"))
        refuse.start()
        self.addCleanup(refuse.stop)


def items_json() -> str:
    return """{"items":[
      {"id":"PVTI_1","title":"Kanban board","status":"Ready","labels":["enhancement"],
       "assignees":["octo", {"login":"cat"}],
       "content":{"number":312,"url":"https://github.com/ACFHarbinger/Coding-Assistants/issues/312","title":"Kanban board"}},
      {"id":"PVTI_2","title":"Mystery","status":"Icebox","content":{"number":1}}
    ]}"""


class ProjectTest(GhCase):
    def test_parse_agent_issue_branch_reads_the_trailing_number(self) -> None:
        self.assertEqual(project.parse_agent_issue_branch("agent/grok-312"), 312)
        self.assertEqual(project.parse_agent_issue_branch("origin/agent/grok-312"), 312)
        self.assertEqual(project.parse_agent_issue_branch("agent/gemini-314-u20"), 314)
        self.assertIsNone(project.parse_agent_issue_branch("main"))
        self.assertIsNone(project.parse_agent_issue_branch("feat/mcp-ableton"))

    def test_gh_json_parses_a_fixture_payload_and_maps_failures(self) -> None:
        self.gh.answers = {("project", "item-list"): '{"items":[]}', ("bad",): "not json",
                           ("down",): github.GhFailed("gh timed out")}
        self.assertEqual(github.gh_json(["project", "item-list"]), {"items": []})
        with self.assertRaisesRegex(StoreError, "^invalid argument: gh JSON parse failed"):
            github.gh_json(["bad"])
        with self.assertRaisesRegex(StoreError, "^invalid argument: gh timed out$"):
            github.gh_json(["down"])

    def test_board_from_items_groups_known_and_unknown_status(self) -> None:
        import json

        board = project.board_from_items("ACFHarbinger", 21, json.loads(items_json())["items"],
                                         [("agent/grok-312", 312)], None)
        ready = next(c for c in board["columns"] if c["name"] == "Ready")
        self.assertEqual(len(ready["cards"]), 1)
        card = ready["cards"][0]
        self.assertEqual(card["issue_number"], 312)
        self.assertEqual(card["linked_branches"], ["agent/grok-312"])
        self.assertEqual(card["url"], "https://github.com/ACFHarbinger/Coding-Assistants/issues/312")
        self.assertEqual(card["github_assignees"], ["octo", "cat"])
        self.assertEqual([c["name"] for c in board["columns"]][-1], "Icebox")
        icebox = board["columns"][-1]["cards"][0]
        self.assertEqual(icebox["url"], "https://github.com/ACFHarbinger/Coding-Assistants/issues/1")

    def test_content_url_synthesizes_pull_requests_without_an_explicit_url(self) -> None:
        self.assertEqual(project._content_url({"number": 99, "repository": "acme/app", "type": "PullRequest"}),
                         "https://github.com/acme/app/pull/99")

    def test_list_project_board_uses_the_configured_project(self) -> None:
        os.environ["CA_GH_PROJECT_OWNER"] = "acme"
        os.environ["CA_GH_PROJECT_NUMBER"] = "7"
        self.gh.answers = {("project", "item-list"): items_json()}
        board = project.list_project_board([])
        self.assertEqual((board["owner"], board["project_number"]), ("acme", 7))
        self.assertEqual(self.gh.calls, [["project", "item-list", "7", "--owner", "acme", "--limit", "400",
                                          "--format", "json"]])

    def test_set_project_item_status_runs_item_edit(self) -> None:
        self.gh.answers = {("project", "item-edit"): ""}
        project.set_project_item_status("https://x/1", "Done")
        self.assertEqual(self.gh.calls, [["project", "item-edit", "21", "--owner", "ACFHarbinger", "--url",
                                          "https://x/1", "--field", "Status", "--value", "Done"]])
        with self.assertRaisesRegex(StoreError, "item url and status are required"):
            project.set_project_item_status(" ", "Done")


class BoardStoreTest(GhCase):
    def test_internal_card_round_trips_and_status_updates(self) -> None:
        with open_hub() as hub:
            card = store.upsert_internal_board_card(hub, "Spike", "Ready", ["grok"], "2026-09-20")
            self.assertEqual(card["kind"], "internal")
            store.set_internal_board_status(hub, card["id"], "In progress")
            listed = store.list_internal_board_cards(hub)
        self.assertEqual(listed[0]["status"], "In progress")
        self.assertEqual(listed[0]["deadline"], "2026-09-20")
        self.assertEqual(listed[0]["roster_assignees"], ["grok"])

    def test_overlay_applies_roster_assignees_to_a_github_card(self) -> None:
        with open_hub() as hub:
            store.set_board_overlay(hub, 312, ["grok"], "2026-10-01")
            board = project.board_from_items("o", 21, [{"id": "PVTI_1", "title": "Kanban", "status": "Ready",
                                                        "content": {"number": 312}}], [], None)
            store.apply_overlays(hub, board)
            card = next(c for c in board["columns"] if c["name"] == "Ready")["cards"][0]
            self.assertEqual((card["roster_assignees"], card["deadline"]), (["grok"], "2026-10-01"))
            # None keeps the stored assignees; an omitted deadline keeps it, an explicit None clears it.
            store.set_board_overlay(hub, 312, None)
            self.assertEqual(hub.conn.execute("SELECT assignees_json, deadline FROM board_overlays").fetchone(),
                             ('["grok"]', "2026-10-01"))
            store.set_board_overlay(hub, 312, [], None)
            self.assertEqual(hub.conn.execute("SELECT assignees_json, deadline FROM board_overlays").fetchone(),
                             ("[]", None))

    def test_internal_cards_merge_into_matching_column(self) -> None:
        with open_hub() as hub:
            store.upsert_internal_board_card(hub, "Hub-only", "Ready", ["human"], None)
            store.upsert_internal_board_card(hub, "Odd", "Someday", [], None)
            board = project.empty_project_board(None)
            store.merge_internal_cards(hub, board)
        ready = next(c for c in board["columns"] if c["name"] == "Ready")
        self.assertEqual((ready["cards"][0]["title"], ready["cards"][0]["kind"]), ("Hub-only", "internal"))
        self.assertEqual(board["columns"][-1]["name"], "Someday")

    def test_github_board_cache_round_trips(self) -> None:
        with open_hub() as hub:
            board = project.empty_project_board(None)
            store.save_github_board_cache(hub, board)
            fetched_at, loaded = store.load_github_board_cache(hub)
        self.assertTrue(fetched_at)
        self.assertEqual(loaded, board)

    def test_missing_internal_card_is_not_found(self) -> None:
        with open_hub() as hub:
            with self.assertRaisesRegex(StoreError, "^not found: internal card nope$"):
                store.set_internal_board_status(hub, "nope", "Done")
            with self.assertRaisesRegex(StoreError, "^not found: internal card nope$"):
                store.set_internal_board_meta(hub, "nope", ["a"])


class BoardRouteTest(GhCase):
    def call(self, fn, body=None, query=None):
        return fn(Request(args=(), query=query or {}, json=body))

    def test_live_board_is_cached_and_merged(self) -> None:
        self.gh.answers = {("project", "item-list"): items_json()}
        self.call(board_routes.hub_create_internal_board_card, {"title": "Hub card", "status": "Ready"})
        self.call(board_routes.hub_set_board_overlay, {"issue_number": 312, "assignees": ["grok"]})
        board = self.call(board_routes.hub_list_project_board)
        self.assertIsNone(board["notice"])
        ready = next(c for c in board["columns"] if c["name"] == "Ready")
        self.assertEqual([c["title"] for c in ready["cards"]], ["Hub card", "Kanban board"])
        self.assertEqual(ready["cards"][1]["roster_assignees"], ["grok"])
        # gh goes down: the cached board comes back, still merged, with a notice.
        self.gh.answers = {("project", "item-list"): github.GhFailed("gh timed out")}
        cached = self.call(board_routes.hub_list_project_board)
        self.assertRegex(cached["notice"], r"^GitHub project unavailable \(invalid argument: gh timed out\)\. "
                                           r"Showing cached board from .+\.$")
        ready = next(c for c in cached["columns"] if c["name"] == "Ready")
        self.assertEqual([c["title"] for c in ready["cards"]], ["Hub card", "Kanban board"])

    def test_move_card(self) -> None:
        card = self.call(board_routes.hub_create_internal_board_card, {"title": "Hub card"})
        self.assertEqual(card["status"], "Backlog")
        self.call(board_routes.hub_move_board_card, {"kind": "internal", "id": card["id"], "status": "Done"})
        with open_hub() as hub:
            self.assertEqual(store.list_internal_board_cards(hub)[0]["status"], "Done")
        self.gh.answers = {("project", "item-edit"): ""}
        self.call(board_routes.hub_move_board_card, {"kind": "github", "id": "PVTI_1", "url": "https://x/1",
                                                     "status": "Done"})
        self.assertEqual(self.gh.calls[-1][:2], ["project", "item-edit"])
        with self.assertRaisesRegex(JobError, "^github cards need an issue url$"):
            self.call(board_routes.hub_move_board_card, {"kind": "github", "id": "PVTI_1", "status": "Done"})
        with self.assertRaisesRegex(JobError, "^status is required$"):
            self.call(board_routes.hub_move_board_card, {"kind": "internal", "id": card["id"], "status": " "})


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.email=u19@test", "-c", "user.name=U19", "-c", "commit.gpgsign=false",
                           *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


class BranchesTest(GhCase):
    def setUp(self) -> None:
        super().setUp()
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        (self.repo / "f").write_text("one")
        git(self.repo, "add", "f")
        git(self.repo, "commit", "-q", "-m", "init")
        git(self.repo, "checkout", "-q", "-b", "agent/cursor-313")
        (self.repo / "f").write_text("two")
        git(self.repo, "commit", "-q", "-am", "link issue")

    def test_collect_lists_local_agent_branch_ahead_of_main(self) -> None:
        found = branches.collect_git_branches(str(self.repo))
        feature = next(b for b in found if b["name"] == "agent/cursor-313")
        self.assertEqual((feature["kind"], feature["inferred_issue"], feature["issue_number"]), ("local", 313, 313))
        self.assertEqual((feature["ahead"], feature["behind"]), (1, 0))
        self.assertIn("link issue", feature["subject"])
        self.assertTrue(any(b["name"] == "main" for b in found))
        self.assertEqual(github.list_issue_branches(str(self.repo)), [("agent/cursor-313", 313)])

    def test_collect_rejects_a_relative_workspace(self) -> None:
        with self.assertRaisesRegex(StoreError, "absolute"):
            branches.collect_git_branches("rel/repo")

    def _branch(self, name: str, issue: int | None) -> dict:
        return {"name": name, "kind": "local", "tip": "abc", "committed_at": 1, "subject": "wip", "ahead": 0,
                "behind": 0, "inferred_issue": issue, "issue_number": issue, "issue_title": None,
                "issue_state": None, "issue_url": None, "override_issue": False}

    def test_attach_prefers_override_and_fills_issue_meta(self) -> None:
        meta = {"title": "Git branches tab", "state": "OPEN", "url": "https://example.test/313"}
        listed = branches.attach_issue_metadata([self._branch("feat/spike", None)], {"feat/spike": 313},
                                                lambda _n: meta)
        self.assertIsNone(listed["notice"])
        row = listed["branches"][0]
        self.assertEqual((row["issue_number"], row["issue_title"], row["override_issue"]),
                         (313, "Git branches tab", True))

    def test_attach_degrades_when_github_is_down(self) -> None:
        def down(_n: int) -> dict:
            raise StoreError("invalid", "gh timed out")

        listed = branches.attach_issue_metadata([self._branch("agent/cursor-313", 313)], {}, down)
        self.assertIn("branch data only", listed["notice"])
        self.assertEqual((listed["branches"][0]["issue_number"], listed["branches"][0]["issue_title"]), (313, None))

    def test_fetch_issue_meta_reads_title_state_url(self) -> None:
        self.gh.answers = {("issue", "view"): '{"title":"Git branches tab","state":"OPEN",'
                                              '"url":"https://github.com/ACFHarbinger/Coding-Assistants/issues/313"}'}
        meta = branches.fetch_issue_meta(313)
        self.assertEqual((meta["title"], meta["state"]), ("Git branches tab", "OPEN"))
        self.assertEqual(self.gh.calls, [["issue", "view", "313", "--repo", "ACFHarbinger/Coding-Assistants",
                                          "--json", "title,state,url"]])

    def test_branch_routes_link_and_unlink(self) -> None:
        self.gh.answers = {("issue", "view"): '{"title":"Spike","state":"OPEN","url":"u"}'}
        ws = str(self.repo)
        listed = branch_routes.hub_set_branch_issue(Request(args=(), query={}, json={
            "workspace": ws, "branch": "main", "issue_number": 9}))
        main = next(b for b in listed["branches"] if b["name"] == "main")
        self.assertEqual((main["issue_number"], main["override_issue"], main["issue_title"]), (9, True, "Spike"))
        listed = branch_routes.hub_set_branch_issue(Request(args=(), query={}, json={
            "workspace": ws, "branch": "main", "issue_number": None}))
        main = next(b for b in listed["branches"] if b["name"] == "main")
        self.assertEqual((main["issue_number"], main["override_issue"]), (None, False))
        got = branch_routes.hub_list_git_branches(Request(args=(), query={"workspace": [ws]}, json=None))
        self.assertEqual({b["name"] for b in got["branches"]}, {"main", "agent/cursor-313"})
        with self.assertRaisesRegex(JobError, "^workspace must be an absolute path$"):
            branch_routes.hub_list_git_branches(Request(args=(), query={"workspace": ["rel"]}, json=None))


class BranchLinkStoreTest(g.TempCaHome, unittest.TestCase):
    def test_set_list_and_clear_a_branch_issue_link(self) -> None:
        ws = "/tmp/ca-u19-ws"
        with open_hub() as hub:
            branch_links.set_branch_issue_link(hub, ws, "feat/spike", 313)
            self.assertEqual(branch_links.list_branch_issue_links(hub, ws), {"feat/spike": 313})
            branch_links.set_branch_issue_link(hub, ws, "feat/spike", None)
            self.assertEqual(branch_links.list_branch_issue_links(hub, ws), {})

    def test_rejects_relative_workspace_and_non_positive_issue(self) -> None:
        with open_hub() as hub:
            with self.assertRaises(StoreError):
                branch_links.set_branch_issue_link(hub, "rel", "main", 1)
            with self.assertRaisesRegex(StoreError, "issue number must be positive"):
                branch_links.set_branch_issue_link(hub, "/abs", "main", 0)


if __name__ == "__main__":
    unittest.main()
