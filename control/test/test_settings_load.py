"""Loading settings.toml: defaults, CA_HOME, broken files and the Rust edge cases."""

from __future__ import annotations

import json
import os
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from src.agents.settings import SettingsError, SettingsStore, harness_ids, toml_read
from src.agents.settings.model import EffectiveSettings, SecretReference
from src.agents.settings.store import normalize_workspace
from src.agents.settings.text import rust_debug, trim
from src.agents.settings.validation import (
    reject_secret_looking,
    validate_executable,
    validate_profile_name,
    validate_secret,
)

HEAD = "schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n"
FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "golden" / "keyring_settings"
BOM = "\ufeff"


class TempHome(unittest.TestCase):
    """A temp data root as CA_HOME, so nothing touches a real one."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)
        env = mock.patch.dict(os.environ, {"CA_HOME": str(self.home)})
        env.start()
        self.addCleanup(env.stop)
        self.addCleanup(self._tmp.cleanup)

    def write(self, text: str) -> SettingsStore:
        (self.home / "settings.toml").write_text(text, encoding="utf-8")
        return SettingsStore.open()

    def reason(self, text: str) -> str:
        load = self.write(text).load
        self.assertEqual(load.status, "invalid", text)
        return load.reason or ""


class DefaultsTest(TempHome):
    def test_no_file_gives_defaults_and_writes_nothing(self) -> None:
        store = SettingsStore.open()
        self.assertEqual(store.path, self.home / "settings.toml")
        self.assertEqual(store.load.to_json(), {"status": "missing"})
        effective = store.effective(None)
        self.assertIsInstance(effective, EffectiveSettings)
        self.assertEqual(effective.backup_retention, 3)
        self.assertEqual(effective.harnesses, [])
        self.assertEqual(effective.orchestration.memory_recall_limit, 5)
        self.assertEqual(effective.tui.prefix_chord, "ctrl+b")
        self.assertEqual(list(self.home.iterdir()), [])

    def test_explicit_path_wins_over_ca_home(self) -> None:
        other = self.home / "elsewhere.toml"
        other.write_text(HEAD.replace("= 3", "= 7"), encoding="utf-8")
        self.assertEqual(SettingsStore.open(other).effective().backup_retention, 7)

    def test_json_field_order_follows_rust(self) -> None:
        keys = list(SettingsStore.open().effective("/w").to_json())
        self.assertEqual(
            keys[:4], ["schema_version", "workspace", "backup_retention", "backup_retention_status"]
        )


class BrokenFileTest(TempHome):
    def test_directory_is_unreadable(self) -> None:
        (self.home / "settings.toml").mkdir()
        load = SettingsStore.open().load
        self.assertEqual(
            load.to_json(), {"status": "unreadable", "reason": "Is a directory (os error 21)"}
        )

    def test_invalid_utf8_is_unreadable(self) -> None:
        (self.home / "settings.toml").write_bytes(b"schema_version = 1\n# \xff\n")
        load = SettingsStore.open().load
        self.assertEqual(
            (load.status, load.reason), ("unreadable", "stream did not contain valid UTF-8")
        )

    def test_broken_file_still_gives_defaults(self) -> None:
        store = self.write("schema_version = 1\n[storage\n")
        self.assertEqual(store.load.status, "invalid")
        self.assertEqual(store.effective(), SettingsStore.open(self.home / "none.toml").effective())
        self.assertEqual(store.document, {})

    def test_duplicate_key_in_a_table(self) -> None:
        reason = self.reason(HEAD + "[tui]\nhigh_contrast = true\n  high_contrast = false\n")
        self.assertEqual(
            reason,
            "invalid settings: TOML parse error at line 8, column 3\n"
            "  |\n8 |   high_contrast = false\n  |   ^\n"
            "duplicate key `high_contrast` in table `tui`\n",
        )

    def test_duplicate_dotted_key_and_header(self) -> None:
        # toml_edit names the header's table, not the dotted prefix.
        reason = self.reason(HEAD + "[tui]\na.b = 1\na.b = 2\n")
        self.assertTrue(reason.endswith("^\nduplicate key `b` in table `tui`\n"), reason)
        # A repeated header carries the "table header" label.
        reason = self.reason(HEAD + "[general]\n[x.general]\n[general]\n")
        self.assertEqual(
            reason,
            "invalid settings: TOML parse error at line 8, column 1\n"
            "  |\n8 | [general]\n  | ^\n"
            "invalid table header\nduplicate key `general` in document root\n",
        )

    def test_other_syntax_errors_keep_the_frame(self) -> None:
        reason = self.reason("schema_version = = 1\n")
        self.assertTrue(
            reason.startswith("invalid settings: TOML parse error at line 1, column "), reason
        )
        self.assertIn("\n  |\n1 | schema_version = = 1\n", reason)


class TypeRulesTest(TempHome):
    def test_a_bool_is_not_an_integer(self) -> None:
        self.assertEqual(
            self.reason("schema_version = true\n[storage]\nbackup_retention = 3\n"),
            "invalid settings: missing or non-integer schema_version",
        )
        self.assertEqual(
            self.reason(HEAD + "[orchestration]\nmemory_recall_limit = true\n"),
            "invalid settings: orchestration.memory_recall_limit must be an integer",
        )

    def test_wrong_types_that_rust_ignores(self) -> None:
        store = self.write(
            HEAD + "[general]\ndefault_session = 5\n\n[orchestration]\nsandbox_strictness = 3\n\n"
            "[tui]\nprefix_chord = 1\n\n"
            '[harness.claude]\nexecutable = "claude"\ncapture_polling = "no"\n\n'
            '[[workspace]]\npath = "/w"\ndefault_session = 9\n'
            'orchestration = { export_enabled = "x", confirm_broadcast = false }\n'
        )
        self.assertEqual(store.load.status, "loaded")
        effective = store.effective("/w")
        self.assertIsNone(effective.default_session)
        self.assertEqual(effective.orchestration.sandbox_strictness, "standard")
        self.assertEqual(effective.tui.prefix_chord, "ctrl+b")
        self.assertTrue(effective.harnesses[0].capture_polling)
        self.assertEqual(effective.orchestration.export_enabled_status, "inherited")
        self.assertEqual(
            (
                effective.orchestration.confirm_broadcast,
                effective.orchestration.confirm_broadcast_status,
            ),
            (False, "override"),
        )

    def test_unknown_keys_load(self) -> None:
        store = self.write(
            HEAD + 'future = "x"\n\n[orchestration]\nfuture_flag = 1\n\n'
            '[harness.claude]\nexecutable = "c"\nextra = 2\n'
        )
        self.assertEqual(store.load.status, "loaded")
        self.assertEqual(store.document["harness"]["claude"]["extra"], 2)

    def test_first_error_follows_rust_order(self) -> None:
        # The u32 range check on backup_retention runs after [orchestration] is parsed.
        text = (
            "schema_version = 1\n[storage]\nbackup_retention = -1\n"
            '[orchestration]\nsandbox_strictness = "x"\n'
        )
        self.assertEqual(
            self.reason(text), 'invalid settings: orchestration.sandbox_strictness "x" is unknown'
        )
        # [tui] booleans report under "orchestration.", as Rust does.
        self.assertEqual(
            self.reason(HEAD + "[tui]\nbell_notification = 0\n"),
            "invalid settings: orchestration.bell_notification must be a boolean",
        )

    def test_unknown_value_is_shown_as_rust_debug(self) -> None:
        reason = self.reason(HEAD + "[memory]\nembedding_provider = 'a\"b\\c'\n")
        self.assertEqual(
            reason, 'invalid settings: memory.embedding_provider "a\\"b\\\\c" is unknown'
        )

    def test_workspace_error_prefixes_nest_like_rust(self) -> None:
        self.assertEqual(
            self.reason(
                HEAD + '[[workspace]]\npath = "/w"\norchestration = { retention_days = 0 }\n'
            ),
            "invalid settings: workspace /w: invalid settings: "
            "orchestration.retention_days must be greater than 0 when set",
        )
        self.assertEqual(
            self.reason(HEAD + '[[workspace]]\npath = "/w"\nkimi_mode = " turbo "\n'),
            "invalid settings: workspace /w: "
            'unknown kimi mode "turbo" (expected "swarm" or "goal")',
        )
        self.assertEqual(
            self.reason(HEAD + '[[workspace]]\npath = "/w"\ndefault_models = "x"\n'),
            "invalid settings: workspace default_models must be an inline table",
        )

    def test_aliases_collapse_to_canonical_ids(self) -> None:
        store = self.write(
            HEAD + '[[profile]]\nname = " work "\nprovider = "anthropic"\n'
            'secret_source = "env_var"\nsecret_ref = "API_KEY"\n\n'
            '[harness.anthropic]\nexecutable = "claude"\n\n'
            '[[workspace]]\npath = "/w"\ndefault_profiles = { anthropic = "work" }\n'
        )
        self.assertEqual(store.load.status, "loaded")
        self.assertEqual(list(store.profiles), ["work"])
        self.assertEqual(store.profiles["work"].provider, "claude")
        self.assertEqual(list(store.harnesses), ["claude"])
        row = store.effective("/w").harnesses[0]
        self.assertEqual(
            (row.harness, row.default_profile, row.default_profile_badge),
            ("claude", "work", "Env Var $API_KEY"),
        )

    def test_kimi_mode_row_and_executable_probe(self) -> None:
        with mock.patch.object(harness_ids, "kimi_executable", return_value="/opt/kimi/bin/kimi"):
            store = self.write(HEAD + '[[workspace]]\npath = "/w"\nkimi_mode = "goal"\n')
            rows = store.effective("/w").harnesses
        self.assertEqual([r.harness for r in rows], ["kimi"])
        self.assertEqual(
            (rows[0].executable, rows[0].selected_kimi_mode), ("/opt/kimi/bin/kimi", "goal")
        )
        self.assertEqual(rows[0].selected_kimi_mode_status, "override")
        self.assertEqual(store.effective(None).harnesses, [])

    def test_cursor_probe_falls_back_in_rust_order(self) -> None:
        harness_ids.cursor_executable.cache_clear()
        self.addCleanup(harness_ids.cursor_executable.cache_clear)
        with mock.patch.object(
            harness_ids, "_answers", side_effect=lambda p: p == "cursor-agent"
        ) as probe:
            self.assertEqual(
                SettingsStore.open().harness_settings("cursor").executable, "cursor-agent"
            )
            self.assertEqual(harness_ids.cursor_executable(), "cursor-agent")
        self.assertEqual([c.args[0] for c in probe.call_args_list], ["agent", "cursor-agent"])

    def test_effective_harness_for_an_unlisted_harness(self) -> None:
        row = SettingsStore.open().effective_harness(None, "codex")
        self.assertEqual(
            (row.harness, row.executable, row.selected_model), ("chat", "codex", "gpt-4o")
        )
        with self.assertRaises(SettingsError) as caught:
            SettingsStore.open().effective_harness(None, "nope")
        self.assertEqual(
            str(caught.exception),
            "invalid settings: invalid argument: unknown harness: nope (expected grok, chat, "
            "claude, gemini, opencode, deepseek, vibe, muse, cursor, qwen, kimi, or hermes)",
        )


class RustUnitCasesTest(TempHome):
    """Read-side cases from crates/hub/src/settings/tests.rs and tests/*.rs."""

    def test_invalid_inputs(self) -> None:
        planted = "sk-live-PLANTED-9f3c2a"
        cases = {
            "this is not toml [[[": None,
            "schema_version = 99\n[storage]\nbackup_retention = 3\n": None,
            "schema_version = 1\n[storage]\nbackup_retention = 99\n": None,
            HEAD + '[memory]\nembedding_provider = "remote"\n': None,
            'schema_version = 1\n\n[[workspace]]\npath = "/repo/ws"\nkimi_mode = "flock"\n': None,
            "# pre-version, not a dialect we upgrade\n[storage]\nbackup_retention = 4\n": None,
            HEAD + '[[profile]]\nname = "work"\nprovider = "grok"\n'
            f'secret_source = "keychain"\nsecret_ref = "{planted}"\n': planted,
        }
        for text, secret in cases.items():
            with self.subTest(text):
                store = self.write(text)
                self.assertEqual(store.load.status, "invalid")
                self.assertEqual(store.snapshot.backup_retention, 3)
                self.assertEqual((self.home / "settings.toml").read_text(), text)
                if secret:
                    self.assertNotIn(secret, store.load.reason or "")
                    self.assertNotIn(secret, json.dumps(store.effective().to_json()))

    def test_leftover_tmp_is_ignored(self) -> None:
        (self.home / "settings.toml.tmp").write_text("garbage")
        self.assertEqual(SettingsStore.open().load.status, "missing")

    def test_hand_authored_files_load(self) -> None:
        store = self.write(
            "# keep-this-header\nschema_version = 1\n\n[storage]\n# keep-retention-note\n"
            'backup_retention = 3\n\n[owner]\n# keep-owner\nname = "harbinger"\n'
        )
        self.assertEqual(store.load.status, "loaded")
        self.assertEqual(store.document["owner"], {"name": "harbinger"})

        store = self.write(
            "schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n[[workspace]]\n"
            '# per-checkout note\npath = "/home/user/project"\nbackup_retention = 5\n'
        )
        effective = store.effective("/home/user/project")
        self.assertEqual(
            (effective.backup_retention, effective.backup_retention_status), (5, "override")
        )
        self.assertEqual(store.effective("/home/user/other").backup_retention, 3)

        store = self.write(
            "schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n"
            "[orchestration]\n# standing policy\nconfirm_new_enrollment = true\n"
            "confirm_broadcast = true\nauto_enrollment_allowed = true\n"
            'sandbox_strictness = "standard"\n'
            'export_enabled = true\n\n[[workspace]]\npath = "/home/user/project"\n'
            "orchestration = { confirm_broadcast = false, retention_days = 7 }\n"
        )
        orchestration = store.effective("/home/user/project").orchestration
        self.assertFalse(orchestration.confirm_broadcast)
        self.assertEqual(orchestration.retention_days, 7)
        self.assertTrue(orchestration.auto_enrollment_allowed)

        store = self.write(
            "# first-release header\nschema_version = 1\n\n[storage]\n"
            "# keep-retention-note\nbackup_retention = 4\n"
        )
        self.assertEqual(store.load.status, "loaded")
        self.assertEqual(
            (store.snapshot.backup_retention, store.snapshot.embedding_provider), (4, "local")
        )
        self.assertTrue(store.snapshot.orchestration.confirm_broadcast)

    @unittest.skipIf(os.geteuid() == 0, "root ignores mode bits")
    def test_unreadable_mode_bits(self) -> None:
        path = self.home / "settings.toml"
        path.write_text(HEAD)
        path.chmod(0)
        self.addCleanup(path.chmod, 0o644)
        load = SettingsStore.open().load
        self.assertEqual(
            (load.status, load.reason), ("unreadable", "Permission denied (os error 13)")
        )




class ByteOrderMarkTest(TempHome):
    """toml_edit drops one leading BOM; its error frames still show and count it."""

    def write_bytes(self, data: bytes) -> SettingsStore:
        (self.home / "settings.toml").write_bytes(data)
        return SettingsStore.open()

    def test_one_leading_bom_loads(self) -> None:
        store = self.write_bytes(
            b"\xef\xbb\xbfschema_version = 1\n\n[storage]\nbackup_retention = 4\n"
        )
        self.assertEqual(store.load.to_json(), {"status": "loaded"})
        self.assertEqual(store.snapshot.backup_retention, 4)

    def test_error_on_the_bom_line_counts_it_as_a_column(self) -> None:
        self.assertEqual(
            self.reason(BOM + "[storage\nbackup_retention = 3\n"),
            "invalid settings: TOML parse error at line 1, column 10\n"
            "  |\n"
            f"1 | {BOM}[storage\n"
            "  |          ^\n"
            "invalid table header\nexpected `.`, `]`\n",
        )

    def test_error_after_the_bom_line_is_unchanged(self) -> None:
        text = "schema_version = 1\n[storage\n"
        self.assertEqual(self.reason(BOM + text), self.reason(text))
        self.assertIn("at line 2, column 9\n", self.reason(text))

    def test_a_second_bom_is_invalid(self) -> None:
        reason = self.reason(BOM + BOM + HEAD)
        # The second BOM is three bytes: toml_edit's column falls back to a byte count.
        self.assertTrue(
            reason.startswith("invalid settings: TOML parse error at line 1, column 4\n"), reason
        )
        self.assertIn(f"1 | {BOM}{BOM}schema_version = 1\n  |    ^\n", reason)


class FramePositionTest(TempHome):
    """Where the frame lands, from toml_edit's translate_position (source-derived, not run).

    Only the frame is checked: the message under it is tomllib's wording here.
    """

    def frame(self, text: str) -> str:
        return "\n".join(self.reason(text).split("\n")[:4])

    def test_error_at_end_of_input_stands_past_the_last_line(self) -> None:
        # The index is one past the final "\n", so toml_edit reports the line before it.
        self.assertEqual(
            self.frame(HEAD + "a = [1,\n"),
            "invalid settings: TOML parse error at line 6, column 9\n"
            "  |\n6 | a = [1,\n  |         ^",
        )

    def test_column_counts_bytes_on_a_multi_byte_character(self) -> None:
        text = 'a = "' + chr(0xE9) + '" ' + chr(0xE9) + "\n"
        self.assertEqual(
            self.frame(text),
            "invalid settings: TOML parse error at line 1, column 10\n"
            f"  |\n1 | {text[:-1]}\n  |          ^",
        )

class TableShapeTest(TempHome):
    """Rust's toml_edit accessors care whether a table was written inline or with a header."""

    def test_inline_storage_is_missing(self) -> None:
        self.assertEqual(
            self.reason("schema_version = 1\nstorage = { backup_retention = 3 }\n"),
            "invalid settings: missing [storage] table",
        )

    def test_workspace_override_must_be_inline(self) -> None:
        orchestration = (
            "invalid settings: workspace /w: invalid settings: "
            "orchestration override must be an inline table"
        )
        for body in (
            "[workspace.orchestration]\nconfirm_broadcast = false\n",
            "orchestration.confirm_broadcast = false\n",
        ):
            with self.subTest(body):
                text = HEAD + '[[workspace]]\npath = "/w"\n' + body
                self.assertEqual(self.reason(text), orchestration)
        for key, body in (
            ("default_profiles", '[workspace.default_profiles]\nclaude = "work"\n'),
            ("default_models", 'default_models.claude = "opus"\n'),
            ("default_efforts", '[workspace.default_efforts]\nclaude = "high"\n'),
        ):
            with self.subTest(key):
                text = HEAD + '[[workspace]]\npath = "/w"\n' + body
                self.assertEqual(
                    self.reason(text), f"invalid settings: workspace {key} must be an inline table"
                )

    def test_inline_harness_entry_is_not_a_table(self) -> None:
        self.assertEqual(
            self.reason(HEAD + '[harness]\nclaude = { executable = "claude" }\n'),
            "invalid settings: harness.claude must be a table",
        )

    def test_inline_top_level_tables_are_ignored(self) -> None:
        store = self.write(
            "schema_version = 1\n"
            "general = { default_session = 's' }\n"
            "memory = { embedding_provider = 'bogus' }\n"
            "orchestration = { sandbox_strictness = 'bogus', confirm_broadcast = false }\n"
            "tui = { high_contrast = 1 }\n"
            "harness = { claude = { executable = 'x y' } }\n"
            "profile = [{ name = 'w', provider = 'nope', secret_source = 'zzz' }]\n"
            "workspace = [{ path = '/w', backup_retention = 9 }]\n"
            "[storage]\nbackup_retention = 3\n"
        )
        self.assertEqual(store.load.to_json(), {"status": "loaded"})
        effective = store.effective("/w")
        self.assertIsNone(effective.default_session)
        self.assertEqual(store.snapshot.embedding_provider, "local")
        self.assertTrue(effective.orchestration.confirm_broadcast)
        self.assertEqual(
            (effective.backup_retention, effective.backup_retention_status), (3, "inherited")
        )
        self.assertEqual((store.profiles, store.harnesses, store.workspaces), ({}, {}, {}))

    def test_dotted_tables_are_tables(self) -> None:
        store = self.write(
            "schema_version = 1\nstorage.backup_retention = 4\ntui.high_contrast = true\n"
            'harness.claude.executable = "claude"\n'
            '[[workspace]]\npath = "/w"\ndefault_profiles = { claude = "work" }\n'
            "orchestration = { confirm_broadcast = false }\n"
        )
        self.assertEqual(store.load.to_json(), {"status": "loaded"})
        self.assertEqual(store.snapshot.backup_retention, 4)
        self.assertTrue(store.snapshot.tui.high_contrast)
        self.assertEqual(list(store.harnesses), ["claude"])
        self.assertFalse(store.effective("/w").orchestration.confirm_broadcast)


TRICKY = (
    "schema_version = 1 # c ]\n"
    "\"quoted.key\" . 'lit' = { a = \"}#\", b = ['x]', \"y\\\"]\"] }\n"
    "[ storage ]\n"
    "backup_retention = 3\n"
    'note = """\n[fake]\nfake = { a = 1 }\n\\""" still in"""\n'
    "lit = 'x' # '''\n"
    "multi = " + "'" * 3 + "x" + "'" * 5 + "\n"
    "arr = [\n  1, # ] comment\n  { z = 1 },\n]\n"
    "[[workspace]]\n"
    'path = "/a"\n'
    "[workspace.default_profiles]\n"
    'claude = "w"\n'
    "[[workspace]]\n"
    'path = "/b"\n'
    'default_profiles = { claude = "w" }\n'
    "[[workspace.sub]]\n"
    "k = [ { q = 1 } ]\n"
)


class InlineScanTest(unittest.TestCase):
    """The scan that tells inline values from header tables, on text tomllib accepted."""

    def assert_consistent(self, text: str) -> set[tuple]:
        plain = tomllib.loads(text)
        marked = toml_read.loads(text)
        self.assertEqual(marked, plain)
        paths = toml_read._inline_paths(text)
        for path in paths:
            node = plain
            for part in path:
                node = node[part]
            self.assertIsInstance(node, (dict, list), path)
        return paths

    def test_tricky_text(self) -> None:
        expected = {
            ("quoted.key", "lit"),
            ("storage", "arr"),
            ("workspace", 1, "default_profiles"),
            ("workspace", 1, "sub", 0, "k"),
        }
        self.assertEqual(self.assert_consistent(TRICKY), expected)
        self.assertEqual(self.assert_consistent(TRICKY.replace("\n", "\r\n")), expected)
        document = toml_read.loads(TRICKY)
        storage = document["storage"]
        self.assertEqual(storage["note"], '[fake]\nfake = { a = 1 }\n""" still in')
        self.assertEqual((storage["lit"], storage["multi"]), ("x", "x''"))
        self.assertNotIsInstance(storage, toml_read.InlineTable)
        self.assertNotIsInstance(document["workspace"], toml_read.InlineArray)
        first, second = document["workspace"]
        self.assertNotIsInstance(first["default_profiles"], toml_read.InlineTable)
        self.assertIsInstance(second["default_profiles"], toml_read.InlineTable)
        self.assertIsInstance(storage["arr"], toml_read.InlineArray)
        self.assertIsInstance(storage["arr"][1], toml_read.InlineTable)
        self.assertIsInstance(second["sub"][0]["k"][0], toml_read.InlineTable)

    def test_every_fixture_and_test_input(self) -> None:
        texts = [path.read_text(encoding="utf-8") for path in sorted(FIXTURES.glob("*.toml"))]
        self.assertGreater(len(texts), 10)
        texts.append(HEAD + '[[workspace]]\npath = "/w"\norchestration = { retention_days = 7 }\n')
        for text in texts:
            with self.subTest(text[:40]):
                self.assert_consistent(text)


class KimiExecutableTest(unittest.TestCase):
    """``kimi_executable`` tries Rust's resolve_kimi_path places in Rust's order."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.kimi_home, self.user_home = root / "kimi-code-home", root / "home"
        env = mock.patch.dict(
            os.environ, {"KIMI_CODE_HOME": str(self.kimi_home), "HOME": str(self.user_home)}
        )
        env.start()
        self.addCleanup(env.stop)

    def plant(self, base: Path) -> str:
        program = base / "bin" / "kimi"
        program.parent.mkdir(parents=True)
        program.write_text("")
        return str(program)

    def resolve(self, on_path: bool) -> tuple[str, list]:
        with mock.patch.object(harness_ids, "_answers", return_value=on_path) as probe:
            return harness_ids.kimi_executable(), probe.call_args_list

    def test_order(self) -> None:
        self.assertEqual(self.resolve(False), ("kimi", [mock.call("kimi")]))
        user_kimi = self.plant(self.user_home / ".kimi-code")
        self.assertEqual(self.resolve(True), ("kimi", [mock.call("kimi")]))
        self.assertEqual(self.resolve(False)[0], user_kimi)
        home_kimi = self.plant(self.kimi_home)
        self.assertEqual(self.resolve(True), (home_kimi, []))
        with mock.patch.dict(os.environ, {"KIMI_CODE_HOME": "  "}):
            self.assertEqual(self.resolve(False)[0], user_kimi)


class RustStringRulesTest(unittest.TestCase):
    def assertRaisesError(self, message: str, fn, *args) -> None:  # noqa: N802
        with self.assertRaises(SettingsError) as caught:
            fn(*args)
        self.assertEqual(str(caught.exception), f"invalid settings: {message}")

    def test_trim_keeps_what_rust_keeps(self) -> None:
        self.assertEqual(trim(" \t" + chr(0x3000) + "x" + chr(0x1C)), "x" + chr(0x1C))
        self.assertEqual(normalize_workspace(chr(0x1C)), chr(0x1C))
        self.assertRaisesError("workspace path must not be empty", normalize_workspace, "  ")

    def test_ascii_only_checks(self) -> None:
        self.assertRaisesError(
            "profile name may contain only letters, digits, '.', '_' and '-'",
            validate_profile_name,
            "caf" + chr(0xE9),
        )
        # Kelvin sign lowercases to "k" in Python but not in to_ascii_lowercase.
        reject_secret_looking("s" + chr(0x212A) + "-model", "model")
        self.assertRaisesError(
            "model contains secret-like content or newline; keep secrets in keychain or env vars",
            reject_secret_looking,
            "SK-live",
            "model",
        )

    def test_lengths_count_utf8_bytes(self) -> None:
        validate_secret(SecretReference("keychain", "x" * 128))
        self.assertRaisesError(
            "keychain id must be 1..=128 characters",
            validate_secret,
            SecretReference("keychain", chr(0xE9) * 65),
        )

    def test_executable_is_one_program(self) -> None:
        self.assertEqual(validate_executable(" claude "), "claude")
        shell = "executable must be a single program name or path, not a shell command"
        for bad in ("claude --flag", "a;b", "echo `id`"):
            self.assertRaisesError(shell, validate_executable, bad)
        self.assertRaisesError("executable must not be empty", validate_executable, "")

    def test_rust_debug(self) -> None:
        self.assertEqual(rust_debug('a"b\\c\n'), '"a\\"b\\\\c\\n"')
        self.assertEqual(rust_debug("x" + chr(0x200B)), '"x\\u{200b}"')
        self.assertEqual(rust_debug(chr(0xE9)), '"' + chr(0xE9) + '"')


if __name__ == "__main__":
    unittest.main()
