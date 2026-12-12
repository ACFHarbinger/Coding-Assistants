"""The port 5555 listener beyond the recorded sessions: StartTask, cancel and input reach the
orchestrator, TaskEvent forwarding, GetModels, framing limits, and where it binds.

Every socket here is 127.0.0.1 port 0: ``sockets.listen`` is wrapped by a tripwire that
refuses anything else, so the 0.0.0.0:5555 default is checked by the address chosen, never
bound.
"""

from __future__ import annotations

import errno
import json
import os
import socket
import threading
import unittest
from unittest import mock

from src.agents import background, events, listeners
from golden_support import load_fixture
from src.agents.agent import commands, llm_seam, memory_recall, periodic_consolidation
from src.agents.agent.task_state import TaskHandles
from src.agents.listeners import sockets, tcp_server, wire
from src.agents.settings import SettingsStore
from src.shared.errors import JobError
from support import TempHome
from test_orchestrator_support import ScriptedClient, config_json, wait_for

TOKEN = "tcp-test-token"
_real_listen = sockets.listen


def loopback_only(host: str, port: int) -> socket.socket:
    if (host, port) != ("127.0.0.1", 0):
        raise AssertionError(f"test tried to bind {host}:{port}")
    return _real_listen(host, port)


class ListenerCase(TempHome):
    def setUp(self) -> None:
        super().setUp()
        for patcher in (mock.patch.object(sockets, "listen", loopback_only),
                        mock.patch.dict(os.environ, {"CA_SECRET_BACKEND": "file", "CA_TCP_AUTH_TOKEN": TOKEN})):
            patcher.start()
            self.addCleanup(patcher.stop)
        from src.agents.llm import llm

        previous = llm.set_attached_endpoint(None)  # starting the listener installs the seam
        self.addCleanup(llm.set_attached_endpoint, previous)
        self.ws = self.home / "ws"
        self.ws.mkdir()
        settings = SettingsStore.open()
        settings.set_default_workspace(str(self.ws))
        settings.save()

    def serve(self, **seams) -> tcp_server.TcpServer:
        server = tcp_server.TcpServer("127.0.0.1", 0, ip=lambda: "127.0.0.1", **seams)
        server.start()
        self.addCleanup(server.stop)
        return server

    def connect(self, server: tcp_server.TcpServer, authenticate: bool = True) -> Client:
        client = Client(server)
        self.addCleanup(client.close)
        if authenticate:
            self.assertEqual(client.ask({"type": "Authenticate", "token": TOKEN}),
                             {"type": "Status", "running": True, "message": "Authenticated"})
        return client


class Client:
    def __init__(self, server: tcp_server.TcpServer) -> None:
        assert server.bound is not None
        self.sock = socket.create_connection(server.bound, timeout=10)
        self.reader = self.sock.makefile("rb")

    def send(self, request: dict | str) -> None:
        line = request if isinstance(request, str) else json.dumps(request, separators=(",", ":"))
        self.sock.sendall((line + "\n").encode("utf-8"))

    def read(self) -> dict | None:
        raw = self.reader.readline()
        return json.loads(raw) if raw else None

    def raw(self) -> bytes:
        """The next reply line as sent, newline included."""
        return self.reader.readline()

    def ask(self, request: dict | str) -> dict | None:
        self.send(request)
        return self.read()

    def close(self) -> None:
        self.reader.close()
        self.sock.close()


def start_task(task: str = "Build it") -> dict:
    return {"type": "StartTask", "config": config_json("/elsewhere", "Dev"), "task": task}


