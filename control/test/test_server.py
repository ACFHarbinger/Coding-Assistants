"""The control server over HTTP.

CA's half: /health, roles, the access log, errors and the request gate of the ``/ca/`` routes.
Rogue Play's half: the dashboard routes and the bind-host policy (``serve``, ``main``,
session kinds, the worker control URL). Both run under unittest and pytest.
"""

from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import re
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stderr
from unittest.mock import patch

from src.agents import events
from src.agents.routes import ANY, OVERSEER, Route, all_params, all_routes
from src.artlab.jobs import workflow_names
from src.artlab.png_edit import encode_png
from src.server import (
    accounts,
    bind_host,
    bind_warnings,
    client_url_host,
    is_loopback,
    main,
    serve,
    session_kind_for,
    worker_control_url,
)
from src.server.accounts import bootstrap_overseer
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


# ---- Rogue Play: dashboard routes and the bind-host policy ----


class ServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        # CA_HOME too: the accounts store is CA's (``<data root>/control``), and a CA_HOME in
        # the developer's environment would otherwise be bootstrapped and rotated by the tests.
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOT": self._tmp.name + "/hot",
                                      "CA_HOME": self._tmp.name + "/ca"})
        env.start()
        self.addCleanup(env.stop)
        self._old = os.environ.get("ROGUE_PLAY_DATA")
        os.environ["ROGUE_PLAY_DATA"] = self._tmp.name
        self.token = bootstrap_overseer("test-overseer")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        host, port = self.server.server_address[:2]
        self.base = f"http://{host}:{port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        if self._old is None:
            os.environ.pop("ROGUE_PLAY_DATA", None)
        else:
            os.environ["ROGUE_PLAY_DATA"] = self._old
        self._tmp.cleanup()

    def _json(self, method: str, path: str, payload: dict | None = None, body: bytes | None = None, content_type: str = "application/json") -> tuple[int, dict]:
        data = body if body is not None else (None if payload is None else json.dumps(payload).encode())
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header("Authorization", "Bearer " + self.token)
        if data is not None:
            request.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(request) as response:
                raw = response.read()
                return response.status, json.loads(raw.decode()) if raw.startswith((b"{", b"[")) else {"raw": raw}
        except urllib.error.HTTPError as exc:
            try:
                return exc.code, json.loads(exc.read().decode())
            finally:
                exc.close()

    def test_queue_upload_and_page(self) -> None:
        with urllib.request.urlopen(self.base + "/studio") as response:
            page = response.read().decode()
        self.assertIn("Rogue Play art dashboard", page)
        self.assertNotIn("observatory", page.lower())
        status, health = self._json("GET", "/health")
        self.assertEqual(status, 200)
        self.assertTrue(health["ok"])
        if not workflow_names():
            self.skipTest("needs the host repository's pipeline/data/comfyui/workflows (Rogue Play's)")
        status, created = self._json(
            "POST",
            "/jobs",
            {"workflow": "card_art", "prompt": "warm wooden dummy", "seed": 4, "asset_id": "card.advance.art"},
        )
        self.assertEqual(status, 201)
        png = encode_png(1, 1, 3, [bytearray((9, 8, 7))])
        status, attached = self._json("POST", f"/jobs/{created['id']}/image", body=png, content_type="image/png")
        self.assertEqual(status, 200)
        self.assertTrue(attached["has_image"])
        with urllib.request.urlopen(urllib.request.Request(
            self.base + f"/jobs/{created['id']}/image",
            headers={"Authorization": "Bearer " + self.token},
        )) as response:
            self.assertEqual(response.headers.get("Content-Type"), "image/png")
            self.assertTrue(response.read().startswith(b"\x89PNG"))
        status, missing = self._json("GET", "/jobs/../../etc/passwd")
        self.assertEqual(status, 404)
        self.assertIn("error", missing)



class _NoBind(Exception):
    """Stands in for binding: the open-host tests never open a non-loopback socket."""


