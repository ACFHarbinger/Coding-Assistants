"""Unit tests for the GitHub Project #34 task board CLI and dashboard mirror (#139).

All tests run 100% offline against an in-memory mocked ``gh`` runner: zero
network calls and zero mutations to live GitHub Project #34.
"""

from __future__ import annotations

import io
import json
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import patch

from src.board.cli import main
from src.board.client import (
    FIELD_AGENT,
    FIELD_DASHBOARD_TASK,
    FIELD_HEARTBEAT,
    FIELD_NEXT_ACTION,
    FIELD_NOW,
    FIELD_STATUS,
    STATUS_BLOCKED,
    STATUS_CLAIMED,
    STATUS_DONE,
    STATUS_IN_PROGRESS,
    STATUS_NEEDS_OWNER,
    STATUS_READY,
    STATUS_REVIEW,
    BoardClient,
    BoardConfig,
    BoardError,
    GhResult,
    normalize_agent,
)
from src.board.mirror import mirror_dashboard_tasks


def _fake_field_list_payload() -> dict[str, Any]:
    """Matches the live Project #34 schema (PVT_kwHOAV-XTM4Bmdu9)."""
    return {
        "fields": [
            {
                "id": "PVTSSF_status",
                "name": "Status",
                "type": "ProjectV2SingleSelectField",
                "options": [
                    {"id": "opt_backlog", "name": "Backlog"},
                    {"id": "opt_ready", "name": "Ready"},
                    {"id": "opt_claimed", "name": "Claimed"},
                    {"id": "opt_in_progress", "name": "In progress"},
                    {"id": "opt_blocked", "name": "Blocked"},
                    {"id": "opt_needs_owner", "name": "Needs ACFHarbinger"},
                    {"id": "opt_review", "name": "Review"},
                    {"id": "opt_done", "name": "Done"},
                    {"id": "opt_rejected", "name": "Rejected"},
                ],
            },
            {
                "id": "PVTSSF_agent",
                "name": "Agent",
                "type": "ProjectV2SingleSelectField",
                "options": [
                    {"id": "opt_claude", "name": "Claude"},
                    {"id": "opt_gemini1", "name": "Gemini 1"},
                    {"id": "opt_gemini2", "name": "Gemini 2"},
                    {"id": "opt_kimi", "name": "Kimi"},
                    {"id": "opt_mistral", "name": "Mistral"},
                    {"id": "opt_owner", "name": "ACFHarbinger"},
                ],
            },
            {"id": "PVTF_now", "name": "Now", "type": "ProjectV2Field"},
            {"id": "PVTF_next", "name": "Next action", "type": "ProjectV2Field"},
            {"id": "PVTF_hb", "name": "Heartbeat", "type": "ProjectV2Field"},
            {"id": "PVTF_dashboard", "name": "Dashboard task", "type": "ProjectV2Field"},
        ]
    }


