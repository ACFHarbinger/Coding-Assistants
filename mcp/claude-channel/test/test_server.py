"""The bridge over stdio, the request dispatch (``crates/mcp/core``) and ``ChannelProvider``
(``crates/claude/src/main/server.rs``). Each test names the Rust test or code it ports."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
from unittest import mock

from channel_support import LAUNCHER, Bridge, TempHub, run_transcript
from scenarios import SCENARIOS

import server
from events import CLAUDE_AGENT_ID, ChannelEvent
from permissions import PENDING, get_permission_request, resolve_permission_request
from src.agents.routes import audit as audit_routes
from src.agents.store import audit
from src.agents.store.messages import get_message, list_read_markers, send_message
from src.agents.store.sessions import create_work_session
from src.agents.store.team import set_team_member
from src.agents.store.agents import upsert_agent

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def enroll(hub, agent_id: str) -> None:  # noqa: ANN001
    upsert_agent(hub, agent_id, agent_id)
    set_team_member(hub, agent_id, True)


class TranscriptTest(TempHub):
    """Whole exchanges (``scenarios.py``) compared byte for byte."""

    def test_scenarios(self) -> None:
        for scenario in SCENARIOS:
            with self.subTest(scenario["name"]):
                stdin = "".join(line + "\n" for line in scenario["send"]).encode("utf-8")
                code, out, err = run_transcript(self.ca_home, self.home, stdin)
                self.assertEqual(err, b"")
                self.assertEqual(code, 0)
                expected = "".join(line + "\n" for line in scenario["receive"]).encode("utf-8")
                self.assertEqual(out, expected)

    def test_a_line_that_is_not_utf8_ends_the_server(self) -> None:
        """``McpServer::run``: ``lines()`` yields an error for invalid UTF-8 and the loop breaks."""
        stdin = (b'{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n'
                 b'{"jsonrpc":"2.0","id":2,"method":"tools/list","x":"\xff"}\n'
                 b'{"jsonrpc":"2.0","id":3,"method":"tools/list"}\n')
        code, out, _err = run_transcript(self.ca_home, self.home, stdin)
        self.assertEqual(code, 0)
        self.assertEqual([json.loads(line)["id"] for line in out.splitlines()], [1])

    def test_numeric_ids_are_echoed_as_serde_json_reads_and_writes_them(self) -> None:
        """``McpServer`` echoes ``id`` as a ``Value``: ``-0`` and integers past u64 parse as f64;
        u64 and i64 bounds stay integers (``src.agents.serde_json`` / ``store.jsontext``)."""
        cases = (("-0", "-0.0"), ("18446744073709551615", "18446744073709551615"),
                 ("18446744073709551616", "1.8446744073709552e+19"),
                 ("-9223372036854775808", "-9223372036854775808"), ("1e2", "100.0"), ("1.5", "1.5"))
        stdin = "".join(f'{{"jsonrpc":"2.0","id":{sent},"method":"initialize"}}\n' for sent, _ in cases)
        _code, out, _err = run_transcript(self.ca_home, self.home, stdin.encode("utf-8"))
        self.assertEqual([line[:line.index(b',"jsonrpc"')] for line in out.splitlines()],
                         [f'{{"id":{echoed}'.encode("utf-8") for _, echoed in cases])

    def test_non_ascii_is_written_raw(self) -> None:
        """serde_json writes non-ASCII unescaped (``⚡`` and the body below)."""
        with self.hub() as hub:
            enroll(hub, "grok")
            send_message(hub, "grok", CLAUDE_AGENT_ID, "message", "héllo ✓ \"quoted\"\ttab")
        stdin = b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"check_inbox"}}\n'
        _code, out, _err = run_transcript(self.ca_home, self.home, stdin)
        self.assertEqual(out, '{"id":1,"jsonrpc":"2.0","result":{"content":[{"text":"[message] grok: '
                              'héllo ✓ \\"quoted\\"\\ttab","type":"text"}]}}\n'.encode("utf-8"))

    def test_a_hub_that_cannot_open_exits_like_the_rust_panic(self) -> None:
        """``HubStore::open(..).expect("open Hub store")``: no stdout, exit 101."""
        blocker = self.home / "file"
        blocker.write_text("x", encoding="utf-8")
        code, out, err = run_transcript(blocker / "ca", self.home, b"")
        self.assertEqual((code, out), (101, b""))
        self.assertTrue(err.startswith(b"open Hub store: io: "), err)


class LiveBridgeTest(TempHub):
    """The poll loop and the permission relay against a running bridge (polling every 50 ms)."""

    def start(self) -> Bridge:
        bridge = Bridge(self.ca_home, self.home, 0.05, ("--workspace", str(self.home)))
        self.addCleanup(lambda: bridge.proc.poll() is None and bridge.proc.kill())
        self.assertIn(b'"protocolVersion":"2024-11-05"', bridge.start())
        return bridge

    def test_wakes_are_pushed_once_and_handed_to_check_inbox_first(self) -> None:
        """events.rs poll_only_returns_events_from_enrolled_senders,
        poll_extracts_session_id_from_the_channel_subject_convention; server.rs poll_loop;
        protocol.rs check_inbox_outcome_shows_buffered_disturb_events_first."""
        with self.hub() as hub:
            enroll(hub, "grok")
            quiet = send_message(hub, "grok", CLAUDE_AGENT_ID, "message", "fyi")
            stray = send_message(hub, "unknown-stray-id", CLAUDE_AGENT_ID, "wake", "from an unenrolled sender")
            wake = send_message(hub, "grok", CLAUDE_AGENT_ID, "wake", "wake up",
                                "channel:session:abc-123:message")
        bridge = self.start()
        pushed = bridge.next_line()
        self.assertEqual(pushed, (
            '{"jsonrpc":"2.0","method":"notifications/claude/channel","params":{"content":"wake up","meta":'
            f'{{"from":"grok","kind":"wake","message_id":"{wake["id"]}","session_id":"abc-123"}}}}}}\n'
        ).encode("utf-8"))
        self.assertEqual(bridge.quiet_for(0.3), [])  # acked: never pushed twice
        response, seen = bridge.call({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                      "params": {"name": "check_inbox", "arguments": {}}})
        self.assertEqual(seen, [])
        text = json.loads(response)["result"]["content"][0]["text"]
        self.assertEqual(text, f"⚡ [WAKE] grok (session abc-123, msg {wake['id']}): wake up\n[message] grok: fyi")
        response, _ = bridge.call({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                                   "params": {"name": "check_inbox"}})
        self.assertEqual(json.loads(response)["result"]["content"][0]["text"], "No new messages.")
        code, rest, err = bridge.close()
        self.assertEqual((code, rest, err), (0, b"", b""))
        with self.hub() as hub:
            self.assertEqual(get_message(hub, wake["id"])["status"], "acked")
            self.assertEqual(get_message(hub, quiet["id"])["status"], "acked")
            self.assertEqual(get_message(hub, stray["id"])["status"], "pending")

    def test_task_tagged_sends_are_pushed_as_goals(self) -> None:
        """events.rs poll_channel_events_disturbs_for_task_tagged_plain_messages_too."""
        with self.hub() as hub:
            enroll(hub, "grok")
            task = send_message(hub, "grok", CLAUDE_AGENT_ID, "message", "/goal [GOAL] please do the thing",
                                task_id="task-1")
        bridge = self.start()
        pushed = json.loads(bridge.next_line())
        self.assertEqual(pushed["params"], {"content": "/goal [GOAL] please do the thing", "meta": {
            "from": "grok", "kind": "message", "message_id": task["id"], "session_id": None}})
        response, _ = bridge.call({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                                   "params": {"name": "check_inbox"}})
        self.assertEqual(json.loads(response)["result"]["content"][0]["text"],
                         f"⚡ [GOAL] grok (session -, msg {task['id']}): /goal [GOAL] please do the thing")
        bridge.close()

    def test_a_permission_verdict_is_relayed_only_after_a_human_resolves_it(self) -> None:
        """server.rs records_a_permission_request_exactly_once and poll_loop's relay;
        permissions.rs permission_request_starts_pending_and_is_never_auto_approved,
        permission_request_can_be_denied."""
        bridge = self.start()
        for request_id in ("req-1", "req-2"):
            bridge.send(json.dumps({"jsonrpc": "2.0", "method": server.PERMISSION_REQUEST, "params": {
                "request_id": request_id, "tool_name": "Bash", "description": "run tests",
                "input_preview": "cargo test"}}))
        bridge.send(json.dumps({"jsonrpc": "2.0", "method": server.PERMISSION_REQUEST,
                                "params": {"request_id": "   "}}))
        bridge.call({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})  # the notifications are handled
        self.assertEqual(bridge.quiet_for(0.4), [])  # pending: nothing relayed
        with self.hub() as hub:
            rows = [e for e in audit.list_audit_events(hub.conn) if e["root_path"] == "claude_channel_permission"]
            self.assertEqual([(e["path"], e["operation"], e["status"]) for e in rows],
                             [("req-1", "request", "pending"), ("req-2", "request", "pending")])
            self.assertEqual(rows[0]["process_json"],
                             '{"description":"run tests","input_preview":"cargo test","tool_name":"Bash"}')
            resolve_permission_request(hub, "req-2", False)
        self.assertEqual(bridge.next_line(), b'{"jsonrpc":"2.0","method":"notifications/claude/channel/permission",'
                                             b'"params":{"behavior":"deny","request_id":"req-2"}}\n')
        with self.hub() as hub:
            resolve_permission_request(hub, "req-1", True)
        self.assertEqual(bridge.next_line(), b'{"jsonrpc":"2.0","method":"notifications/claude/channel/permission",'
                                             b'"params":{"behavior":"allow","request_id":"req-1"}}\n')
        self.assertEqual(bridge.quiet_for(0.3), [])  # each verdict is relayed once
        bridge.close()

    def test_reply_routes_to_the_sender_and_into_a_session(self) -> None:
        """reply.rs reply_routes_to_the_original_senders_and_falls_back_to_human,
        reply_gives_each_session_scoped_reply_a_distinct_subject; protocol.rs reply_outcome."""
        with self.hub() as hub:
            enroll(hub, "grok")
            original = send_message(hub, "grok", CLAUDE_AGENT_ID, "message", "question")
            upsert_agent(hub, "human", "human")
            session = create_work_session(hub, "acceptance", ["human"])
        bridge = Bridge(self.ca_home, self.home, 3600)
        self.addCleanup(lambda: bridge.proc.poll() is None and bridge.proc.kill())
        sent = []
        for request_id, arguments in enumerate([
            {"text": "answer", "in_reply_to": original["id"]},
            {"text": "unprompted note", "in_reply_to": "no-such-message"},
            {"text": "first reply", "session_id": session["id"]},
            {"text": "second reply", "session_id": session["id"], "in_reply_to": 7},
        ]):
            response, _ = bridge.call({"jsonrpc": "2.0", "id": request_id, "method": "tools/call",
                                       "params": {"name": "reply", "arguments": arguments}})
            match = re.fullmatch(r'\{"id":\d,"jsonrpc":"2.0","result":\{"content":\[\{"text":'
                                 rf'"relayed to Hub as message ({UUID})","type":"text"\}}\]\}}\}}\n',
                                 response.decode("utf-8"))
            self.assertIsNotNone(match, response)
            sent.append(match.group(1))
        response, _ = bridge.call({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {
            "name": "reply", "arguments": {"text": "x", "session_id": "no-such-session"}}})
        self.assertEqual(json.loads(response)["result"], {"content": [{"type": "text", "text":
            "failed to relay reply: not found: work session no-such-session does not exist"}], "isError": True})
        bridge.close()
        with self.hub() as hub:
            rows = [get_message(hub, message_id) for message_id in sent]
            markers = list_read_markers(hub, f"channel:session:{session['id']}")
        self.assertEqual([(r["from_agent"], r["to_agent"]) for r in rows],
                         [("claude", "grok"), ("claude", "human"), ("claude", "human"), ("claude", "human")])
        self.assertEqual([r["subject"] for r in rows[:2]], [None, None])
        for row in rows[2:]:
            self.assertRegex(row["subject"], rf"^channel:session:{session['id']}:reply:{UUID}$")
        self.assertNotEqual(rows[2]["subject"], rows[3]["subject"])
        self.assertEqual([m["agent_id"] for m in markers], ["claude"])


class DispatchTest(TempHub):
    """``crates/mcp/core`` tests, run on ``McpServer.dispatch`` with an in-memory stdout."""

    def setUp(self) -> None:
        super().setUp()
        self.provider = server.ChannelProvider(self.hub)
        self.out = io.BytesIO()
        self.server = server.McpServer(self.provider, self.out)

    def lines(self) -> list[dict]:
        return [json.loads(line) for line in self.out.getvalue().splitlines()]

    def test_initialize_echoes_protocol_version_and_provider_identity(self) -> None:
        self.server.dispatch({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        out = self.lines()
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["result"]["protocolVersion"], "2024-11-05")
        self.assertEqual(out[0]["result"]["serverInfo"], {"name": "coding-assistants-channel", "version": "0.1.0"})
        self.assertEqual(out[0]["result"]["capabilities"]["tools"], {})

    def test_extra_capabilities_are_merged_not_replaced(self) -> None:
        self.server.dispatch({"jsonrpc": "2.0", "id": 7, "method": "initialize"})
        caps = self.lines()[0]["result"]["capabilities"]
        self.assertEqual(caps["tools"], {})
        self.assertEqual(caps["experimental"]["claude/channel"], {})

    def test_tools_call_wraps_ok_and_err(self) -> None:
        """tools_call_dispatches_and_wraps_ok, tools_call_wraps_err_as_tool_error_not_protocol_error."""
        self.server.dispatch({"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "check_inbox"}})
        self.server.dispatch({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "reply"}})
        ok, err = self.lines()
        self.assertEqual(ok["result"], {"content": [{"type": "text", "text": "No new messages."}]})
        self.assertNotIn("error", err)
        self.assertIs(err["result"]["isError"], True)

    def test_unknown_tool_is_a_protocol_error(self) -> None:
        self.server.dispatch({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
                              "params": {"name": "nope", "arguments": {}}})
        self.assertEqual(self.lines()[0]["error"]["code"], -32601)

    def test_notifications_never_get_a_response(self) -> None:
        self.server.dispatch({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.server.dispatch({"jsonrpc": "2.0", "id": 1, "method": "ping"})
        self.assertEqual(self.out.getvalue(), b"")

    def test_emitter_writes_line_framed_json(self) -> None:
        """emitter_is_cloneable_and_writes_line_framed_json."""
        self.server.emitter.notify("notifications/tick", {"n": 1})
        self.server.emitter.notify("notifications/tick", {"n": 2})
        self.assertEqual(self.out.getvalue(), b'{"jsonrpc":"2.0","method":"notifications/tick","params":{"n":1}}\n'
                                              b'{"jsonrpc":"2.0","method":"notifications/tick","params":{"n":2}}\n')

    def test_a_closed_emitter_writes_nothing(self) -> None:
        """Not Rust: at stdin EOF the poll thread loses stdout (see ``ShutdownTest``)."""
        self.server.emitter.notify("notifications/tick", {"n": 1})
        self.server.emitter.close()
        self.server.emitter.notify("notifications/tick", {"n": 2})
        self.assertEqual(self.out.getvalue(), b'{"jsonrpc":"2.0","method":"notifications/tick","params":{"n":1}}\n')

    def test_close_does_not_wait_forever_for_a_stuck_write(self) -> None:
        """A write blocked on a pipe nobody reads must not hang EOF."""
        self.server.emitter._lock.acquire()  # stands in for the stuck write
        self.addCleanup(self.server.emitter._lock.release)
        self.server.emitter.close(wait=0.05)
        self.assertTrue(self.server.emitter._closed)

    def test_fd_writer_writes_a_line_larger_than_the_pipe_whole(self) -> None:
        """Not Rust: the server writes stdout with os.write, so a short write must continue."""
        read_fd, write_fd = os.pipe()
        self.addCleanup(os.close, read_fd)
        data = b"x" * 300_000 + b"\n"

        def push() -> None:
            server.FdWriter(write_fd).write(data)
            os.close(write_fd)

        pusher = threading.Thread(target=push)
        pusher.start()
        got = b""
        while chunk := os.read(read_fd, 65536):
            got += chunk
        pusher.join(10)
        self.assertEqual(got, data)

    def test_write_errors_are_ignored_and_later_writes_still_tried(self) -> None:
        """mcp_core Emitter: `let _ = writeln!(...)`, so one failed write does not stop the next."""
        class FailsOnce(io.BytesIO):
            failed = False

            def write(self, data) -> int:  # noqa: ANN001
                if not self.failed:
                    self.failed = True
                    raise BrokenPipeError(32, "Broken pipe")
                return super().write(data)

        out = FailsOnce()
        emitter = server.Emitter(out)
        emitter.notify("notifications/tick", {"n": 1})
        emitter.notify("notifications/tick", {"n": 2})
        self.assertEqual(out.getvalue(), b'{"jsonrpc":"2.0","method":"notifications/tick","params":{"n":2}}\n')


class ShutdownTest(TempHub):
    """Not Rust (its process exit ends the poll thread): stdin EOF while a poll pass is pushing."""

    def test_eof_during_a_push_waits_for_the_poll_thread_and_drops_its_late_write(self) -> None:
        polling = threading.Event()
        finish = threading.Event()

        def slow_poll(_provider, emitter, _relayed):  # noqa: ANN001, ANN202
            polling.set()
            finish.wait(10)
            emitter.notify("notifications/late", {})

        class EofOnceTheFirstPollRuns(io.BytesIO):
            def readline(self, *_args) -> bytes:  # noqa: ANN002
                polling.wait(10)
                threading.Timer(0.2, finish.set).start()  # the push lands after EOF
                return b""

        stdout = io.BytesIO()
        stdin = EofOnceTheFirstPollRuns()
        with mock.patch.object(server, "poll_once", slow_poll), \
                mock.patch.dict("os.environ", {server.POLL_INTERVAL_ENV: "0.01"}):
            self.assertEqual(server.run_server([], stdin, stdout), 0)
        self.assertFalse([t for t in threading.enumerate() if t.name == "channel-poll" and t.is_alive()])
        self.assertEqual(stdout.getvalue(), b"")

    def test_a_bridge_closed_while_pushing_exits_cleanly(self) -> None:
        """Many wakes are pushed while stdin closes; the exit is 0 with nothing on stderr."""
        with self.hub() as hub:
            enroll(hub, "grok")
            for n in range(200):
                send_message(hub, "grok", CLAUDE_AGENT_ID, "wake", f"wake {n}")
        bridge = Bridge(self.ca_home, self.home, 0.001)
        self.addCleanup(lambda: bridge.proc.poll() is None and bridge.proc.kill())
        bridge.lines.get(timeout=10)  # the first push is out
        code, _rest, err = bridge.close()
        self.assertEqual((code, err), (0, b""))

    def launcher(self, poll_seconds: str) -> subprocess.Popen:
        env = {k: v for k, v in os.environ.items() if k not in ("CA_HOME", "HOME")}
        env.update({"CA_HOME": str(self.ca_home), "HOME": str(self.home), server.POLL_INTERVAL_ENV: poll_seconds})
        proc = subprocess.Popen([sys.executable, str(LAUNCHER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, env=env, cwd=str(self.home))
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        self.addCleanup(proc.stderr.close)
        return proc

    def test_a_client_that_closed_stdout_gets_a_clean_exit(self) -> None:
        """Fix round 2 verifier repro: a broken stdout pipe left bytes in sys.stdout's buffer,
        so the interpreter printed BrokenPipeError at shutdown and exited 120. Rust exits 0
        silently (it ignores write errors)."""
        proc = self.launcher("3600")
        proc.stdout.close()  # the client stops reading
        for n in range(50):
            proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": n, "method": "tools/list"}).encode() + b"\n")
        proc.stdin.close()
        self.assertEqual(proc.wait(timeout=30), 0)
        self.assertEqual(proc.stderr.read(), b"")

    def test_eof_exits_while_a_push_is_stuck_on_a_full_pipe(self) -> None:
        """Fix round 2 verifier repro: the poll thread blocked in a write held sys.stdout's
        buffer lock, so the interpreter hung at shutdown. Rust's process exit ends the thread."""
        with self.hub() as hub:
            enroll(hub, "grok")
            for n in range(1500):
                send_message(hub, "grok", CLAUDE_AGENT_ID, "wake", f"wake {n} " + "x" * 200)
        proc = self.launcher("0.05")  # stdout is never read: the pushes fill the pipe
        deadline, last = time.monotonic() + 20, -1
        while time.monotonic() < deadline:  # blocked: some wakes acked, and no progress for 0.3 s
            with self.hub() as hub:
                acked = hub.conn.execute("SELECT COUNT(*) FROM messages WHERE to_agent = ? AND status = 'acked'",
                                         (CLAUDE_AGENT_ID,)).fetchone()[0]
            if acked > 0 and acked == last:
                break
            last = acked
            time.sleep(0.3)
        else:
            self.fail("the poll pass never started")
        proc.stdin.close()
        started = time.monotonic()
        self.assertEqual(proc.wait(timeout=server.SHUTDOWN_WAIT + 15), 0)
        self.assertLess(time.monotonic() - started, server.SHUTDOWN_WAIT + 5)
        self.assertEqual(proc.stderr.read(), b"")
        proc.stdout.close()


