"""Start and stop hooks (P14-SERVER-FINISH 1): ``serve('127.0.0.1', 0)`` runs the families'
start hooks, and its shutdown stops the port 5555 listener, the A2A listener, the remote
runners and the orchestrator's background loops in process, not only at exit.

Every socket is 127.0.0.1 port 0; the remote runner gets a scripted transport (no bot API).
"""

from __future__ import annotations

import argparse
import contextlib
import io
import os
import socket
import subprocess
import sys
import threading
from pathlib import Path
from unittest import mock

from src.agents import background, endpoint_link, lifecycle, listeners
from src.agents.a2a import server as a2a_server
from src.agents.listeners import sockets, tcp_server
from src.agents.llm import llm
from src.agents.remote import runner
from src.agents.secret import SecretString
from src.agents.settings import SettingsStore
from src.server import serving
from src.server.serving import serve
from support import TempHome
from test_orchestrator_support import wait_for

_real_listen = sockets.listen
CONTROL = Path(__file__).resolve().parents[1]


def loopback_only(host: str, port: int) -> socket.socket:
    if (host, port) != ("127.0.0.1", 0):
        raise AssertionError(f"test tried to bind {host}:{port}")
    return _real_listen(host, port)


class IdleTelegram:
    """A Telegram transport with nothing to say."""

    def __init__(self) -> None:
        self.calls = threading.Event()

    def get_updates(self, token: str, offset: int) -> tuple[int, list]:
        self.calls.set()
        threading.Event().wait(0.02)
        return 0, []

    def send_message(self, *args: object) -> None:
        return None


class HookCase(TempHome):
    def setUp(self) -> None:
        super().setUp()
        for patcher in (mock.patch.object(sockets, "listen", loopback_only),
                        mock.patch.object(listeners, "bind_address", lambda: ("127.0.0.1", 0)),
                        mock.patch.object(tcp_server, "LOCAL_IP_PROBE", ("127.0.0.1", 9)),
                        mock.patch.dict(os.environ, {"CA_SECRET_BACKEND": "file", "CA_TCP_AUTH_TOKEN": "t"})):
            patcher.start()
            self.addCleanup(patcher.stop)
        previous = llm.set_attached_endpoint(None)
        self.addCleanup(llm.set_attached_endpoint, previous)
        for stop in (listeners.stop_all, background.stop, runner.stop_all):
            self.addCleanup(stop)

    def hook(self, kind: str, fn=None) -> list:
        """Register a recording hook for this test only."""
        seen: list = []
        fn = fn or (lambda: seen.append(kind))
        (lifecycle.on_start if kind == "start" else lifecycle.on_stop)(fn)
        self.addCleanup(lifecycle.forget, fn)
        return seen

    def serve(self) -> serving.ControlHTTPServer:
        server = serve("127.0.0.1", 0)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server


class StartHookTest(HookCase):
    def test_serve_wires_the_attached_endpoint_seam(self) -> None:
        self.assertIs(llm._attached_endpoint, llm._attached_endpoint_not_ported)
        self.serve()
        self.assertIs(llm._attached_endpoint, endpoint_link.attached_endpoint)

    def test_a_saved_connected_endpoint_is_honoured_without_an_endpoint_call(self) -> None:
        # The seam a run consults right after start: a connected address passes, a
        # disconnected one is refused with Rust's text (endpoint_link.rs).
        self.serve()
        self.assertEqual(llm._attached_endpoint(" http://127.0.0.1:9/v1 ", "connected"), "http://127.0.0.1:9/v1")
        with self.assertRaisesRegex(Exception, "disconnected"):
            llm._attached_endpoint("http://127.0.0.1:9/v1", "disconnected")

    def test_start_hooks_run_once_per_server(self) -> None:
        seen = self.hook("start")
        server = self.serve()
        server.start_hooks()
        self.assertEqual(seen, ["start"])

    def test_a_table_built_without_serve_runs_no_hooks(self) -> None:
        seen = self.hook("start")
        stops = self.hook("stop")
        server = serving.ControlHTTPServer(("127.0.0.1", 0))
        server.server_close()
        self.assertEqual((seen, stops), ([], []))


