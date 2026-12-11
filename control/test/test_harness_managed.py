"""Start managed, stop managed and presence. Cases ported from ``bridge/relaunch/managed.rs``,
``bridge/relaunch_claude.rs``, ``harness/vibe_spawn.rs`` (``managed_start_registers_discovered_vibe_uuid``),
``bridge/stop.rs`` and ``bridge/presence.rs``."""

from __future__ import annotations

import os
import signal
import sys
import time
from unittest import mock

from src.agents.harness import bridges, managed, presence, processes, stop
from src.agents.store import open_hub
from src.agents.store import harness_sessions as hs
from src.shared.errors import JobError
from test_harness_processes import HarnessHome


def _row(harness: str, mode: str, state: str, pid: int | None, workspace: str = "/abs/repo") -> dict:
    return {"harness": harness, "workspace": workspace, "disk_session_id": "sess", "leader_socket": None,
            "registered_at": "", "mode": mode, "state": state, "managed_pid": pid, "writer_owner": None,
            "writer_acquired_at": None, "pid_alive": None}


class StartManagedTest(HarnessHome):
    def test_rejections(self) -> None:  # managed.rs: rejects relative / claude / unknown; cursor routes to bridge
        with open_hub() as hub:
            for harness, workspace, text in (("grok", "relative/path", "absolute"), ("cursor", "relative/path", "absolute"),
                                             ("claude", "/abs/repo", "Channel-connected"),
                                             ("not-a-harness", "/abs/repo", "unknown harness")):
                with self.subTest(harness=harness), self.assertRaises(JobError) as caught:
                    managed.start_managed_harness(hub, harness, workspace, "thread-1", "hi")
                self.assertIn(text, str(caught.exception))
                self.assertEqual(caught.exception.status, 400)

    def test_managed_start_id_is_fresh_and_never_uses_a_requested_provider_id(self) -> None:  # managed.rs
        first, second = managed.fresh_managed_session_id(), managed.fresh_managed_session_id()
        self.assertTrue(first.startswith("managed-"))
        self.assertNotEqual(first, second)

    def test_kills_a_prior_registered_managed_pid_before_replacing_it(self) -> None:  # managed.rs
        sleeper = self.sleeper()
        with open_hub() as hub:
            hs.register_managed_harness_session(hub, "grok", "/abs/repo", "old-thread", sleeper.pid)
            with self.assertRaises(JobError):  # grok is not on PATH: the kill still happened first
                managed.start_managed_harness(hub, "grok", "/abs/repo", "new-thread", "hi")
        self.assertEqual(sleeper.wait(5), -signal.SIGTERM)

    def test_a_worker_that_fails_at_once_is_unavailable_and_retryable(self) -> None:
        self.fake("grok")
        with open_hub() as hub, mock.patch.dict(os.environ, {"FAKE_EXIT": "3"}):
            started, registration = managed.start_managed_harness(hub, "grok", str(self.ws), "ignored", "hi")
        self.assertEqual(started, {"harness": "grok", "pid": None, "status": "unavailable",
                                   "detail": "grok managed worker exited immediately (exit code 3). Retry Start managed."})
        self.assertEqual((registration["state"], registration["managed_pid"]), ("unavailable", None))
        self.assertTrue(registration["disk_session_id"].startswith("managed-"))
        argv = self.calls()[0]["argv"]
        self.assertEqual(argv[1:], ["--cwd", str(self.ws), "hi"])

    def test_a_quick_failure_is_unavailable_even_while_a_grandchild_holds_stderr(self) -> None:  # managed.rs try_wait
        script = self.bin / "grok"
        script.write_text(f"#!/bin/sh\n'{sys.executable}' -c 'import time; time.sleep(3)' &\nexit 3\n")
        script.chmod(0o755)
        with open_hub() as hub:
            started, registration = managed.start_managed_harness(hub, "grok", str(self.ws), "ignored", "hi")
        self.assertEqual((started["status"], started["pid"]), ("unavailable", None))
        self.assertIn("exit code 3", started["detail"])
        self.assertEqual(registration["state"], "unavailable")

    def test_a_worker_that_completes_at_once_is_started_awaiting_a_task(self) -> None:
        self.fake("muse")
        with open_hub() as hub:
            started, registration = managed.start_managed_harness(hub, "muse", str(self.ws), "global-id", "hi")
        self.assertEqual((started["status"], started["pid"]), ("started", None))
        self.assertEqual(started["detail"], "muse managed startup completed; session is awaiting its first task "
                         "before capture starts.")
        self.assertEqual(registration["state"], "queued")
        uuid = registration["disk_session_id"].removeprefix("managed-")
        self.assertEqual(self.calls()[0]["argv"][1:3], ["exec", "--session-id"])
        self.assertEqual(self.calls()[0]["argv"][3], uuid)

    def test_managed_reaper_waits_for_exit_and_marks_only_its_pid_unavailable(self) -> None:  # managed.rs
        self.fake("grok")
        with open_hub() as hub, mock.patch.dict(os.environ, {"FAKE_EXIT": "23", "FAKE_SLEEP": "0.6"}):
            started, registration = managed.start_managed_harness(hub, "grok", str(self.ws), "x", "hi")
            self.assertEqual((started["status"], registration["state"]), ("started", "queued"))
            pid = started["pid"]
            self.assertEqual(registration["managed_pid"], pid)
            deadline = time.monotonic() + 5
            while (row := hs.get_harness_session(hub, "grok", str(self.ws)))["state"] != "unavailable":
                self.assertLess(time.monotonic(), deadline, "managed child was not reaped in time")
                time.sleep(0.02)
            self.assertIsNone(row["managed_pid"])
        self.assertFalse(processes.is_pid_running(pid))

    def test_provider_id_harnesses_go_to_their_bridge(self) -> None:
        with open_hub() as hub:
            for harness in ("cursor", "gemini", "kimi", "hermes"):
                with self.subTest(harness=harness), self.assertRaises(JobError) as caught:
                    managed.start_managed_harness(hub, harness, "/abs/repo", "x", "hi")
                self.assertEqual(caught.exception.status, 501)
                self.assertEqual(str(caught.exception), f"not ported yet: start_{harness}_managed_harness")

    def test_managed_start_registers_discovered_vibe_uuid(self) -> None:  # vibe_spawn.rs
        uuid = "123e4567-e89b-42d3-a456-426614174000"
        seen = []
        with open_hub() as hub, mock.patch.object(bridges, "latest_vibe_session_id_from",
                                                  lambda root, ws, limit: seen.append((root, ws, limit)) or uuid):
            started, registration = managed.start_vibe_managed_harness(
                hub, "/tmp/coding-assistants-c14-vibe", "hello", lambda ws, prompt: 4242, "/sessions")
        self.assertEqual(started["pid"], 4242)
        self.assertEqual(started["detail"], f"Vibe managed session started (session {uuid})")
        self.assertEqual((registration["disk_session_id"], registration["mode"], registration["state"]),
                         (uuid, "managed", "ready"))
        self.assertEqual(seen, [("/sessions", "/tmp/coding-assistants-c14-vibe", 200)])

    def test_vibe_without_a_transcript_is_not_registered(self) -> None:
        with open_hub() as hub, mock.patch.object(bridges, "latest_vibe_session_id_from", lambda *a: None):
            with self.assertRaisesRegex(JobError, "no matching session transcript was found"):
                managed.start_vibe_managed_harness(hub, str(self.ws), "hello", lambda ws, p: None, "/s")
            self.assertEqual(hs.list_harness_sessions(hub), [])

    def test_vibe_runs_one_real_turn_through_the_cli(self) -> None:
        self.fake("vibe")
        with open_hub() as hub, mock.patch.object(bridges, "latest_vibe_session_id_from", lambda *a: "v-1"), \
                mock.patch.object(bridges, "vibe_logs_root", lambda: "/logs"):
            started, _ = managed.start_managed_harness(hub, "vibe", str(self.ws), "x", "hello")
        self.assertEqual(started["status"], "started")
        self.assertEqual(self.calls()[0]["argv"][1:3], ["-p", "hello"])


