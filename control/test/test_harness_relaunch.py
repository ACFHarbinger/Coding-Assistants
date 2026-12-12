"""Interactive relaunch. Cases ported from ``bridge/relaunch/mod.rs`` (resume args, Grok scroll flags,
bounded discovery, Channel ``.mcp.json``, relative/unknown refusals) and
``src-tauri/src/harness/commands/relaunch.rs`` (``validate_instance_key``). The terminal emulator is a
fake on the temp PATH."""

from __future__ import annotations

import json
import os
import signal
import threading
import unittest
from unittest import mock

from src.agents.harness import bridges, processes, relaunch
from src.shared.errors import JobError
from test_harness_processes import HarnessHome


class ArgsTest(unittest.TestCase):
    def test_interactive_resume_args_match_each_harness_documented_flag(self) -> None:  # mod.rs
        cases = {
            ("grok", "abc"): ["--leader", "--resume", "abc"], ("grok", None): ["--leader"],
            ("claude", "abc"): ["--resume", "abc"], ("claude", None): [],
            ("chat", "abc"): ["resume", "abc"], ("gemini", "abc"): ["--conversation", "abc"],
            ("muse", "abc"): ["resume", "abc"], ("muse", None): [],
            ("cursor", "abc"): ["--resume", "abc"], ("cursor", None): [],
            ("vibe", "abc"): ["--resume", "abc"], ("vibe", None): [],
            ("qwen", "abc"): ["--resume", "abc", "--chat-recording"], ("qwen", None): ["--chat-recording"],
            ("kimi", "abc"): ["--session", "abc"], ("kimi", None): [],
            ("hermes", "abc"): ["--resume", "abc"], ("opencode", "abc"): [], ("deepseek", None): [],
        }
        for (harness, session), expected in cases.items():
            self.assertEqual(relaunch.interactive_resume_args(harness, session), expected, (harness, session))

    def test_grok_embedded_scroll_flags_are_documented_and_idempotent(self) -> None:  # mod.rs
        args = relaunch.interactive_resume_args("grok", "abc")
        relaunch.apply_grok_embedded_scroll_flags(args)
        relaunch.apply_grok_embedded_scroll_flags(args)
        self.assertEqual(args, ["--leader", "--resume", "abc", "--no-alt-screen", "--minimal"])

    def test_session_discovery_returns_a_fast_id_without_timing_out(self) -> None:  # mod.rs
        self.assertEqual(relaunch.discover_session_id_bounded("grok", "/nonexistent", 0.5, lambda h, w: "session-fast"),
                         ("session-fast", False))

    def test_session_discovery_that_never_returns_times_out_truthfully(self) -> None:  # mod.rs
        release = threading.Event()
        self.addCleanup(release.set)
        self.assertEqual(relaunch.discover_session_id_bounded("grok", "/nonexistent", 0.15,
                                                              lambda h, w: release.wait(30) and "too-late"),
                         (None, True))

    def test_an_unported_discovery_bridge_is_501_not_a_fresh_session(self) -> None:
        with self.assertRaises(JobError) as caught:
            relaunch.discover_session_id_bounded("chat", "/w", 1.0)
        self.assertEqual((str(caught.exception), caught.exception.status), ("not ported yet: latest_codex_thread_id", 501))
        self.assertEqual(relaunch.discover_session_id_bounded("opencode", "/w", 1.0), (None, False))

    def test_validate_instance_key(self) -> None:  # relaunch.rs: test_validate_instance_key_valid/_invalid
        for good in ("leaf-gemini-m7u8-1", "leaf_1", "a-b_c", "x" * 64):
            self.assertIsNone(relaunch.validate_instance_key(good))
        for bad in ("", "x" * 65, "leaf with spaces", "leaf/1", "leaf:1", "leaf..1", "leaf@1", "é" * 33):
            self.assertIsNotNone(relaunch.validate_instance_key(bad), bad)
        self.assertEqual(relaunch.validate_instance_key("é" * 33), "instance_key must not exceed 64 characters")
        self.assertEqual(relaunch.validate_instance_key("é"), "instance_key must contain only ASCII alphanumeric, "
                         "hyphen, or underscore characters")