class StartTaskTest(ListenerCase):
    def test_start_task_runs_on_the_desktop_workspace_and_replies_when_done(self) -> None:
        seen: list = []

        def runner(config, task, task_id):
            seen.append((config.work_dir, task, task_id))
            return {"task_id": task_id, "result": "all done"}

        client = self.connect(self.serve(runner=runner))
        self.assertEqual(client.ask(start_task()), {"type": "TaskComplete", "result": "all done"})
        self.assertEqual(seen[0][:2], (str(self.ws), "Build it"))
        self.assertRegex(seen[0][2], r"^[A-Za-z0-9_-]+$")

    def test_a_failed_task_is_an_error_line(self) -> None:
        def runner(config, task, task_id):
            raise commands.RunError("No roles configured")

        client = self.connect(self.serve(runner=runner))
        self.assertEqual(client.ask(start_task()), {"type": "Error", "message": "No roles configured"})

    def test_cancel_and_input_reach_the_running_task(self) -> None:
        release = threading.Event()
        cancelled: list[str] = []
        inputs: list[tuple[str, str]] = []
        started: list[str] = []

        def runner(config, task, task_id):
            started.append(task_id)
            release.wait(10)
            return {"task_id": task_id, "result": "stopped"}

        server = self.serve(runner=runner, cancel=cancelled.append, submit=lambda t, s: inputs.append((t, s)))
        client = self.connect(server)
        client.send(start_task())
        self.assertTrue(wait_for(lambda: server.running_tasks() != []))
        # The connection keeps reading while the task runs.
        self.assertEqual(client.ask({"type": "GetStatus"}), {"type": "Status", "running": True, "message": "Connected"})
        self.assertEqual(client.ask({"type": "SubmitInput", "input": "yes"}),
                         {"type": "Status", "running": True, "message": "Input submitted"})
        self.assertTrue(wait_for(lambda: inputs == [(started[0], "yes")]))
        self.assertEqual(client.ask({"type": "CancelTask"}),
                         {"type": "Status", "running": False, "message": "Cancel request sent"})
        self.assertEqual(cancelled, started)
        release.set()
        self.assertEqual(client.read(), {"type": "TaskComplete", "result": "stopped"})
        self.assertTrue(wait_for(lambda: server.running_tasks() == []))

    def test_rusts_android_events_are_published(self) -> None:
        from test_orchestrator_support import published

        client = self.connect(self.serve(runner=lambda c, t, i: {"task_id": i, "result": "r"}))
        request = start_task("Ship")
        client.ask(request)
        client.ask({"type": "CancelTask"})
        client.ask({"type": "SubmitInput", "input": "yes"})
        task_request = published("android-task-request")
        self.assertEqual(task_request[0]["task"], "Ship")
        self.assertEqual(task_request[0]["config"]["work_dir"], "/elsewhere")  # as the phone sent it
        self.assertEqual(len(published("android-cancel-request")), 1)
        self.assertEqual(published("android-input"), [{"topic": "android-input", "input": "yes"}])

    def test_cancel_and_input_with_no_task_keep_rusts_replies(self) -> None:
        calls: list = []
        client = self.connect(self.serve(cancel=calls.append, submit=lambda *a: calls.append(a)))
        self.assertEqual(client.ask({"type": "CancelTask"})["message"], "Cancel request sent")
        self.assertEqual(client.ask({"type": "SubmitInput", "input": "x"})["message"], "Input submitted")
        self.assertEqual(calls, [])

    def test_orchestrator_errors_on_input_never_reach_the_client(self) -> None:
        release = threading.Event()

        def runner(config, task, task_id):
            release.wait(10)
            return {"task_id": task_id, "result": "r"}

        def submit(task_id, text):
            raise commands.RunError("No active task")

        server = self.serve(runner=runner, submit=submit)
        client = self.connect(server)
        client.send(start_task())
        self.assertTrue(wait_for(lambda: server.running_tasks() != []))
        with mock.patch.object(tcp_server.sys, "stderr"):
            self.assertEqual(client.ask({"type": "SubmitInput", "input": "x"})["message"], "Input submitted")
        release.set()
        self.assertEqual(client.read()["type"], "TaskComplete")


