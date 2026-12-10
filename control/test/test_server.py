"""The control server over HTTP: /health, roles, the access log, errors and the request gate."""

from __future__ import annotations

import contextlib
import http.client
import io
import json
import os

from src.agents import events
from src.agents.routes import ANY, OVERSEER, Route, all_params, all_routes
from src.server import accounts
from src.shared.errors import JobError

from support import ServerCase


def _refuse(request):
    raise JobError("not today", 409)


def _crash(request):
    raise RuntimeError("/secret/path")


# Extra rows for these tests only; the routes package is not touched.
TEST_ROWS = (
    *all_routes(),
    Route("GET", "/ca/test/echo/{id}", ANY, lambda r: {"args": list(r.args), "q": r.q("x")}),
    Route("POST", "/ca/test/echo", ANY, lambda r: {"body": r.body}, 201),
    Route("DELETE", "/ca/test/echo", ANY, lambda r: {"deleted": True}),
    Route("POST", "/ca/test/admin", OVERSEER, lambda r: {"done": True}),
    Route("GET", "/ca/test/refuse", ANY, _refuse),
    Route("GET", "/ca/test/crash", ANY, _crash),
    Route("GET", "/ca/test/text", ANY, lambda r: (b"hi", "text/plain"), 200, None),
    Route("GET", "/ca/test/claimed", ANY, None),
)