class BindHostTests(unittest.TestCase):
    """Loopback is the default; another host is allowed with a startup warning (Cross D5/Q6)."""

    def test_default_host_is_loopback(self) -> None:
        from src.config import host
        self.assertTrue(is_loopback(host()))
        self.assertEqual(bind_warnings("127.0.0.1", accounts_ready=False), [])
        self.assertEqual(bind_warnings("localhost", accounts_ready=False), [])
        self.assertEqual(bind_warnings("::1", accounts_ready=False), [])

    def test_open_host_warns_about_plain_http(self) -> None:
        lines = bind_warnings("0.0.0.0", accounts_ready=True)
        self.assertEqual(len(lines), 1)
        self.assertIn("not loopback", lines[0])
        self.assertIn("plain HTTP", lines[0])
        lines = bind_warnings("192.168.1.20", accounts_ready=False)
        self.assertEqual(len(lines), 2)
        self.assertIn("local overseer", lines[1])

    def test_client_url_host_dials_wildcards_on_loopback(self) -> None:
        self.assertEqual(client_url_host("0.0.0.0"), "127.0.0.1")
        self.assertEqual(client_url_host("::"), "[::1]")
        self.assertEqual(client_url_host("::1"), "[::1]")
        self.assertEqual(client_url_host("10.0.0.5"), "10.0.0.5")
        self.assertEqual(client_url_host("127.0.0.1"), "127.0.0.1")

    def test_bracketed_and_long_form_hosts(self) -> None:
        # URL brackets are dropped before bind; every spelling of the IPv6 wildcard dials ::1.
        self.assertEqual(bind_host(" [::1] "), "::1")
        self.assertEqual(bind_host("studio-box.lan"), "studio-box.lan")
        self.assertEqual(client_url_host("[::1]"), "[::1]")
        self.assertEqual(client_url_host("[::]"), "[::1]")
        self.assertEqual(client_url_host("0:0:0:0:0:0:0:0"), "[::1]")
        self.assertEqual(client_url_host("studio-box.lan"), "studio-box.lan")
        self.assertTrue(is_loopback("[::1]"))

    def test_main_accepts_open_host_and_warns(self) -> None:
        err = io.StringIO()
        with patch("src.server.serving.DashboardHTTPServer", side_effect=_NoBind) as fake, \
                patch("src.server.serving.accounts_initialized", return_value=True), \
                redirect_stderr(err), self.assertRaises(_NoBind):
            main(["--host", "0.0.0.0", "--port", "0"])
        self.assertEqual(fake.call_args.args[0], ("0.0.0.0", 0))
        self.assertIn("not loopback", err.getvalue())

    def test_serve_accepts_open_host_and_warns(self) -> None:
        # Once an account exists. Rogue Play's server also started with none (and warned that
        # every caller was then the local overseer); the merged server refuses that, see below.
        err = io.StringIO()
        with patch("src.server.serving.DashboardHTTPServer", side_effect=_NoBind) as fake, \
                patch("src.server.serving.accounts_initialized", return_value=True), \
                redirect_stderr(err), self.assertRaises(_NoBind):
            serve("0.0.0.0", 0)
        self.assertEqual(fake.call_args.args[0], ("0.0.0.0", 0))
        self.assertIn("not loopback", err.getvalue())

    def test_serve_and_main_refuse_open_host_without_accounts(self) -> None:
        # CA's rule, which replaces Rogue Play's warn-and-serve for the one server (the warning
        # for this case, bind_warnings(..., accounts_ready=False), stays for callers of that).
        for start in (lambda: serve("0.0.0.0", 0), lambda: main(["--host", "0.0.0.0", "--port", "0"])):
            with patch("src.server.serving.DashboardHTTPServer", side_effect=_NoBind) as fake, \
                    patch("src.server.serving.accounts_initialized", return_value=False), \
                    redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as refused:
                start()
            self.assertIn("accounts bootstrap", str(refused.exception.code))
            fake.assert_not_called()

    def test_a_busy_port_is_a_clear_startup_error(self) -> None:
        with socket.socket() as holder:
            holder.bind(("127.0.0.1", 0))
            holder.listen(1)
            busy = holder.getsockname()[1]
            err = io.StringIO()
            with redirect_stderr(err), self.assertRaises(SystemExit) as stopped:
                main(["--host", "127.0.0.1", "--port", str(busy)])
        self.assertEqual(stopped.exception.code, 1)
        message = err.getvalue()
        self.assertIn(f"cannot serve on 127.0.0.1:{busy}", message)
        self.assertIn("--port", message)
        self.assertNotIn("Traceback", message)

    def test_loopback_main_prints_no_warning(self) -> None:
        err = io.StringIO()
        with patch("src.server.serving.DashboardHTTPServer", side_effect=_NoBind), \
                redirect_stderr(err), self.assertRaises(_NoBind):
            main(["--host", "127.0.0.1", "--port", "0"])
        self.assertEqual(err.getvalue(), "")