class ResolveTest(HarnessHome):
    def test_workspace_has_channel_mcp_detects_the_channel_server_entry(self) -> None:  # mod.rs
        ws = str(self.ws)
        self.assertFalse(relaunch.workspace_has_channel_mcp(ws))
        mcp = self.ws / ".mcp.json"
        mcp.write_text('{"mcpServers":{"coding-assistants-channel":{"command":"x"},"other":{"command":"y"}}}')
        self.assertTrue(relaunch.workspace_has_channel_mcp(ws))
        for text in ('{"mcpServers":{"other":{"command":"y"}}}', "not json", '{"mcpServers":["coding-assistants-channel"]}',
                     "[1]"):
            mcp.write_text(text)
            self.assertFalse(relaunch.workspace_has_channel_mcp(ws), text)

    def test_relaunch_rejects_a_relative_workspace_and_an_unknown_harness(self) -> None:  # mod.rs
        with self.assertRaisesRegex(JobError, "absolute"):
            relaunch.relaunch_harness_in_terminal("claude", "relative/path", None)
        with self.assertRaisesRegex(JobError, "unknown harness"):
            relaunch.relaunch_harness_in_terminal("not-a-harness", "/abs/repo", None)

    def test_a_resumed_claude_reconnects_the_channel(self) -> None:
        (self.ws / ".mcp.json").write_text(json.dumps({"mcpServers": {"coding-assistants-channel": {}}}))
        with mock.patch.object(bridges, "active_claude_session", lambda ws: {"session_id": "c-9", "pid": 5}):
            resolved = relaunch.resolve_interactive_relaunch("claude", str(self.ws), None)
        self.assertEqual(resolved["args"], ["--resume", "c-9", "--dangerously-load-development-channels",
                                            "server:coding-assistants-channel"])
        with mock.patch.object(bridges, "active_claude_session", lambda ws: None):
            self.assertEqual(relaunch.resolve_interactive_relaunch("claude", str(self.ws), None)["args"], [])

    def test_an_existing_pid_is_killed_first(self) -> None:
        sleeper = self.sleeper()
        with mock.patch.object(bridges, "latest_muse_session_id", lambda ws: None):
            resolved = relaunch.resolve_interactive_relaunch("muse", str(self.ws), sleeper.pid)
            self.assertEqual(resolved["killed_pid"], sleeper.pid)
            self.assertEqual(sleeper.wait(5), -signal.SIGTERM)
            self.assertIsNone(relaunch.resolve_interactive_relaunch("muse", str(self.ws), sleeper.pid)["killed_pid"])

    def test_the_terminal_runs_the_cli_behind_the_hold_open_script(self) -> None:
        self.fake("konsole")
        with mock.patch.object(bridges, "latest_codex_thread_id", lambda ws: "th-1"):
            out = relaunch.relaunch_harness_in_terminal("codex", str(self.ws), None)
        self.assertEqual(out, {"harness": "chat", "killed_pid": None, "resumed_session_id": "th-1",
                               "detail": "Relaunched codex in a new terminal, resuming session th-1"})
        call = self.wait_calls(1)[0]
        self.assertEqual(call["argv"][1:], ["-e", "sh", "-c", relaunch.HOLD_OPEN_SCRIPT, "codex", "resume", "th-1"])
        self.assertEqual(call["cwd"], str(self.ws))

    def test_the_terminal_window_is_kept_open_when_control_stops(self) -> None:
        # Cross, 2026-12-11: a relaunch window is the user's; stop_all leaves it, and it has its
        # own session so a Ctrl-C to control's process group does not reach it either.
        self.fake("konsole")
        with mock.patch.dict("os.environ", {"FAKE_SLEEP": "30"}), \
                mock.patch.object(bridges, "latest_codex_thread_id", lambda ws: None):
            relaunch.relaunch_harness_in_terminal("codex", str(self.ws), None)
        self.wait_calls(1)
        child = next(c for c in processes.children() if c.label == "terminal")
        self.assertTrue(child.keep)
        self.assertEqual(os.getsid(child.pid), child.pid)
        for fd in (0, 1, 2):  # no pipe of control's, which closes when control stops
            self.assertEqual(os.readlink(f"/proc/{child.pid}/fd/{fd}"), os.devnull, fd)
        processes.stop_all(1.0)
        self.assertTrue(processes.is_pid_running(child.pid))
        processes.stop_all(1.0, kept=True)
        self.assertIsNotNone(child.wait_exit(5))

    def test_gnome_terminal_takes_a_double_dash_and_a_timeout_is_said(self) -> None:
        self.fake("gnome-terminal")
        release = threading.Event()
        self.addCleanup(release.set)
        with mock.patch.object(relaunch, "DISCOVERY_TIMEOUT", 0.1), \
                mock.patch.object(bridges, "latest_grok_session_id", lambda ws: release.wait(30) and "late"):
            out = relaunch.relaunch_harness_in_terminal("grok", str(self.ws), None)
        self.assertEqual(out["detail"], "Launched a fresh grok session in a new terminal (no prior session found to "
                         "resume) Session discovery timed out, so this is a fresh session, not a resume.")
        self.assertEqual(self.wait_calls(1)[0]["argv"][1:4], ["--", "sh", "-c"])
        self.assertEqual(self.wait_calls(1)[0]["argv"][-2:], ["grok", "--leader"])

    def test_no_terminal_emulator_is_an_error_naming_each_tried(self) -> None:
        with self.assertRaises(JobError) as caught:
            relaunch.relaunch_harness_in_terminal("opencode", str(self.ws), None)
        error = "No such file or directory (os error 2)"
        self.assertEqual(str(caught.exception), "could not find a terminal emulator to launch (tried x-terminal-emulator, "
                         f"konsole, gnome-terminal, xterm): x-terminal-emulator: {error}; konsole: {error}; "
                         f"gnome-terminal: {error}; xterm: {error}")


