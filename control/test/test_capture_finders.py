"""Transcript finders and gated wrappers, ported from the Rust bridge and harness tests.

Each test names its source test (``crates/hub/src/bridge/*_tests.rs`` or
``src-tauri/src/harness/*.rs``). The kimi wire tests in ``bridge/kimi_wire.rs`` are covered by
the ``kimi_wire_helpers.json`` and ``capture_kimi.json`` golden replays.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from src.agents.claude_channel import grok as grok_leader
from src.agents.claude_channel.context import Channel
from src.agents.harness.capture import muse, qwen, vibe
from src.agents.harness.capture.context import Capture
from src.agents.harness.capture.dirnames import grok_dir_name, qwen_dir_name
from src.agents.providers.deps import Deps
from src.agents.store import open_hub

from support import TempHome
from test_capture_fakes import fake_seams, offline_capture, temp_dir


def write_muse_log(directory: Path, workspace_root: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    meta = {"payload_type": "runtime.session.metadata",
            "payload": {"kind": "metadata", "record": {"workspace_root": workspace_root}}}
    event = {"payload_type": "runtime.session",
             "payload": {"kind": "run", "event": {"kind": "assistant_message_committed", "text": "hi"}}}
    (directory / "session.jsonl").write_text(f"{json.dumps(meta)}\n{json.dumps(event)}\n", encoding="utf-8")


class GrokBridgeTest(TempHome):
    """``bridge/grok_tests.rs``."""

    def test_encode_matches_grok_session_folder_names(self) -> None:
        self.assertEqual(grok_dir_name("/home/pkhunter/Repositories/Repos/Coding-Assistants"),
                         "%2Fhome%2Fpkhunter%2FRepositories%2FRepos%2FCoding-Assistants")

    def test_parse_active_sessions_reads_the_live_tui_record(self) -> None:
        rows = grok_leader.parse_active_grok_sessions(
            '[{"session_id":"019ffa19-d2c4-7452-9f51-66623841870a","pid":690024,"cwd":"/tmp/ws"}]')
        self.assertEqual((rows[0].session_id, rows[0].pid), ("019ffa19-d2c4-7452-9f51-66623841870a", 690024))

    def test_latest_grok_session_prefers_the_live_active_tui_over_disk_history(self) -> None:
        grok_home = temp_dir(self)
        workspace = grok_home / "ws"
        workspace.mkdir()
        ch = Channel(capture=Capture(deps=Deps.offline(temp_dir(self), env={"GROK_HOME": str(grok_home)}),
                                     seams=fake_seams()))
        (grok_home / "active_sessions.json").write_text(
            json.dumps([{"session_id": "live-tui-1", "pid": 4242, "cwd": str(workspace)}]), encoding="utf-8")
        old = grok_home / "sessions" / grok_dir_name(str(workspace)) / "disk-old"
        old.mkdir(parents=True)
        (old / "chat_history.jsonl").write_text("x", encoding="utf-8")
        self.assertEqual(grok_leader.latest_grok_session_id(ch, str(workspace)), "live-tui-1")


class MuseBridgeTest(TempHome):
    """``bridge/muse_tests.rs``."""

    def test_finds_a_sharded_session_log_by_id(self) -> None:
        root = temp_dir(self)
        directory = root / "2026" / "09" / "08" / "sess-1"
        write_muse_log(directory, "/tmp/ws")
        self.assertEqual(muse.muse_session_log_path(str(root), "sess-1"), str(directory / "session.jsonl"))
        self.assertIsNone(muse.muse_session_log_path(str(root), "nope"))
        self.assertIsNone(muse.muse_session_log_path(str(root), "  "))

    def test_skips_hidden_and_tool_output_trees(self) -> None:
        root = temp_dir(self)
        write_muse_log(root / ".msp-view-v1" / "sess-hidden", "/tmp/ws")
        self.assertIsNone(muse.muse_session_log_path(str(root), "sess-hidden"))
        write_muse_log(root / "tool-outputs" / "sess-tool", "/tmp/ws")  # not in Rust: the named excludes
        self.assertIsNone(muse.muse_session_log_path(str(root), "sess-tool"))


class QwenBridgeTest(TempHome):
    """``bridge/qwen_tests.rs``."""

    def test_encode_workspace_matches_the_live_cli_sanitiser(self) -> None:
        self.assertEqual(qwen_dir_name("/tmp/c14-qwen"), "-tmp-c14-qwen")


class VibeBridgeTest(TempHome):
    """``bridge/vibe_tests.rs``."""

    def test_vibe_logs_root_uses_vibe_home_env(self) -> None:
        cx = offline_capture(Path("/test/home"), env={"VIBE_HOME": "/custom/vibe"})
        self.assertEqual(cx.vibe_sessions(), "/custom/vibe/logs/session")

    def test_vibe_logs_root_falls_back_to_home_vibe(self) -> None:
        self.assertEqual(offline_capture(Path("/test/home")).vibe_sessions(), "/test/home/.vibe/logs/session")

    def test_vibe_session_log_path(self) -> None:
        root = temp_dir(self)
        session = root / "session_20260909_120000_test"
        session.mkdir()
        (session / "messages.jsonl").write_text("", encoding="utf-8")
        # vibe_session_log_path_finds_existing_session
        self.assertEqual(vibe.vibe_session_log_path(str(root), "session_20260909_120000_test"),
                         str(session / "messages.jsonl"))
        # vibe_session_log_path_returns_none_for_missing_session
        self.assertIsNone(vibe.vibe_session_log_path(str(root), "nonexistent"))
        # vibe_session_log_path_returns_none_for_empty_id
        self.assertIsNone(vibe.vibe_session_log_path(str(root), ""))

    def test_vibe_session_id_reads_from_meta_json(self) -> None:
        session = temp_dir(self) / "session_test"
        session.mkdir()
        # vibe_session_id_returns_none_for_missing_meta
        self.assertIsNone(vibe.vibe_session_id(str(session)))
        (session / "meta.json").write_text(json.dumps({
            "environment": {"working_directory": "/test/workspace"},
            "session_id": "123e4567-e89b-42d3-a456-426614174000"}), encoding="utf-8")
        self.assertEqual(vibe.vibe_session_id(str(session)), "123e4567-e89b-42d3-a456-426614174000")


class UnregisteredWorkspaceTest(TempHome):
    """``unregistered_workspace_captures_nothing`` in ``src-tauri/src/harness/{muse,qwen,vibe}.rs``."""

    def test_unregistered_workspace_captures_nothing(self) -> None:
        cx = offline_capture(temp_dir(self))
        cases = [(muse.capture_muse_session, "/tmp/c14-muse-capture"),
                 (qwen.capture_qwen_session, "/tmp/c14-qwen-capture"),
                 (vibe.capture_vibe_session, "/tmp/c14-vibe-capture")]
        with open_hub() as hub:
            for capture, workspace in cases:
                with self.subTest(workspace=workspace):
                    gated = capture(hub, cx, workspace, None, None)
                    self.assertFalse(gated["transcript_found"])
                    self.assertEqual(gated["captured"], [])


class MuseManagedIdTest(TempHome):
    """``managed_hub_id_resolves_to_the_stripped_uuid_log`` (``src-tauri/src/harness/muse.rs``) through the finder."""

    def test_managed_hub_id_resolves_to_the_stripped_uuid_log(self) -> None:
        root = temp_dir(self)
        uuid = "123e4567-e89b-42d3-a456-426614174000"
        write_muse_log(root / "2026" / "09" / "08" / uuid, "/tmp/ws")
        cx = offline_capture(temp_dir(self))
        self.assertEqual(muse.latest_session_log(cx, str(root), f"managed-{uuid}"),
                         os.path.join(root, "2026", "09", "08", uuid, "session.jsonl"))