class HealthTest(ServerCase):
    def test_health_shape(self) -> None:
        self.start()
        status, response, body = self.call("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["ok"], True)
        self.assertEqual(body["service"], "ca-control")
        self.assertEqual(body["pid"], os.getpid())
        self.assertIsInstance(body["uptime_seconds"], int)
        self.assertGreaterEqual(body["uptime_seconds"], 0)
        self.assertEqual(body["boot"], events.boot())
        self.assertEqual(body["session"], {"kind": "loopback", "account": {"name": "local", "role": "overseer"},
                                           "accounts_initialized": False})
        self.assertEqual(response.getheader("Cache-Control"), "no-store")

    def test_health_bytes_match_the_dashboard_probe(self) -> None:
        # RP's probe matches substrings of the raw reply: "ok": true and the service name.
        self.start()
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            connection.request("GET", "/health", headers={"Host": f"127.0.0.1:{self.port}"})
            response = connection.getresponse()
            raw = response.read()
        finally:
            connection.close()
        self.assertEqual(response.status, 200)
        self.assertIn(b'"ok": true', raw)
        self.assertIn(b'"service": "ca-control"', raw)

    def test_health_is_open_once_accounts_exist(self) -> None:
        token = accounts.bootstrap_overseer("cross")
        self.start()
        status, _, body = self.call("GET", "/health")
        self.assertEqual((status, body["session"]["account"]), (200, None))
        status, _, body = self.call("GET", "/health", token="wrong")
        self.assertEqual((status, body["session"]["account"]), (200, None))
        status, _, body = self.call("GET", "/health", token=token)
        self.assertEqual(body["session"]["account"], {"name": "cross", "role": "overseer"})
        self.assertTrue(body["session"]["accounts_initialized"])


class AccessTest(ServerCase):
    def test_bad_token_is_401(self) -> None:
        accounts.bootstrap_overseer("cross")
        self.start(rows=TEST_ROWS)
        for token in (None, "wrong", "ünicode"):
            status, _, body = self.call("GET", "/ca/events", token=token)
            self.assertEqual(status, 401, token)
            self.assertIn("error", body)
        status, _, _ = self.call("GET", "/ca/events", headers={"Authorization": "Basic abc"})
        self.assertEqual(status, 401)
        # Unknown paths need an account as well.
        self.assertEqual(self.call("GET", "/ca/nowhere")[0], 401)

    def test_token_before_bootstrap_is_401(self) -> None:
        self.start()
        self.assertEqual(self.call("GET", "/ca/events", token="anything")[0], 401)

    def test_disabled_account_is_401(self) -> None:
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start()
        self.assertEqual(self.call("GET", "/ca/events", token=partner)[0], 200)
        accounts.set_enabled("pat", False)
        self.assertEqual(self.call("GET", "/ca/events", token=partner)[0], 401)

    def _log(self) -> list[dict]:
        path = accounts.access_log_path()
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def test_partner_on_overseer_row_is_403_and_logged(self) -> None:
        overseer = accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start(rows=TEST_ROWS)
        before = len(self._log())
        status, _, body = self.call("POST", "/ca/test/admin", {}, token=partner)
        self.assertEqual((status, body), (403, {"error": "overseer role required"}))
        lines = self._log()[before:]
        self.assertEqual([(l["who"], l["what"], l["outcome"]) for l in lines],
                         [("pat", "POST /ca/test/admin", "403")])
        # A partner may still call ANY rows.
        self.assertEqual(self.call("GET", "/ca/test/echo/a", token=partner)[0], 200)
        status, _, body = self.call("POST", "/ca/test/admin", {}, token=overseer)
        self.assertEqual((status, body), (200, {"done": True}))
        lines = self._log()[before + 1:]
        self.assertEqual([(l["who"], l["what"], l["outcome"]) for l in lines],
                         [("cross", "POST /ca/test/admin", "attempt"),
                          ("cross", "POST /ca/test/admin", "200")])
        self.assertTrue(all(set(l) == {"who", "when", "what", "outcome"} for l in lines))
        self.assertNotIn(overseer, accounts.access_log_path().read_text())
        self.assertEqual(accounts.access_log_path().stat().st_mode & 0o777, 0o600)

    def test_local_overseer_before_bootstrap(self) -> None:
        self.start(rows=TEST_ROWS)
        status, _, _ = self.call("POST", "/ca/test/admin", {})
        self.assertEqual(status, 200)
        self.assertEqual([(l["who"], l["outcome"]) for l in self._log()],
                         [("local", "attempt"), ("local", "200")])

    def test_any_rows_are_not_logged(self) -> None:
        self.start(rows=TEST_ROWS)
        self.call("GET", "/ca/test/echo/a")
        self.assertEqual(self._log(), [])


class DispatchTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.start(rows=TEST_ROWS)

    def test_path_parameters_query_and_status(self) -> None:
        status, _, body = self.call("GET", "/ca/test/echo/agent-7?x=1")
        self.assertEqual((status, body), (200, {"args": ["agent-7"], "q": "1"}))
        status, _, body = self.call("POST", "/ca/test/echo", {"a": 1})
        self.assertEqual((status, body), (201, {"body": {"a": 1}}))
        status, response, _ = self.call("GET", "/ca/test/text")
        self.assertEqual((status, response.getheader("Content-Type")), (200, "text/plain"))

    def test_job_error_maps_to_status_and_error(self) -> None:
        self.assertEqual(self.call("GET", "/ca/test/refuse")[::2], (409, {"error": "not today"}))

    def test_unexpected_error_is_500_without_detail(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            status, _, body = self.call("GET", "/ca/test/crash")
        self.assertEqual((status, body), (500, {"error": "internal error"}))

    def test_not_found(self) -> None:
        for path in ("/ca/nowhere", "/ca/test/echo/a/b", "/ca/test/claimed", "/ca/../health"):
            status, _, body = self.call("GET", path)
            self.assertEqual((status, body), (404, {"error": "not found"}), path)

    def test_wrong_method_is_405_with_allow(self) -> None:
        status, response, body = self.call("PUT", "/ca/test/echo", {})
        self.assertEqual((status, body), (405, {"error": "method not allowed"}))
        self.assertEqual(response.getheader("Allow"), "DELETE, POST")
        status, response, _ = self.call("POST", "/health", {})
        self.assertEqual((status, response.getheader("Allow")), (405, "GET"))
        status, response, _ = self.call("HEAD", "/ca/events")
        self.assertEqual((status, response.getheader("Allow")), (405, "GET"))

    def test_body_limit(self) -> None:
        status, _, body = self.call("POST", "/ca/test/echo", b"{}", headers={"Content-Length": "70000"})
        self.assertEqual((status, body), (413, {"error": "body is too large"}))
        big = json.dumps({"x": "a" * 66_000}).encode()
        self.assertEqual(self.call("POST", "/ca/test/echo", big)[0], 413)
        ok = json.dumps({"x": "a" * 60_000}).encode()
        self.assertEqual(self.call("POST", "/ca/test/echo", ok)[0], 201)

    def test_bad_bodies_are_400(self) -> None:
        for raw in (b"not json", b"[1, 2]", b"\xff"):
            status, _, body = self.call("POST", "/ca/test/echo", raw)
            self.assertEqual(status, 400, raw)
        self.assertEqual(self.call("POST", "/ca/test/echo", b"{}",
                                   headers={"Content-Length": "x"})[0], 400)


class GateTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        self.start(rows=TEST_ROWS)

    def test_host_header(self) -> None:
        for host, expected in ((f"127.0.0.1:{self.port}", 200), (f"localhost:{self.port}", 200),
                               (f"evil.example:{self.port}", 403), ("127.0.0.1:1", 403),
                               (f"192.168.1.5:{self.port}", 403)):
            status, _, _ = self.call("GET", "/health", headers={"Host": host})
            self.assertEqual(status, expected, host)

    def test_allowed_host(self) -> None:
        self.server.allowed_hosts = frozenset({"studio.lan"})
        self.assertEqual(self.call("GET", "/health", headers={"Host": f"studio.lan:{self.port}"})[0], 200)

    def test_cross_site_write_is_refused(self) -> None:
        status, _, body = self.call("POST", "/ca/test/echo", {}, headers={"Origin": "http://evil.example"})
        self.assertEqual((status, body), (403, {"error": "cross-site request refused"}))
        own = f"http://127.0.0.1:{self.port}"
        self.assertEqual(self.call("POST", "/ca/test/echo", {}, headers={"Origin": own})[0], 201)
        self.assertEqual(self.call("POST", "/ca/test/echo", {},
                                   headers={"Sec-Fetch-Site": "cross-site"})[0], 403)


class DefaultTableTest(ServerCase):
    def test_default_server_uses_the_routes_package(self) -> None:
        self.start()
        self.assertEqual(self.server.table.rows, all_routes())
        self.assertEqual(self.call("GET", "/ca/test/refuse")[0], 404)
        self.assertIn("id", all_params())


if __name__ == "__main__":
    import unittest

    unittest.main()