class EmbeddedTest(HarnessHome):
    def test_an_instance_key_starts_fresh_without_kill_or_discovery(self) -> None:
        sleeper = self.sleeper()
        out = relaunch.relaunch_harness_embedded("grok", "/abs/repo", sleeper.pid, "leaf-1", None)
        self.assertEqual(out, {"harness": "grok", "killedPid": None, "resumedSessionId": None,
                               "sessionId": "harness-terminal:grok:/abs/repo:leaf-1",
                               "detail": "Started a fresh grok instance session in-app", "program": "grok",
                               "args": ["--leader", "--no-alt-screen", "--minimal"], "cwd": "/abs/repo",
                               "rows": 24, "cols": 80})
        self.assertIsNone(sleeper.poll())
        self.assertEqual(self.calls(), [], "the embedded path starts nothing")

    def test_without_a_key_it_resolves_and_honours_cwd(self) -> None:
        with mock.patch.object(bridges, "latest_kimi_session_id", lambda ws: "k-2"):
            out = relaunch.relaunch_harness_embedded("kimi", "/abs/repo", None, None, "/abs/repo/sub")
        self.assertEqual((out["sessionId"], out["resumedSessionId"], out["args"], out["cwd"]),
                         ("harness-terminal:kimi:/abs/repo", "k-2", ["--session", "k-2"], "/abs/repo/sub"))
        self.assertEqual(out["detail"], "Resumed kimi in-app, session k-2")
        with self.assertRaises(JobError) as caught:
            relaunch.relaunch_harness_embedded("deepseek", "/abs/repo", None, None, None)
        self.assertEqual(str(caught.exception), "deepseek is a web-app harness, not a PTY")

    def test_refusals(self) -> None:
        for args, text in ((("grok", "/abs", None, None, "rel"), "cwd must be an absolute path"),
                           (("grok", "/abs", None, "a b", None), "invalid instance_key: instance_key must contain only"),
                           (("grok", "rel", None, "k", None), "workspace must be an absolute path"),
                           (("nope", "/abs", None, "k", None), "invalid argument: unknown harness: nope"),
                           (("grok", "rel", None, None, None), "workspace must be an absolute path")):
            with self.subTest(args=args), self.assertRaises(Exception) as caught:
                relaunch.relaunch_harness_embedded(*args)
            self.assertTrue(str(caught.exception).startswith(text), str(caught.exception))


if __name__ == "__main__":
    unittest.main()
