"""The listeners family and the endpoint link rows over HTTP (127.0.0.1 port 0)."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import listeners
from src.agents.listeners import sockets, tcp_server
from src.agents.llm import llm
from src.agents.routes import ANY, OVERSEER
from src.agents.routes import endpoint as endpoint_family
from src.agents.routes import listeners as family
from src.agents.secret.endpoint_url import ENDPOINT_URL_ERROR
from src.agents.settings import SettingsStore
from src.server import accounts
from support import ServerCase

_real_listen = sockets.listen


def loopback_only(host: str, port: int) -> socket.socket:
    if (host, port) != ("127.0.0.1", 0):
        raise AssertionError(f"test tried to bind {host}:{port}")
    return _real_listen(host, port)


class RouteTableTest(ServerCase):
    def test_roles(self) -> None:
        roles = {(r.method, r.path): r.role for r in family.ROUTES}
        self.assertEqual(roles, {
            ("GET", "/ca/listeners"): ANY,
            ("POST", "/ca/listeners/tcp/start"): OVERSEER,
            ("POST", "/ca/listeners/tcp/stop"): OVERSEER,
            ("POST", "/ca/listeners/a2a/start"): OVERSEER,
            ("POST", "/ca/listeners/a2a/stop"): OVERSEER,
            ("GET", "/ca/listeners/ip"): ANY,
        })
        # P14-SERVER-FINISH folded routes/endpoint_link.py into routes/endpoint.py: the link
        # rows follow the credential rows, so the table keeps its order.
        rows = [(r.method, r.path, r.role, r.call.__name__) for r in endpoint_family.ROUTES]
        self.assertEqual(rows, [
            ("GET", "/ca/endpoint/credential", OVERSEER, "endpoint_credential_status"),
            ("POST", "/ca/endpoint/credential/set", OVERSEER, "endpoint_credential_set"),
            ("POST", "/ca/endpoint/credential/clear", OVERSEER, "endpoint_credential_clear"),
            ("POST", "/ca/endpoint/connect", OVERSEER, "endpoint_link_connect"),
            ("POST", "/ca/endpoint/disconnect", OVERSEER, "endpoint_link_disconnect"),
            ("GET", "/ca/endpoint/health", OVERSEER, "endpoint_link_health"),
        ])
        from src.agents import routes

        everything = routes.all_routes()
        self.assertTrue(set(family.ROUTES) <= set(everything))
        self.assertTrue(set(endpoint_family.ROUTES) <= set(everything))

    def test_start_stop_and_link_rows_need_the_overseer(self) -> None:
        accounts.bootstrap_overseer("cross")
        partner = accounts.save_account("pat", "partner")["token"]
        self.start(rows=family.ROUTES + endpoint_family.ROUTES)
        for method, path, body in (("POST", "/ca/listeners/tcp/start", {}), ("POST", "/ca/listeners/tcp/stop", {}),
                                   ("POST", "/ca/listeners/a2a/start", {}), ("POST", "/ca/listeners/a2a/stop", {}),
                                   ("POST", "/ca/endpoint/connect", {"endpoint": "http://127.0.0.1:1/v1"}),
                                   ("POST", "/ca/endpoint/disconnect", {"endpoint": "x"}),
                                   ("GET", "/ca/endpoint/health?endpoint=x&endpoint_state=disconnected", None)):
            with self.subTest(path=path):
                self.assertEqual(self.call(method, path, body, token=partner)[::2],
                                 (403, {"error": "overseer role required"}))
        self.assertEqual(self.call("GET", "/ca/listeners", token=partner)[0], 200)


class ListenersHttpTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        for patcher in (mock.patch.object(sockets, "listen", loopback_only),
                        mock.patch.object(listeners, "bind_address", lambda: ("127.0.0.1", 0)),
                        mock.patch.object(tcp_server, "LOCAL_IP_PROBE", ("127.0.0.1", 9)),
                        mock.patch.object(listeners.a2a_server, "DEFAULT_A2A_PORT", 0),
                        mock.patch.dict(os.environ, {"CA_SECRET_BACKEND": "file"})):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(listeners.stop_all)
        previous = llm.set_attached_endpoint(None)
        self.addCleanup(llm.set_attached_endpoint, previous)
        self.start(rows=family.ROUTES)

    def test_tcp_start_status_stop(self) -> None:
        status, _, address = self.call("POST", "/ca/listeners/tcp/start", {"bind": "127.0.0.1"})
        self.assertEqual(status, 200)
        self.assertTrue(address.startswith("127.0.0.1:"), address)
        _, _, state = self.call("GET", "/ca/listeners")
        self.assertEqual((state["tcp"]["running"], state["tcp"]["address"]), (True, address))
        self.assertEqual(self.call("POST", "/ca/listeners/tcp/stop", {})[::2], (200, None))
        self.assertFalse(self.call("GET", "/ca/listeners")[2]["tcp"]["running"])

    def test_bad_bodies(self) -> None:
        self.assertEqual(self.call("POST", "/ca/listeners/tcp/start", {"bind": 5})[::2],
                         (400, {"error": "bind must be a string or null"}))
        self.assertEqual(self.call("POST", "/ca/listeners/tcp/start", {"bind": "nope"})[::2],
                         (400, {"error": "bind must be an IP address"}))
        self.assertEqual(self.call("POST", "/ca/listeners/a2a/start", {"port": 70000})[::2],
                         (400, {"error": "port must be an integer from 0 to 65535 or null"}))

    def test_a2a_start_refused_then_allowed(self) -> None:
        self.assertEqual(self.call("POST", "/ca/listeners/a2a/start", {})[::2],
                         (409, {"error": "A2A listener is disabled (orchestration.a2a_enabled)"}))
        settings = SettingsStore.open()
        settings.set_a2a_enabled(True)
        settings.save()
        status, _, address = self.call("POST", "/ca/listeners/a2a/start", {"port": 0})
        self.assertEqual(status, 200)
        self.assertTrue(address.startswith("127.0.0.1:"))
        self.assertEqual(self.call("GET", "/ca/listeners")[2]["a2a"], {"running": True, "address": address})
        self.assertEqual(self.call("POST", "/ca/listeners/a2a/stop", {})[0], 200)

    def test_server_ip(self) -> None:
        self.assertEqual(self.call("GET", "/ca/listeners/ip")[::2], (200, "127.0.0.1"))


class EndpointLinkHttpTest(ServerCase):
    def setUp(self) -> None:
        super().setUp()
        previous = llm.set_attached_endpoint(None)
        self.addCleanup(llm.set_attached_endpoint, previous)
        self.start(rows=endpoint_family.ROUTES)

    def test_connect_disconnect_and_health(self) -> None:
        self.assertEqual(self.call("POST", "/ca/endpoint/connect", {"endpoint": " http://127.0.0.1:1/v1 "})[::2],
                         (200, {"endpoint": "http://127.0.0.1:1/v1", "state": "connected", "owns_process": False}))
        from src.agents import endpoint_link

        self.assertIs(llm._attached_endpoint, endpoint_link.attached_endpoint)
        self.assertEqual(self.call("POST", "/ca/endpoint/connect", {"endpoint": "file:///x"})[::2],
                         (400, {"error": ENDPOINT_URL_ERROR}))
        self.assertEqual(self.call("POST", "/ca/endpoint/disconnect", {"endpoint": " x "})[::2],
                         (200, {"endpoint": "x", "state": "disconnected", "owns_process": False}))
        self.assertEqual(self.call("GET", "/ca/endpoint/health?endpoint=http://h/v1&endpoint_state=disconnected")[::2],
                         (200, {"kind": "not_probed", "status": None,
                                "message": "Disconnected. Reachability was not checked."}))
        self.assertEqual(self.call("GET", "/ca/endpoint/health?endpoint=x&endpoint_state=maybe")[::2],
                         (400, {"error": "endpoint_state must be connected or disconnected"}))
        self.assertEqual(self.call("GET", "/ca/endpoint/health?endpoint_state=connected")[::2],
                         (400, {"error": "endpoint must be a string"}))
        self.assertEqual(self.call("POST", "/ca/endpoint/connect", {})[::2],
                         (400, {"error": "endpoint must be a string"}))


# A fresh process starts both listeners on 127.0.0.1:0 and exits normally. A check registered
# before ``src.agents.listeners`` is imported runs after its atexit ``stop_all`` (atexit is
# last-in, first-out) and finds both ports closed.
EXIT_SCRIPT = """
import atexit, socket
ports = []
def check():
    from src.agents import listeners
    for port in ports:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=2).close()
            print("open", port)
        except OSError:
            print("closed")
    print("cleared" if listeners._tcp is None and listeners._a2a is None else "kept")
atexit.register(check)
from src.agents import listeners
from src.agents.listeners import tcp_server
from src.agents.settings import SettingsStore
listeners.bind_address = lambda: ("127.0.0.1", 0)
tcp_server.LOCAL_IP_PROBE = ("127.0.0.1", 9)
settings = SettingsStore.open()
settings.set_a2a_enabled(True)
settings.save()
listeners.start_tcp_server()
ports.append(listeners._tcp.bound[1])
ports.append(int(listeners.start_a2a_server(port=0).rsplit(":", 1)[1]))
print("started")
"""


class ExitTest(unittest.TestCase):
    def test_a_normal_exit_stops_both_listeners(self) -> None:
        control = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory(prefix="ca-p14-test-") as tmp:
            env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(control), "CA_HOME": str(Path(tmp) / "ca"),
                   "HOME": tmp, "XDG_CONFIG_HOME": str(Path(tmp) / "xdg"), "CA_SECRET_BACKEND": "file",
                   "CA_TCP_AUTH_TOKEN": "exit-test-token"}
            done = subprocess.run([sys.executable, "-c", EXIT_SCRIPT], cwd=control, env=env, capture_output=True,
                                  text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(done.stdout.split(), ["started", "closed", "closed", "cleared"], done.stderr)
