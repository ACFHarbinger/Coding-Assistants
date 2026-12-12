"""Capture gate, capture records and the Claude/Gemini capture tests, ported from Rust.

Each test names its source test. Paths are temp dirs; ``HOME`` is a temp dir as well.
"""

from __future__ import annotations

import json
import os
import time
import unittest
from pathlib import Path

from support import TempHome
from src.agents.harness.capture import claude, gemini
from src.agents.harness.capture.context import Capture, resolve_capture_session_id
from src.agents.harness.capture.seams import Seams
from src.agents.harness.capture.dirnames import claude_dir_name
from src.agents.harness.capture.record import mark_harness_capture_seen, record_harness_capture
from src.agents.store import open_hub
from src.agents.store.audit import list_audit_events
from src.agents.store.errors import StoreError
from src.agents.store.messages import list_channel_messages
from src.agents.store.sessions import create_work_session
from test_capture_fakes import (
    offline_capture, register_harness_session, register_managed_harness_session, set_state, temp_dir,
)

ASSISTANT = '{"type":"assistant","message":{"role":"assistant","content":[{"type":"text","text":"%s"}]}}'


def write_transcript(directory: Path, session_id: str, lines: list[str]) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{session_id}.jsonl"
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
    return path


class GateTest(TempHome):
    """``src-tauri/src/harness/mod.rs`` tests."""

    def setUp(self) -> None:
        super().setUp()
        self.cx = offline_capture(temp_dir(self))

    def test_explicit_session_id_wins_over_any_registration(self) -> None:
        with open_hub() as hub:
            register_harness_session(hub, "claude", "/abs/ws", "registered-1", None)
            self.assertEqual(resolve_capture_session_id(hub, self.cx, "claude", "/abs/ws", "explicit-2"),
                             "explicit-2")

    def test_registered_session_is_used_when_no_explicit_id(self) -> None:
        with open_hub() as hub:
            register_harness_session(hub, "claude", "/abs/ws", "registered-1", None)
            self.assertEqual(resolve_capture_session_id(hub, self.cx, "claude", "/abs/ws", None), "registered-1")

    def test_unregistered_workspace_resolves_to_none(self) -> None:
        with open_hub() as hub:
            self.assertIsNone(resolve_capture_session_id(hub, self.cx, "claude", "/abs/ws", None))
            # A blank explicit id is treated the same as no id.
            self.assertIsNone(resolve_capture_session_id(hub, self.cx, "claude", "/abs/ws", "  "))

    def test_ready_managed_session_arms_capture(self) -> None:
        with open_hub() as hub:
            register_managed_harness_session(hub, "muse", "/abs/ws", "managed-disk-1", 4321)
            self.assertEqual(resolve_capture_session_id(hub, self.cx, "muse", "/abs/ws", None), "managed-disk-1")

    def test_queued_managed_session_does_not_arm_capture_of_a_prior_transcript(self) -> None:
        with open_hub() as hub:
            register_managed_harness_session(hub, "gemini", "/abs/fresh-workspace", "managed-fresh-id", 1)
            set_state(hub, "gemini", "/abs/fresh-workspace", "queued")
            self.assertIsNone(resolve_capture_session_id(hub, self.cx, "gemini", "/abs/fresh-workspace", None))

    def test_registration_under_the_canonical_workspace_is_found(self) -> None:
        """Not a Rust test: the gate's second lookup, by ``canonicalize``d workspace."""
        real = temp_dir(self) / "real"
        real.mkdir()
        link = real.parent / "link"
        link.symlink_to(real)
        with open_hub() as hub:
            register_harness_session(hub, "codex", os.path.realpath(real), "disk-1", None)
            self.assertEqual(resolve_capture_session_id(hub, self.cx, "codex", str(link), None), "disk-1")


class GateProductionSeamTest(GateTest):
    """The same gate cases through the shipped ``Seams().get_harness_session`` (the owner's
    ``list_harness_sessions``); rows are still written by the fake register functions."""

    def setUp(self) -> None:
        super().setUp()
        self.cx = Capture(deps=self.cx.deps, seams=Seams())


