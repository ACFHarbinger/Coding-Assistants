"""The access log's throttle on successful OVERSEER GETs (Cross, 2026-12-11; B2-FIX-CONTROL 3,
then P14-SERVER-FINISH 6).

A 2xx OVERSEER GET writes its attempt and outcome lines together, at most once per minute per
(account, route pattern), so the lines stay paired. Failures and every non-GET are logged every
time. The clock is the server's ``access_clock``, set here by hand."""

from __future__ import annotations

import json
from unittest import mock

from src.agents.routes import ANY, OVERSEER, Route
from src.server import accounts, handler
from src.shared.errors import JobError

from support import ServerCase


def _refuse(request):
    raise JobError("no such thing", 404)


ROWS = (
    Route("GET", "/ca/test/secret/{id}", OVERSEER, lambda r: {"id": r.args[0]}),
    Route("GET", "/ca/test/other", OVERSEER, lambda r: {"ok": True}),
    Route("GET", "/ca/test/missing", OVERSEER, _refuse),
    Route("POST", "/ca/test/secret", OVERSEER, lambda r: {"done": True}),
    Route("GET", "/ca/test/open", ANY, lambda r: {}),
)


class GetThrottleTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.now = 1000.0
        self.overseer = accounts.bootstrap_overseer("cross")
        self.second = accounts.save_account("ada", "overseer")["token"]
        self.partner = accounts.save_account("pat", "partner")["token"]
        server = self.start(rows=ROWS)
        server.access_clock = lambda: self.now
        self.mark = len(self._log())

    def _log(self) -> list[tuple[str, str, str]]:
        path = accounts.access_log_path()
        lines = path.read_text().splitlines() if path.exists() else []
        return [(r["who"], r["what"], r["outcome"]) for r in map(json.loads, lines)]

    def _new(self) -> list[tuple[str, str, str]]:
        lines = self._log()[self.mark:]
        self.mark += len(lines)
        return lines

    def get(self, path: str, token: str | None = None) -> int:
        return self.call("GET", path, token=token or self.overseer)[0]

    def test_success_is_logged_once_per_minute_per_route_pattern(self) -> None:
        self.assertEqual(self.get("/ca/test/secret/a"), 200)
        self.assertEqual(self._new(), [("cross", "GET /ca/test/secret/a", "attempt"),
                                       ("cross", "GET /ca/test/secret/a", "200")])
        # Same pattern, another id, 59 s later: nothing (attempt and outcome are held together).
        self.now += 59.0
        self.assertEqual(self.get("/ca/test/secret/b"), 200)
        self.assertEqual(self._new(), [])
        # Another pattern is its own key.
        self.assertEqual(self.get("/ca/test/other"), 200)
        self.assertEqual(self._new(), [("cross", "GET /ca/test/other", "attempt"),
                                       ("cross", "GET /ca/test/other", "200")])
        # A minute after the last written line, it is written again.
        self.now += 1.0
        self.assertEqual(self.get("/ca/test/secret/c"), 200)
        self.assertEqual(self._new(), [("cross", "GET /ca/test/secret/c", "attempt"),
                                       ("cross", "GET /ca/test/secret/c", "200")])

    def test_each_account_has_its_own_minute(self) -> None:
        self.get("/ca/test/other")
        self.get("/ca/test/other", self.second)
        self.get("/ca/test/other", self.second)
        self.assertEqual(self._new(), [("cross", "GET /ca/test/other", "attempt"),
                                       ("cross", "GET /ca/test/other", "200"),
                                       ("ada", "GET /ca/test/other", "attempt"),
                                       ("ada", "GET /ca/test/other", "200")])

    def test_failures_and_writes_are_logged_every_time(self) -> None:
        for _ in range(2):
            self.assertEqual(self.get("/ca/test/missing"), 404)
        for _ in range(2):
            self.assertEqual(self.call("POST", "/ca/test/secret", {}, token=self.overseer)[0], 200)
        for _ in range(2):
            self.assertEqual(self.get("/ca/test/other", self.partner), 403)
        self.assertEqual(self._new(), [
            ("cross", "GET /ca/test/missing", "attempt"), ("cross", "GET /ca/test/missing", "404"),
            ("cross", "GET /ca/test/missing", "attempt"), ("cross", "GET /ca/test/missing", "404"),
            ("cross", "POST /ca/test/secret", "attempt"), ("cross", "POST /ca/test/secret", "200"),
            ("cross", "POST /ca/test/secret", "attempt"), ("cross", "POST /ca/test/secret", "200"),
            ("pat", "GET /ca/test/other", "403"), ("pat", "GET /ca/test/other", "403")])

    def test_a_failure_does_not_start_the_minute(self) -> None:
        # Only a written success line starts the window; a refused GET leaves it open.
        self.get("/ca/test/other", self.partner)
        self.get("/ca/test/other")
        self.assertEqual(self._new(), [("pat", "GET /ca/test/other", "403"),
                                       ("cross", "GET /ca/test/other", "attempt"),
                                       ("cross", "GET /ca/test/other", "200")])

    def test_any_rows_stay_unlogged_and_servers_do_not_share_state(self) -> None:
        self.get("/ca/test/open")
        self.assertEqual(self._new(), [])
        self.get("/ca/test/other")
        self._new()
        other = self.start(rows=ROWS)
        other.access_clock = lambda: self.now
        self.get("/ca/test/other")  # self.port is now the second server's
        self.assertEqual(self._new(), [("cross", "GET /ca/test/other", "attempt"),
                                       ("cross", "GET /ca/test/other", "200")])

    def test_default_clock_and_interval(self) -> None:
        self.assertEqual(handler.GET_LOG_INTERVAL, 60.0)
        bare = object.__new__(type("S", (), {}))
        self.assertTrue(handler._log_attempt_now(bare, ("a", "/p")))
        handler._logged_success(bare, ("a", "/p"))  # the default clock is monotonic
        self.assertFalse(handler._log_attempt_now(bare, ("a", "/p")))

    def test_a_failure_in_the_quiet_minute_writes_its_held_attempt_with_it(self) -> None:
        self.get("/ca/test/secret/a")
        self._new()
        self.now += 10.0
        # The same pattern answers 404 for this id only.
        with mock.patch.object(handler.routes, "call", side_effect=JobError("gone", 404)):
            self.assertEqual(self.get("/ca/test/secret/z"), 404)
        self.assertEqual(self._new(), [("cross", "GET /ca/test/secret/z", "attempt"),
                                       ("cross", "GET /ca/test/secret/z", "404")])
        # A failure does not start or end the minute: the next success is still quiet.
        self.assertEqual(self.get("/ca/test/secret/b"), 200)
        self.assertEqual(self._new(), [])

    def test_every_attempt_line_has_its_outcome(self) -> None:
        for step in range(5):
            self.get("/ca/test/secret/a")
            self.get("/ca/test/missing")
            self.call("POST", "/ca/test/secret", {}, token=self.overseer)
            self.now += 25.0 * step
        lines = self._new()
        self.assertEqual(len(lines) % 2, 0)
        for attempt, outcome in zip(lines[::2], lines[1::2]):
            self.assertEqual((attempt[0], attempt[1], attempt[2]), (outcome[0], outcome[1], "attempt"))
            self.assertNotEqual(outcome[2], "attempt")