class ClaudeChannelTest(HarnessHome):
    def test_start_managed_claude_channel_rejects_a_relative_workspace(self) -> None:  # relaunch_claude.rs
        with open_hub() as hub, self.assertRaisesRegex(JobError, "absolute"):
            managed.start_managed_claude_channel(hub, "relative/path")

    def test_kill_prior_managed_pid_kills_a_registered_pid_and_skips_self(self) -> None:  # relaunch_claude.rs
        sleeper = self.sleeper()
        with open_hub() as hub:
            hs.register_managed_harness_session(hub, "claude", "/abs/a", "s", sleeper.pid)
            hs.register_managed_harness_session(hub, "claude", "/abs/b", "s", os.getpid())
            managed.kill_prior_managed_pid(hub, "claude", "/abs/a", skip_self=True)
            managed.kill_prior_managed_pid(hub, "claude", "/abs/b", skip_self=True)
        self.assertEqual(sleeper.wait(5), -signal.SIGTERM)

    def test_an_already_live_channel_is_registered_ready(self) -> None:
        with open_hub() as hub, mock.patch.object(bridges, "is_channel_session_live", lambda ws: True), \
                mock.patch.object(bridges, "active_claude_session", lambda ws: {"session_id": "c-1", "pid": None}):
            started, registration = managed.start_managed_claude_channel(hub, "/abs/repo")
        self.assertEqual(started, {"harness": "claude", "pid": None, "status": "started",
                                   "detail": "Channel-connected Claude Code session is already live for this workspace"})
        self.assertEqual((registration["disk_session_id"], registration["state"]), ("c-1", "ready"))

    def test_a_new_terminal_that_never_connects_is_queued(self) -> None:
        launched = []
        with open_hub() as hub, mock.patch.object(bridges, "is_channel_session_live", lambda ws: False), \
                mock.patch.object(bridges, "active_claude_session", lambda ws: None), \
                mock.patch.object(bridges, "launch_claude_channel_session", lambda hub, ws: launched.append(ws) or 777):
            started, registration = managed.start_managed_claude_channel(hub, "/abs/repo")
        self.assertEqual(launched, ["/abs/repo"])
        self.assertEqual((started["status"], started["pid"]), ("queued", 777))
        self.assertIn("waiting for the Channel bridge", started["detail"])
        self.assertEqual(registration["state"], "queued")
        self.assertTrue(registration["disk_session_id"].startswith("channel:"))

    def test_an_unported_channel_bridge_is_501(self) -> None:
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            managed.start_managed_claude_channel(hub, "/abs/repo")
        self.assertEqual(caught.exception.status, 501)


