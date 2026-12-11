"""Schedule, board and branch routes over HTTP: roles, bodies and refusals.

The server binds 127.0.0.1 port 0. ``systemctl`` and ``gh`` are replaced, so a partner's 403
and an overseer's call never reach a real process outside git.
"""

from __future__ import annotations

from unittest import mock

from src.agents import github, schedule_trigger
from src.server import accounts
from support import ServerCase

CREATE_ARGS = {"name": "nightly", "instruction": "Keep files small", "target": {"kind": "team"},
               "workspace": "/tmp/ws", "fire_at": "2026-10-20T00:00:00Z", "max_attempts": 3}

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
