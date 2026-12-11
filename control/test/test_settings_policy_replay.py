"""Replays steps 0-11 of the ``policy`` family of ``store_work/_script.json`` through the routes.

Steps 3-11 are this lane's standing-policy and budget commands; their cases are compared with
``fixtures/golden/store_work/settings_*.json`` byte for byte. Steps 0-2 (the hub wake policy,
another family) run through ``store.wakes`` because step 3 reads the policy they set. Steps
12 and on are ``hub_run_os_tool`` (not this lane) and a setup step that needs their output,
so the replay stops before them.
"""

from __future__ import annotations

import copy
import os
import unittest
from unittest import mock

import golden_support as g
from src.agents import routes
from src.agents.store import open_hub
from src.agents.store.wakes import get_wake_policy, set_wake_policy
from src.shared.errors import JobError
from src.shared.request import Request

STEPS = 12
# Tauri command -> (method, route path, how the input becomes a request)
COMMANDS = {
    "settings_get_standing_policy": ("GET", "/ca/settings/standing-policy", "query"),
    "settings_set_confirm_wakes": ("PUT", "/ca/settings/standing-policy/confirm-wakes", "body"),
    "settings_set_allow_auto_wake": ("PUT", "/ca/settings/standing-policy/allow-auto-wake", "body"),
    "settings_list_agent_budgets": ("GET", "/ca/settings/agent-budgets", "query"),
    "settings_set_agent_budget": ("PUT", "/ca/settings/agent-budgets", "body"),
}


def route(method: str, path: str) -> routes.Route:
    found = [r for r in routes.all_routes() if r.method == method and r.path == path]
    if len(found) != 1:
        raise LookupError(f"{method} {path}: {len(found)} rows")
    return found[0]


def dispatch(_cx: g.ReplayContext, cmd: str, payload: dict) -> object:
    if cmd in ("hub_get_wake_policy", "hub_set_wake_policy"):
        with open_hub() as hub:
            if cmd == "hub_set_wake_policy":
                set_wake_policy(hub, payload["policy"])
            return get_wake_policy(hub)
    if cmd not in COMMANDS:
        raise g.NotPorted(cmd)
    method, path, shape = COMMANDS[cmd]
    query = {k: [str(v)] for k, v in payload.items() if v is not None} if shape == "query" else {}
    body = payload if shape == "body" else None
    try:
        return route(method, path).call(Request(args=(), query=query, json=body))
    except JobError as err:
        raise g.CommandError(str(err)) from err


class PolicyFamilyReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.published: list[tuple[str, object]] = []
        publish = mock.patch(
            "src.agents.events.publish", side_effect=lambda t, p: self.published.append((t, p)) or 0
        )
        publish.start()
        self.addCleanup(publish.stop)

    def _set_home(self, cx: g.ReplayContext) -> None:
        os.environ["CA_HOME"] = str(cx.home)

    def test_policy_family_settings_steps_match_fixtures_byte_for_byte(self) -> None:
        replay = g.StoreWorkReplay(dispatch)
        replay.script = copy.deepcopy(replay.script)
        for family in replay.script["families"]:
            if family["name"] == "policy":
                self.assertEqual(family["steps"][STEPS]["cmd"], "hub_run_os_tool")
                family["steps"] = family["steps"][:STEPS]
        result = replay.run("policy", prepare=self._set_home)

        self.assertEqual(result.skipped, [])
        compared = 0
        for cmd in COMMANDS:
            stored_text = g.fixture_text(g.STORE_WORK, f"{cmd}.json")
            stored = g.load_fixture(g.STORE_WORK, f"{cmd}.json")
            mine = {(c["family"], c["step"]): c for c in result.replayed.get(cmd, [])}
            for case in stored["cases"]:
                with self.subTest(cmd=cmd, step=case["step"]):
                    key = (case["family"], case["step"])
                    self.assertIn(key, mine, f"{cmd} {key} not replayed")
                    self.assertEqual(g.to_fixture_text(mine[key]), g.to_fixture_text(case))
                compared += 1
            self.assertEqual(len(mine), len(stored["cases"]), cmd)
            rebuilt = {"command": cmd, "cases": [mine[(c["family"], c["step"])] for c in stored["cases"]]}
            self.assertEqual(g.to_fixture_text(rebuilt), stored_text, cmd)
        self.assertEqual(compared, 9)
        # Rust's settings commands emit no Tauri event.
        self.assertEqual(self.published, [])


if __name__ == "__main__":
    unittest.main()