class ProviderTest(TempHub):
    """``crates/claude/src/main/server.rs`` tests and one ``poll_loop`` pass at a time."""

    def setUp(self) -> None:
        super().setUp()
        self.provider = server.ChannelProvider(self.hub)
        self.out = io.BytesIO()
        self.emitter = server.Emitter(self.out)

    def test_initialize_declares_both_channel_capabilities(self) -> None:
        caps = self.provider.extra_capabilities()
        self.assertEqual(caps["experimental"]["claude/channel"], {})
        self.assertEqual(caps["experimental"]["claude/channel/permission"], {})

    def test_tools_list_exposes_reply_and_check_inbox(self) -> None:
        self.assertEqual([tool["name"] for tool in self.provider.tools()], ["reply", "check_inbox"])

    def test_records_a_permission_request_exactly_once(self) -> None:
        self.provider.on_notification(server.PERMISSION_REQUEST, {
            "request_id": "req-1", "tool_name": "Bash", "description": "d", "input_preview": "p"}, self.emitter)
        self.assertIn("req-1", self.provider.known_permission_requests)
        with self.hub() as hub:
            self.assertEqual(get_permission_request(hub, "req-1"), PENDING)
        self.assertEqual(self.out.getvalue(), b"")

    def test_unknown_tool_name_is_a_tool_error(self) -> None:
        text, is_error = self.provider.call("nope", {})
        self.assertTrue(is_error)
        self.assertIn("nope", text)

    def test_other_notifications_and_bad_params_are_ignored(self) -> None:
        """``on_notification``: another method, a missing or non-string ``request_id``."""
        for method, params in [("notifications/other", {"request_id": "r"}),
                               (server.PERMISSION_REQUEST, None), (server.PERMISSION_REQUEST, ["r"]),
                               (server.PERMISSION_REQUEST, {"request_id": 5}),
                               (server.PERMISSION_REQUEST, {"request_id": ""}),
                               (server.PERMISSION_REQUEST, {"request_id": " "})]:
            self.provider.on_notification(method, params, self.emitter)
        self.assertEqual(self.provider.known_permission_requests, {})
        with self.hub() as hub:
            self.assertEqual(audit.list_audit_events(hub.conn), [])

    def test_permission_request_fields_default_to_empty(self) -> None:
        self.provider.on_notification(server.PERMISSION_REQUEST, {"request_id": "r", "tool_name": 3}, self.emitter)
        with self.hub() as hub:
            (row,) = audit.list_audit_events(hub.conn)
        self.assertEqual(row["process_json"], '{"description":"","input_preview":"","tool_name":""}')

    def test_poll_once_relays_each_resolved_verdict_once(self) -> None:
        relayed: set[str] = set()
        for request_id in ("a", "b", "c"):
            self.provider.on_notification(server.PERMISSION_REQUEST, {"request_id": request_id}, self.emitter)
        server.poll_once(self.provider, self.emitter, relayed)
        self.assertEqual(self.out.getvalue(), b"")
        with self.hub() as hub:
            resolve_permission_request(hub, "a", True)
            resolve_permission_request(hub, "c", False)
        server.poll_once(self.provider, self.emitter, relayed)
        server.poll_once(self.provider, self.emitter, relayed)
        self.assertEqual(self.out.getvalue(),
                         b'{"jsonrpc":"2.0","method":"notifications/claude/channel/permission",'
                         b'"params":{"behavior":"allow","request_id":"a"}}\n'
                         b'{"jsonrpc":"2.0","method":"notifications/claude/channel/permission",'
                         b'"params":{"behavior":"deny","request_id":"c"}}\n')
        self.assertEqual(relayed, {"a", "c"})

    def test_the_audit_routes_resolve_a_permission_request(self) -> None:
        """Not a Rust test: ``POST /ca/audit/{id}/approve`` and ``/quarantine`` (control's
        ``routes/audit.py``) are the human action; the bridge relays each verdict once."""
        relayed: set[str] = set()
        self.provider.on_notification(server.PERMISSION_REQUEST, {"request_id": "q1", "tool_name": "Bash"},
                                      self.emitter)
        self.provider.on_notification(server.PERMISSION_REQUEST, {"request_id": "q2"}, self.emitter)
        with self.hub() as hub:
            rows = {row["path"]: row["id"] for row in audit.list_audit_events(hub.conn)}
        server.poll_once(self.provider, self.emitter, relayed)
        self.assertEqual(self.out.getvalue(), b"")
        audit_routes.hub_approve_audit(SimpleNamespace(args=[rows["q1"]]))
        audit_routes.hub_quarantine_audit(SimpleNamespace(args=[rows["q2"]]))
        server.poll_once(self.provider, self.emitter, relayed)
        server.poll_once(self.provider, self.emitter, relayed)
        self.assertEqual(self.out.getvalue(),
                         b'{"jsonrpc":"2.0","method":"notifications/claude/channel/permission",'
                         b'"params":{"behavior":"allow","request_id":"q1"}}\n'
                         b'{"jsonrpc":"2.0","method":"notifications/claude/channel/permission",'
                         b'"params":{"behavior":"deny","request_id":"q2"}}\n')

    def test_check_inbox_drains_the_disturb_buffer_once(self) -> None:
        """protocol.rs check_inbox_outcome_shows_buffered_disturb_events_first, through the provider."""
        with self.hub() as hub:
            enroll(hub, "human")
            task = send_message(hub, "human", CLAUDE_AGENT_ID, "message", "do the thing",
                                "channel:session:sess-9:x", task_id="t-1")
        server.poll_once(self.provider, self.emitter, set())
        self.assertEqual(self.provider.pending_disturb, [ChannelEvent(task["id"], "human", "sess-9", "message",
                                                                      "t-1", "do the thing")])
        self.assertEqual(self.provider.call("check_inbox", None),
                         (f"⚡ [GOAL] human (session sess-9, msg {task['id']}): do the thing", False))
        self.assertEqual(self.provider.call("check_inbox", None), ("No new messages.", False))

    def test_a_failed_drain_is_a_tool_error_and_still_takes_the_buffer(self) -> None:
        """server.rs ``call("check_inbox")``: the buffer is taken before the outcome is decided."""
        self.provider.pending_disturb.append(ChannelEvent("m", "grok", None, "wake", None, "b"))

        def broken():  # noqa: ANN202
            raise OSError(13, "Permission denied")

        self.provider.open_store = broken
        self.assertEqual(self.provider.call("check_inbox", {}),
                         ("failed to check inbox: io: Permission denied (os error 13)", True))
        self.assertEqual(self.provider.pending_disturb, [])
        self.assertEqual(self.provider.call("reply", {"text": "x"})[0],
                         "failed to relay reply: io: Permission denied (os error 13)")

    def test_poll_interval_override(self) -> None:
        self.assertEqual(server.poll_interval({}), 2.0)
        self.assertEqual(server.poll_interval({server.POLL_INTERVAL_ENV: "0.05"}), 0.05)
        for bad in ("0", "-1", "nan", "inf", "x"):
            self.assertEqual(server.poll_interval({server.POLL_INTERVAL_ENV: bad}), 2.0)