class StopHookTest(HookCase):
    def test_shutdown_stops_listeners_runners_and_loops(self) -> None:
        settings = SettingsStore.open()
        settings.set_a2a_enabled(True)
        settings.save()
        server = self.serve()
        listeners.start_tcp_server()
        with mock.patch.object(a2a_server, "DEFAULT_A2A_PORT", 0):
            listeners.start_a2a_server()
        transport = IdleTelegram()
        started, _ = runner.start_telegram(SecretString("bot-token"), transport, root=self.home)
        self.assertTrue(transport.calls.wait(5))
        background.start()
        state = listeners.status()
        self.assertEqual((state["tcp"]["running"], state["a2a"]["running"]), (True, True))
        self.assertTrue(background.running())

        server.shutdown()

        state = listeners.status()
        self.assertEqual((state["tcp"]["running"], state["a2a"]["running"]), (False, False))
        self.assertFalse(background.running())
        self.assertIsNone(runner.runner(runner.TELEGRAM))
        self.assertTrue(wait_for(lambda: not started.alive))

    def test_the_listeners_sockets_are_closed(self) -> None:
        server = self.serve()
        listeners.start_tcp_server()
        bound = listeners._tcp.bound
        server.shutdown()
        with self.assertRaises(OSError):
            socket.create_connection(bound, timeout=2).close()

    def test_stop_hooks_run_once_for_shutdown_then_close(self) -> None:
        seen = self.hook("stop")
        server = self.serve()
        server.shutdown()
        server.server_close()
        self.assertEqual(seen, ["stop"])

    def test_close_alone_runs_the_stop_hooks(self) -> None:
        # As the serve command does: hooks started, no serve thread, then only close.
        seen = self.hook("stop")
        server = serving.ControlHTTPServer(("127.0.0.1", 0))
        server.start_hooks()
        server.server_close()
        self.assertEqual(seen, ["stop"])

    def test_a_failing_hook_does_not_keep_the_others_from_running(self) -> None:
        seen = self.hook("stop")

        def broken() -> None:
            raise RuntimeError("hook broke")

        self.hook("stop", broken)  # registered last, so it runs first
        server = self.serve()
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            server.shutdown()
        self.assertEqual(seen, ["stop"])
        self.assertIn("hook broke", err.getvalue())

    def test_stops_also_run_at_exit(self) -> None:
        script = ("from src.agents import lifecycle\n"
                  "lifecycle.on_stop(lambda: print('stopped at exit'))\n")
        env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(CONTROL), "CA_HOME": str(self.home / "child"),
               "HOME": str(self.home)}
        done = subprocess.run([sys.executable, "-c", script], cwd=CONTROL, env=env,
                              capture_output=True, text=True, timeout=60)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, "stopped at exit\n", ""))

    def test_hooks_of_modules_never_imported_are_skipped(self) -> None:
        stop = lifecycle._stop_loaded("src.agents.no_such_family", "stop")
        stop()  # nothing imported, nothing to stop


class ServeCommandTest(TempHome):
    """``python -m src.main serve`` builds its server directly: it runs the hooks too, and binds
    the saved ``network.control_host`` when ``--host`` is not given."""

    def run_command(self, host: str | None) -> list:
        calls: list = []

        class FakeServer:
            server_address = ("127.0.0.1", 8878)

            def __init__(self, address, **options) -> None:
                calls.append(("bind", address[0]))

            def start_hooks(self) -> None:
                calls.append("start")

            def serve_forever(self) -> None:
                raise KeyboardInterrupt

            def server_close(self) -> None:
                calls.append("close")

        args = argparse.Namespace(host=host, port=0, allow_host=[])
        with mock.patch.object(serving, "ControlHTTPServer", FakeServer), \
                contextlib.redirect_stdout(io.StringIO()):
            serving.run(args)
        return calls

    def test_hooks_run_and_the_default_host_is_loopback(self) -> None:
        self.assertEqual(self.run_command(None), [("bind", "127.0.0.1"), "start", "close"])

    def test_the_saved_control_host_is_used_without_host(self) -> None:
        settings = SettingsStore.open()
        settings.set_network_host("control_host", "::1")
        settings.save()
        self.assertEqual(self.run_command(None)[0], ("bind", "::1"))
        self.assertEqual(self.run_command("127.0.0.1")[0], ("bind", "127.0.0.1"))

    def test_a_saved_lan_host_still_needs_an_account(self) -> None:
        settings = SettingsStore.open()
        settings.set_network_host("control_host", "0.0.0.0")
        settings.save()
        with self.assertRaises(SystemExit):
            self.run_command(None)


if __name__ == "__main__":
    import unittest

    unittest.main()
