"""Per-harness argv builders. Cases ported from ``crates/hub/src/harness/spawn_tests.rs``, the inline
tests of ``cursor_spawn.rs``, ``hermes_spawn.rs``, ``kimi_spawn.rs``, ``qwen_spawn.rs`` and
``vibe_spawn.rs``, and ``src-tauri/src/harness/acceptance.rs``
(``all_four_spawn_arg_builders_never_split_or_interpret_shell_metacharacters``)."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents.harness import ids
from src.agents.harness.cursor_spawn import cursor_managed_spawn_args, cursor_spawn_args
from src.agents.harness.hermes_spawn import (
    hermes_managed_spawn_args,
    hermes_spawn_args,
    hermes_usage_file,
    usage_file_name,
)
from src.agents.harness.kimi_spawn import kimi_managed_spawn_args, kimi_spawn_args
from src.agents.harness.qwen_spawn import (
    qwen_disk_session_id,
    qwen_managed_spawn_args,
    qwen_resume_spawn_args,
    qwen_spawn_args,
)
from src.agents.harness.spawn import (
    DEFAULT_DEEPSEEK_MODEL,
    claude_spawn_args,
    codex_spawn_args,
    gemini_managed_spawn_args,
    gemini_spawn_args,
    grok_spawn_args,
    muse_disk_session_id,
    muse_managed_spawn_args,
    muse_spawn_args,
    opencode_spawn_args,
)
from src.agents.harness.vibe_spawn import vibe_disk_session_id, vibe_managed_spawn_args, vibe_spawn_args
from src.agents.settings import harness_ids
from src.agents.store import StoreError
from support import TempHome

WS = "/tmp/coding-assistants-c12"
UUID = "123e4567-e89b-42d3-a456-426614174000"


class CoreArgvTest(unittest.TestCase):
    def test_grok_argv_is_explicit_and_rejects_relative_workspace(self) -> None:  # grok_argv_is_explicit_...
        self.assertEqual(grok_spawn_args(WS, "review the hub", None, None), ["--cwd", WS, "review the hub"])
        self.assertEqual(grok_spawn_args(WS, "review", "grok-4.6", "high"),
                         ["--cwd", WS, "--model", "grok-4.6", "--reasoning-effort", "high", "review"])
        with self.assertRaises(StoreError) as caught:
            grok_spawn_args("relative", "x", None, None)
        self.assertEqual(str(caught.exception), "invalid argument: Grok spawn workspace must be an absolute path")
        with self.assertRaisesRegex(StoreError, "^invalid argument: Grok spawn requires a prompt$"):
            grok_spawn_args(WS, "   ", None, None)

    def test_codex_argv_is_explicit_and_rejects_relative_workspace(self) -> None:  # codex_argv_is_explicit_...
        self.assertEqual(codex_spawn_args(WS, "run task", None, None), ["exec", "--cd", WS, "run task"])
        self.assertEqual(codex_spawn_args(WS, "run", "o3", "high"),
                         ["exec", "--cd", WS, "--model", "o3", "-c", 'model_reasoning_effort="high"', "run"])
        escaped = codex_spawn_args(WS, "run", None, 'high"; model="other')
        self.assertEqual(escaped[4], 'model_reasoning_effort="high\\"; model=\\"other"')
        with self.assertRaisesRegex(StoreError, "Codex model_reasoning_effort must not contain control characters"):
            codex_spawn_args(WS, "run", None, "high\nother")
        with self.assertRaises(StoreError):
            codex_spawn_args(WS, "run", None, "hi\x85gh")  # U+0085 is a control character too
        for bad in (("relative", "x"), (WS, "   ")):
            with self.assertRaises(StoreError):
                codex_spawn_args(*bad, None, None)

    def test_claude_argv_is_explicit_and_rejects_relative_workspace(self) -> None:  # claude_argv_is_explicit_...
        self.assertEqual(claude_spawn_args(WS, "fix bug", None, None), ["-p", "fix bug"])
        self.assertEqual(claude_spawn_args(WS, "fix bug", "sonnet", "high"),
                         ["--model", "sonnet", "--effort", "high", "-p", "fix bug"])
        self.assertEqual(claude_spawn_args(WS, "fix bug", "  ", " \t"), ["-p", "fix bug"])
        for bad in (("relative", "x"), (WS, "   ")):
            with self.assertRaises(StoreError):
                claude_spawn_args(*bad, None, None)

    def test_gemini_argv_is_explicit_and_rejects_relative_workspace(self) -> None:  # gemini_argv_is_explicit_...
        self.assertEqual(gemini_spawn_args(WS, "build feature", None, None),
                         ["--output-format", "stream-json", "--print", "build feature"])
        self.assertEqual(gemini_spawn_args(WS, "build feature", "gemini-3.7-flash-high", "high"),
                         ["--output-format", "stream-json", "--model", "gemini-3.7-flash-high", "--effort", "high",
                          "--print", "build feature"])
        for bad in (("relative", "x"), (WS, "   ")):
            with self.assertRaises(StoreError):
                gemini_spawn_args(*bad, None, None)

    def test_gemini_managed_argv_places_conversation_before_print(self) -> None:  # gemini_managed_argv_places_...
        self.assertEqual(gemini_managed_spawn_args(WS, "continue", "conv-123", None, None),
                         ["--output-format", "stream-json", "--conversation", "conv-123", "--print", "continue"])

    def test_harness_ids_cover_the_v1_identities(self) -> None:  # harness_ids_cover_the_four_v1_identities
        for raw, canonical in (("grok", "grok"), ("codex", "chat"), ("claude", "claude"), ("agy", "gemini"),
                               ("opencode", "opencode"), ("deepseek", "deepseek"), ("mistral", "vibe"),
                               ("qwen", "qwen"), ("qwen-code", "qwen"), ("muse-code", "muse"),
                               ("cursor-agent", "cursor")):
            self.assertEqual(ids.parse(raw), canonical)
        self.assertEqual((ids.executable("qwen"), ids.executable("muse"), ids.executable("cursor"),
                          ids.executable("gemini"), ids.executable("deepseek")),
                         ("qwen", "muse", "agent", "agy", "opencode"))
        with self.assertRaises(StoreError) as caught:
            ids.parse("ollama")
        self.assertEqual(str(caught.exception), "invalid argument: unknown harness: ollama (expected grok, chat, "
                         "claude, gemini, opencode, deepseek, vibe, muse, cursor, qwen, kimi, or hermes)")

    def test_muse_argv_is_explicit_and_rejects_relative_workspace(self) -> None:  # muse_argv_is_explicit_...
        self.assertEqual(muse_spawn_args(WS, "do the thing", None, None),
                         ["exec", "--workspace", WS, "do the thing"])
        self.assertEqual(muse_spawn_args(WS, "do the thing", "test-model", "low"),
                         ["exec", "--model", "test-model", "--reasoning-effort", "low", "--workspace", WS,
                          "do the thing"])
        for bad in (("relative", "x"), (WS, "   ")):
            with self.assertRaises(StoreError):
                muse_spawn_args(*bad, None, None)

    def test_muse_managed_argv_pins_a_uuid_session_id(self) -> None:  # muse_managed_argv_pins_a_uuid_session_id
        for given in (UUID, f"managed-{UUID}"):
            args = muse_managed_spawn_args(WS, "continue", given, None, None)
            self.assertEqual(args[args.index("--session-id") + 1], UUID)
        with self.assertRaises(StoreError) as caught:
            muse_managed_spawn_args(WS, "continue", " chat-1 ", None, None)
        self.assertEqual(str(caught.exception), 'invalid argument: Muse session id "chat-1" is not a UUID and cannot '
                         "be passed to `muse exec --session-id`")
        self.assertNotIn("--session-id", muse_managed_spawn_args(WS, "continue", "  ", None, None))

    def test_muse_disk_session_id_maps_hub_ids_to_cli_uuids(self) -> None:  # muse_disk_session_id_maps_...
        self.assertEqual(muse_disk_session_id(UUID), UUID)
        self.assertEqual(muse_disk_session_id(f"managed-{UUID}"), UUID)
        for other in ("chat-1", "managed-not-a-uuid", "  "):
            self.assertIsNone(muse_disk_session_id(other))

    def test_rust_uuid_forms(self) -> None:
        for good in (UUID, UUID.upper(), UUID.replace("-", ""), "{" + UUID + "}", "urn:uuid:" + UUID):
            self.assertTrue(ids.is_uuid(good), good)
        for bad in ("URN:UUID:" + UUID, UUID[:-1], UUID + "0", "123e4567e89b-42d3-a456-426614174000-",
                    "{" + UUID.replace("-", "") + "}", "g" * 32, " " + UUID):
            self.assertFalse(ids.is_uuid(bad), bad)

    def test_opencode_and_vibe_argv_are_explicit(self) -> None:  # opencode_and_vibe_argv_are_explicit
        self.assertEqual(opencode_spawn_args(WS, "review", None, None),
                         ["run", "review", "--model", "opencode-go/glm-5.3", "--dir", WS])
        self.assertEqual(opencode_spawn_args(WS, "review", DEFAULT_DEEPSEEK_MODEL, "high"),
                         ["run", "review", "--model", "deepseek/deepseek-v4-flash", "--variant", "high", "--dir", WS])
        self.assertEqual(vibe_spawn_args(WS, "review", None, None),
                         ["-p", "review", "--workdir", WS, "--trust", "--output", "streaming", "--auto-approve"])
        resumed = vibe_managed_spawn_args(WS, "review", "6d2776e5-fd91-a416-68df-ea585bacb872", None, None)
        self.assertEqual(resumed[:3], ["--resume", "6d2776e5-fd91-a416-68df-ea585bacb872", "-p"])
        with self.assertRaises(StoreError):
            opencode_spawn_args("relative", "x", None, None)
        with self.assertRaises(StoreError):
            vibe_spawn_args("relative", "x", None, None)


class OtherHarnessArgvTest(unittest.TestCase):
    def test_cursor_argv_is_explicit_and_rejects_relative_workspace(self) -> None:  # cursor_spawn.rs
        ws = "/tmp/coding-assistants-c14-cursor"
        self.assertEqual(cursor_spawn_args(ws, "review the hub", None, None),
                         ["-p", "review the hub", "--output-format", "stream-json"])
        self.assertEqual(cursor_spawn_args(ws, "review", "composer-2.5", None)[:4],
                         ["--model", "composer-2.5", "-p", "review"])
        for bad in (("relative", "x"), (ws, "   ")):
            with self.assertRaises(StoreError):
                cursor_spawn_args(*bad, None, None)

    def test_cursor_managed_argv_uses_resume_for_real_session_ids_only(self) -> None:  # cursor_spawn.rs
        ws = "/tmp/coding-assistants-c14-cursor"
        for placeholder in ("managed-abc", "pending", "  "):
            self.assertNotIn("--resume", cursor_managed_spawn_args(ws, "continue", placeholder, None, None))
        self.assertEqual(cursor_managed_spawn_args(ws, "continue", "ec48d856-c722-44b3-aa9a-99481f5334a4", None,
                                                   None)[:4],
                         ["--resume", "ec48d856-c722-44b3-aa9a-99481f5334a4", "-p", "continue"])
        self.assertFalse({"--trust", "--yolo"} & set(cursor_spawn_args(ws, "do the thing", None, None)))

    def test_muse_and_cursor_spawn_argv_are_real(self) -> None:  # spawn_tests.rs
        self.assertEqual((ids.parse("muse"), ids.parse("muse-code")), ("muse", "muse"))
        self.assertEqual((ids.parse("cursor"), ids.parse("cursor-agent")), ("cursor", "cursor"))
        self.assertEqual(ids.executable("muse"), "muse")
        self.assertEqual(ids.executable("cursor"), "agent")
        args = cursor_spawn_args("/tmp/coding-assistants-c14", "do the thing", None, None)
        self.assertEqual(args[:2], ["-p", "do the thing"])

    def test_gemini_uses_the_installed_antigravity_executable(self) -> None:  # spawn_tests.rs
        self.assertEqual(ids.executable("gemini"), "agy")

    def test_cursor_spawn_never_passes_trust_or_yolo(self) -> None:  # cursor_spawn.rs
        args = cursor_spawn_args("/tmp/coding-assistants-c14-cursor", "do the thing", None, None)
        self.assertFalse({"--trust", "--yolo"} & set(args))

    def test_kimi_spawn_never_passes_auto_or_yolo(self) -> None:  # kimi_spawn.rs
        args = kimi_spawn_args("/tmp/coding-assistants-c14-kimi", "do not automate unsafely", None, None)
        self.assertFalse({"--auto", "--yolo", "-y"} & set(args))

    def test_kimi_argv(self) -> None:  # kimi_spawn.rs: kimi_argv_is_explicit_..., kimi_managed_argv_..._session_flag
        ws = "/tmp/coding-assistants-c14-kimi"
        self.assertEqual(kimi_spawn_args(ws, "test task", None, None),
                         ["-p", "test task", "--output-format", "stream-json"])
        for bad in (("relative/path", "test"), (ws, "   ")):
            with self.assertRaises(StoreError):
                kimi_spawn_args(*bad, None, None)
        for fresh in (None, "pending"):
            self.assertNotIn("--session", kimi_managed_spawn_args(ws, "hello", fresh, None, None))
        self.assertEqual(kimi_managed_spawn_args(ws, "resume work", "managed-session_c3856fb0", None, None),
                         ["--session", "session_c3856fb0", "-p", "resume work", "--output-format", "stream-json"])
        self.assertEqual(kimi_managed_spawn_args(ws, "task with model", None, "kimi-code/k3", None)[:4],
                         ["-m", "kimi-code/k3", "-p", "task with model"])
        self.assertFalse({"--auto", "--yolo", "-y"} & set(kimi_spawn_args(ws, "do not automate", None, None)))

    def test_resolve_kimi_path_honors_kimi_code_home(self) -> None:  # kimi_spawn.rs
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "bin" / "kimi"
            fake.parent.mkdir()
            fake.write_text("#!/bin/sh\nexit 0\n")
            with mock.patch.dict(os.environ, {"KIMI_CODE_HOME": tmp}):
                self.assertEqual(ids.spawn_program("kimi"), str(fake))

    def test_qwen_argv(self) -> None:  # qwen_spawn.rs: the four inline tests
        ws = "/tmp/coding-assistants-c14-qwen"
        self.assertEqual(qwen_spawn_args(ws, "review", None, None),
                         ["--output-format", "stream-json", "--chat-recording", "-y", "review"])
        self.assertEqual(qwen_spawn_args(ws, "review", "qwen3-coder", None)[4:], ["--model", "qwen3-coder", "review"])
        for bad in (("relative", "x"), (ws, "  ")):
            with self.assertRaises(StoreError):
                qwen_spawn_args(*bad, None, None)
        for given in (UUID, f"managed-{UUID}"):
            args = qwen_managed_spawn_args(ws, "continue", given, None, None)
            self.assertEqual(args[args.index("--session-id") + 1], UUID)
        with self.assertRaises(StoreError):
            qwen_managed_spawn_args(ws, "continue", "chat-1", None, None)
        self.assertNotIn("--session-id", qwen_managed_spawn_args(ws, "continue", "  ", None, None))
        self.assertEqual((qwen_disk_session_id("chat-1"), qwen_disk_session_id("managed-not-a-uuid")), (None, None))
        resumed = qwen_resume_spawn_args(ws, "pong2", f"managed-{UUID}", None, None)
        self.assertEqual(resumed, ["--output-format", "stream-json", "--chat-recording", "-y", "--resume", UUID,
                                   "pong2"])
        with self.assertRaisesRegex(StoreError, 'Qwen session id "chat-1" is not a UUID and cannot be passed to '
                                    "`qwen --resume`"):
            qwen_resume_spawn_args(ws, "x", "chat-1", None, None)

    def test_vibe_argv(self) -> None:  # vibe_spawn.rs: the three argv tests
        ws = "/tmp/coding-assistants-c14-vibe"
        for given in (UUID, f"managed-{UUID}"):
            self.assertEqual(vibe_managed_spawn_args(ws, "continue", given, None, None)[:2], ["--resume", UUID])
        with self.assertRaises(StoreError):
            vibe_managed_spawn_args(ws, "continue", "chat-1", None, None)
        self.assertNotIn("--resume", vibe_managed_spawn_args(ws, "continue", None, None, None))
        self.assertEqual([vibe_disk_session_id(x) for x in ("not-a-uuid", "", "managed-not-a-uuid")],
                         [None, None, None])

    def test_every_builder_keeps_a_shell_prompt_as_one_argument(self) -> None:  # acceptance.rs
        dangerous = "; rm -rf / && echo pwned $(whoami) `id` | cat > /tmp/evil"
        ws = "/tmp/c12-acceptance-shell-safety"
        for build in (grok_spawn_args, codex_spawn_args, claude_spawn_args, gemini_spawn_args, opencode_spawn_args,
                      vibe_spawn_args, cursor_spawn_args, muse_spawn_args, qwen_spawn_args, kimi_spawn_args):
            self.assertEqual(build(ws, dangerous, None, None).count(dangerous), 1, build.__name__)


class HermesArgvTest(TempHome):
    def test_hermes_argv_is_explicit_and_rejects_bad_input(self) -> None:  # hermes_spawn.rs
        ws = "/tmp/coding-assistants-c14-hermes"
        args = hermes_spawn_args(ws, "test task", None, None)
        self.assertEqual(args[:4], ["--in", ws, "--usage-file", args[3]])
        self.assertEqual(args[4:], ["-z", "test task"])
        self.assertTrue(Path(args[3]).name.startswith("oneshot-"))
        self.assertNotIn("--resume", args)
        for bad in (("relative/path", "test"), (ws, "   ")):
            with self.assertRaises(StoreError):
                hermes_spawn_args(*bad, None, None)

    def test_hermes_managed_argv_resumes_and_sets_model(self) -> None:
        # hermes_spawn.rs: hermes_managed_argv_* and, in the last line, hermes_spawn_never_passes_auto_approve
        ws = "/tmp/coding-assistants-c14-hermes"
        args = hermes_managed_spawn_args(ws, "resume work", "managed-20260912_232548_916eae", "upstage/solar-pro4", None)
        self.assertEqual(args[:4], ["--resume", "20260912_232548_916eae", "-m", "upstage/solar-pro4"])
        self.assertNotIn("--resume", hermes_managed_spawn_args(ws, "hello", "pending", None, None))
        for session in (None, "20260912_232548_916eae"):
            self.assertFalse({"--accept-hooks", "--yolo"} & set(hermes_managed_spawn_args(ws, "x", session, None, None)))

    def test_usage_file_lands_under_the_hub_home(self) -> None:  # usage_file_lands_under_the_hub_home
        path = hermes_usage_file("20260912_232548_916eae")
        self.assertEqual(path, self.home / "hermes-usage" / "20260912_232548_916eae.json")
        self.assertTrue(path.parent.is_dir())

    def test_usage_file_names_are_session_scoped_and_safe(self) -> None:  # usage_file_names_are_session_scoped_...
        self.assertEqual(usage_file_name("managed-20260912_232548_916eae"), "20260912_232548_916eae.json")
        self.assertEqual(usage_file_name("../../evil"), "evil.json")
        self.assertTrue(usage_file_name(None).startswith("oneshot-"))
        self.assertTrue(usage_file_name("pending").startswith("oneshot-"))


class CursorProgramTest(unittest.TestCase):
    def test_cursor_resolves_agent_then_cursor_agent_on_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "cursor-agent"
            fake.write_text("#!/bin/sh\nexit 0\n")
            fake.chmod(0o755)
            harness_ids.cursor_executable.cache_clear()
            self.addCleanup(harness_ids.cursor_executable.cache_clear)
            with mock.patch.dict(os.environ, {"PATH": tmp}):
                self.assertEqual(ids.spawn_program("cursor"), "cursor-agent")


if __name__ == "__main__":
    unittest.main()