class OrchestratorIntegrationTest(ListenerCase):
    def setUp(self) -> None:
        super().setUp()
        for target, value in ((memory_recall, ("RECALL", lambda hub, q, limit, ws: [])),
                              (background.Poller, ("start", lambda self: None))):
            patcher = mock.patch.object(target, *value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(background.stop)
        periodic_consolidation.reset()
        self.client = ScriptedClient(["x", "s"])
        llm_seam.set_client(self.client)
        self.addCleanup(llm_seam.set_client, None)

    def test_start_task_runs_the_real_orchestrator_and_forwards_its_events(self) -> None:
        client = self.connect(self.serve())
        client.send(start_task())
        lines = []
        while True:
            line = client.read()
            self.assertIsNotNone(line)
            lines.append(line)
            if line["type"] != "TaskEvent":
                break
        self.assertEqual(lines[-1], {"type": "TaskComplete", "result": "## Dev Output\nx\n\n"})
        self.assertTrue(any(line["type"] == "TaskEvent" for line in lines[:-1]), lines)
        self.assertEqual(self.client.calls[0]["work_dir"], str(self.ws))


    def test_a_cancel_before_the_task_registers_still_cancels_it(self) -> None:
        # StartTask hands the task to its own thread; a CancelTask that arrives before
        # run_agent_task has registered it used to find nothing and cancel nothing.
        gate = threading.Event()

        def runner(config, task, task_id):
            gate.wait(10)
            return tcp_server.run_agent_task(config, task, task_id)

        tokens: list[threading.Event] = []

        def blocking(call: dict) -> str:
            tokens.append(call["token"])
            call["token"].wait(10)
            return "late"

        self.client.replies = [blocking, "s"]
        server = self.serve(runner=runner)
        client = self.connect(server)
        client.send(start_task())
        self.assertTrue(wait_for(lambda: server.running_tasks() != []))
        task_id = server.running_tasks()[0]
        self.assertIsNone(commands.TASKS.get(task_id))
        self.assertEqual(client.ask({"type": "CancelTask"}),
                         {"type": "Status", "running": False, "message": "Cancel request sent"})
        gate.set()
        while True:
            line = client.read()
            self.assertIsNotNone(line)
            if line["type"] != "TaskEvent":
                break
        from test_orchestrator_support import published

        statuses = [e.get("status") for e in published("task-lifecycle") if e.get("task_id") == task_id]
        self.assertIn("cancelled", statuses)
        self.assertTrue(all(token.is_set() for token in tokens))
        self.assertTrue(wait_for(lambda: server.running_tasks() == []))


class DefaultCancelTest(ListenerCase):
    def test_a_cancel_waits_for_the_task_to_register(self) -> None:
        task_id = "tcp-cancel-wait-1"
        tcp_server.cancel_task(task_id)  # not registered yet: the cancel waits for it
        handles = TaskHandles()
        self.assertTrue(commands.TASKS.register(task_id, handles))
        self.addCleanup(commands.TASKS.remove, task_id)
        self.assertTrue(handles.cancellation.wait(5))

    def test_a_registered_task_is_cancelled_at_once(self) -> None:
        task_id = "tcp-cancel-now-1"
        handles = TaskHandles()
        self.assertTrue(commands.TASKS.register(task_id, handles))
        self.addCleanup(commands.TASKS.remove, task_id)
        tcp_server.cancel_task(task_id)
        self.assertTrue(handles.cancellation.is_set())

    def test_the_wait_gives_up_after_cancel_wait(self) -> None:
        with mock.patch.object(tcp_server, "CANCEL_WAIT", 0.05):
            tcp_server.cancel_task("tcp-cancel-never-1")
        self.assertTrue(wait_for(lambda: not any(t.name == "ca-tcp-cancel" and t.is_alive()
                                                 for t in threading.enumerate())))


class RawReplyTest(ListenerCase):
    """The reply lines tcp-session.json copies by hand (``not_driven_hand_transcribed``), byte
    for byte off a live 127.0.0.1:0 socket."""

    def setUp(self) -> None:
        super().setUp()
        self.expected = load_fixture("wire", "tcp-session.json")["not_driven_hand_transcribed"]

    def line(self, text: str) -> bytes:
        return (text + "\n").encode("utf-8")

    def test_cancel_input_and_status_lines(self) -> None:
        client = self.connect(self.serve(cancel=lambda t: None, submit=lambda t, s: None))
        client.send({"type": "CancelTask"})
        self.assertEqual(client.raw(), self.line(self.expected["CancelTask"][1]))
        client.send({"type": "SubmitInput", "input": "yes"})
        self.assertEqual(client.raw(), self.line(self.expected["SubmitInput"][1]))
        client.send({"type": "GetStatus"})
        self.assertEqual(client.raw(), b'{"type":"Status","running":true,"message":"Connected"}\n')

    def test_models_error_line(self) -> None:
        def boom() -> list[str]:
            raise RuntimeError("no providers")

        client = self.connect(self.serve(models=boom))
        client.send({"type": "GetModels"})
        want = self.expected["GetModels"][1].replace("<error>", "no providers")
        self.assertEqual(client.raw(), self.line(want))

    def test_task_complete_and_task_error_lines(self) -> None:
        results = iter([{"task_id": "t", "result": "all \"done\"\n"}, commands.RunError("No roles configured")])

        def runner(config, task, task_id):
            outcome = next(results)
            if isinstance(outcome, BaseException):
                raise outcome
            return outcome

        client = self.connect(self.serve(runner=runner))
        client.send(start_task())
        complete = self.expected["StartTask"][1].replace("<outcome.result>", 'all \\"done\\"\\n')
        self.assertEqual(client.raw(), self.line(complete))
        client.send(start_task())
        failed = self.expected["StartTask"][2].replace("<run_agent_task error>", "No roles configured")
        self.assertEqual(client.raw(), self.line(failed))


class ForwardingTest(ListenerCase):
    def test_agent_events_reach_authenticated_connections_only(self) -> None:
        server = self.serve()
        authed = self.connect(server)
        stranger = self.connect(server, authenticate=False)
        events.publish("task-lifecycle", {"task_id": "t", "status": "running"})
        events.publish("agent-event", {"source": "Dev", "event_type": "response", "content": "hi"})
        self.assertEqual(authed.read(), {"type": "TaskEvent", "source": "Dev", "event_type": "response",
                                         "content": "hi"})
        stranger.sock.settimeout(0.3)
        with self.assertRaises(TimeoutError):
            stranger.reader.readline()

    def test_a_reset_event_log_is_followed(self) -> None:
        server = self.serve()
        client = self.connect(server)
        events.reset()
        events.publish("agent-event", {"source": "S", "event_type": "e", "content": "c"})
        self.assertEqual(client.read()["source"], "S")

    def test_task_event_line_skips_other_shapes(self) -> None:
        self.assertIsNone(tcp_server.task_event_line({"topic": "agent-event", "payload": {"source": "x"}}))
        self.assertIsNone(tcp_server.task_event_line({"topic": "other", "payload": {}}))


class RequestsTest(ListenerCase):
    def test_models_are_grouped_by_lowercased_provider(self) -> None:
        client = self.connect(self.serve(models=lambda: ["OpenAI/gpt-4o", "openai/o3", "big-pickle", "x/a/b"]))
        self.assertEqual(client.ask({"type": "GetModels"}),
                         {"type": "ModelsList", "models": {"openai": ["gpt-4o", "o3"], "opencode": ["big-pickle"],
                                                           "x": ["a/b"]}})

    def test_model_listing_failure(self) -> None:
        def boom() -> list[str]:
            raise RuntimeError("no providers")

        client = self.connect(self.serve(models=boom))
        self.assertEqual(client.ask({"type": "GetModels"}),
                         {"type": "Error", "message": "Failed to get models: no providers"})

    def test_invalid_utf8_closes_the_connection(self) -> None:
        client = self.connect(self.serve())
        client.sock.sendall(b"\xff\xfe\n")
        self.assertIsNone(client.read())

    def test_an_overlong_line_closes_the_connection(self) -> None:
        with mock.patch.object(tcp_server, "MAX_LINE", 64):
            client = self.connect(self.serve())
            client.sock.sendall(b'{"type":"SubmitInput","input":"' + b"a" * 100 + b'"}\n')
            self.assertIsNone(client.read())

    def test_store_errors_are_error_lines(self) -> None:
        client = self.connect(self.serve())
        self.assertEqual(client.ask({"type": "ResolveWake", "wake_id": "nope", "approve": True}),
                         {"type": "Error", "message": "not found: nope"})

    def test_reject_writes_an_audit_row_with_the_peer(self) -> None:
        from src.agents.store import open_hub
        from src.agents.store.audit import list_audit_events

        server = self.serve()
        client = self.connect(server, authenticate=False)
        self.assertEqual(client.ask({"type": "Authenticate", "token": "nope"}),
                         {"type": "Error", "message": "authentication required"})
        self.assertIsNone(client.read())
        host, port = client.sock.getsockname()[:2]
        with open_hub() as hub:
            rows = [e for e in list_audit_events(hub.conn) if e["operation"] == "tcp.auth_rejected"]
        self.assertEqual(json.loads(rows[-1]["process_json"]), {"peer": f"{host}:{port}", "reason": "mismatch"})

    def test_peer_text_matches_socketaddr_display(self) -> None:
        self.assertEqual(tcp_server.peer_text(("10.0.0.8", 5555)), "10.0.0.8:5555")
        self.assertEqual(tcp_server.peer_text(("::1", 5555, 0, 0)), "[::1]:5555")


class LifecycleTest(ListenerCase):
    def setUp(self) -> None:
        super().setUp()
        self.addCleanup(listeners.stop_all)

    def test_default_bind_is_all_interfaces_on_5555(self) -> None:
        self.assertEqual(listeners.bind_address(), ("0.0.0.0", 5555))
        chosen: list = []

        def refuse(host: str, port: int) -> socket.socket:
            chosen.append((host, port))
            raise OSError(errno.EADDRINUSE, os.strerror(errno.EADDRINUSE))

        with mock.patch.object(sockets, "listen", refuse):
            with self.assertRaises(JobError) as caught:
                listeners.start_tcp_server()
            with self.assertRaises(JobError):
                listeners.start_tcp_server("::1")
        self.assertEqual(chosen, [("0.0.0.0", 5555), ("::1", 5555)])
        self.assertEqual(str(caught.exception),
                         "Failed to bind TCP server: Address already in use (os error 98)")
        self.assertFalse(listeners.status()["tcp"]["running"])

    def test_start_stop_and_status(self) -> None:
        from src.agents.llm import llm

        listener = loopback_only("127.0.0.1", 0)
        self.addCleanup(listener.close)
        with mock.patch.object(sockets, "listen", return_value=listener), \
                mock.patch.object(listeners, "bind_address", lambda: ("127.0.0.1", 0)), \
                mock.patch.object(tcp_server, "local_ip", lambda: "192.0.2.10"):
            address = listeners.start_tcp_server()
        status = listeners.status()["tcp"]
        self.assertTrue(status["running"])
        port = int(status["bind"].rsplit(":", 1)[1])
        self.assertEqual(address, f"192.0.2.10:{port}")
        self.assertEqual(status["connections"], 0)
        # Starting the listener wires the attached-endpoint seam for phone-started tasks.
        from src.agents import endpoint_link

        self.assertIs(llm._attached_endpoint, endpoint_link.attached_endpoint)
        listeners.stop_tcp_server()
        self.assertFalse(listeners.status()["tcp"]["running"])
        self.assertEqual(listener.fileno(), -1)
        listeners.stop_tcp_server()  # idempotent

    def test_bind_must_be_an_ip_address(self) -> None:
        for bad in ("localhost", "[::1]", "fe80::1%lo", ""):
            with self.assertRaises(JobError) as caught:
                listeners.start_tcp_server(bad)
            self.assertEqual(str(caught.exception), "bind must be an IP address")

    def test_server_ip_uses_a_udp_connect(self) -> None:
        with mock.patch.object(tcp_server, "LOCAL_IP_PROBE", ("127.0.0.1", 9)):
            self.assertEqual(listeners.get_server_ip(), "127.0.0.1")

    def test_a2a_needs_the_setting_and_an_ip(self) -> None:
        with self.assertRaises(JobError) as caught:
            listeners.start_a2a_server("127.0.0.1", 0)
        self.assertEqual((str(caught.exception), caught.exception.status),
                         ("A2A listener is disabled (orchestration.a2a_enabled)", 409))
        settings = SettingsStore.open()
        settings.set_a2a_enabled(True)
        settings.save()
        with self.assertRaises(JobError) as caught:
            listeners.start_a2a_server("localhost", 0)
        self.assertEqual(str(caught.exception), "bind must be an IP address")
        with mock.patch.object(listeners.a2a_server, "DEFAULT_A2A_PORT", 0):
            address = listeners.start_a2a_server()
        self.assertTrue(address.startswith("127.0.0.1:"), address)
        self.assertEqual(listeners.start_a2a_server("::1", 1), address)  # idempotent while running
        self.assertEqual(listeners.status()["a2a"], {"running": True, "address": address})
        listeners.stop_a2a_server()
        self.assertFalse(listeners.status()["a2a"]["running"])


if __name__ == "__main__":
    unittest.main()
