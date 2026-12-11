"""Replays the OS tool steps of the ``policy`` family of ``store_work/_script.json``.

Steps 12-21 (``hub_run_os_tool``) and 22, 23, 25 (``hub_approve_os_tool``) go through
``routes/os_tool.py`` and are compared with the fixtures byte for byte; step 24
(``setup.set_audit_status``) quarantines the proposal as the recorder did. The wake-policy
steps use ``test_journal_golden``'s dispatcher. The standing-policy and agent-budget steps
(3-11) belong to the settings lane; they are skipped and their placeholders absorbed. No step
in this family runs a program: every request is denied or proposed.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

import golden_support as g
import test_journal_golden
from src.agents import routes
from src.agents.store import audit, open_hub
from src.shared.errors import JobError
from src.shared.request import Request

MINE = ("hub_run_os_tool", "hub_approve_os_tool")


def route(method: str, path: str) -> routes.Route:
    found = [r for r in routes.all_routes() if r.method == method and r.path == path]
    if len(found) != 1:
        raise LookupError(f"{method} {path}: {len(found)} rows")
    return found[0]


def dispatch(cx: g.ReplayContext, cmd: str, payload: dict) -> object:
    if cmd == "setup.set_audit_status":
        with open_hub() as hub:
            audit.set_audit_status(hub.conn, payload["id"], payload["status"])
        return None
    if cmd == "hub_run_os_tool":
        row = route("POST", "/ca/os-tool/run")
    elif cmd == "hub_approve_os_tool":
        row = route("POST", "/ca/os-tool/approve")
    else:
        return test_journal_golden.store_work_dispatch(cx, cmd, payload)
    try:
        return row.call(Request(args=(), query={}, json=payload))
    except JobError as err:
        raise g.CommandError(str(err)) from err


class OsToolReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.spawned: list[object] = []
        popen = mock.patch("subprocess.Popen", side_effect=lambda *a, **k: self.spawned.append(a) or None)
        popen.start()
        self.addCleanup(popen.stop)

    def _set_home(self, cx: g.ReplayContext) -> None:
        os.environ["CA_HOME"] = str(cx.home)

    def test_policy_family_os_tool_steps_match_fixtures_byte_for_byte(self) -> None:
        result = g.StoreWorkReplay(dispatch).run("policy", prepare=self._set_home)
        self.assertEqual([step for step, _ in result.skipped], list(range(3, 12)))
        self.assertEqual(self.spawned, [])
        compared = 0
        for cmd in MINE:
            stored_text = g.fixture_text(g.STORE_WORK, f"{cmd}.json")
            stored = g.load_fixture(g.STORE_WORK, f"{cmd}.json")
            mine = {(c["family"], c["step"]): c for c in result.replayed[cmd]}
            self.assertEqual(set(mine), {(c["family"], c["step"]) for c in stored["cases"]}, cmd)
            for case in stored["cases"]:
                key = (case["family"], case["step"])
                self.assertEqual(g.to_fixture_text(mine[key]), g.to_fixture_text(case), f"{cmd} {key}")
                compared += 1
            self.assertEqual(g.to_fixture_text({"command": cmd, "cases": result.replayed[cmd]}), stored_text, cmd)
        self.assertEqual(compared, 13)

    def test_replayed_rows_are_on_the_audit_chain(self) -> None:
        captured: dict[str, list[dict]] = {}

        def capture(cx: g.ReplayContext, cmd: str, payload: dict) -> object:
            out = dispatch(cx, cmd, payload)
            if cmd == "hub_run_os_tool":  # the error steps raise above and never get here
                with open_hub() as hub:
                    audit.verify_audit_chain(hub.conn)
                    captured["events"] = audit.list_audit_events(hub.conn)
            return out

        g.StoreWorkReplay(capture).run("policy", prepare=self._set_home)
        events = captured["events"]
        os_rows = [e for e in events if e["operation"].startswith("os_tool.")]
        self.assertEqual([e["operation"] for e in os_rows],
                         ["os_tool.denied", "os_tool.proposed", "os_tool.proposed", "os_tool.proposed",
                          "os_tool.denied", "os_tool.denied", "os_tool.denied", "os_tool.denied"])
        self.assertEqual([e["status"] for e in os_rows],
                         ["quarantined", "pending", "pending", "pending",
                          "quarantined", "quarantined", "quarantined", "quarantined"])
        proposed = os_rows[1]
        # The stamp and the root: workspace when given, else the cwd.
        self.assertIn('"task_id":"task-77"', proposed["process_json"])
        self.assertIn('"attribution":"registered"', proposed["process_json"])
        self.assertTrue(proposed["root_path"].endswith("/ws"))
        self.assertTrue(os_rows[6]["root_path"].endswith("/ws"))  # workspace null: the cwd


if __name__ == "__main__":
    unittest.main()
