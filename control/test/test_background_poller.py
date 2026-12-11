"""The Scheduled Goals poller (``src/agents/background.py``), after
``src-tauri/src/commands/tests/schedule_poller.rs``.

The tick's quota cases (``tick_in_app``) are ported in ``test_schedule_tick.py``; here are the two
cases that mix the poller's tick with a headless tick, the loop, its clock, the in-flight guard,
the fixed data root, and the lazy start from the run routes.
"""

from __future__ import annotations

import threading
import unittest
from unittest import mock

from src.agents import background
from src.agents.routes import run as run_routes
from src.agents.routes import schedule as schedule_routes
from src.agents.store import open_hub
from src.agents.store import schedule as schedule_store
from src.agents.store import schedule_tick
from src.agents.store.messages import list_messages
from support import ServerCase, TempHome


class FakeClock:
    """``wait(seconds)`` for ``Poller``: records each wait and stops after ``limit`` waits."""

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.waits: list[float] = []

    def __call__(self, seconds: float) -> bool:
        self.waits.append(seconds)
        return len(self.waits) > self.limit


class PollerLoopTest(unittest.TestCase):
    def test_interval_is_fifteen_seconds(self) -> None:
        # schedule_poller.rs (poller_loop_stops_after_cancel): SCHEDULE_POLLER_INTERVAL == 15 s
        self.assertEqual(background.SCHEDULE_POLLER_INTERVAL, 15.0)

    def test_sleeps_before_each_tick_and_stops_when_the_clock_says(self) -> None:
        clock, ticks = FakeClock(3), []
        background.Poller(lambda: ticks.append(1), 15.0, clock).run()
        self.assertEqual(clock.waits, [15.0] * 4)
        self.assertEqual(len(ticks), 3)

    def test_tick_errors_do_not_stop_the_loop(self) -> None:
        calls = []

        def tick():
            calls.append(1)
            raise RuntimeError("store down")

        background.Poller(tick, 1.0, FakeClock(2)).run()
        self.assertEqual(len(calls), 2)

    def test_poller_loop_stops_after_cancel(self) -> None:
        # schedule_poller.rs: poller_loop_stops_after_cancel (real time, short interval)
        ticks = []
        poller = background.Poller(lambda: ticks.append(1), 0.02)
        poller.start()
        deadline = threading.Event()
        while len(ticks) < 1 and not deadline.wait(0.01):
            pass
        poller.stop()
        after = len(ticks)
        threading.Event().wait(0.08)
        self.assertEqual(len(ticks), after)
        self.assertGreaterEqual(after, 1)
        self.assertTrue(poller.stopped)

    def test_stop_during_a_tick_ends_after_it(self) -> None:
        holder: dict = {}

        def tick():
            holder["poller"]._stop.set()

        poller = background.Poller(tick, 0.0, lambda s: False)
        holder["poller"] = poller
        poller.run()  # returns: the stop is seen right after the tick