class RecordTest(TempHome):
    """``crates/hub/src/store/agents/capture.rs`` tests."""

    def test_distinct_captures_in_the_same_session_get_distinct_subjects(self) -> None:
        with open_hub() as hub:
            session = create_work_session(hub, "capture regression")
            grok = record_harness_capture(hub, "grok", "grok", session["id"], "grok's update", None)
            claude_ = record_harness_capture(hub, "claude", "claude", session["id"], "claude's update", None)
            self.assertIsNotNone(grok)
            self.assertIsNotNone(claude_)
            self.assertNotEqual(grok["subject"], claude_["subject"])
            listed = list_channel_messages(hub, f"session:{session['id']}", 20)
            self.assertEqual(len(listed), 2)
            self.assertEqual({m["from_agent"] for m in listed}, {"grok", "claude"})

    def test_mark_harness_capture_seen_suppresses_a_later_passive_capture_of_the_same_text(self) -> None:
        with open_hub() as hub:
            session = create_work_session(hub, "dedup regression")
            mark_harness_capture_seen(hub, "codex", "chat", session["id"], "already delivered via C14.2",
                                      "reply-message-id")
            self.assertIsNone(record_harness_capture(hub, "codex", "chat", session["id"],
                                                     "already delivered via C14.2", None))

    def test_mark_harness_capture_seen_is_idempotent_with_a_real_prior_capture(self) -> None:
        with open_hub() as hub:
            self.assertIsNotNone(record_harness_capture(hub, "codex", "chat", None, "hello from codex", None))
            mark_harness_capture_seen(hub, "codex", "chat", None, "hello from codex", None)
            self.assertIsNone(record_harness_capture(hub, "codex", "chat", None, "hello from codex", None))

    def test_blank_fields_are_rejected(self) -> None:
        """Not a Rust test: the two ``HubError::Invalid`` texts."""
        with open_hub() as hub:
            with self.assertRaises(StoreError) as caught:
                record_harness_capture(hub, " ", "chat", None, "x", None)
            self.assertEqual(str(caught.exception), "invalid argument: harness capture requires harness and agent_id")
            with self.assertRaises(StoreError) as caught:
                record_harness_capture(hub, "codex", "chat", None, "  ", None)
            self.assertEqual(str(caught.exception), "invalid argument: harness capture body must not be empty")


class ClaudeCaptureTest(TempHome):
    """``src-tauri/src/harness/claude.rs`` tests."""

    def setUp(self) -> None:
        super().setUp()
        self.user_home = temp_dir(self)
        self.cx = offline_capture(self.user_home)
        self.workspace = self.user_home / "ws"
        self.workspace.mkdir()
        self.session_dir = Path(self.cx.claude_projects()) / claude_dir_name(str(self.workspace))

    def test_capture_gate_ignores_an_unregistered_external_transcript(self) -> None:
        write_transcript(self.session_dir, "external-session", [ASSISTANT % "external reply"])
        with open_hub() as hub:
            outcome = claude.capture_claude_session(hub, self.cx, str(self.workspace), None, None)
        self.assertFalse(outcome["transcript_found"])
        self.assertEqual(outcome["captured"], [])

    def test_capture_gate_captures_the_registered_session_not_the_newest_external_one(self) -> None:
        with open_hub() as hub:
            register_harness_session(hub, "claude", str(self.workspace), "registered-1", None)
            write_transcript(self.session_dir, "registered-1", [ASSISTANT % "registered reply"])
            time.sleep(0.01)
            write_transcript(self.session_dir, "external-newer", [ASSISTANT % "external reply"])
            outcome = claude.capture_claude_session(hub, self.cx, str(self.workspace), None, None)
        self.assertTrue(outcome["transcript_found"])
        self.assertEqual(len(outcome["captured"]), 1)
        self.assertIn("registered reply", outcome["captured"][0]["body"])

    def test_capture_records_provider_usage_once_per_newly_captured_turn(self) -> None:
        line = ('{"type":"assistant","message":{"role":"assistant","model":"claude-sonnet-4","content":'
                '[{"type":"text","text":"costed reply"}],"usage":{"input_tokens":10,"output_tokens":20,'
                '"cache_read_input_tokens":100}}}')
        with open_hub() as hub:
            register_harness_session(hub, "claude", str(self.workspace), "spend-1", None)
            write_transcript(self.session_dir, "spend-1", [line])
            first = claude.capture_claude_session(hub, self.cx, str(self.workspace), None, "hub-sess")
            self.assertEqual(len(first["captured"]), 1)
            rows = [e for e in list_audit_events(hub.conn) if e["operation"] == "provider.usage"]
            self.assertEqual(len(rows), 1)
            data = json.loads(rows[0]["process_json"])
            self.assertEqual((data["actor_agent"], data["prompt_tokens"], data["completion_tokens"],
                              data["cache_tokens"], data["session_id"]), ("claude", 10, 20, 100, "hub-sess"))
            second = claude.capture_claude_session(hub, self.cx, str(self.workspace), None, "hub-sess")
            self.assertEqual(second["captured"], [])
            self.assertEqual(len(list_audit_events(hub.conn)), 1)

    def test_picks_the_most_recently_modified_transcript_when_no_session_given(self) -> None:
        projects = temp_dir(self)
        directory = projects / claude_dir_name("/fake/workspace")
        write_transcript(directory, "older", ['{"type":"system"}'])
        time.sleep(0.01)
        newer = write_transcript(directory, "newer", ['{"type":"system"}'])
        self.assertEqual(claude.latest_transcript_path(str(projects), "/fake/workspace", None), str(newer))

    def test_honors_an_explicit_session_id_even_if_not_the_newest_file(self) -> None:
        projects = temp_dir(self)
        directory = projects / claude_dir_name("/fake/workspace")
        write_transcript(directory, "target", ['{"type":"system"}'])
        time.sleep(0.01)
        write_transcript(directory, "other-newer", ['{"type":"system"}'])
        self.assertEqual(claude.latest_transcript_path(str(projects), "/fake/workspace", "target"),
                         str(directory / "target.jsonl"))

    def test_capture_dedups_repeated_polls_of_the_same_transcript(self) -> None:
        projects = temp_dir(self)
        write_transcript(projects / claude_dir_name("/fake/workspace"), "poll-session", [ASSISTANT % "first reply"])
        with open_hub() as hub:
            first = claude.capture_claude_session_from(str(projects), hub, self.cx, "/fake/workspace", None, None)
            self.assertTrue(first["transcript_found"])
            self.assertEqual(len(first["captured"]), 1)
            second = claude.capture_claude_session_from(str(projects), hub, self.cx, "/fake/workspace", None, None)
            self.assertEqual(second["captured"], [])

    def test_missing_transcript_directory_reports_not_found_without_erroring(self) -> None:
        with open_hub() as hub:
            outcome = claude.capture_claude_session_from(str(temp_dir(self)), hub, self.cx,
                                                         "/nonexistent/workspace", None, None)
        self.assertFalse(outcome["transcript_found"])
        self.assertEqual(outcome["captured"], [])

    def test_disk_session_id_and_hub_session_id_serve_distinct_purposes(self) -> None:
        projects = temp_dir(self)
        write_transcript(projects / claude_dir_name("/fake/workspace"), "claude-cli-own-session-id",
                         [ASSISTANT % "scoped to a hub session"])
        hub_session_id = "11111111-2222-3333-4444-555555555555"
        with open_hub() as hub:
            outcome = claude.capture_claude_session_from(str(projects), hub, self.cx, "/fake/workspace",
                                                         "claude-cli-own-session-id", hub_session_id)
            self.assertTrue(outcome["transcript_found"])
            self.assertEqual(len(outcome["captured"]), 1)
            self.assertEqual(len(list_channel_messages(hub, f"session:{hub_session_id}", 10)), 1)


