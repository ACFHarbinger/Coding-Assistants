"""Replays the whole ``agents`` family of ``store_work/_script.json``, avatar steps included.

``hub_set_agent_avatar`` (steps 11, 12) and ``hub_clear_agent_avatar`` (14, 15) go through
``routes/avatar.py``; step 13 reads the stored avatar back through the attachments route. The
other steps use the dispatchers of ``test_store_replay`` and ``test_journal_golden``, so no
step is skipped and every case of the family is compared with its fixture byte for byte.
"""

from __future__ import annotations

import os
import unittest
from unittest import mock

import golden_support as g
import test_journal_golden
from src.agents import routes
from src.shared.errors import JobError
from src.shared.request import Request


def route(method: str, path: str) -> routes.Route:
    found = [r for r in routes.all_routes() if r.method == method and r.path == path]
    if len(found) != 1:
        raise LookupError(f"{method} {path}: {len(found)} rows")
    return found[0]


def dispatch(cx: g.ReplayContext, cmd: str, payload: dict) -> object:
    if cmd == "hub_set_agent_avatar":
        a = payload["args"]
        body = {"agent_id": a["agentId"], "filename": a["filename"], "mime": a["mime"],
                "data_base64": a["dataBase64"]}
        request = Request(args=(), query={}, json=body)
        row = route("POST", "/ca/agents/avatar")
    elif cmd == "hub_clear_agent_avatar":
        request = Request(args=(), query={"agent_id": [payload["agent_id"]]})
        row = route("DELETE", "/ca/agents/avatar")
    else:
        return test_journal_golden.store_work_dispatch(cx, cmd, payload)
    try:
        return row.call(request)
    except JobError as err:
        raise g.CommandError(str(err)) from err


class AvatarReplayTest(unittest.TestCase):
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
        self.assertEqual(result.skipped, [])
        compared = 0
        for cmd, cases in result.replayed.items():
            stored = g.load_fixture(g.STORE_WORK, f"{cmd}.json")
            mine = {(c["family"], c["step"]): c for c in cases}
            for case in stored["cases"]:
                if case["family"] != "agents":
                    continue
                key = (case["family"], case["step"])
                self.assertIn(key, mine, f"{cmd} {key} not replayed")
                self.assertEqual(g.to_fixture_text(mine[key]), g.to_fixture_text(case), f"{cmd} {key}")
                compared += 1
            self.assertEqual(len(mine), sum(1 for c in stored["cases"] if c["family"] == "agents"), cmd)
        self.assertEqual(compared, 35)  # 36 steps less one setup step
        for cmd in ("hub_set_agent_avatar", "hub_clear_agent_avatar"):
            stored_text = g.fixture_text(g.STORE_WORK, f"{cmd}.json")
            rebuilt = {"command": cmd, "cases": result.replayed[cmd]}
            self.assertEqual(g.to_fixture_text(rebuilt), stored_text, cmd)
        # Only the rename and role changes emit; the avatar commands never did.
        self.assertEqual(self.published, [("hub:agents-changed", None)] * 3)


if __name__ == "__main__":
    unittest.main()