class PollerTickTest(TempHome):
    def create_due(self, stop_on_quota: bool = True) -> dict:
        workspace = self.home / "ws"
        workspace.mkdir(exist_ok=True)
        with open_hub() as hub:
            args = schedule_store.create_args_from_json({
                "name": "n", "instruction": "do the thing", "target": {"kind": "agent", "agent_id": "cursor"},
                "workspace": str(workspace), "fire_at": "2020-01-01T00:00:00Z", "repeat_interval_secs": 60,
                "response_timeout_secs": 3600, "budget": {"stop_on_quota_exhausted": stop_on_quota},
                "max_attempts": 5,
            })
            return schedule_store.create_scheduled_task(hub, created_by="owner", **args)

    def test_tick_pauses_on_an_exhausted_probe(self) -> None:
        # schedule_poller.rs: exhausted_quota_pauses_and_does_not_dispatch, through the poller's tick
        task = self.create_due()
        probe = lambda agent: {"agent_id": agent, "status": "ok", "detail": None,  # noqa: E731
                               "windows": [{"label": "5h", "remaining_percent": 0}]}
        summary = background.poller_tick_live(self.home, lambda: "2020-01-01T00:00:01Z", probe)
        self.assertIn("paused", [o["action"] for o in summary["outcomes"]])
        with open_hub() as hub:
            self.assertEqual(schedule_store.get_scheduled_task(hub, task["id"])["status"], "paused")

    def test_concurrent_headless_tick_shares_one_attempt(self) -> None:
        # schedule_poller.rs: concurrent_headless_tick_shares_one_attempt
        task = self.create_due()
        probe = lambda agent: {"agent_id": agent, "status": "ok", "detail": None,  # noqa: E731
                               "windows": [{"label": "5h", "remaining_percent": 50}]}
        errors: list[BaseException] = []

        def poller() -> None:
            try:
                background.poller_tick_live(self.home, lambda: "2020-01-01T00:00:01Z", probe)
            except BaseException as err:  # noqa: BLE001
                errors.append(err)

        def headless() -> None:
            try:
                with open_hub(self.home) as hub:
                    schedule_tick.tick_scheduled_tasks(hub, "2020-01-01T00:00:01Z")
            except BaseException as err:  # noqa: BLE001
                errors.append(err)

        threads = [threading.Thread(target=poller), threading.Thread(target=headless)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        self.assertEqual(errors, [])
        with open_hub() as hub:
            self.assertEqual(schedule_store.get_scheduled_task(hub, task["id"])["attempts"], 1)
            sent = [m for m in list_messages(hub) if m["task_id"] == task["id"]]
        self.assertEqual(len(sent), 1)

    def test_exhausted_bridge_then_headless_tick_does_not_dispatch(self) -> None:
        # schedule_poller.rs: exhausted_bridge_then_headless_tick_does_not_dispatch
        task = self.create_due()
        probe = lambda agent: {"agent_id": agent, "status": "ok", "detail": None,  # noqa: E731
                               "windows": [{"label": "5h", "remaining_percent": 0}]}
        background.poller_tick_live(self.home, lambda: "2020-01-01T00:00:01Z", probe)
        with open_hub() as hub:
            summary = schedule_tick.tick_scheduled_tasks(hub, "2020-01-01T00:00:02Z")
            fetched = schedule_store.get_scheduled_task(hub, task["id"])
        self.assertTrue(all(o["action"] == "noop" for o in summary["outcomes"]))
        self.assertEqual((fetched["status"], fetched["attempts"]), ("paused", 0))

    def test_default_probe_is_the_schedule_routes_probe(self) -> None:
        self.create_due()
        seen = []

        def probe(agent):
            seen.append(agent)
            return {"agent_id": agent, "status": "ok", "detail": None,
                    "windows": [{"label": "5h", "remaining_percent": 42}]}

        with mock.patch.object(schedule_routes, "QUOTA_PROBE", probe):
            summary = background.poller_tick_live(self.home, lambda: "2020-01-01T00:00:01Z")
        self.assertEqual(seen, ["cursor"])
        self.assertIn("dispatched", [o["action"] for o in summary["outcomes"]])

    def test_overlapping_tick_is_a_noop(self) -> None:
        self.create_due()
        self.assertTrue(background._TICK_IN_FLIGHT.acquire(blocking=False))
        try:
            self.assertEqual(background.poller_tick_live(self.home, lambda: "2020-01-01T00:00:01Z"),
                             {"outcomes": []})
        finally:
            background._TICK_IN_FLIGHT.release()

    def test_a_gone_root_is_skipped_and_not_recreated(self) -> None:
        gone = self.home / "removed-root"
        self.assertEqual(background.poller_tick_live(gone), {"outcomes": []})
        self.assertFalse(gone.exists())

    def test_tick_uses_the_root_it_was_given(self) -> None:
        other = self.home / "other"
        other.mkdir()
        background.poller_tick_live(other, lambda: "2020-01-01T00:00:01Z")
        self.assertTrue((other / "hub.db").exists())


class StartStopTest(TempHome):
    def setUp(self) -> None:
        super().setUp()
        background.stop()
        self.addCleanup(background.stop)

    def test_start_is_idempotent_and_stop_is_safe(self) -> None:
        background.stop()
        with mock.patch.object(background.Poller, "start") as start:
            self.assertTrue(background.start())
            self.assertFalse(background.start())
            self.assertEqual(start.call_count, 1)
            self.assertTrue(background.running())
        background.stop()
        self.assertFalse(background.running())
        background.stop()

    def test_the_poller_keeps_its_start_root(self) -> None:
        roots = []
        with mock.patch.object(background, "poller_tick_live", lambda root: roots.append(root)), \
                mock.patch.object(background.Poller, "start"):
            background.start()
            poller = background._POLLER
            poller.tick()
        self.assertEqual(roots, [self.home])


class LazyStartTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        background.stop()
        self.addCleanup(background.stop)
        patcher = mock.patch.object(background.Poller, "start")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_reads_do_not_start_and_run_routes_do(self) -> None:
        self.start()
        self.call("GET", "/ca/events")
        self.call("GET", "/ca/schedule/tasks")
        self.assertFalse(background.running())
        self.call("POST", "/ca/run/cancel", {"task_id": "nothing"})
        self.assertTrue(background.running())

    def test_every_run_route_starts_the_loops(self) -> None:
        for call in (run_routes.cancel_task, run_routes.submit_user_input, run_routes.run_agent_task):
            background.stop()
            with self.subTest(route=call.__name__):
                try:
                    call(mock.Mock(body={}, json={}))
                except Exception:  # noqa: BLE001 — the empty body is refused after the start
                    pass
                self.assertTrue(background.running())


if __name__ == "__main__":
    unittest.main()
