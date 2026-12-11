"""Lane P7 routes beyond the fixture replay: roles, refusals and nested sub-workflows."""

from __future__ import annotations

import json
import unittest

from support import TempHome

from src.agents import routes
from src.agents.routes import ANY, OVERSEER
from src.agents.store import open_hub
from src.agents.store.tasks_borrowed import _borrowed_set_wake_policy
from src.shared.errors import JobError
from src.shared.request import Request

FAMILIES = ("tasks", "budget", "metrics", "activity", "scorecard")
OVERSEER_ROWS = {
    ("POST", "/ca/budget"),
    ("POST", "/ca/budget/resume"),
    ("GET", "/ca/scorecard"),
}


def family(r: routes.Route) -> str:
    parts = r.path.split("/")
    return parts[2] if len(parts) > 2 else ""


def row(method: str, path: str) -> routes.Route:
    return next(r for r in routes.all_routes() if r.method == method and r.path == path)


def call(method: str, path: str, body=None, args: tuple = (), **query: str) -> object:
    result = row(method, path).call(Request(args=args, query={k: [v] for k, v in query.items()}, json=body))
    json.dumps(result)  # every answer is JSON-able
    return result


def step(agent: str, instruction: str = "do it", **extra) -> dict:
    return {"agent": agent, "instruction": instruction, **extra}


class RoleTableTest(unittest.TestCase):
    def test_owner_actions_need_the_overseer(self) -> None:
        mine = [r for r in routes.all_routes() if family(r) in FAMILIES]
        self.assertEqual(len(mine), 21)
        for r in mine:
            with self.subTest(method=r.method, path=r.path):
                expected = OVERSEER if (r.method, r.path) in OVERSEER_ROWS else ANY
                self.assertEqual(r.role, expected)

    def test_no_agent_id_in_a_path(self) -> None:
        for r in routes.all_routes():
            if family(r) in FAMILIES:
                self.assertNotIn("agent}", r.path)