class StopTest(HarnessHome):
    def test_stop_rejects_a_relative_workspace_and_an_unknown_harness(self) -> None:  # stop.rs
        with open_hub() as hub:
            with self.assertRaisesRegex(JobError, "absolute"):
                stop.stop_managed_harness(hub, "chat", "relative/path")
            with self.assertRaisesRegex(JobError, "unknown harness"):
                stop.stop_managed_harness(hub, "not-a-harness", "/abs/repo")

    def test_stop_chat_kills_a_registered_managed_pid(self) -> None:  # stop.rs
        sleeper = self.sleeper()
        with open_hub() as hub:
            hs.register_managed_harness_session(hub, "chat", "/abs/repo", "thread-1", sleeper.pid)
            outcome = stop.stop_managed_harness(hub, "codex", "/abs/repo")
            self.assertEqual(outcome, {"harness": "chat", "killed_pids": [sleeper.pid],
                                       "detail": "Stopped the live chat session for this workspace"})
            row = hs.get_harness_session(hub, "chat", "/abs/repo")
        self.assertEqual(sleeper.wait(5), -signal.SIGTERM)
        self.assertEqual((row["state"], row["managed_pid"], row["mode"]), ("stopped", None, "managed"))

    def test_stop_claude_does_not_kill_a_terminal_emulator_managed_pid(self) -> None:  # stop.rs
        sleeper = self.sleeper()
        with open_hub() as hub, mock.patch.object(bridges, "active_claude_session", lambda ws: None), \
                mock.patch.object(bridges, "channel_bridge_pids", lambda ws: []):
            hs.register_managed_harness_session(hub, "claude", "/abs/repo", "channel:1", sleeper.pid)
            with self.assertRaises(JobError) as caught:
                stop.stop_managed_harness(hub, "claude", "/abs/repo")
            self.assertIn("terminal-emulator", str(caught.exception))
            self.assertEqual(hs.get_harness_session(hub, "claude", "/abs/repo")["managed_pid"], sleeper.pid)
        self.assertIsNone(sleeper.poll(), "stored emulator pid must be left alone")

    def test_stop_claude_kills_the_session_and_its_bridges(self) -> None:
        session, bridge = self.sleeper(), self.sleeper()
        with open_hub() as hub, \
                mock.patch.object(bridges, "active_claude_session", lambda ws: {"session_id": "c", "pid": session.pid}), \
                mock.patch.object(bridges, "channel_bridge_pids", lambda ws: [bridge.pid, os.getpid()]):
            hs.register_managed_harness_session(hub, "claude", "/abs/repo", "c", 5)
            outcome = stop.stop_managed_harness(hub, "claude", "/abs/repo")
            self.assertEqual(outcome["killed_pids"], [session.pid, bridge.pid])
            self.assertEqual(hs.get_harness_session(hub, "claude", "/abs/repo")["state"], "stopped")

    def test_gemini_uses_the_agy_kill_and_grok_adds_its_live_session(self) -> None:
        sleeper = self.sleeper()
        with open_hub() as hub, mock.patch.object(bridges, "kill_managed_agy_process", lambda pid: pid == 41):
            hs.register_managed_harness_session(hub, "agy", "/abs/repo", "s", 41)
            self.assertEqual(stop.stop_managed_harness(hub, "gemini", "/abs/repo")["killed_pids"], [41])
        with open_hub() as hub, mock.patch.object(bridges, "active_grok_session_for",
                                                  lambda ws: {"session_id": "g", "pid": sleeper.pid}):
            self.assertEqual(stop.stop_managed_harness(hub, "grok", "/abs/repo")["killed_pids"], [sleeper.pid])

    def test_nothing_live_is_an_error_and_marks_nothing(self) -> None:
        with open_hub() as hub:
            hs.register_managed_harness_session(hub, "muse", "/abs/repo", "s", 2**31 - 2)
            with self.assertRaises(JobError) as caught:
                stop.stop_managed_harness(hub, "muse", "/abs/repo")
            self.assertEqual(str(caught.exception), "nothing honestly live to kill for muse in this workspace")
            self.assertEqual(hs.get_harness_session(hub, "muse", "/abs/repo")["state"], "ready")

    def test_rows_match_on_the_canonical_workspace(self) -> None:
        link = self.tmp / "link"
        link.symlink_to(self.ws)
        self.assertTrue(stop.same_workspace(str(link), str(self.ws)))
        self.assertFalse(stop.same_workspace("/abs/a", "/abs/b"))


