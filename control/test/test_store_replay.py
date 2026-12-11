"""Replays ``store_work/_script.json`` through the agents and workspaces routes.

Every case the ``agents`` family records for these nine commands is produced by Python and
compared with the fixture byte for byte. The family's avatar and attachment steps belong to
other lanes; they are skipped and their recorded placeholders absorbed (``Normalizer.absorb``).
The two ``hub_list_agents`` cases in the ``oversight`` family need lane P7's commands and are
not replayed here.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

import golden_support as g
from src.agents import routes
from src.agents.store import agents as store_agents
from src.agents.store import open_hub
from src.shared.errors import JobError
from src.shared.request import Request

# Tauri command -> (method, route path, path args from the input)
COMMANDS = {
    "hub_init": ("POST", "/ca/agents/init", None),
    "hub_get_data_dir": ("GET", "/ca/agents/data-dir", None),
    "hub_list_agents": ("GET", "/ca/agents", None),
    "hub_set_agent_display_name": ("PATCH", "/ca/agents/display-name", None),
    "hub_set_agent_role": ("PATCH", "/ca/agents/role", None),
    "hub_upsert_agent_card": ("POST", "/ca/agents/card", None),
    "hub_list_workspaces": ("GET", "/ca/workspaces", None),
    "hub_save_workspace": ("POST", "/ca/workspaces", None),
    # Over HTTP a blank id never matches {id}; called directly, the store refuses it as Rust does.
    "hub_delete_workspace": ("DELETE", "/ca/workspaces/{id}", "id"),
}


def route(method: str, path: str) -> routes.Route:
    found = [r for r in routes.all_routes() if r.method == method and r.path == path]
    if len(found) != 1:
        raise LookupError(f"{method} {path}: {len(found)} rows")
    return found[0]


def dispatch(cx: g.ReplayContext, cmd: str, payload: dict) -> object:
    if cmd == "setup.upsert_agent":
        with open_hub() as hub:
            store_agents.upsert_agent(hub, payload["id"], payload["display_name"])
        return None
    if cmd not in COMMANDS:
        raise g.NotPorted(cmd)
    method, path, arg = COMMANDS[cmd]
    args = (payload[arg],) if arg else ()
    body = None if arg or method == "GET" else payload
    try:
        return route(method, path).call(Request(args=args, query={}, json=body))
    except JobError as err:
        raise g.CommandError(str(err)) from err


class AgentsFamilyReplayTest(unittest.TestCase):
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

    def test_agents_family_matches_fixtures_byte_for_byte(self) -> None:
        result = g.StoreWorkReplay(dispatch).run("agents", prepare=self._set_home)

        self.assertEqual(
            result.skipped,
            [
                (11, "hub_set_agent_avatar"),
                (12, "hub_set_agent_avatar"),
                (13, "hub_get_attachment"),
                (14, "hub_clear_agent_avatar"),
                (15, "hub_clear_agent_avatar"),
                (29, "hub_save_attachment"),
                (30, "hub_save_attachment"),
                (31, "hub_save_attachment"),
                (32, "hub_get_attachment"),
                (33, "hub_get_attachment"),
                (34, "hub_save_attachment_to_path"),
                (35, "hub_save_attachment_to_path"),
            ],
        )
        self.assertEqual(set(result.replayed), set(COMMANDS))
        replayed_steps = 0
        for cmd, cases in result.replayed.items():
            stored_text = g.fixture_text(g.STORE_WORK, f"{cmd}.json")
            stored = g.load_fixture(g.STORE_WORK, f"{cmd}.json")
            mine = {(c["family"], c["step"]): c for c in cases}
            for case in stored["cases"]:
                key = (case["family"], case["step"])
                if case["family"] == "agents":
                    self.assertIn(key, mine, f"{cmd} {key} not replayed")
                    self.assertEqual(g.to_fixture_text(mine[key]), g.to_fixture_text(case), f"{cmd} {key}")
                    replayed_steps += 1
            self.assertEqual(len(mine), sum(1 for c in stored["cases"] if c["family"] == "agents"), cmd)
            # The whole file, with the cases of families not replayed here taken from the fixture.
            rebuilt = {"command": cmd, "cases": [mine.get((c["family"], c["step"]), c) for c in stored["cases"]]}
            self.assertEqual(g.to_fixture_text(rebuilt), stored_text, cmd)
        self.assertEqual(replayed_steps, 23)

        # Tauri emitted hub:agents-changed after each successful rename or role change only.
        self.assertEqual(self.published, [("hub:agents-changed", None)] * 3)


if __name__ == "__main__":
    unittest.main()