class _FakeServer:
    """Stands in for DashboardHTTPServer: records the session kind, never opens a socket."""

    def __init__(self, address, **_):
        self.server_address = address

    def serve_forever(self):
        if threading.current_thread() is threading.main_thread():
            raise KeyboardInterrupt  # main() stops; serve() runs this in its own thread

    def server_close(self):
        pass


class SessionKindTests(unittest.TestCase):
    """/health and /overview report the truthful kind: a non-loopback bind is 'network'."""

    def test_kind_follows_the_bind(self) -> None:
        for host in ("127.0.0.1", "localhost", "::1", "[::1]"):
            self.assertEqual(session_kind_for(host), "loopback")
            self.assertEqual(session_kind_for(host, "ssh-forwarded"), "ssh-forwarded")
        for host in ("0.0.0.0", "::", "192.168.1.20", "studio-box.lan"):
            self.assertEqual(session_kind_for(host), "network")
            self.assertEqual(session_kind_for(host, "network"), "network")
            self.assertEqual(session_kind_for(host, "ssh-forwarded"), "network")

    def test_contradicting_kinds_are_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "--session-kind loopback does not match --host 0.0.0.0"):
            session_kind_for("0.0.0.0", "loopback")
        with self.assertRaisesRegex(ValueError, "needs a non-loopback --host"):
            session_kind_for("127.0.0.1", "network")
        with self.assertRaisesRegex(ValueError, "invalid session kind"):
            session_kind_for("127.0.0.1", "public")

    def test_main_refuses_declared_loopback_on_an_open_bind_before_binding(self) -> None:
        err = io.StringIO()
        with patch("src.server.serving.DashboardHTTPServer", side_effect=_NoBind) as fake, \
                redirect_stderr(err), self.assertRaises(SystemExit) as stop:
            main(["--host", "0.0.0.0", "--port", "0", "--session-kind", "loopback"])
        self.assertEqual(stop.exception.code, 2)
        fake.assert_not_called()
        self.assertIn("--session-kind loopback does not match --host 0.0.0.0", err.getvalue())
        self.assertNotIn("Traceback", err.getvalue())

    def test_serve_refuses_declared_loopback_on_an_open_bind_before_binding(self) -> None:
        with patch("src.server.serving.DashboardHTTPServer", side_effect=_NoBind) as fake, \
                self.assertRaises(ValueError):
            serve("192.168.1.20", 0, session_kind="loopback")
        fake.assert_not_called()

    def test_main_and_serve_report_network_on_an_open_bind(self) -> None:
        made = []

        def build(address, **kwargs):
            made.append(_FakeServer(address, **kwargs))
            return made[-1]

        with patch("src.server.serving.DashboardHTTPServer", side_effect=build), \
                patch("src.server.serving.accounts_initialized", return_value=True), \
                redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            main(["--host", "0.0.0.0", "--port", "0"])
            server = serve("0.0.0.0", 0)
            main(["--host", "127.0.0.1", "--port", "0"])
        self.assertEqual([m.session_kind for m in made], ["network", "network", "loopback"])
        self.assertEqual(server.session_kind, "network")
        self.assertFalse(server.ssh_forwarded)

    def test_cli_leaves_the_kind_to_the_server_when_not_declared(self) -> None:
        from src.main import main as cli_main

        with patch("src.server.main") as serve_main:
            self.assertEqual(cli_main(["serve", "--host", "0.0.0.0"]), 0)
        self.assertNotIn("--session-kind", serve_main.call_args.args[0])


