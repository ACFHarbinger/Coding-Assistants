"""Loading settings.toml: defaults, CA_HOME, broken files and the Rust edge cases."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents.settings import SettingsError, SettingsStore, harness_ids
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
        with self.assertRaises(SettingsError):
            SettingsStore.open().effective_harness(None, "nope")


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


class RustStringRulesTest(unittest.TestCase):
    def test_trim_keeps_what_rust_keeps(self) -> None:
        self.assertEqual(trim(" \t" + chr(0x3000) + "x" + chr(0x1C)), "x" + chr(0x1C))
        self.assertEqual(normalize_workspace(chr(0x1C)), chr(0x1C))
        with self.assertRaises(SettingsError):
            normalize_workspace("  ")

    def test_ascii_only_checks(self) -> None:
        with self.assertRaises(SettingsError):
            validate_profile_name("caf" + chr(0xE9))
        # Kelvin sign lowercases to "k" in Python but not in to_ascii_lowercase.
        reject_secret_looking("s" + chr(0x212A) + "-model", "model")
        with self.assertRaises(SettingsError):
            reject_secret_looking("SK-live", "model")

    def test_lengths_count_utf8_bytes(self) -> None:
        validate_secret(SecretReference("keychain", "x" * 128))
        with self.assertRaises(SettingsError):
            validate_secret(SecretReference("keychain", chr(0xE9) * 65))

    def test_executable_is_one_program(self) -> None:
        self.assertEqual(validate_executable(" claude "), "claude")
        for bad in ("claude --flag", "a;b", "echo `id`", ""):
            with self.assertRaises(SettingsError):
                validate_executable(bad)

    def test_rust_debug(self) -> None:
        self.assertEqual(rust_debug('a"b\\c\n'), '"a\\"b\\\\c\\n"')
        self.assertEqual(rust_debug("x" + chr(0x200B)), '"x\\u{200b}"')
        self.assertEqual(rust_debug(chr(0xE9)), '"' + chr(0xE9) + '"')


if __name__ == "__main__":
    unittest.main()
