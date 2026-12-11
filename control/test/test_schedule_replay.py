"""Replays the ``schedule`` family of ``store_work/_script.json`` through the schedule routes.

Every case is produced by Python and compared with the fixture byte for byte after the
recorder's normalisation. As in the recorder, the tick's ``now`` comes from the script (the
route's clock is patched) and the trigger status uses the script's unit directory and a fake
``systemctl`` that answers ``enabled``/``active`` when systemd is "available" and "Failed to
connect to bus" when it is not. Nothing runs the real ``systemctl``.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest import mock

import golden_support as g
from src.agents import routes, schedule_trigger
from src.agents.routes import schedule as schedule_routes
from src.agents.store import agents as store_agents
from src.agents.store import open_hub
from src.agents.store import schedule as store
from src.shared.errors import JobError
from src.shared.request import Request

FAMILY = "schedule"
COMMANDS = {
    "hub_schedule_list": ("GET", "/ca/schedule/tasks", None),
    "hub_schedule_create": ("POST", "/ca/schedule/tasks", None),
    "hub_schedule_get": ("GET", "/ca/schedule/tasks/{id}", "id"),
    "hub_schedule_cancel": ("POST", "/ca/schedule/tasks/{id}/cancel", "id"),
    "hub_schedule_tick": ("POST", "/ca/schedule/tick", None),
    "settings_schedule_trigger_status": ("GET", "/ca/schedule/trigger", None),
}


class FakeSystemd:
    """The recorder's ``Systemd`` runner (golden_rec/store_work.rs)."""

    def __init__(self, up: bool) -> None:
        self.up = up
        self.calls: list[list[str]] = []

    def run(self, program: str, args: list[str]) -> schedule_trigger.CommandOutput:
        self.calls.append([program, *args])
        up = self.up and program == "systemctl"
        verb = args[1][3:] if len(args) > 1 and args[1].startswith("is-") else ""
        return schedule_trigger.CommandOutput(
            up, verb if up else "", "" if up else "Failed to connect to bus: No such file or directory")


def route(method: str, path: str) -> routes.Route:
    found = [r for r in routes.all_routes() if r.method == method and r.path == path]
    if len(found) != 1:
        raise LookupError(f"{method} {path}: {len(found)} rows")
    return found[0]


def compare_family(test: unittest.TestCase, family: str, result: g.ReplayResult, commands: set[str]) -> int:
    """Each replayed case equals its fixture case, and each fixture file rebuilds byte for byte."""
    test.assertEqual(result.skipped, [])
    test.assertEqual(set(result.replayed), commands)
    steps = 0
    for cmd, cases in result.replayed.items():
        stored = g.load_fixture(g.STORE_WORK, f"{cmd}.json")
        mine = {(c["family"], c["step"]): c for c in cases}
        for case in stored["cases"]:
            if case["family"] == family:
                key = (case["family"], case["step"])
                test.assertIn(key, mine, f"{cmd} {key} not replayed")
                test.assertEqual(g.to_fixture_text(mine[key]), g.to_fixture_text(case), f"{cmd} {key}")
                steps += 1
        test.assertEqual(len(mine), sum(1 for c in stored["cases"] if c["family"] == family), cmd)
        rebuilt = {"command": cmd, "cases": [mine.get((c["family"], c["step"]), c) for c in stored["cases"]]}
        test.assertEqual(g.to_fixture_text(rebuilt), g.fixture_text(g.STORE_WORK, f"{cmd}.json"), cmd)
    return steps


class ScheduleFamilyReplayTest(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.published: list[tuple[str, object]] = []
        publish = mock.patch("src.agents.events.publish", side_effect=lambda t, p: self.published.append((t, p)) or 0)
        publish.start()
        self.addCleanup(publish.stop)
        # No test here may reach the real systemctl or the real unit directory.
        refuse = mock.patch.object(schedule_trigger.RealRunner, "run", side_effect=AssertionError("real systemctl"))
        refuse.start()
        self.addCleanup(refuse.stop)

    def _prepare(self, cx: g.ReplayContext) -> None:
        os.environ["CA_HOME"] = str(cx.home)
        os.environ["XDG_CONFIG_HOME"] = str(cx.root / "xdg")

    def dispatch(self, cx: g.ReplayContext, cmd: str, payload: dict) -> object:
        if cmd == "setup.upsert_agent":
            with open_hub() as hub:
                store_agents.upsert_agent(hub, payload["id"], payload["display_name"])
            return None
        if cmd == "setup.set_team_member":
            with open_hub() as hub:
                return store._borrowed_set_team_member(hub, payload["id"], payload["enrolled"])
        if cmd == "setup.write_file":
            path = Path(payload["path"])
            self.assertTrue(path.is_relative_to(cx.root), path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(payload["contents"], encoding="utf-8")
            return None
        if cmd not in COMMANDS:
            raise g.NotPorted(cmd)
        method, path, arg = COMMANDS[cmd]
        args = (payload[arg],) if arg else ()
        body = payload if method == "POST" and not arg else None
        patches = []
        if cmd == "hub_schedule_tick":
            patches.append(mock.patch.object(schedule_routes, "_now", return_value=payload["now"]))
        if cmd == "settings_schedule_trigger_status":
            unit_dir = Path(payload["unit_dir"])
            self.assertTrue(unit_dir.is_relative_to(cx.root), unit_dir)
            patches.append(mock.patch.object(schedule_trigger, "systemd_user_unit_dir", return_value=unit_dir))
            patches.append(mock.patch.object(schedule_trigger, "RUNNER", FakeSystemd(payload["systemd_available"])))
        for p in patches:
            p.start()
        try:
            return route(method, path).call(Request(args=args, query={}, json=body))
        except JobError as err:
            raise g.CommandError(str(err)) from err
        finally:
            for p in patches:
                p.stop()

    def test_schedule_family_matches_fixtures_byte_for_byte(self) -> None:
        result = g.StoreWorkReplay(self.dispatch).run(FAMILY, prepare=self._prepare)
        self.assertEqual(compare_family(self, FAMILY, result, set(COMMANDS)), 20)
        self.assertEqual(self.published, [])  # the Tauri commands emitted no events


if __name__ == "__main__":
    unittest.main()
