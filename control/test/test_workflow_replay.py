"""Replays the ``workflow`` family of ``store_work/_script.json`` through the routes.

Every case the family records for lane P7's twenty commands is produced by Python and compared
with the fixture byte for byte; the whole fixture file is rebuilt with other families' cases
taken from the fixture. Step 0 (``hub_set_wake_policy``, another family) runs through the
borrowed store call, because every later wake depends on the policy it sets.

``hub_get_scorecard`` reads its visibility from ``settings.toml``; the fixture-only
``visibility`` input is written there before the call, as the recorder's input says.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

import golden_support as g
from src.agents import routes
from src.agents.store import open_hub
from src.agents.store.tasks_borrowed import _borrowed_get_wake_policy, _borrowed_set_wake_policy
from src.shared.errors import JobError
from src.shared.request import Request

# Tauri command -> (method, route path, how the input becomes a request)
COMMANDS = {
    "hub_create_task": ("POST", "/ca/tasks", "body"),
    "hub_list_tasks": ("GET", "/ca/tasks", "query"),
    "hub_get_task": ("GET", "/ca/tasks/{id}", "path:id"),
    "hub_advance_task": ("POST", "/ca/tasks/advance", "body"),
    "hub_cancel_task": ("POST", "/ca/tasks/cancel", "body"),
    "hub_retry_task": ("POST", "/ca/tasks/retry", "body"),
    "hub_complete_parallel_member": ("POST", "/ca/tasks/complete-member", "body"),
    "hub_get_budget": ("GET", "/ca/budget", "query"),
    "hub_set_agent_budget": ("POST", "/ca/budget", "body"),
    "hub_record_budget_usage": ("POST", "/ca/budget/usage", "body"),
    "hub_consume_budget": ("POST", "/ca/budget/consume", "body"),
    "hub_resume_agent": ("POST", "/ca/budget/resume", "body"),
    "hub_pause_for_budget": ("POST", "/ca/budget/pause", "body"),
    "hub_gate_provider_call": ("POST", "/ca/budget/gate", "body"),
    "hub_record_shutdown": ("POST", "/ca/budget/shutdown", "body"),
    "hub_list_agent_metrics": ("GET", "/ca/metrics", "query"),
    "hub_record_agent_metrics": ("POST", "/ca/metrics", "body"),
    "hub_get_activity_view": ("GET", "/ca/activity", "filter"),
    "hub_get_task_timeline": ("GET", "/ca/activity/timeline", "query"),
    "hub_get_scorecard": ("GET", "/ca/scorecard", "scorecard"),
}


def route(method: str, path: str) -> routes.Route:
    found = [r for r in routes.all_routes() if r.method == method and r.path == path]
    if len(found) != 1:
        raise LookupError(f"{method} {path}: {len(found)} rows")
    return found[0]


def _query(payload: dict) -> dict[str, list[str]]:
    return {k: [str(v)] for k, v in payload.items() if v is not None}


def _write_visibility(cx: g.ReplayContext, visibility: str | None) -> None:
    path = cx.home / "settings.toml"
    if visibility is None:
        path.unlink(missing_ok=True)
    else:
        path.write_text(
            f'schema_version = 1\n\n[storage]\nbackup_retention = 5\n\n'
            f'[orchestration]\nscorecard_visibility = "{visibility}"\n',
            encoding="utf-8",
        )


def dispatch(cx: g.ReplayContext, cmd: str, payload: dict) -> object:
    if cmd == "hub_set_wake_policy":
        with open_hub() as hub:
            _borrowed_set_wake_policy(hub, payload["policy"])
            return _borrowed_get_wake_policy(hub)
    if cmd not in COMMANDS:
        raise g.NotPorted(cmd)
    method, path, shape = COMMANDS[cmd]
    args: tuple = ()
    query: dict = {}
    body = None
    if shape == "body":
        body = payload
    elif shape == "query":
        query = _query(payload)
    elif shape.startswith("path:"):
        args = (payload[shape[5:]],)
    elif shape == "filter":
        query = _query(payload["filter"] or {})
    elif shape == "scorecard":
        _write_visibility(cx, payload.get("visibility"))
        caller = payload["caller_agent_id"]
        if caller is not None:
            path, query = "/ca/scorecard/agent", {"caller_agent_id": [caller]}
    try:
        return route(method, path).call(Request(args=args, query=query, json=body))
    except JobError as err:
        raise g.CommandError(str(err)) from err


class WorkflowFamilyReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.published: list[tuple[str, object]] = []
        publish = mock.patch("src.agents.events.publish", side_effect=lambda t, p: self.published.append((t, p)) or 0)
        publish.start()
        self.addCleanup(publish.stop)

    def _set_home(self, cx: g.ReplayContext) -> None:
        os.environ["CA_HOME"] = str(cx.home)

    def test_workflow_family_matches_fixtures_byte_for_byte(self) -> None:
        result = g.StoreWorkReplay(dispatch).run("workflow", prepare=self._set_home)

        self.assertEqual(result.skipped, [])
        self.assertEqual(set(result.replayed), set(COMMANDS) | {"hub_set_wake_policy"})
        replayed_steps = 0
        for cmd, cases in sorted(result.replayed.items()):
            if cmd not in COMMANDS:
                continue
            stored_text = g.fixture_text(g.STORE_WORK, f"{cmd}.json")
            stored = g.load_fixture(g.STORE_WORK, f"{cmd}.json")
            mine = {(c["family"], c["step"]): c for c in cases}
            for case in stored["cases"]:
                key = (case["family"], case["step"])
                if case["family"] == "workflow":
                    with self.subTest(cmd=cmd, step=case["step"]):
                        self.assertIn(key, mine, f"{cmd} {key} not replayed")
                        self.assertEqual(g.to_fixture_text(mine[key]), g.to_fixture_text(case), f"{cmd} {key}")
                    replayed_steps += 1
            self.assertEqual(len(mine), sum(1 for c in stored["cases"] if c["family"] == "workflow"), cmd)
            rebuilt = {"command": cmd, "cases": [mine.get((c["family"], c["step"]), c) for c in stored["cases"]]}
            self.assertEqual(g.to_fixture_text(rebuilt), stored_text, cmd)
        self.assertEqual(replayed_steps, 61)

        # No workflow command emits an event in Rust: task-lifecycle comes from run_agent_task.
        self.assertEqual(self.published, [])


if __name__ == "__main__":
    unittest.main()
