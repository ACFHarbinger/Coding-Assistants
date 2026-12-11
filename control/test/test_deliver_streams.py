"""Cursor, Gemini and Grok bridges (``bridge/{cursor,gemini,grok}.rs`` and ``channels/gemini/relaunch.rs``).

Each test names the Rust test or function it ports (read at ``fd1d01ee``). The CLIs are fake
executables on a temp ``PATH`` (a Python script for Grok's ACP client); nothing real is started.
"""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import seam_wiring
from src.agents.harness import bridges, grok_deliver, inject
from src.agents.harness import stream_workers as sw
from src.agents.store import harness_sessions as hs
from src.agents.store import messages, open_hub, sessions
from src.agents.store.errors import StoreError
from src.shared.errors import JobError
from support import TempHome


class Tmp(TempHome):
    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-streams-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.ws = str(self.root / "ws")
        os.makedirs(self.ws)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "args.log"
        patcher = mock.patch.dict(os.environ, {"PATH": str(self.bin), "FAKE_LOG": str(self.log), "HOME": str(self.root)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def request(self, harness: str, **more: object) -> dict:
        return {"harness": harness, "workspace": self.ws, "session_id": None, "message_id": None,
                "body": "do the thing", "is_task": True, "is_wake": False, "model": None, "effort": None, **more}

    def fake(self, name: str, lines: list[str] | None = None, code: int = 0) -> None:
        """A shell CLI that logs its argv, prints ``lines`` and exits with ``code``."""
        script = self.bin / name
        printed = "".join(f"printf '%s\\n' '{line}'\n" for line in lines or [])
        script.write_text(f'#!/bin/sh\n[ "$1" = "--version" ] && exit 0\nfor a in "$@"; do echo "$a"; done >> "$FAKE_LOG"\n'
                          f"{printed}exit {code}\n")
        script.chmod(script.stat().st_mode | stat.S_IXUSR)

    def argv(self) -> list[str]:
        return self.log.read_text().split("\n")[:-1]


def done(session_id: str | None = None, texts: list[str] | None = None) -> sw.StreamOutput:
    return sw.StreamOutput(session_id, texts or [])


class CursorTest(Tmp):
    def register(self, hub, chat: str = "chat-owned-1", pid: int | None = None) -> None:
        hs.register_managed_harness_session_with_state(hub, "cursor", self.ws, chat, pid, "queued")

    def test_parse_cursor_stream_json_line(self) -> None:
        # parse_cursor_stream_json_line
        line = '{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"Done"}]},"session_id":"chat-123"}'
        parsed = sw.parse_cursor_stream_line(line)
        self.assertEqual((parsed.session_id, parsed.assistant_texts), ("chat-123", ["Done"]))
        for nothing in ("", "  ", "not json", '{"type":"result"}', '{"type":"assistant","message":{"content":[]}}'):
            self.assertIsNone(sw.parse_cursor_stream_line(nothing), nothing)

    def test_unmanaged_delivery_is_unavailable(self) -> None:
        # unmanaged_cursor_delivery_returns_unavailable
        with open_hub() as hub:
            result = sw.deliver_cursor_task(hub, self.request("cursor", message_id="msg-1"), lambda *_a: self.fail("ran"))
            self.assertEqual(result["status"], "unavailable")
            self.assertIn("managed session", result["detail"])
            hs.register_harness_session(hub, "cursor", self.ws, "observed-chat", None)
            self.assertEqual(sw.deliver_cursor_task(hub, self.request("cursor"), lambda *_a: self.fail("ran"))["status"],
                             "unavailable")

    def test_delivery_takes_and_releases_the_writer_lease(self) -> None:
        # managed_cursor_delivery_acquires_and_releases_writer_lease
        seen = []

        def runner(ws, prompt, chat_id, model):
            seen.append((ws, prompt, chat_id, model))
            return 1234, done("chat-owned-1", ["Done"])

        with open_hub() as hub:
            self.register(hub, pid=1234)
            result = sw.deliver_cursor_task(hub, self.request("cursor", message_id="msg-test-1", model="m"), runner)
            self.assertEqual((result["status"], result["pid"]), ("ok", None))
            self.assertEqual(result["detail"], "Cursor worker completed successfully (session: chat-owned-1)")
            row = hs.get_harness_session(hub, "cursor", self.ws)
        self.assertEqual(seen, [(self.ws, "do the thing", "chat-owned-1", "m")])
        self.assertEqual((row["state"], row["writer_owner"]), ("ready", None))

    def test_a_placeholder_chat_id_is_not_persisted(self) -> None:
        # managed_cursor_delivery_without_persisted_chat_id_is_unavailable + persisted_chat_id_rejects_managed_placeholder
        with open_hub() as hub:
            self.register(hub, "managed-fresh", 1234)
            result = sw.deliver_cursor_task(hub, self.request("cursor"), lambda *_a: self.fail("ran"))
        self.assertEqual(result["status"], "unavailable")
        self.assertIn("persisted chat id", result["detail"])
        for placeholder in ("managed-abc", "pending", "  ", ""):
            self.assertIsNone(sw.persisted_cursor_chat_id({"disk_session_id": placeholder}))
        self.assertEqual(sw.persisted_cursor_chat_id({"disk_session_id": " real "}), "real")
        self.assertIsNone(sw.persisted_cursor_chat_id(None))

    def test_delivery_ignores_hub_session_routing_metadata_for_resume(self) -> None:
        # delivery_ignores_hub_session_routing_metadata_for_resume
        chats = []
        with open_hub() as hub:
            self.register(hub, "cursor-chat-real", 1234)
            result = sw.deliver_cursor_task(hub, self.request("cursor", session_id="hub-work-session-routing-id"),
                                            lambda _w, _p, chat, _m: chats.append(chat) or (None, done()))
        self.assertEqual((chats, result["status"], result["detail"]), (["cursor-chat-real"], "ok",
                                                                       "Cursor worker completed successfully"))

    def test_a_new_chat_id_is_persisted_and_a_failure_requeues(self) -> None:
        with open_hub() as hub:
            self.register(hub)
            sw.deliver_cursor_task(hub, self.request("cursor"), lambda *_a: (None, done("chat-2")))
            self.assertEqual(hs.get_harness_session(hub, "cursor", self.ws)["disk_session_id"], "chat-2")

            def failing(*_a):
                raise sw.WorkerFailed("agent exited with code Some(1)")

            result = sw.deliver_cursor_task(hub, self.request("cursor"), failing)
            self.assertEqual((result["status"], result["detail"]), ("errored", "Cursor worker failed: agent exited "
                                                                    "with code Some(1)"))
            self.assertEqual(hs.get_harness_session(hub, "cursor", self.ws)["state"], "queued")
            hs.acquire_harness_writer(hub, "cursor", self.ws, "other")
            self.assertEqual(sw.deliver_cursor_task(hub, self.request("cursor"), failing)["status"], "queued")

    def test_delivery_surfaces_a_writer_release_failure(self) -> None:
        # delivery_surfaces_writer_release_failure
        with open_hub() as hub:
            self.register(hub, "chat")

            def runner(*_a):
                hs.release_harness_writer(hub, "cursor", self.ws, "cursor-worker:release", "ready")
                return None, done()

            with self.assertRaises(StoreError) as caught:
                sw.deliver_cursor_task(hub, self.request("cursor", message_id="release"), runner)
        self.assertIn("lease is not held", str(caught.exception))

    def test_start_persists_the_stream_session_id(self) -> None:
        # managed_start_persists_stream_session_id_as_disk_session_id
        with open_hub() as hub:
            started, registration = sw.start_cursor_managed_harness(
                hub, self.ws, "Coding-Assistants managed session", lambda *_a: (None, done("stream-chat-42")))
            row = hs.get_harness_session(hub, "cursor", self.ws)
        self.assertEqual((started["status"], started["pid"]), ("started", None))
        self.assertEqual(started["detail"], "Cursor managed session registered (chat id: stream-chat-42); awaiting "
                         "its first task before capture starts.")
        self.assertEqual((registration["disk_session_id"], row["disk_session_id"], row["writer_owner"],
                          row["managed_pid"]), ("stream-chat-42",) * 2 + (None, None))

    def test_start_without_a_session_id_releases_the_lease(self) -> None:
        # managed_start_missing_stream_session_id_releases_writer_lease
        with open_hub() as hub:
            with self.assertRaises(JobError) as caught:
                sw.start_cursor_managed_harness(hub, self.ws, "p", lambda *_a: (None, done()))
            row = hs.get_harness_session(hub, "cursor", self.ws)
        self.assertIn("did not include a session_id", str(caught.exception))
        self.assertEqual((row["writer_owner"], row["state"]), (None, "queued"))

    def test_start_replaces_an_observed_registration(self) -> None:
        # managed_start_replaces_an_observed_workspace_registration
        with open_hub() as hub:
            hs.register_harness_session(hub, "cursor", self.ws, "observed-chat", None)
            _started, registration = sw.start_cursor_managed_harness(hub, self.ws, "p",
                                                                     lambda *_a: (None, done("managed-chat")))
        self.assertEqual((registration["mode"], registration["disk_session_id"], registration["writer_owner"]),
                         ("managed", "managed-chat", None))

    def test_a_failed_restart_clears_the_stale_chat_id(self) -> None:
        # managed_restart_failure_clears_the_stale_chat_id
        def failing(*_a):
            raise sw.WorkerFailed("worker failed")

        with open_hub() as hub:
            self.register(hub, "old-chat", 99999999)
            with self.assertRaises(JobError) as caught:
                sw.start_cursor_managed_harness(hub, self.ws, "p", failing)
            row = hs.get_harness_session(hub, "cursor", self.ws)
        self.assertIn("worker failed", str(caught.exception))
        self.assertEqual((row["disk_session_id"], row["state"], row["writer_owner"]), ("pending", "queued", None))

    def test_start_uses_the_canonical_workspace_key(self) -> None:
        # managed_start_uses_the_canonical_workspace_registration_key
        nested = Path(self.ws) / "nested"
        nested.mkdir()
        loose = f"{nested}/.."
        with open_hub() as hub:
            _s, registration = sw.start_cursor_managed_harness(hub, loose, "p", lambda *_a: (None, done("canonical-chat")))
            self.assertEqual(registration["workspace"], self.ws)
            self.assertIsNone(hs.get_harness_session(hub, "cursor", loose))

    def test_start_refuses_a_relative_workspace_and_a_busy_start(self) -> None:
        with open_hub() as hub:
            with self.assertRaises(JobError) as relative:
                sw.start_cursor_managed_harness(hub, "relative", "p", lambda *_a: self.fail("ran"))
            self.assertEqual(str(relative.exception), "workspace must be an absolute path")
            self.register(hub)
            hs.acquire_harness_writer(hub, "cursor", self.ws, sw.CURSOR_START_WRITER)
            with self.assertRaises(JobError) as busy:
                sw.start_cursor_managed_harness(hub, self.ws, "p", lambda *_a: self.fail("ran"))
        self.assertTrue(str(busy.exception).startswith("Cursor managed start is busy: "), str(busy.exception))

    def test_the_real_worker_reads_the_stream_of_a_fake_cli(self) -> None:
        stream = ['{"type":"system","session_id":"chat-9"}',
                  '{"type":"assistant","message":{"content":[{"type":"text","text":" hi "}]}}']
        self.fake("agent", stream)
        with open_hub() as hub:
            started, registration = sw.start_cursor_managed_harness(hub, self.ws, "hello")
            self.assertEqual(registration["disk_session_id"], "chat-9")
            self.assertEqual(self.argv(), ["-p", "hello", "--output-format", "stream-json"])
            self.log.unlink()
            result = sw.deliver_cursor_task(hub, self.request("cursor", model="m1"))
        self.assertEqual((result["status"], result["detail"]), ("ok", "Cursor worker completed successfully (session: chat-9)"))
        self.assertEqual(self.argv(), ["--resume", "chat-9", "--model", "m1", "-p", "do the thing", "--output-format",
                                       "stream-json"])

    def test_the_real_worker_reports_an_exit_code(self) -> None:
        self.fake("agent", [], 3)
        with self.assertRaises(sw.WorkerFailed) as caught:
            sw.run_cursor_worker(self.ws, "p", None, None)
        self.assertEqual(str(caught.exception), "agent exited with code Some(3)")
        with self.assertRaises(sw.WorkerFailed) as bad:
            sw.run_cursor_worker("relative", "p", None, None)
        self.assertTrue(str(bad.exception).startswith("invalid spawn args: "), str(bad.exception))
        (self.bin / "agent").unlink()
        with self.assertRaises(sw.WorkerFailed) as missing:
            sw.run_cursor_worker(self.ws, "p", None, None)
        self.assertTrue(str(missing.exception).startswith("failed to spawn agent: "), str(missing.exception))


class GeminiTest(Tmp):
    def test_agy_stream_lines(self) -> None:
        parse = sw.parse_agy_stream_line
        answer = parse('{"source":"MODEL","type":"PLANNER_RESPONSE","content":" Hello ","conversationId":"c-1"}')
        self.assertEqual((answer.session_id, answer.assistant_texts), ("c-1", ["Hello"]))
        self.assertEqual(parse('{"conversation_id":"c-2"}').session_id, "c-2")
        self.assertEqual(parse('{"text":" plain "}').assistant_texts, ["plain"])
        for skipped in ('{"source":"MODEL","type":"RUN_COMMAND","content":"ls"}',
                        '{"source":"MODEL","content":"x","tool_calls":[{"name":"a"}]}',
                        '{"source":"MODEL","content":"Created At: now"}',
                        '{"source":"MODEL","content":"The following code has been modified: a"}',
                        '{"text":"```json {}"}', "", "garbage"):
            self.assertIsNone(parse(skipped), skipped)
        # the strict "has been modified" filter is only on the model branch
        self.assertEqual(parse('{"text":"The following code has been modified"}').assistant_texts,
                         ["The following code has been modified"])

    def test_start_registers_the_conversation_the_stream_reports(self) -> None:
        # start_gemini_managed_harness_with
        with open_hub() as hub:
            started, registration = sw.start_gemini_managed_harness(hub, self.ws, "go", lambda *_a: (777, done("conv-1")))
        self.assertEqual(started, {"harness": "gemini", "pid": 777, "status": "started",
                                   "detail": "Gemini managed session started (agy conversation conv-1)"})
        self.assertEqual((registration["disk_session_id"], registration["managed_pid"], registration["state"]),
                         ("conv-1", 777, "ready"))

    def test_start_without_a_conversation_id_or_with_a_failure(self) -> None:
        with open_hub() as hub:
            with self.assertRaises(JobError) as caught:
                sw.start_gemini_managed_harness(hub, self.ws, "go", lambda *_a: (1, done("  ")))
            self.assertIn("agy started but reported no conversation id", str(caught.exception))

            def failing(*_a):
                raise sw.WorkerFailed("agy exited with code Some(2)")

            with self.assertRaises(JobError) as failed:
                sw.start_gemini_managed_harness(hub, self.ws, "go", failing)
            self.assertEqual(str(failed.exception), "agy exited with code Some(2)")
            with self.assertRaises(JobError):
                sw.start_gemini_managed_harness(hub, "relative", "go", failing)

    def test_the_real_worker_reads_a_fake_agy(self) -> None:
        self.fake("agy", ['{"conversationId":"conv-7"}', '{"source":"MODEL","content":"done"}'])
        with open_hub() as hub:
            _started, registration = sw.start_gemini_managed_harness(hub, self.ws, "go")
        self.assertEqual((registration["disk_session_id"], registration["state"]), ("conv-7", "ready"))
        self.assertEqual(self.argv(), ["--output-format", "stream-json", "--print", "go"])

    def test_delivery_requires_a_managed_registration(self) -> None:
        with open_hub() as hub:
            result = sw.deliver_gemini_task(hub, self.request("gemini"), lambda *_a: self.fail("ran"))
        self.assertEqual((result["status"], result["pid"]), ("unavailable", None))
        self.assertTrue(result["detail"].startswith("Gemini/Antigravity active session delivery requires"))

    def test_delivery_relaunches_the_conversation_and_posts_the_reply(self) -> None:
        # relaunch_and_deliver_gemini_task_with + record_gemini_worker_reply
        seen = []

        def runner(ws, prompt, conversation):
            seen.append((ws, prompt, conversation))
            return 4242, done("conv-new", ["first", "second"])

        with open_hub() as hub:
            hs.register_managed_harness_session_with_state(hub, "gemini", self.ws, "conv-old", None, "queued")
            result = sw.deliver_gemini_task(hub, self.request("gemini"), runner)
            row = hs.get_harness_session(hub, "gemini", self.ws)
        self.assertEqual(seen, [(self.ws, "do the thing", "conv-old")])
        self.assertEqual((result["status"], result["pid"]), ("ok", 4242))
        self.assertEqual(result["detail"], "Gemini managed session relaunched and delivered successfully "
                         "(conversation: conv-new)")
        self.assertEqual((row["disk_session_id"], row["managed_pid"], row["state"], row["writer_owner"]),
                         ("conv-new", 4242, "ready", None))

    def test_the_request_session_id_is_tried_first_and_a_failure_requeues(self) -> None:
        # resolves_continuation_id_priority
        resolve = sw.resolve_gemini_continuation_id
        reg = {"disk_session_id": " reg "}
        self.assertEqual(resolve(self.ws, reg, " req ", " cap "), "cap")
        self.assertEqual(resolve(self.ws, reg, " req ", None), "req")
        self.assertEqual(resolve(self.ws, reg, "  ", None), "reg")
        self.assertIsNone(resolve(self.ws, None, None, None))

        def failing(*_a):
            raise sw.WorkerFailed("agy exited with code Some(1)")

        with open_hub() as hub:
            hs.register_managed_harness_session_with_state(hub, "gemini", self.ws, "conv-old", None, "ready")
            result = sw.deliver_gemini_task(hub, self.request("gemini"), failing)
            self.assertEqual((result["status"], result["detail"]), ("errored", "Gemini worker failed: agy exited with "
                                                                    "code Some(1)"))
            self.assertEqual(hs.get_harness_session(hub, "gemini", self.ws)["state"], "queued")
            hs.acquire_harness_writer(hub, "gemini", self.ws, "other")
            self.assertEqual(sw.deliver_gemini_task(hub, self.request("gemini"), failing)["status"], "queued")

    def test_a_worker_reply_lands_in_the_session_of_the_task_sender(self) -> None:
        # worker_reply_lands_in_the_session_addressed_to_the_task_sender and ..._is_a_noop_without_a_session_subject
        with open_hub() as hub:
            session_id = sessions.create_work_session(hub, "reply session", ["claude", "gemini"])["id"]
            task = messages.send_message(hub, "claude", "gemini", "task", "do it", f"channel:session:{session_id}:t1", self.ws)
            message_id = task["id"]
            reply = sw.record_gemini_worker_reply(hub, message_id, "  the answer  ")
            self.assertEqual((reply["from_agent"], reply["to_agent"], reply["body"]), ("gemini", "claude", "the answer"))
            self.assertTrue(reply["subject"].startswith(f"channel:session:{session_id}:reply:"))
            self.assertIsNone(sw.record_gemini_worker_reply(hub, message_id, "   "))
            self.assertIsNone(sw.record_gemini_worker_reply(hub, None, "text"))
            self.assertIsNone(sw.record_gemini_worker_reply(hub, "no-such-message", "text"))
            plain = messages.send_message(hub, "a", "b", "message", "hi", None, None)
            self.assertIsNone(sw.record_gemini_worker_reply(hub, plain["id"], "text"))


class GrokTest(Tmp):
    ACP = r'''#!{python}
import json, os, sys
log = open(os.environ["FAKE_LOG"], "a")
log.write(" ".join(sys.argv[1:]) + "\n")
mode = os.environ.get("FAKE_ACP", "ok")
for line in sys.stdin:
    msg = json.loads(line)
    log.write(msg["method"] + "\n"); log.flush()
    if mode == "close" and msg["method"] == "session/load":
        sys.exit(0)
    if mode == "load-error" and msg["method"] == "session/load":
        print(json.dumps({{"jsonrpc": "2.0", "id": msg["id"], "error": {{"code": -1, "message": "no such session"}}}}), flush=True)
        continue
    if msg["method"] != "session/prompt":
        print(json.dumps({{"jsonrpc": "2.0", "id": msg["id"], "result": {{}}}}), flush=True)
        continue
    print("noise that is not json", flush=True)
    if mode != "silent":
        for part in ("Hel", "lo"):
            print(json.dumps({{"jsonrpc": "2.0", "method": "session/update", "params": {{"update": {{
                "sessionUpdate": "agent_message_chunk", "content": {{"text": part}}}}}}}}), flush=True)
    print(json.dumps({{"jsonrpc": "2.0", "id": 3, "result": {{"stopReason": "end_turn"}}}}), flush=True)
'''

    def acp(self) -> None:
        script = self.bin / "grok"
        script.write_text(self.ACP.format(python=sys.executable))
        script.chmod(script.stat().st_mode | stat.S_IXUSR)

    def leader(self) -> str:
        socket = str(self.root / "leader.sock")
        Path(socket).write_text("")
        return socket

    def test_acp_frames_use_documented_methods(self) -> None:
        # acp_frames_use_documented_methods
        self.assertEqual(grok_deliver.acp_initialize()["method"], "initialize")
        self.assertEqual(grok_deliver.acp_session_load("sess-1", "/tmp/ws")["method"], "session/load")
        self.assertEqual(grok_deliver.acp_session_prompt("sess-1", "do the task")["params"]["prompt"][0]["text"],
                         "do the task")
        self.assertEqual(grok_deliver.grok_acp_client_args("/tmp/leader.sock"),
                         ["agent", "--leader", "--leader-socket", "/tmp/leader.sock", "stdio"])

    def test_a_missing_leader_is_unavailable_and_starts_nothing(self) -> None:
        # missing_leader_is_unavailable_and_does_not_spawn_a_tui
        with open_hub() as hub:
            hs.register_harness_session(hub, "grok", self.ws, "019ff7ff", str(self.root / "missing.sock"))
            result = grok_deliver.deliver_grok_task(hub, self.request("grok", message_id="msg-1"),
                                                    lambda *_a: self.fail("ran"))
        self.assertEqual((result["status"], result["pid"]), ("unavailable", None))
        self.assertIn(f"no leader socket at {self.root / 'missing.sock'} — start Grok with --leader", result["detail"])

    def test_a_registration_is_required_or_inferred_from_disk(self) -> None:
        # registration_is_required_or_inferred_from_disk
        with open_hub() as hub:
            result = grok_deliver.deliver_grok_task(hub, self.request("grok"), lambda *_a: self.fail("ran"))
        self.assertEqual(result["status"], "unavailable")
        self.assertTrue(result["detail"].startswith("no registered or on-disk Grok session"), result["detail"])
        self.assertNotIn("Shared Hub", result["detail"])

    def test_delivery_acks_the_message_and_records_the_reply(self) -> None:
        calls = []

        def runner(socket, ws, session, text):
            calls.append((socket, ws, session, text))
            return "the reply"

        socket = self.leader()
        with open_hub() as hub:
            hs.register_harness_session(hub, "grok", self.ws, "grok-sess", socket)
            sent = messages.send_message(hub, "sender", "grok", "message", "Do it", "task", self.ws)
            result = grok_deliver.deliver_grok_task(hub, self.request("grok", message_id=sent["id"],
                                                                      session_id="hub-session"), runner)
            self.assertEqual(messages.get_message(hub, sent["id"])["status"], "acked")
            captured = [m for m in messages.list_messages(hub, "session:hub-session")]
        self.assertEqual(calls, [(socket, self.ws, "grok-sess", "do the thing")])
        self.assertEqual((result["status"], result["pid"]), ("delivered", None))
        self.assertEqual(result["detail"], f"forwarded to registered Grok session grok-sess via leader {socket}")
        self.assertEqual([m["body"] for m in captured], ["the reply"])

    def test_an_acp_failure_is_unavailable_with_its_reason(self) -> None:
        def runner(*_a):
            raise grok_deliver.AcpError("Grok ACP client closed")

        with open_hub() as hub:
            hs.register_harness_session(hub, "grok", self.ws, "grok-sess", self.leader())
            result = grok_deliver.deliver_grok_task(hub, self.request("grok"), runner)
        self.assertEqual((result["status"], result["detail"]), ("unavailable", "Grok ACP client closed"))

    def test_the_real_client_speaks_acp_to_a_fake_grok(self) -> None:
        self.acp()
        socket = self.leader()
        with open_hub() as hub:
            hs.register_harness_session(hub, "grok", self.ws, "grok-sess", socket)
            result = grok_deliver.deliver_grok_task(hub, self.request("grok", message_id=None))
        self.assertEqual((result["status"], result["pid"]), ("delivered", None))
        self.assertEqual(self.log.read_text().split("\n")[:-1],
                         [f"agent --leader --leader-socket {socket} stdio", "initialize", "session/load", "session/prompt"])

    def test_the_real_client_reports_its_failures(self) -> None:
        self.acp()
        for mode, text in (("close", "Grok ACP client closed"),
                           ("load-error", 'Grok ACP error: {"code":-1,"message":"no such session"}'),
                           ("silent", "Grok session/prompt returned no assistant text")):
            with self.subTest(mode), mock.patch.dict(os.environ, {"FAKE_ACP": mode}), self.assertRaises(
                    grok_deliver.AcpError) as caught:
                grok_deliver.run_acp_prompt("/tmp/sock", self.ws, "s", "hi")
            self.assertEqual(str(caught.exception), text)
        (self.bin / "grok").unlink()
        with self.assertRaises(grok_deliver.AcpError) as missing:
            grok_deliver.run_acp_prompt("/tmp/sock", self.ws, "s", "hi")
        self.assertTrue(str(missing.exception).startswith("could not start Grok ACP client: "), str(missing.exception))

    def test_a_handshake_that_never_answers_times_out(self) -> None:
        script = self.bin / "grok"
        script.write_text("#!/bin/sh\n/bin/cat > /dev/null\n")
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        with mock.patch.object(grok_deliver, "HANDSHAKE_SECS", 0.3), self.assertRaises(grok_deliver.AcpError) as caught:
            grok_deliver.run_acp_prompt("/tmp/sock", self.ws, "s", "hi")
        self.assertEqual(str(caught.exception), "timed out waiting for Grok ACP id 1")

    def test_empty_body_and_relative_workspace_are_invalid(self) -> None:
        with open_hub() as hub:
            for bad in ({"body": " "}, {"workspace": "relative"}):
                with self.subTest(str(bad)), self.assertRaises(StoreError):
                    grok_deliver.deliver_grok_task(hub, self.request("grok", **bad), lambda *_a: "x")


class WiringTest(Tmp):
    def test_every_ported_bridge_is_wired_while_control_serves(self) -> None:
        seam_wiring.install()
        self.addCleanup(seam_wiring.uninstall)
        names = ("start_cursor_managed_harness", "deliver_cursor_task", "start_gemini_managed_harness",
                 "deliver_gemini_task", "deliver_grok_task")
        for name in names:
            with self.subTest(name):
                self.assertNotIn(getattr(bridges, name), bridges._STUBS)  # noqa: SLF001
        with open_hub() as hub:
            for harness in ("cursor", "gemini", "grok"):
                result = inject.inject_harness_with_store(hub, self.request(harness))
                self.assertEqual((result["harness"], result["status"]), (harness, "unavailable"), harness)


if __name__ == "__main__":
    unittest.main()