class WorkerControlUrlTests(unittest.TestCase):
    """Job workers get a loopback control URL unless the server is bound to one LAN address."""

    def test_wildcard_binds_hand_workers_loopback(self) -> None:
        # 0.0.0.0 and :: also listen on loopback, so the per-job token never crosses the LAN.
        self.assertEqual(worker_control_url("0.0.0.0", 8877), "http://127.0.0.1:8877")
        self.assertEqual(worker_control_url("::", 8877), "http://[::1]:8877")
        self.assertEqual(worker_control_url("[::]", 8877), "http://[::1]:8877")
        self.assertEqual(worker_control_url("127.0.0.1", 8877), "http://127.0.0.1:8877")

    def test_one_lan_address_is_handed_out(self) -> None:
        self.assertEqual(worker_control_url("192.168.1.20", 8877), "http://192.168.1.20:8877")
        self.assertEqual(worker_control_url("fe80::1", 8877), "http://[fe80::1]:8877")


def _ipv6_loopback_available() -> bool:
    if not socket.has_ipv6:
        return False
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_STREAM) as probe:
            probe.bind(("::1", 0))
        return True
    except OSError:
        return False


class LoopbackBindTests(unittest.TestCase):
    """Real binds, loopback only (port 0): the control URL handed to job workers."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOT": self._tmp.name + "/hot",
                                      "ROGUE_PLAY_DATA": self._tmp.name,
                                      "CA_HOME": self._tmp.name + "/ca"})
        env.start()
        self.addCleanup(env.stop)

    @contextlib.contextmanager
    def _serve(self, host: str):
        # One at a time: the pipeline supervisor holds a lock on the shared data root.
        server = serve(host, 0)
        try:
            yield server
        finally:
            server.shutdown()
            server.server_close()

    def _health(self, url: str) -> int:
        with urllib.request.urlopen(url + "/health", timeout=5) as response:
            return response.status

    def test_ipv4_loopback_control_url(self) -> None:
        with self._serve("127.0.0.1") as server:
            port = server.server_address[1]
            self.assertEqual(server.supervisor.control_url, f"http://127.0.0.1:{port}")
            self.assertEqual(self._health(server.supervisor.control_url), 200)

    def test_health_answers_a_lan_address_on_a_wildcard_bind_like_ca_routes_do(self) -> None:
        """CA's dashboard and the Android client probe /health by the LAN address of the server."""
        token = bootstrap_overseer("tester")
        with self._serve("0.0.0.0") as server:
            port = server.server_address[1]
            lan = {"Host": f"192.168.1.5:{port}", "Authorization": f"Bearer {token}"}

            def get(path: str, headers: dict[str, str]) -> int:
                connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
                try:
                    connection.request("GET", path, headers=headers)
                    return connection.getresponse().status
                finally:
                    connection.close()

            self.assertEqual(get("/health", lan), 200)
            self.assertEqual(get("/ca/events", lan), 200)
            self.assertEqual(get("/tasks", lan), 403)  # Rogue Play's routes keep their stricter rule
            self.assertEqual(get("/health", {**lan, "Host": f"rebind.example:{port}"}), 403)

    def test_ipv6_loopback_plain_and_bracketed(self) -> None:
        if not _ipv6_loopback_available():
            self.skipTest("IPv6 loopback not available")
        for host in ("::1", "[::1]"):
            with self.subTest(host=host), self._serve(host) as server:
                self.assertEqual(server.address_family, socket.AF_INET6)
                port = server.server_address[1]
                self.assertEqual(server.supervisor.control_url, f"http://[::1]:{port}")
                self.assertEqual(self._health(server.supervisor.control_url), 200)