class WorkflowRoutesTest(TempHome):
    def setUp(self) -> None:
        super().setUp()
        with open_hub() as hub:
            _borrowed_set_wake_policy(hub, {"default_requires_human_gate": False, "allow_auto_wake": True})

    def create(self, steps: list[dict], title: str = "t") -> dict:
        args = {"title": title, "workspace": None, "steps": steps, "require_human_approval": False}
        return call("POST", "/ca/tasks", {"args": args})

    def refused(self, code: int, method: str, path: str, body=None, **kw) -> str:
        with self.assertRaises(JobError) as caught:
            call(method, path, body, **kw)
        self.assertEqual(caught.exception.status, code, str(caught.exception))
        return str(caught.exception)

    def test_peer_steps_are_refused_not_skipped(self) -> None:
        body = {"args": {"title": "t", "steps": [step("claude", peer="remote-hub:7000")]}}
        self.assertIn("remote peer dispatch", self.refused(501, "POST", "/ca/tasks", body))
        # Rust's own refusals for later steps come first.
        body = {"args": {"title": "t", "steps": [step("claude", peer="remote-hub:7000"), step("gemini", "  ")]}}
        self.assertEqual(self.refused(400, "POST", "/ca/tasks", body), "invalid argument: step 1: instruction required")
        self.assertEqual(call("GET", "/ca/tasks"), [])

    def test_bad_step_features_are_400_at_create(self) -> None:
        cases = (
            ({"context_filter": "  "}, "invalid argument: step 0: context_filter must be strip_tools, cap:<n>,"
                                       " summarize, or a comma-separated list"),
            ({"context_filter": "last"}, "invalid argument: step 0: unknown context_filter step 'last'"
                                         " (expected strip_tools, cap:<n>, summarize)"),
            ({"handoff_metadata": {"k": 1}}, "invalid argument: step 0: handoff_metadata key 'k' is not reason"
                                             " or priority"),
            ({"branch": {"when": "x"}}, "args.steps[0].branch: missing field `criteria`"),
        )
        for extra, message in cases:
            with self.subTest(extra=extra):
                body = {"args": {"title": "t", "steps": [step("claude", **extra)]}}
                self.assertEqual(self.refused(400, "POST", "/ca/tasks", body), message)
        self.assertEqual(call("GET", "/ca/tasks"), [])

    def test_bad_bodies_are_400(self) -> None:
        self.refused(400, "POST", "/ca/tasks", {"args": {"title": "t", "steps": [{"agent": "a"}]}})
        self.refused(400, "POST", "/ca/tasks", {"args": {"title": "t", "steps": [step("a", max_retries=-1)]}})
        self.refused(400, "POST", "/ca/tasks/advance", {"id": 3})
        self.refused(400, "POST", "/ca/budget", {"agent": "claude", "limit": "10"})
        self.refused(400, "POST", "/ca/metrics", {"agent": "a", "lines_written": 1.5, "tokens_used": 0,
                                                 "tokens_cached": 0, "output_chars": 0})
        self.refused(400, "GET", "/ca/activity", limit="-1")
        self.refused(400, "GET", "/ca/tasks", status="bogus")

    def test_missing_task_is_404(self) -> None:
        message = self.refused(404, "GET", "/ca/tasks/{id}", args=("nope",))
        self.assertEqual(message, "task not found: nope")

    def test_agent_scorecard_refuses_an_owner_like_caller(self) -> None:
        for caller in (None, "", "  ", "human"):
            with self.subTest(caller=caller):
                query = {} if caller is None else {"caller_agent_id": caller}
                self.refused(400, "GET", "/ca/scorecard/agent", **query)
        view = call("GET", "/ca/scorecard/agent", caller_agent_id="gemini")
        self.assertEqual(view["agents"], [])  # owner_only by default
        self.assertIsNone(view["digest"])
        self.assertIsNotNone(call("GET", "/ca/scorecard")["digest"])

    def test_sub_workflow_finishes_the_parent_with_the_child(self) -> None:
        child = self.create([step("gemini")], "child")
        parent = self.create([step("claude", sub_task_id=child["id"])], "parent")

        started = call("POST", "/ca/tasks/advance", {"id": parent["id"]})
        self.assertEqual(started["status"], "running")
        self.assertEqual(started["open_agents"], [f"\x1fsub:{child['id']}"])
        self.assertIsNone(started["last_message_id"])
        self.assertEqual(call("GET", "/ca/tasks/{id}", args=(child["id"],))["status"], "running")

        message = self.refused(400, "POST", "/ca/tasks/advance", {"id": parent["id"]})
        self.assertEqual(message, f"invalid argument: waiting on sub-task {child['id']}")

        self.assertEqual(call("POST", "/ca/tasks/advance", {"id": child["id"]})["status"], "done")
        finished = call("GET", "/ca/tasks/{id}", args=(parent["id"],))
        self.assertEqual(finished["status"], "done")
        self.assertEqual(finished["open_agents"], [])

    def test_cancelled_child_fails_the_parent(self) -> None:
        child = self.create([step("gemini")], "child")
        parent = self.create([step("claude", sub_task_id=child["id"])], "parent")
        call("POST", "/ca/tasks/advance", {"id": parent["id"]})
        call("POST", "/ca/tasks/cancel", {"id": child["id"]})
        self.assertEqual(call("GET", "/ca/tasks/{id}", args=(parent["id"],))["status"], "failed")

    def test_sub_workflow_cycle_is_refused_and_fails_the_parent(self) -> None:
        a = self.create([step("claude", sub_task_id="later")], "a")
        with open_hub() as hub:
            hub.conn.execute(
                "UPDATE tasks SET steps_json = ? WHERE id = ?",
                (json.dumps([step("claude", sub_task_id=a["id"])]), a["id"]),
            )
        message = self.refused(400, "POST", "/ca/tasks/advance", {"id": a["id"]})
        self.assertEqual(message, f"invalid argument: sub-workflow cycle: {a['id']} -> {a['id']}")
        self.assertEqual(call("GET", "/ca/tasks/{id}", args=(a["id"],))["status"], "failed")


if __name__ == "__main__":
    unittest.main()
