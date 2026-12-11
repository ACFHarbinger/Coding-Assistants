"""The event ring buffer and GET /ca/events."""

from __future__ import annotations

import threading
import time
import unittest
from unittest import mock

from src.agents import events
from src.agents.routes import events as events_route
from src.shared.errors import JobError
from src.shared.request import Request, query_map

from support import ServerCase


class EventLogTest(unittest.TestCase):
    def test_sequence_starts_at_one_and_steps_by_one(self) -> None:
        log = events.EventLog()
        self.assertEqual(log.latest(), 0)
        self.assertEqual([log.publish("t", {"n": n}) for n in range(3)], [1, 2, 3])
        event = log.since(0)[0]
        self.assertEqual(set(event), {"seq", "topic", "payload", "at"})
        self.assertRegex(event["at"], r"\A\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z\Z")

    def test_cursor_order(self) -> None:
        log = events.EventLog()
        for n in range(5):
            log.publish("t", n)
        self.assertEqual([e["seq"] for e in log.since(0)], [1, 2, 3, 4, 5])
        self.assertEqual([e["payload"] for e in log.since(3)], [3, 4])
        self.assertEqual(log.since(5), [])

    def test_overrun_and_cursor_ahead_are_gone(self) -> None:
        log = events.EventLog(capacity=3)
        for n in range(5):
            log.publish("t", n)
        self.assertEqual(log.oldest(), 3)
        self.assertEqual([e["seq"] for e in log.since(2)], [3, 4, 5])  # nothing lost after 2
        with self.assertRaises(events.CursorGone) as gone:
            log.since(1)
        self.assertEqual((gone.exception.oldest, gone.exception.latest), (3, 5))
        with self.assertRaises(events.CursorGone):
            log.since(6)

    def test_fresh_log_accepts_zero(self) -> None:
        log = events.EventLog()
        self.assertEqual(log.oldest(), 1)
        self.assertEqual(log.since(0), [])

    def test_wait_returns_when_an_event_arrives(self) -> None:
        log = events.EventLog()
        threading.Timer(0.1, log.publish, ("t", "late")).start()
        started = time.monotonic()
        found = log.since(0, wait=5)
        self.assertLess(time.monotonic() - started, 2)
        self.assertEqual([e["payload"] for e in found], ["late"])

    def test_wait_times_out_empty(self) -> None:
        started = time.monotonic()
        self.assertEqual(events.EventLog().since(0, wait=0.2), [])
        self.assertGreaterEqual(time.monotonic() - started, 0.15)

    def test_concurrent_publishers_get_distinct_sequence_numbers(self) -> None:
        log = events.EventLog(capacity=1000)
        got: list[int] = []
        lock = threading.Lock()

        def work() -> None:
            mine = [log.publish("t", None) for _ in range(100)]
            with lock:
                got.extend(mine)

        threads = [threading.Thread(target=work) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sorted(got), list(range(1, 801)))
        self.assertEqual([e["seq"] for e in log.since(0)], list(range(1, 801)))

    def test_payload_is_copied_and_must_be_json(self) -> None:
        log = events.EventLog()
        payload = {"a": [1]}
        log.publish("t", payload)
        payload["a"].append(2)
        self.assertEqual(log.since(0)[0]["payload"], {"a": [1]})
        with self.assertRaises(TypeError):
            log.publish("t", object())
        with self.assertRaises(ValueError):
            log.publish("", {})
        with self.assertRaises(ValueError):
            events.EventLog(capacity=0)

    def test_module_publish_and_boot(self) -> None:
        events.reset()
        first = events.boot()
        self.assertRegex(first, r"\A[0-9a-f]{16}\Z")
        self.assertEqual(events.publish("agent-event", {}), 1)
        self.assertEqual(events.publish("agent-event", {}), 2)
        events.reset(capacity=2)
        self.assertNotEqual(events.boot(), first)
        self.assertEqual(events.publish("agent-event", {}), 1)