class GeminiCaptureTest(TempHome):
    """``src-tauri/src/harness/gemini.rs`` tests."""

    def test_unarmed_managed_start_ignores_preexisting_global_transcript(self) -> None:
        user_home = temp_dir(self)
        cx = offline_capture(user_home)
        log = Path(cx.gemini_brain()) / "global-history" / ".system_generated" / "logs" / "transcript.jsonl"
        log.parent.mkdir(parents=True)
        log.write_text('{"source":"MODEL","content":"private prior work report"}\n', encoding="utf-8")
        workspace = "/tmp/isolated-managed-workspace"
        with open_hub() as hub:
            register_managed_harness_session(hub, "gemini", workspace, "managed-fresh-id", 1)
            set_state(hub, "gemini", workspace, "queued")
            outcome = gemini.capture_gemini_session(hub, cx, workspace, None, "work-session")
            self.assertFalse(outcome["transcript_found"])
            self.assertEqual(outcome["captured"], [])
            self.assertEqual(list_channel_messages(hub, "channel:session:work-session", 20), [])


class EnvRootsTest(unittest.TestCase):
    """Not Rust tests: every harness root comes from the injected environment."""

    def test_roots_follow_home_and_the_harness_variables(self) -> None:
        home = Path("/h")
        cx = offline_capture(home)
        self.assertEqual(cx.claude_projects(), "/h/.claude/projects")
        self.assertEqual(cx.codex_sessions(), "/h/.codex/sessions")
        self.assertEqual(cx.muse_sessions(), "/h/.local/share/muse/sessions")
        self.assertEqual(cx.vibe_sessions(), "/h/.vibe/logs/session")
        self.assertEqual(cx.kimi_sessions(), "/h/.kimi-code/sessions")
        self.assertEqual(cx.grok_leader_socket(), "/h/.grok/leader.sock")
        cx = offline_capture(home, env={"XDG_DATA_HOME": "rel", "VIBE_HOME": " /v ", "KIMI_CODE_HOME": "/k",
                                        "GROK_HOME": "/g", "GROK_LEADER_SOCKET": " "})
        self.assertEqual(cx.muse_sessions(), "/h/.local/share/muse/sessions")
        self.assertEqual(cx.vibe_sessions(), "/v/logs/session")
        self.assertEqual(cx.kimi_sessions(), "/k/sessions")
        self.assertEqual(cx.grok_leader_socket(), "/g/leader.sock")
        self.assertEqual(cx.grok_capture_sessions(), "/h/.grok/sessions")


if __name__ == "__main__":
    unittest.main()