class NonRoguePlayHostTests(unittest.TestCase):
    """A host repository without ``pipeline/``: Rogue Play's routes say so, they do not crash."""

    REASON = "not Rogue Play's"

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        host = os.path.join(self._tmp.name, "host")
        os.makedirs(host)
        # Nothing may reach the real home (the playtests store sits under it), a real gh or the
        # network: HOME and the XDG dirs are temporary, and ``gh`` on PATH is a recorder that fails.
        bin_dir = os.path.join(self._tmp.name, "bin")
        os.makedirs(bin_dir)
        self.gh_calls = os.path.join(self._tmp.name, "gh-calls")
        gh = os.path.join(bin_dir, "gh")
        with open(gh, "w", encoding="utf-8") as handle:
            handle.write(f'#!/bin/sh\necho "$@" >> "{self.gh_calls}"\nexit 1\n')
        os.chmod(gh, 0o755)
        env = patch.dict(os.environ, {"ROGUE_PLAY_HOST_ROOT": host,
                                      "ROGUE_PLAY_DATA": self._tmp.name + "/data",
                                      "ROGUE_PLAY_HOT": self._tmp.name + "/hot",
                                      "CA_HOME": self._tmp.name + "/ca",
                                      "HOME": self._tmp.name + "/home",
                                      "XDG_CONFIG_HOME": self._tmp.name + "/home/config",
                                      "XDG_STATE_HOME": self._tmp.name + "/home/state",
                                      "XDG_DATA_HOME": self._tmp.name + "/home/data",
                                      "XDG_CACHE_HOME": self._tmp.name + "/home/cache",
                                      "PATH": bin_dir + os.pathsep + os.environ.get("PATH", "")})
        env.start()
        self.addCleanup(env.stop)
        os.makedirs(self._tmp.name + "/home")
        self.server = serve("127.0.0.1", 0)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.port = self.server.server_address[1]

    def _request(self, method: str, path: str, body: bytes | None = None) -> tuple[int, bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=15)
        try:
            headers = {"Host": f"127.0.0.1:{self.port}"}
            if body is not None:
                headers["Content-Type"] = "application/json"
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            return response.status, response.read()
        finally:
            connection.close()

    def _get(self, path: str) -> tuple[int, bytes]:
        return self._request("GET", path)

    def test_routes_that_read_host_files_answer_503_with_the_reason(self) -> None:
        for path in ("/lore/index", "/lore/changes", "/lore/decisions", "/lore/concordance",
                     "/lore/timeline", "/lore/portrait/x", "/cast/meta", "/cast/view", "/cast/health",
                     "/cast/composition", "/research/gpu-usage", "/catalog/images", "/catalog/search",
                     "/ingest/tag-vocab"):
            with self.subTest(path=path):
                status, raw = self._get(path)
                self.assertEqual(status, 503, raw)
                self.assertIn(self.REASON, json.loads(raw)["error"])

    def _sweep(self, methods: tuple[str, ...]) -> list[tuple]:
        """Request every Rogue Play row of ``methods`` (a ``*`` row counts as GET)."""
        from src.server import routes
        failures = []
        for row in routes.ROUTES:
            method = "GET" if row.method == "*" else row.method
            if method not in methods:
                continue
            path = re.sub(r"\{(\w+)\}", lambda m: "a" * 32 if m.group(1) in ("id", "job", "pid") else "x",
                          row.path)
            if path.startswith(("/research/comfy", "/board/")):
                continue  # a ComfyUI on a fixed local port; the GitHub CLI
            status, raw = self._request(method, path, None if method == "GET" else b"{}")
            if status == 500 or b"catalog bridge" in raw:
                failures.append((method, path, status, raw[:100]))
        return failures

    def test_no_route_of_rogue_play_answers_500(self) -> None:
        self.assertEqual(self._sweep(("GET",)), [])
        self.assertFalse(os.path.exists(self.gh_calls), "a test reached the GitHub CLI")

    def test_no_write_route_of_rogue_play_answers_500(self) -> None:
        self.assertEqual(self._sweep(("POST", "PUT", "PATCH", "DELETE")), [])
        self.assertFalse(os.path.exists(self.gh_calls), "a test reached the GitHub CLI")

    def test_a_crash_in_a_rogue_play_route_is_a_503_here_and_a_500_on_a_rogue_play_host(self) -> None:
        def boom(*args, **kwargs):
            raise RuntimeError("/secret/path")

        with patch("src.server.routes.handle", boom), redirect_stderr(io.StringIO()):
            status, raw = self._get("/lore/index")
            self.assertEqual(status, 503, raw)
            self.assertIn(self.REASON, json.loads(raw)["error"])
            self.assertNotIn(b"/secret/path", raw)
            os.makedirs(os.path.join(os.environ["ROGUE_PLAY_HOST_ROOT"], "pipeline"))
            status, raw = self._get("/lore/index")
            self.assertEqual((status, json.loads(raw)), (500, {"error": "internal error"}))

    def test_health_and_ca_routes_are_unaffected(self) -> None:
        self.assertEqual(self._get("/health")[0], 200)
        self.assertEqual(self._get("/ca/events")[0], 200)


if __name__ == "__main__":
    unittest.main()