class FakeGh:
    """In-memory mock of the ``gh`` CLI backing Project #34 and repo issues."""

    def __init__(self, *, now: datetime | None = None) -> None:
        self.now = now or datetime(2026, 11, 24, 15, 0, 0, tzinfo=timezone.utc)
        self.project_id = "PVT_kwHOAV-XTM4Bmdu9"
        self.fields_payload = _fake_field_list_payload()
        self.items: list[dict[str, Any]] = []
        self.issues: dict[int, dict[str, Any]] = {}
        self.comments: dict[int, list[dict[str, Any]]] = {}
        self.calls: list[tuple[list[str], str | None]] = []
        self.item_times: dict[str, str] = {}
        self.graphql_calls: list[dict[str, Any]] = []
        self.transient_failures_left = 0
        self._next_issue_num = 200
        self._next_item_num = 1000

    def add_item(
        self,
        issue_number: int,
        *,
        title: str = "Task",
        status: str = STATUS_READY,
        agent: str = "",
        lane: str = "L1 Tooling and judge",
        day: str = "D1",
        now: str = "",
        next_action: str = "",
        heartbeat: str = "",
        dashboard_task: str = "",
        issue_body: str = "",
        issue_state: str = "OPEN",
    ) -> dict[str, Any]:
        item_id = f"PVTI_{issue_number}"
        row = {
            "id": item_id,
            "title": title,
            "status": status,
            "agent": agent,
            "lane": lane,
            "day": day,
            "now": now,
            "next action": next_action,
            "heartbeat": heartbeat,
            "dashboard task": dashboard_task,
            "content": {
                "type": "Issue",
                "number": issue_number,
                "title": title,
                "url": f"https://github.com/ACFHarbinger/Project-Rogue-Play/issues/{issue_number}",
            },
        }
        self.items.append(row)
        self.issues[issue_number] = {
            "number": issue_number,
            "title": title,
            "body": issue_body,
            "state": issue_state,
            "url": row["content"]["url"],
        }
        self.comments.setdefault(issue_number, [])
        return row

    def _option_name(self, field_id: str, option_id: str) -> str:
        for field in self.fields_payload["fields"]:
            if field["id"] == field_id:
                for opt in field.get("options") or []:
                    if opt["id"] == option_id:
                        return opt["name"]
        return option_id

    def _field_name(self, field_id: str) -> str:
        for field in self.fields_payload["fields"]:
            if field["id"] == field_id:
                return field["name"]
        return field_id

    def __call__(self, args: list[str], input_text: str | None = None) -> GhResult:
        self.calls.append((list(args), input_text))
        if self.transient_failures_left > 0:
            self.transient_failures_left -= 1
            return GhResult(1, "", "HTTP 503 Service Unavailable")

        if args[:2] == ["project", "view"]:
            return GhResult(0, json.dumps({"id": self.project_id, "number": 34}))

        if args[:2] == ["project", "field-list"]:
            return GhResult(0, json.dumps(self.fields_payload))

        if args[:2] == ["project", "item-list"]:
            limit = int(args[args.index("--limit") + 1])
            return GhResult(0, json.dumps({"items": self.items[:limit], "totalCount": len(self.items)}))

        if args[:2] == ["project", "item-add"]:
            url = args[args.index("--url") + 1]
            issue_num = int(url.rstrip("/").split("/")[-1])
            self._next_item_num += 1
            item_id = f"PVTI_{self._next_item_num}"
            issue = self.issues.get(issue_num, {"title": f"Issue {issue_num}", "url": url})
            row = {
                "id": item_id,
                "title": issue["title"],
                "status": "",
                "agent": "",
                "lane": "",
                "day": "",
                "now": "",
                "next action": "",
                "heartbeat": "",
                "dashboard task": "",
                "content": {"type": "Issue", "number": issue_num, "title": issue["title"], "url": url},
            }
            self.items.append(row)
            return GhResult(0, json.dumps({"id": item_id, "title": issue["title"]}))

        if args[:2] == ["api", "graphql"]:
            payload = json.loads(input_text or "{}")
            self.graphql_calls.append(payload)
            if "query BoardItemTimes" in payload["query"]:
                nodes = [{"id": key, "updatedAt": self.item_times[key]}
                         if key in self.item_times else None for key in payload["variables"]["ids"]]
                return GhResult(0, json.dumps({"data": {"nodes": nodes}}))
            variables = payload.get("variables") or {}
            item_id = variables.get("itemId")
            target = next((it for it in self.items if it["id"] == item_id), None)
            if target is None:
                return GhResult(0, json.dumps({"errors": [{"message": f"unknown item {item_id}"}]}))
            idx = 0
            while f"f{idx}" in variables:
                fid = variables[f"f{idx}"]
                val = variables[f"v{idx}"]
                fname = self._field_name(fid)
                if fname == FIELD_STATUS:
                    target["status"] = self._option_name(fid, str(val))
                elif fname == FIELD_AGENT:
                    target["agent"] = self._option_name(fid, str(val))
                elif fname == FIELD_NOW:
                    target["now"] = str(val)
                elif fname == FIELD_NEXT_ACTION:
                    target["next action"] = str(val)
                elif fname == FIELD_HEARTBEAT:
                    target["heartbeat"] = str(val)
                elif fname == FIELD_DASHBOARD_TASK:
                    target["dashboard task"] = str(val)
                idx += 1
            return GhResult(0, json.dumps({"data": {"ok": True}}))

        if args[:2] == ["issue", "comment"]:
            issue_num = int(args[2])
            body = args[args.index("--body") + 1]
            self.comments.setdefault(issue_num, []).append(
                {"body": body, "createdAt": self.now.strftime("%Y-%m-%dT%H:%M:%SZ")}
            )
            return GhResult(0, "")

        if args[:2] == ["issue", "view"]:
            issue_num = int(args[2])
            return GhResult(0, json.dumps({"comments": self.comments.get(issue_num, [])}))

        if args[:2] == ["issue", "list"]:
            return GhResult(0, json.dumps(list(self.issues.values())))

        if args[:2] == ["issue", "create"]:
            title = args[args.index("--title") + 1]
            body = args[args.index("--body") + 1]
            self._next_issue_num += 1
            num = self._next_issue_num
            url = f"https://github.com/ACFHarbinger/Project-Rogue-Play/issues/{num}"
            self.issues[num] = {"number": num, "title": title, "body": body, "state": "OPEN", "url": url}
            self.comments[num] = []
            return GhResult(0, url + "\n")

        if args[:2] == ["issue", "close"]:
            num = int(args[2])
            self.issues[num]["state"] = "CLOSED"
            return GhResult(0, "")

        if args[:2] == ["issue", "reopen"]:
            num = int(args[2])
            self.issues[num]["state"] = "OPEN"
            return GhResult(0, "")

        return GhResult(1, "", f"unexpected gh args: {args}")


class BoardClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.base = Path(self._tmp.name)
        self.now = datetime(2026, 11, 24, 15, 0, 0, tzinfo=timezone.utc)
        self.gh = FakeGh(now=self.now)
        self.sleeps: list[float] = []
        self.cfg = BoardConfig(data_dir=self.base / "data")
        self.client = BoardClient(
            self.cfg,
            runner=self.gh,
            now_fn=lambda: self.now,
            sleep_fn=self.sleeps.append,
        )

    def test_gh_timeout_surfaces_without_replaying_request(self) -> None:
        client = BoardClient(self.cfg, sleep_fn=self.sleeps.append)
        with patch("src.board.client.config.subprocess.run",
                   side_effect=subprocess.TimeoutExpired("gh", 30)) as run:
            with self.assertRaisesRegex(BoardError, "timed out after 30 seconds"):
                client.list_items()
        run.assert_called_once()
        self.assertEqual(run.call_args.kwargs["timeout"], 30)
        self.assertEqual(self.sleeps, [])
    def test_large_board_lists_all_items_before_filtering(self) -> None:
        for number in range(1, 306):
            self.gh.add_item(number, agent="Codex" if number == 305 else "")
        rows = self.client.list_items()
        self.assertEqual([row["issue_number"] for row in rows], list(range(1, 306)))
        self.assertEqual(self.client.list_items(agent="codex")[0]["issue_number"], 305)
        self.assertEqual(self.client.ensure_issue_on_board(305)["item_id"], "PVTI_305")
        self.assertFalse(any(args[:2] == ["project", "item-add"] for args, _ in self.gh.calls))
        self.gh.calls.clear()
        self.assertEqual(len(self.client.list_items(limit=200)), 200)
        self.assertEqual(len(self.gh.calls), 1)

    def test_large_board_without_total_count(self) -> None:
        for number in range(401):
            self.gh.add_item(number)

        def legacy_runner(args, input_text):
            response = self.gh(args, input_text)
            return GhResult(0, json.dumps(json.loads(response.stdout)["items"]))

        rows = BoardClient(self.cfg, runner=legacy_runner).list_items()
        self.assertEqual([row["issue_number"] for row in rows], list(range(401)))

    def test_item_times_batch_requests_and_ignore_missing_nodes(self) -> None:
        ids = [f"PVTI_{i}" for i in range(201)]
        self.gh.item_times[ids[-1]] = "2026-12-10T02:03:04Z"
        self.assertEqual(self.client.item_update_times([]), {})
        self.assertEqual(self.client.item_update_times(ids), self.gh.item_times)
        self.assertEqual([len(json.loads(body)["variables"]["ids"]) for _, body in self.gh.calls],
                         [100, 100, 1])

    def test_normalize_agent_aliases(self) -> None:
        self.assertEqual(normalize_agent("gemini-1"), "Gemini 1")
        self.assertEqual(normalize_agent("gemini-a"), "Gemini 1")
        self.assertEqual(normalize_agent("afonso"), "ACFHarbinger")
        self.assertEqual(normalize_agent("grok"), "Grok Bot")

    def test_schema_cache_and_single_batched_graphql_mutation(self) -> None:
        self.gh.add_item(139, title="Task board CLI", status=STATUS_READY)
        res = self.client.start_issue(
            139,
            now_text="Building CLI",
            agent="gemini-1",
            next_action="Run unit tests",
        )
        self.assertEqual(res["status"], STATUS_IN_PROGRESS)
        self.assertEqual(res["agent"], "Gemini 1")
        # All 4 fields (Status, Now, Heartbeat, Agent, Next action = 5) batched into ONE GraphQL request!
        self.assertEqual(len(self.gh.graphql_calls), 1)
        query = self.gh.graphql_calls[0]["query"]
        self.assertIn("u0: updateProjectV2ItemFieldValue", query)
        self.assertIn("u4: updateProjectV2ItemFieldValue", query)
        self.assertTrue(self.cfg.schema_cache_path.is_file())

        # Second client reads from disk cache without calling gh project view / field-list again.
        calls_before = len(self.gh.calls)
        second = BoardClient(self.cfg, runner=self.gh, now_fn=lambda: self.now, sleep_fn=self.sleeps.append)
        second.heartbeat_issue(139, now_text="Still building")
        new_cmds = [args[:2] for args, _ in self.gh.calls[calls_before:]]
        self.assertNotIn(["project", "view"], new_cmds)
        self.assertNotIn(["project", "field-list"], new_cmds)

    def test_claim_win_and_race_loss(self) -> None:
        self.gh.add_item(39, title="Art wiring", status=STATUS_READY)
        win = self.client.claim_issue(39, "gemini-1", now_text="Starting #39")
        self.assertEqual(win["status"], STATUS_CLAIMED)
        self.assertEqual(win["agent"], "Gemini 1")

        # Another agent tries to claim the already-claimed item -> rejected cleanly.
        with self.assertRaises(BoardError) as ctx:
            self.client.claim_issue(39, "kimi")
        self.assertIn("already Claimed by Gemini 1", str(ctx.exception))

        # Simulated tie-break race on issue #143: Kimi posted an earlier comment before Gemini 1.
        self.gh.add_item(143, title="Stitcher v0", status=STATUS_READY)
        self.gh.comments[143].append(
            {"body": "Claimed by Kimi (2026-11-24T14:59:50Z)", "createdAt": "2026-11-24T14:59:50Z"}
        )
        gql_before = len(self.gh.graphql_calls)
        with self.assertRaises(BoardError) as race_ctx:
            self.client.claim_issue(143, "gemini-1")
        self.assertIn("Kimi", str(race_ctx.exception))
        # Loser did NOT overwrite Project #34 fields.
        self.assertEqual(len(self.gh.graphql_calls), gql_before)

    def test_block_done_and_transient_retry(self) -> None:
        self.gh.add_item(139, title="Task board CLI", status=STATUS_IN_PROGRESS, agent="Gemini 1")
        self.gh.transient_failures_left = 2
        blk = self.client.block_issue(139, on="afonso", note="Need live approval")
        self.assertEqual(blk["status"], STATUS_NEEDS_OWNER)
        self.assertEqual(len(self.sleeps), 2)

        blk_other = self.client.block_issue(139, on="ci", note="Flaky runner")
        self.assertEqual(blk_other["status"], STATUS_BLOCKED)

        # done_issue MUST move to Review, never Done.
        done = self.client.done_issue(139, note="Commits ready on agent/gemini", comment=True)
        self.assertEqual(done["status"], STATUS_REVIEW)
        self.assertEqual(self.gh.items[0]["status"], STATUS_REVIEW)
        self.assertTrue(any("Ready for review" in c["body"] for c in self.gh.comments[139]))

    def test_stale_is_read_only_and_detects_missing_and_expired_heartbeats(self) -> None:
        self.gh.add_item(1, title="Fresh", status=STATUS_IN_PROGRESS, agent="Kimi", heartbeat="2026-11-24T14:30:00Z")
        self.gh.add_item(2, title="Old", status=STATUS_IN_PROGRESS, agent="Claude", heartbeat="2026-11-24T11:00:00Z")
        self.gh.add_item(3, title="NoHB", status=STATUS_IN_PROGRESS, agent="Mistral", heartbeat="")
        self.gh.add_item(4, title="ReadyOld", status=STATUS_READY, heartbeat="2026-11-20T00:00:00Z")

        gql_before = len(self.gh.graphql_calls)
        stale = self.client.find_stale(hours=2.0)
        self.assertEqual([row["issue_number"] for row in stale], [2, 3])
        self.assertEqual(stale[0]["stale_reason"], "expired_heartbeat")
        self.assertEqual(stale[0]["age_hours"], 4.0)
        self.assertEqual(stale[1]["stale_reason"], "missing_heartbeat")
        # Strictly zero mutations!
        self.assertEqual(len(self.gh.graphql_calls), gql_before)

    def test_mirror_is_one_way_and_idempotent(self) -> None:
        tasks_path = self.cfg.dashboard_dir / "tasks.json"
        tasks_path.parent.mkdir(parents=True, exist_ok=True)
        dashboard_tasks = [
            {
                "id": "task-uuid-1",
                "title": "Review Verdigris stills",
                "description": "Check hands and eyes.",
                "where": "Review / concepts / mob-1",
                "link": "#/review?worktree=art-lab&library=concepts",
                "created_by": "codex",
                "status": "pending",
                "items": [{"worktree": "art-lab", "root": "concepts", "path": "mob-1/a.png"}],
                "history": [{"status": "pending", "note": ""}],
            },
            {
                "id": "task-uuid-2",
                "title": "Check SFX pack",
                "description": "Ten wav files.",
                "where": "Review / audio",
                "created_by": "kimi",
                "status": "done",
                "history": [{"status": "done", "note": "Sounds good"}],
            },
        ]
        raw_before = json.dumps(dashboard_tasks, indent=2)
        tasks_path.write_text(raw_before, encoding="utf-8")

        # Dry-run writes nothing.
        dry = mirror_dashboard_tasks(self.client, tasks_path=tasks_path, dry_run=True)
        self.assertEqual(len(dry.created), 2)
        self.assertEqual(len(self.gh.issues), 0)

        # First real run creates both issues, closes the done one, and sets Project #34 fields.
        first = mirror_dashboard_tasks(self.client, tasks_path=tasks_path, dry_run=False)
        self.assertEqual(len(first.created), 2)
        self.assertEqual(len(first.updated), 0)
        self.assertEqual(len(first.skipped), 0)
        by_dashboard = {it["dashboard task"]: it for it in self.gh.items}
        self.assertEqual(by_dashboard["task-uuid-1"]["status"], STATUS_NEEDS_OWNER)
        self.assertEqual(by_dashboard["task-uuid-2"]["status"], STATUS_DONE)
        done_num = by_dashboard["task-uuid-2"]["content"]["number"]
        self.assertEqual(self.gh.issues[done_num]["state"], "CLOSED")

        # Second run with unchanged tasks.json is a 100% no-op!
        gql_before = len(self.gh.graphql_calls)
        second = mirror_dashboard_tasks(self.client, tasks_path=tasks_path, dry_run=False)
        self.assertEqual(len(second.created), 0)
        self.assertEqual(len(second.updated), 0)
        self.assertEqual(len(second.skipped), 2)
        self.assertEqual(len(self.gh.graphql_calls), gql_before)

        # Transition task-uuid-2 to rejected -> reopens issue, sets Ready, posts rejection note.
        dashboard_tasks[1]["status"] = "rejected"
        dashboard_tasks[1]["history"].append({"status": "rejected", "note": "Click too loud"})
        tasks_path.write_text(json.dumps(dashboard_tasks, indent=2), encoding="utf-8")
        third = mirror_dashboard_tasks(self.client, tasks_path=tasks_path, dry_run=False)
        self.assertEqual(len(third.updated), 1)
        self.assertEqual(self.gh.issues[done_num]["state"], "OPEN")
        self.assertEqual(by_dashboard["task-uuid-2"]["status"], STATUS_READY)
        self.assertTrue(any("Click too loud" in c["body"] for c in self.gh.comments[done_num]))

        # tasks.json was never written back by mirror_dashboard_tasks.
        self.assertIn("Click too loud", tasks_path.read_text(encoding="utf-8"))

    def test_cli_dispatch_and_error_exit(self) -> None:
        self.gh.add_item(139, title="Board CLI", status=STATUS_READY, day="D1")
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["--json", "list", "--ready"], client=self.client)
        self.assertEqual(code, 0)
        parsed = json.loads(out.getvalue())
        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0]["issue_number"], 139)

        err = io.StringIO()
        with redirect_stderr(err):
            bad = main(["start", "9999", "--now", "Missing"], client=self.client)
        self.assertEqual(bad, 1)
        self.assertIn("#9999", err.getvalue())


if __name__ == "__main__":
    unittest.main()
