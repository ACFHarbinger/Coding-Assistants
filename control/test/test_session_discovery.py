"""The bridges' newest-session finders (``harness/session_discovery.py``), against temp trees.

Each test names the Rust test it ports (``crates/hub/src/bridge/*``, read at ``fd1d01ee``). Times
are set with ``os.utime`` instead of sleeping. The Kimi and Hermes CLIs are fake executables on a
temp ``PATH``; ``HOME`` and the harness homes point at temp dirs.
"""

from __future__ import annotations

import json
import os
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from src.agents.harness import session_discovery as sd


def touch(path: Path, age: int = 0, text: str = "") -> Path:
    """Write ``text`` and set the mtime to ``age`` seconds ago."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    stamp = time.time() - age
    os.utime(path, (stamp, stamp))
    return path


class Tmp(unittest.TestCase):
    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-discovery-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(os.path.realpath(tmp.name))
        # No test reads the real home: every finder takes explicit roots or finds them under HOME.
        patcher = mock.patch.dict(os.environ, {"HOME": str(self.root / "home"), "CA_HOME": str(self.root / "ca")})
        patcher.start()
        self.addCleanup(patcher.stop)


class EnvTest(Tmp):
    """``vibe_logs_root_uses_vibe_home_env`` and ``vibe_logs_root_falls_back_to_home_vibe`` (vibe_tests.rs)."""

    def test_vibe_logs_root_uses_vibe_home(self) -> None:
        with mock.patch.dict(os.environ, {"VIBE_HOME": "/custom/vibe"}):
            self.assertEqual(sd.vibe_logs_root(), "/custom/vibe/logs/session")

    def test_vibe_logs_root_trims_and_ignores_a_blank_vibe_home(self) -> None:
        with mock.patch.dict(os.environ, {"VIBE_HOME": "  /custom/vibe \n"}):
            self.assertEqual(sd.vibe_logs_root(), "/custom/vibe/logs/session")
        with mock.patch.dict(os.environ, {"VIBE_HOME": "   ", "HOME": "/test/home"}):
            self.assertEqual(sd.vibe_logs_root(), "/test/home/.vibe/logs/session")

    def test_vibe_logs_root_falls_back_to_home(self) -> None:
        with mock.patch.dict(os.environ, {"HOME": "/test/home"}):
            os.environ.pop("VIBE_HOME", None)
            self.assertEqual(sd.vibe_logs_root(), "/test/home/.vibe/logs/session")

    def test_muse_root_ignores_a_relative_xdg_data_home(self) -> None:  # muse_sessions_root
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": "relative", "HOME": "/h"}):
            self.assertEqual(sd.muse_sessions_root(), "/h/.local/share/muse/sessions")
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": "/x", "HOME": "/h"}):
            self.assertEqual(sd.muse_sessions_root(), "/x/muse/sessions")


class VibeTest(Tmp):
    def session(self, name: str, workspace: str, session_id: str, age: int = 0) -> Path:
        directory = self.root / name
        touch(directory / "messages.jsonl", age)
        touch(directory / "meta.json", age,
              json.dumps({"environment": {"working_directory": workspace}, "session_id": session_id}))
        return directory

    def test_returns_the_meta_json_session_id_not_the_dir_name(self) -> None:
        # latest_vibe_session_id_from_returns_meta_json_session_id_not_dir_name
        self.session("session_20260909_120000_abc", "/workspace/match", "123e4567-e89b-42d3-a456-426614174000")
        found = sd.latest_vibe_session_id_from(str(self.root), "/workspace/match", 10)
        self.assertEqual(found, "123e4567-e89b-42d3-a456-426614174000")

    def test_none_for_no_matching_workspace(self) -> None:
        # latest_vibe_session_id_from_returns_none_for_no_matching_workspace
        self.session("session_20260909_120000_test", "/workspace/one", "123e4567-e89b-42d3-a456-426614174000")
        self.assertIsNone(sd.latest_vibe_session_id_from(str(self.root), "/workspace/different", 10))

    def test_picks_the_newest_matching(self) -> None:
        # latest_vibe_session_id_from_picks_newest_matching
        self.session("session_20260909_100000_old", "/workspace/match", "11111111-1111-1111-1111-111111111111", 100)
        self.session("session_20260909_130000_new", "/workspace/match", "22222222-2222-2222-2222-222222222222", 10)
        self.assertEqual(sd.latest_vibe_session_id_from(str(self.root), "/workspace/match", 10),
                         "22222222-2222-2222-2222-222222222222")

    def test_missing_or_blank_meta_gives_nothing(self) -> None:
        # vibe_session_workspace_returns_none_for_missing_meta, vibe_session_id_returns_none_for_missing_meta
        empty = self.root / "session_test"
        empty.mkdir()
        self.assertIsNone(sd.vibe_session_workspace(str(empty)))
        self.assertIsNone(sd.vibe_session_id(str(empty)))
        touch(empty / "meta.json", 0, json.dumps({"session_id": "  ", "environment": {"working_directory": ""}}))
        self.assertIsNone(sd.vibe_session_id(str(empty)))
        self.assertIsNone(sd.vibe_session_workspace(str(empty)))

    def test_hidden_trees_are_skipped_and_nested_sessions_found(self) -> None:
        nested = self.root / "2026" / "09"
        directory = nested / "session_a"
        touch(directory / "messages.jsonl")
        touch(directory / "meta.json", 0, json.dumps({"environment": {"working_directory": "/w"}, "session_id": "id-a"}))
        hidden = self.root / ".cache" / "session_b"
        touch(hidden / "messages.jsonl")
        touch(hidden / "meta.json", 0, json.dumps({"environment": {"working_directory": "/w"}, "session_id": "id-b"}))
        self.assertEqual(sd.latest_vibe_session_id_from(str(self.root), "/w", 10), "id-a")

    def test_a_workspace_matches_by_canonical_path(self) -> None:
        real = self.root / "real"
        real.mkdir()
        link = self.root / "link"
        link.symlink_to(real)
        self.assertTrue(sd.workspace_matches(str(link), str(real)))
        self.assertTrue(sd.workspace_matches(str(real), str(link)))
        self.assertFalse(sd.workspace_matches(str(real), str(self.root / "other")))


class CursorQwenTest(Tmp):
    def test_cursor_finds_the_newest_transcript_dir(self) -> None:
        # latest_cursor_session_id_finds_the_newest_transcript_dir
        for session, age in (("older-chat", 20), ("newer-chat", 5)):
            touch(self.root / session / f"{session}.jsonl", age, "a")
        (self.root / "no-transcript").mkdir()
        self.assertEqual(sd.latest_cursor_session_id_from(str(self.root)), "newer-chat")

    def test_cursor_dir_is_the_slug_of_the_workspace(self) -> None:
        with mock.patch.dict(os.environ, {"HOME": str(self.root)}):
            touch(self.root / ".cursor/projects/work-my-proj/agent-transcripts/c1/c1.jsonl")
            self.assertEqual(sd.latest_cursor_session_id("/work/my-proj"), "c1")
            self.assertIsNone(sd.latest_cursor_session_id("/work/other"))

    def test_qwen_picks_the_newest_jsonl_in_the_workspace_chats_dir(self) -> None:
        # latest_session_id_picks_the_newest_jsonl_in_the_workspace_chats_dir
        chats = self.root / "-tmp-c14-qwen-deliver" / "chats"
        touch(chats / "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa.jsonl", 20, "{}\n")
        touch(chats / "123e4567-e89b-42d3-a456-426614174000.jsonl", 5, "{}\n")
        touch(chats / "notes.txt", 0)
        self.assertEqual(sd.latest_qwen_session_id_from(str(self.root), "/tmp/c14-qwen-deliver"),
                         "123e4567-e89b-42d3-a456-426614174000")
        self.assertIsNone(sd.latest_qwen_session_id_from(str(self.root), "/tmp/elsewhere"))


def codex_log(path: Path, cwd: str, session_id: str, age: int) -> None:
    line = json.dumps({"type": "session_meta", "payload": {"cwd": cwd, "session_id": session_id}})
    touch(path, age, line + "\n")


class CodexTest(Tmp):
    def test_newest_thread_of_the_workspace_wins(self) -> None:
        workspace = self.root / "ws"
        workspace.mkdir()
        sessions = self.root / "sessions"
        codex_log(sessions / "2026/09/01/a.jsonl", str(workspace), "old", 100)
        codex_log(sessions / "2026/09/02/b.jsonl", str(workspace), "new", 10)
        codex_log(sessions / "2026/09/03/c.jsonl", "/elsewhere", "other", 1)
        self.assertEqual(sd.latest_codex_thread_id_from(str(sessions), str(workspace)), "new")
        self.assertIsNone(sd.latest_codex_thread_id_from(str(sessions), "/nobody"))

    def test_a_symlinked_workspace_is_the_same_workspace(self) -> None:
        real = self.root / "real"
        real.mkdir()
        link = self.root / "link"
        link.symlink_to(real)
        sessions = self.root / "sessions"
        codex_log(sessions / "2026/09/01/a.jsonl", str(real), "thread", 5)
        self.assertEqual(sd.latest_codex_thread_id_from(str(sessions), str(link)), "thread")

    def test_of_equal_times_the_first_wins(self) -> None:
        sessions = self.root / "sessions"
        first = sessions / "2026/09/01/a.jsonl"
        codex_log(first, "/w", "first", 5)
        stamp = os.stat(first).st_mtime
        second = sessions / "2026/09/01/b.jsonl"
        codex_log(second, "/w", "second", 5)
        os.utime(second, (stamp, stamp))
        found = sd.latest_codex_thread_id_from(str(sessions), "/w")
        order = [os.path.basename(p) for p in sd.capture_codex.transcript_paths(str(sessions))]
        self.assertEqual(found, "first" if order[0] == "a.jsonl" else "second")


def muse_log(directory: Path, workspace_root: str, age: int) -> None:
    lines = [
        {"payload_type": "runtime.session.metadata", "payload": {"kind": "metadata",
                                                                   "record": {"workspace_root": workspace_root}}},
        {"payload_type": "runtime.session", "payload": {"kind": "run", "event": {"kind": "assistant_message_committed",
                                                                                 "text": "hi"}}},
    ]
    touch(directory / "session.jsonl", age, "\n".join(json.dumps(line) for line in lines) + "\n")


class MuseTest(Tmp):
    def test_attributes_a_log_to_its_workspace_and_picks_newest(self) -> None:
        # attributes_a_log_to_its_workspace_and_picks_newest
        muse_log(self.root / "2026/09/07/sess-old", "/tmp/other-ws", 200)
        muse_log(self.root / "2026/09/08/sess-new", "/tmp/ws", 100)
        muse_log(self.root / "2026/09/06/sess-older", "/tmp/ws", 300)
        self.assertEqual(sd.latest_muse_session_id_from(str(self.root), "/tmp/ws", 200), "sess-new")
        self.assertIsNone(sd.latest_muse_session_id_from(str(self.root), "/tmp/unknown", 200))

    def test_skips_hidden_and_tool_output_trees(self) -> None:
        # skips_hidden_and_tool_output_trees
        muse_log(self.root / ".msp-view-v1" / "sess-hidden", "/tmp/ws", 5)
        muse_log(self.root / "2026" / "tool-outputs" / "sess-tool", "/tmp/ws", 5)
        muse_log(self.root / "2026" / "sess-ok", "/tmp/ws", 50)
        self.assertEqual(sd.latest_muse_session_id_from(str(self.root), "/tmp/ws", 200), "sess-ok")

    def test_the_candidate_cap_bounds_the_attribution(self) -> None:
        muse_log(self.root / "a" / "wanted", "/tmp/ws", 100)
        muse_log(self.root / "b" / "newer-other", "/tmp/else", 10)
        self.assertIsNone(sd.latest_muse_session_id_from(str(self.root), "/tmp/ws", 1))
        self.assertEqual(sd.latest_muse_session_id_from(str(self.root), "/tmp/ws", 2), "wanted")

    def test_only_the_log_head_and_identity_records_attribute(self) -> None:
        log = self.root / "2026" / "s" / "session.jsonl"
        touch(log, 0, json.dumps({"payload_type": "other", "payload": {"record": {"workspace_root": "/no"}}}) + "\n")
        self.assertIsNone(sd.muse_session_workspace(str(log)))
        self.assertIsNone(sd.muse_session_workspace(str(self.root / "missing.jsonl")))


class KimiTest(Tmp):
    def state(self, name: str, **fields: object) -> None:
        touch(self.root / "sessions" / "wd_x" / name / "state.json", 0, json.dumps(fields))

    def test_state_json_on_disk(self) -> None:
        # latest_kimi_session_id_from_disk_reads_state_json
        self.state("session_1111-2222", id="session_1111-2222", cwd="/path/to/my-project",
                   updatedAt=1789126200000, archived=False)
        root = str(self.root / "sessions")
        self.assertEqual(sd.latest_kimi_session_id_from(root, "/path/to/my-project", 10), "session_1111-2222")
        self.assertIsNone(sd.latest_kimi_session_id_from(root, "/other/project", 10))
        self.assertIsNone(sd.latest_kimi_session_id_from(str(self.root / "none"), "/path/to/my-project", 10))

    def test_newest_unarchived_wins(self) -> None:
        self.state("a", id="a", cwd="/w", updatedAt=5)
        self.state("b", id="b", cwd="/w", updatedAt=9, archived=True)
        self.state("c", id="c", cwd="/w", updatedAt=7)
        self.state("d", id="d", cwd="/w")
        self.state("e", cwd="/w", updatedAt=99)  # no id: unreadable
        self.assertEqual(sd.latest_kimi_session_id_from(str(self.root / "sessions"), "/w", 10), "c")

    def fake_kimi(self, stdout: str, code: int = 0) -> dict:
        home = self.root / "kimi-home"
        binary = home / "bin" / "kimi"
        binary.parent.mkdir(parents=True, exist_ok=True)
        binary.write_text(f"#!/bin/sh\necho \"$@\" > '{self.root}/args.txt'\ncat <<'EOF'\n{stdout}\nEOF\nexit {code}\n")
        binary.chmod(binary.stat().st_mode | stat.S_IXUSR)
        return {"KIMI_CODE_HOME": str(home), "HOME": str(self.root / "no-home")}

    def test_the_cli_answers_first(self) -> None:
        listing = json.dumps([{"id": "archived", "workDir": "/w", "archived": True},
                              {"id": "elsewhere", "workDir": "/other"},
                              {"id": "live", "workDir": "/w", "updatedAt": 3}])
        with mock.patch.dict(os.environ, self.fake_kimi(listing)):
            self.assertEqual(sd.latest_kimi_session_id("/w"), "live")
        self.assertEqual((self.root / "args.txt").read_text().split(), ["session", "list", "--json", "--cwd", "/w"])

    def test_a_session_without_a_work_dir_matches_any_workspace(self) -> None:
        with mock.patch.dict(os.environ, self.fake_kimi(json.dumps([{"id": "anywhere"}]))):
            self.assertEqual(sd.latest_kimi_session_id("/w"), "anywhere")

    def test_a_cli_failure_or_bad_output_falls_back_to_the_disk(self) -> None:
        touch(self.root / "kimi-home" / "sessions" / "wd" / "s1" / "state.json", 0,
              json.dumps({"id": "from-disk", "cwd": "/w", "updatedAt": 1}))
        for stdout, code in (("[]", 1), ("not json", 0), ('[{"id": 5}]', 0)):
            with self.subTest(stdout=stdout, code=code), mock.patch.dict(os.environ, self.fake_kimi(stdout, code)):
                self.assertEqual(sd.latest_kimi_session_id("/w"), "from-disk")

    def test_serde_shapes(self) -> None:
        self.assertIsNone(sd._kimi_summaries(b'{"id": "x"}'))  # noqa: SLF001
        self.assertIsNone(sd._kimi_summaries(b'[{"id": "x", "archived": null}]'))  # noqa: SLF001
        self.assertIsNone(sd._kimi_summaries(b'[{"id": "x", "updatedAt": -1}]'))  # noqa: SLF001
        self.assertEqual([s["id"] for s in sd._kimi_summaries(b'[{"id": "x", "workDir": null, "extra": 1}]')], ["x"])  # noqa: SLF001


EXPORT_LINE = ('{"id":"20260912_232548_916eae","cwd":"/tmp/hermes-spike","started_at":"20260912_232548_916eae",'
               '"last_activity_at":"1789251950.7676367","messages":[]}')


class HermesTest(Tmp):
    def test_latest_session_prefers_workspace_match_then_recency(self) -> None:
        # latest_session_prefers_workspace_match_then_recency
        other = ('{"id":"20260911_000000_aaaaaa","cwd":"/other","started_at":"20260911_000000_aaaaaa",'
                 '"last_activity_at":"1789165000.0","messages":[]}')
        payload = f"{other}\n{EXPORT_LINE}\nnot json\n"
        self.assertEqual(sd.latest_session_from_export(payload, "/tmp/hermes-spike"), "20260912_232548_916eae")
        self.assertEqual(sd.latest_session_from_export(payload, "/nowhere"), "20260912_232548_916eae")
        self.assertIsNone(sd.latest_session_from_export("not json\n", None))
        self.assertIsNone(sd.latest_session_from_export("", None))

    def test_a_workspace_match_beats_a_newer_session_elsewhere(self) -> None:
        newer = ('{"id":"newer","cwd":"/other","last_activity_at":"1789999999.0"}')
        mine = '{"id":"mine","cwd":"/w","last_activity_at":"1789000000.0"}'
        self.assertEqual(sd.latest_session_from_export(f"{newer}\n{mine}\n", "/w"), "mine")
        self.assertEqual(sd.latest_session_from_export(f"{newer}\n{mine}\n", None), "newer")

    def test_timestamps_parse_both_live_shapes(self) -> None:
        # hermes_timestamps_parse_both_live_shapes
        self.assertEqual(sd.parse_hermes_time("1789251950.7676367"), 1789251950)
        early, late = sd.parse_hermes_time("20260911_000000_aaaaaa"), sd.parse_hermes_time("20260912_232548_916eae")
        self.assertLess(early, late)
        self.assertIsNone(sd.parse_hermes_time(""))
        self.assertIsNone(sd.parse_hermes_time("yesterday"))

    def fake_hermes(self, body: str) -> dict:
        binary = self.root / "bin" / "hermes"
        binary.parent.mkdir(parents=True)
        binary.write_text("#!/bin/sh\n" + body)
        binary.chmod(binary.stat().st_mode | stat.S_IXUSR)
        return {"PATH": f"{binary.parent}{os.pathsep}{os.environ['PATH']}"}

    def test_the_export_command_is_run_and_its_file_read(self) -> None:
        script = (f"echo \"$@\" > '{self.root}/args.txt'\n"
                  "for last; do :; done\n"
                  f"printf '%s\\n' '{EXPORT_LINE}' > \"$last\"\necho 'exported 1 session'\n")
        with mock.patch.dict(os.environ, self.fake_hermes(script)):
            self.assertEqual(sd.latest_hermes_session_id("/tmp/hermes-spike"), "20260912_232548_916eae")
        args = (self.root / "args.txt").read_text().split()
        self.assertEqual(args[:5], ["sessions", "export", "--format", "jsonl", "--cwd"])
        self.assertEqual(args[5], "/tmp/hermes-spike")
        self.assertFalse(os.path.exists(args[6]))  # the temp file is removed

    def test_a_failing_export_is_no_session(self) -> None:
        with mock.patch.dict(os.environ, self.fake_hermes("exit 3\n")):
            self.assertIsNone(sd.latest_hermes_session_id("/w"))
        with mock.patch.dict(os.environ, {"PATH": str(self.root / "empty")}):
            self.assertIsNone(sd.latest_hermes_session_id("/w"))


class KillTest(unittest.TestCase):
    def test_a_running_process_is_terminated(self) -> None:
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        self.addCleanup(child.kill)
        self.addCleanup(child.wait)
        reaper = __import__("threading").Thread(target=child.wait, daemon=True)
        reaper.start()
        self.assertTrue(sd.is_pid_running(child.pid))
        self.assertTrue(sd.kill_managed_agy_process(child.pid))
        reaper.join(5)
        self.assertEqual(child.returncode, -signal.SIGTERM)
        self.assertFalse(sd.kill_managed_agy_process(child.pid))

    def test_a_process_that_ignores_sigterm_is_killed(self) -> None:
        code = "import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nprint('up', flush=True)\ntime.sleep(30)"
        child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE)
        self.addCleanup(child.kill)
        self.addCleanup(child.wait)
        self.addCleanup(child.stdout.close)
        child.stdout.readline()
        reaper = __import__("threading").Thread(target=child.wait, daemon=True)
        reaper.start()
        self.assertTrue(sd.kill_managed_agy_process(child.pid))
        reaper.join(5)
        self.assertEqual(child.returncode, -signal.SIGKILL)

    def test_pid_zero_and_a_missing_pid_are_not_running(self) -> None:
        self.assertFalse(sd.is_pid_running(0))
        self.assertFalse(sd.kill_managed_agy_process(0))
        self.assertFalse(sd.is_pid_running(2**22 + 12345))


if __name__ == "__main__":
    unittest.main()
