"""Schedule, board and branch routes over HTTP: roles, bodies and refusals.

The server binds 127.0.0.1 port 0. ``systemctl`` and ``gh`` are replaced, so a partner's 403
and an overseer's call never reach a real process outside git.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

from src.agents import github, schedule_trigger
from src.agents.store import open_hub
from src.server import accounts
from support import ServerCase
from test_board_github import FakeGh, items_json
from test_schedule_trigger import FakeRunner

CREATE_ARGS = {"name": "nightly", "instruction": "Keep files small", "target": {"kind": "team"},
               "workspace": "/tmp/ws", "fire_at": "2026-10-20T00:00:00Z", "max_attempts": 3}
NO_BUDGET = {"credit_allowance": None, "credit_spent": 0.0, "stop_on_quota_exhausted": False}

OVERSEER_ONLY = [
    ("POST", "/ca/schedule/tick", {}),
    ("GET", "/ca/schedule/trigger", None),
    ("POST", "/ca/schedule/trigger/install", {"interval_minutes": 5, "workspace": "/tmp"}),
    ("POST", "/ca/schedule/trigger/remove", {}),
    ("GET", "/ca/board", None),
    ("POST", "/ca/board/cards/move", {"kind": "internal", "id": "x", "status": "Done"}),
    ("GET", "/ca/branches?workspace=/tmp", None),
    ("PATCH", "/ca/branches/issue", {"workspace": "/tmp", "branch": "main", "issue_number": 1}),
]


class Refuse:
    def run(self, program, args):
        raise AssertionError(f"process run: {program} {args}")


class ScheduleRoutesTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        for target, value in ((schedule_trigger, "RUNNER"), (github, "GH")):
            patch = mock.patch.object(target, value, Refuse() if value == "RUNNER" else Refuse().run)
            patch.start()
            self.addCleanup(patch.stop)
        # Unit files, should a later test install, land in a temp dir and never in ~/.config.
        xdg = tempfile.TemporaryDirectory(prefix="ca-xdg-")
        self.addCleanup(xdg.cleanup)
        env = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": xdg.name})
        env.start()
        self.addCleanup(env.stop)
        for key in ("CA_GH_PROJECT_OWNER", "CA_GH_PROJECT_NUMBER", "CA_GH_ISSUE_REPO"):
            os.environ.pop(key, None)
        self.xdg = Path(xdg.name)
        self.overseer = accounts.bootstrap_overseer("cross")
        self.partner = accounts.save_account("pat", "partner")["token"]
        self.start()

    def test_partner_is_refused_on_every_overseer_route(self) -> None:
        for method, path, body in OVERSEER_ONLY:
            with self.subTest(path=path):
                status, _, payload = self.call(method, path, body, token=self.partner)
                self.assertEqual((status, payload), (403, {"error": "overseer role required"}))

    def test_schedule_create_list_get_cancel(self) -> None:
        status, _, task = self.call("POST", "/ca/schedule/tasks", {"args": CREATE_ARGS}, token=self.partner)
        self.assertEqual(status, 200, task)
        self.assertEqual((task["created_by"], task["status"]), ("human", "scheduled"))
        status, _, listed = self.call("GET", "/ca/schedule/tasks", token=self.partner)
        self.assertEqual([t["id"] for t in listed], [task["id"]])
        status, _, fetched = self.call("GET", f"/ca/schedule/tasks/{task['id']}", token=self.partner)
        self.assertEqual(fetched, task)
        status, _, missing = self.call("GET", "/ca/schedule/tasks/nope", token=self.partner)
        self.assertEqual((status, missing), (200, None))
        status, _, cancelled = self.call("POST", f"/ca/schedule/tasks/{task['id']}/cancel", {}, token=self.partner)
        self.assertEqual(cancelled["status"], "cancelled")
        status, _, error = self.call("POST", "/ca/schedule/tasks/nope/cancel", {}, token=self.partner)
        self.assertEqual((status, error), (404, {"error": "not found: nope"}))

    def test_schedule_create_records_the_caller_and_refuses_bad_args(self) -> None:
        status, _, task = self.call("POST", "/ca/schedule/tasks", {"args": CREATE_ARGS, "caller_agent_id": "grok"},
                                    token=self.partner)
        self.assertEqual(task["created_by"], "grok")
        status, _, error = self.call("POST", "/ca/schedule/tasks", {"args": dict(CREATE_ARGS, name=" ")},
                                     token=self.partner)
        self.assertEqual((status, error), (400, {"error": "invalid argument: schedule name must not be empty"}))
        status, _, error = self.call("POST", "/ca/schedule/tasks", {}, token=self.partner)
        self.assertEqual(status, 400)

    def test_schedule_create_refuses_non_finite_budgets_before_any_row(self) -> None:
        base = json.dumps({"args": dict(CREATE_ARGS, budget=dict(NO_BUDGET, credit_allowance=0.0))})
        for literal in ("NaN", "Infinity", "-Infinity", "1e999", "1" + "0" * 400):
            for key in ("credit_allowance", "credit_spent"):
                with self.subTest(key=key, literal=literal[:12]):
                    old = '"credit_allowance": 0.0' if key == "credit_allowance" else '"credit_spent": 0.0'
                    body = base.replace(old, f'"{key}": {literal}')
                    self.assertNotEqual(body, base)
                    status, _, error = self.call("POST", "/ca/schedule/tasks", body.encode(), token=self.partner)
                    self.assertEqual((status, error),
                                     (400, {"error": f"invalid argument: args.budget.{key} must be a finite number"
                                                     + (" or null" if key == "credit_allowance" else "")}))
        status, _, listed = self.call("GET", "/ca/schedule/tasks", token=self.partner)
        self.assertEqual(listed, [])
        with open_hub() as hub:
            self.assertEqual(hub.conn.execute("SELECT COUNT(*) FROM audit_events").fetchone()[0], 0)

    def test_overseer_tick_runs_the_shared_tick(self) -> None:
        status, _, summary = self.call("POST", "/ca/schedule/tick", {}, token=self.overseer)
        self.assertEqual((status, summary), (200, {"outcomes": []}))

    def test_board_card_routes_for_any_role(self) -> None:
        status, _, card = self.call("POST", "/ca/board/cards", {"title": "Hub card", "assignees": ["grok"]},
                                    token=self.partner)
        self.assertEqual((status, card["kind"], card["status"]), (200, "internal", "Backlog"))
        status, _, _ = self.call("PATCH", "/ca/board/overlay", {"kind": "internal", "id": card["id"],
                                                                "deadline": "2026-12-31"}, token=self.partner)
        self.assertEqual(status, 200)
        status, _, error = self.call("PATCH", "/ca/board/overlay", {"kind": "github"}, token=self.partner)
        self.assertEqual((status, error), (400, {"error": "github cards need an issue number"}))
        status, _, error = self.call("POST", "/ca/board/cards", {"title": "  "}, token=self.partner)
        self.assertEqual((status, error), (400, {"error": "invalid argument: title is required"}))

    def test_overseer_installs_reads_and_removes_the_trigger_over_http(self) -> None:
        runner = FakeRunner()
        ca_bin = self.xdg / "ca"
        ca_bin.write_text("#!/bin/sh\n")
        ca_bin.chmod(0o755)
        with mock.patch.object(schedule_trigger, "RUNNER", runner):
            status, _, installed = self.call("POST", "/ca/schedule/trigger/install",
                                             {"ca_bin": str(ca_bin), "interval_minutes": 5,
                                              "workspace": str(self.xdg)}, token=self.overseer)
            self.assertEqual(status, 200, installed)
            self.assertTrue(installed["enabled"])
            self.assertTrue(installed["service_path"].startswith(str(self.xdg / "systemd/user")))
            status, _, read = self.call("GET", "/ca/schedule/trigger", token=self.overseer)
            self.assertTrue((status, read["installed"]) == (200, True), read)
            status, _, removed = self.call("POST", "/ca/schedule/trigger/remove", {}, token=self.overseer)
            self.assertEqual((status, removed["installed"]), (200, False))
        self.assertTrue(all(call.startswith("systemctl --user") for call in runner.calls))
        self.assertEqual(list((self.xdg / "systemd/user").iterdir()), [])

    def test_overseer_board_and_branch_routes_over_http(self) -> None:
        gh = FakeGh({("project", "item-list"): items_json(), ("project", "item-edit"): "",
                     ("issue", "view"): '{"title":"Spike","state":"OPEN","url":"u"}'})
        with mock.patch.object(github, "GH", gh):
            status, _, board = self.call("GET", "/ca/board", token=self.overseer)
            self.assertEqual(status, 200, board)
            self.assertIn("Kanban board", [c["title"] for col in board["columns"] for c in col["cards"]])
            status, _, card = self.call("POST", "/ca/board/cards", {"title": "Hub card"}, token=self.overseer)
            status, _, _ = self.call("POST", "/ca/board/cards/move",
                                     {"kind": "internal", "id": card["id"], "status": "Done"}, token=self.overseer)
            self.assertEqual(status, 200)
            status, _, _ = self.call("POST", "/ca/board/cards/move",
                                     {"kind": "github", "id": "PVTI_1", "url": "https://x/1", "status": "Done"},
                                     token=self.overseer)
            self.assertEqual((status, gh.calls[-1][:2]), (200, ["project", "item-edit"]))
            repo = self.xdg / "repo"
            repo.mkdir()
            for args in (["init", "-q", "-b", "main"], ["commit", "-q", "--allow-empty", "-m", "init"]):
                subprocess.run(["git", "-c", "user.email=u@test", "-c", "user.name=U", "-c", "commit.gpgsign=false",
                                *args], cwd=repo, check=True, capture_output=True)
            status, _, listed = self.call("GET", f"/ca/branches?workspace={repo}", token=self.overseer)
            self.assertEqual((status, [b["name"] for b in listed["branches"]]), (200, ["main"]))
            status, _, linked = self.call("PATCH", "/ca/branches/issue",
                                          {"workspace": str(repo), "branch": "main", "issue_number": 9},
                                          token=self.overseer)
            self.assertEqual(status, 200, linked)
            self.assertEqual((linked["branches"][0]["issue_number"], linked["branches"][0]["issue_title"]),
                             (9, "Spike"))