class EventsRouteUnitTest(unittest.TestCase):
    def setUp(self) -> None:
        events.reset()

    def _read(self, query: str):
        return events_route.read(Request((), query_map(query)))

    def test_wait_is_capped(self) -> None:
        with mock.patch.object(events.EventLog, "since", return_value=[]) as since:
            self._read("after=0&wait=600")
        since.assert_called_once_with(0, events_route.MAX_WAIT)

    def test_bad_numbers(self) -> None:
        for query in ("after=-1", "after=x", "after=1.5", "after=" + "9" * 40,
                      "after=0&wait=-1", "after=0&wait=nan", "after=0&wait=inf", "after=0&wait=1e3"):
            with self.subTest(query=query), self.assertRaises(JobError) as raised:
                self._read(query)
            self.assertEqual(raised.exception.status, 400)


class EventsHttpTest(ServerCase):
    def test_no_cursor_starts_from_now(self) -> None:
        self.start()
        events.publish("agent-event", {"n": 1})
        events.publish("agent-event", {"n": 2})
        status, _, body = self.call("GET", "/ca/events?wait=5")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"boot": events.boot(), "events": [], "next": 2})

    def test_cursor_reads_in_order(self) -> None:
        self.start()
        for n in range(3):
            events.publish("task-lifecycle", {"n": n})
        status, _, body = self.call("GET", "/ca/events?after=0")
        self.assertEqual(status, 200)
        self.assertEqual([e["seq"] for e in body["events"]], [1, 2, 3])
        self.assertEqual([e["topic"] for e in body["events"]], ["task-lifecycle"] * 3)
        self.assertEqual(body["next"], 3)
        status, _, body = self.call("GET", f"/ca/events?after=1&boot={body['boot']}")
        self.assertEqual([e["seq"] for e in body["events"]], [2, 3])
        _, _, body = self.call("GET", "/ca/events?after=3")
        self.assertEqual((body["events"], body["next"]), ([], 3))

    def test_overrun_is_410(self) -> None:
        events.reset(capacity=2)
        self.start()
        for n in range(4):
            events.publish("t", n)
        status, _, body = self.call("GET", "/ca/events?after=1")
        self.assertEqual(status, 410)
        self.assertEqual((body["oldest"], body["latest"], body["boot"]), (3, 4, events.boot()))
        self.assertIn("error", body)

    def test_cursor_beyond_latest_is_410(self) -> None:
        self.start()
        events.publish("t", 1)
        status, _, body = self.call("GET", "/ca/events?after=9")
        self.assertEqual(status, 410)
        self.assertEqual((body["oldest"], body["latest"]), (1, 1))

    def test_other_boot_is_410(self) -> None:
        self.start()
        status, _, body = self.call("GET", "/ca/events?after=0&boot=0123456789abcdef")
        self.assertEqual(status, 410)
        self.assertEqual(body["boot"], events.boot())

    def test_bad_numbers_are_400(self) -> None:
        self.start()
        for query in ("after=-1", "after=abc", "after=0&wait=x"):
            status, _, body = self.call("GET", "/ca/events?" + query)
            self.assertEqual(status, 400, query)
            self.assertIn("error", body)

    def test_held_poll_does_not_block_health(self) -> None:
        self.start()
        result: dict = {}
        poll = threading.Thread(target=lambda: result.update(
            zip(("status", "response", "body"), self.call("GET", "/ca/events?after=0&wait=5"))))
        poll.start()
        time.sleep(0.2)  # let the poll reach the wait
        started = time.monotonic()
        status, _, body = self.call("GET", "/health")
        self.assertLess(time.monotonic() - started, 0.5)
        self.assertEqual((status, body["ok"]), (200, True))
        self.assertTrue(poll.is_alive(), "the poll should still be held")
        events.publish("t", "release")
        poll.join(5)
        self.assertEqual(result["status"], 200)

    def test_held_poll_returns_promptly_on_publish(self) -> None:
        self.start()
        result: dict = {}

        def hold() -> None:
            started = time.monotonic()
            result["reply"] = self.call("GET", "/ca/events?after=0&wait=5")
            result["took"] = time.monotonic() - started

        poll = threading.Thread(target=hold)
        poll.start()
        time.sleep(0.2)
        events.publish("agent-event", {"hello": "world"})
        poll.join(5)
        status, _, body = result["reply"]
        self.assertEqual(status, 200)
        self.assertEqual([(e["seq"], e["payload"]) for e in body["events"]], [(1, {"hello": "world"})])
        self.assertEqual(body["next"], 1)
        self.assertLess(result["took"], 1.5)


if __name__ == "__main__":
    unittest.main()