class PresenceTest(HarnessHome):
    def test_registered_session_presence_rules(self) -> None:  # presence.rs: the four session tests
        self.assertTrue(presence.registered_session_is_present(_row("chat", "observed", "ready", None)))
        self.assertFalse(presence.registered_session_is_present(_row("gemini", "managed", "ready", 2**32 - 1)))
        self.assertFalse(presence.registered_session_is_present(_row("chat", "managed", "stopped", 2**32 - 1)))
        self.assertTrue(presence.registered_session_is_present(_row("gemini", "managed", "queued", None)))
        self.assertFalse(presence.registered_session_is_present({**_row("chat", "managed", "busy", 1), "pid_alive": False}))

    def test_newer_harnesses_report_live_through_the_same_generic_path(self) -> None:  # presence.rs
        ready_qwen = _row("qwen", "managed", "ready", os.getpid())
        self.assertTrue(presence.any_managed_live([ready_qwen], "/abs/repo", ("qwen",)))
        self.assertFalse(presence.any_managed_live([ready_qwen], "/abs/repo", ("kimi",)))
        self.assertFalse(presence.any_managed_live([], "/abs/repo", ("qwen",)))

    def test_workspace_agent_presence(self) -> None:
        with open_hub() as hub, mock.patch.object(bridges, "is_channel_session_live", lambda ws: True), \
                mock.patch.object(bridges, "grok_leader_status",
                                  lambda ws: {"leader_live": True, "live_standalone": {"pid": 1}}):
            hs.register_harness_session(hub, "codex", "/abs/repo", "t", None)
            hs.register_managed_harness_session(hub, "kimi", "/abs/repo", "k", os.getpid())
            hs.register_managed_harness_session(hub, "hermes", "/abs/repo", "h", os.getpid())
            out = presence.workspace_agent_presence(hub, "/abs/repo")
        self.assertEqual(list(out), list(presence.FIELDS))
        self.assertEqual({k for k, v in out.items() if v}, {"claude", "chat", "grok", "kimi"})

    def test_unported_bridges_answer_501(self) -> None:
        with open_hub() as hub, self.assertRaises(JobError) as caught:
            presence.workspace_agent_presence(hub, "/abs/repo")
        self.assertEqual(caught.exception.status, 501)


if __name__ == "__main__":
    import unittest

    unittest.main()
