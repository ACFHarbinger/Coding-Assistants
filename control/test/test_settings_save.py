"""Saving ``settings.toml``: Rust's store tests, ported. Each test names its source test in
``crates/hub/src/settings/tests.rs`` or ``tests/*.rs``.

The ``HandWrittenLayoutTest`` cases have no recorded output; their expected bytes follow the
``toml_edit`` 0.22 source (a replaced value gets fresh decor and loses its trailing comment;
``\\r`` in decor is dropped; key spacing is kept).
"""

from __future__ import annotations

import os
import stat
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from src.agents.settings import SettingsStore, harness_ids, persist
from src.agents.settings.model import (
    DEFAULT_BACKUP_RETENTION,
    HarnessSettings,
    ProviderProfile,
    SecretReference,
    SettingsError,
)

TAIL = (
    '\n[memory]\nembedding_provider = "local"\n\n[orchestration]\nconfirm_new_enrollment = true\n'
    "confirm_broadcast = true\nauto_enrollment_allowed = true\n"
    'sandbox_strictness = "standard"\nexport_enabled = true\nlink_suggestion_mode = "off"\n'
    "memory_recall_enabled = true\nmemory_recall_limit = 5\nallow_metered_quota_probes = true\n"
    "a2a_enabled = false\nquota_auto_refresh_enabled = false\n"
    'quota_auto_refresh_interval_secs = 300\nscorecard_visibility = "owner_only"\n\n[tui]\n'
    'prefix_chord = "ctrl+b"\nunicode_fallback = false\nbell_notification = true\n'
    "high_contrast = true\n"
)


class SaveCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-settings-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.path = self.home / "settings.toml"
        # No settings test may run a real harness CLI (``kimi --version`` and the like).
        spawn = mock.patch(
            "subprocess.Popen", side_effect=AssertionError("a settings test tried to run a process")
        )
        spawn.start()
        self.addCleanup(spawn.stop)

    def open(self) -> SettingsStore:
        return SettingsStore.open(self.path)

    def write(self, text: str) -> None:
        self.path.write_bytes(text.encode("utf-8"))


class StoreTest(SaveCase):
    def test_save_creates_file_and_round_trips(self) -> None:
        """``save_creates_file_and_round_trips``."""
        store = self.open()
        store.set_backup_retention(5)
        store.save()
        reloaded = self.open()
        self.assertEqual(reloaded.load.status, "loaded")
        self.assertEqual(reloaded.snapshot.backup_retention, 5)

    def test_save_preserves_hand_authored_comments_and_unknown_tables(self) -> None:
        """``save_preserves_hand_authored_comments_and_unknown_tables``."""
        self.write(
            "# keep-this-header\nschema_version = 1\n\n[storage]\n# keep-retention-note\n"
            'backup_retention = 3\n\n[owner]\n# keep-owner\nname = "harbinger"\n'
        )
        store = self.open()
        self.assertEqual(store.load.status, "loaded")
        store.set_backup_retention(4)
        store.save()
        raw = self.path.read_text(encoding="utf-8")
        for kept in ("# keep-this-header", "# keep-retention-note", "# keep-owner", 'name = "harbinger"', "backup_retention = 4"):
            self.assertIn(kept, raw)

    def test_malformed_file_is_not_overwritten(self) -> None:
        """``malformed_file_loads_defaults_and_leaves_original``."""
        self.write("this is not toml [[[")
        store = self.open()
        self.assertEqual(store.load.status, "invalid")
        self.assertEqual(store.snapshot.backup_retention, DEFAULT_BACKUP_RETENTION)
        with self.assertRaises(SettingsError) as caught:
            store.save()
        self.assertEqual(caught.exception.kind, SettingsError.CONFLICT)
        self.assertTrue(str(caught.exception).startswith(f"refusing to overwrite unusable settings at {self.path}: "))
        self.assertEqual(self.path.read_text(encoding="utf-8"), "this is not toml [[[")

    def test_unversioned_document_is_not_migrated_or_overwritten(self) -> None:
        """``unversioned_document_is_not_migrated_or_overwritten`` (tests/s7.rs)."""
        original = "# pre-version, not a dialect we upgrade\n[storage]\nbackup_retention = 4\n"
        self.write(original)
        store = self.open()
        self.assertEqual(store.load.status, "invalid")
        self.assertRaises(SettingsError, store.save)
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_save_writes_timestamped_backups_and_prunes(self) -> None:
        """``save_writes_timestamped_backups_and_prunes``."""
        store = self.open()
        store.set_backup_retention(2)
        store.save()
        for retention in (2, 2, 2, 2):
            time.sleep(0.005)
            store.set_backup_retention(retention)
            store.save()
        backups = store.list_backups()
        self.assertEqual(len(backups), 2, backups)
        self.assertEqual(backups, sorted(backups, reverse=True))
        self.assertFalse((self.home / "settings.toml.tmp").exists())

    def test_first_save_makes_no_backup(self) -> None:
        store = self.open()
        store.save()
        self.assertEqual(store.list_backups(), [])

    def test_first_release_document_loads_and_keeps_comments_on_save(self) -> None:
        """``first_release_document_loads_and_keeps_comments_on_save`` (tests/s7.rs)."""
        self.write("# first-release header\nschema_version = 1\n\n[storage]\n# keep-retention-note\nbackup_retention = 4\n")
        store = self.open()
        self.assertEqual(store.load.status, "loaded")
        self.assertEqual(store.snapshot.backup_retention, 4)
        self.assertEqual(store.snapshot.embedding_provider, "local")
        store.save()
        raw = self.path.read_text(encoding="utf-8")
        for kept in ("# first-release header", "# keep-retention-note", "backup_retention = 4"):
            self.assertIn(kept, raw)
        self.assertEqual(self.open().snapshot.backup_retention, 4)

    @unittest.skipIf(os.geteuid() == 0, "euid 0 ignores mode bits, so a denial cannot be forced")
    def test_save_permission_failure_keeps_the_last_good_file(self) -> None:
        """``save_permission_failure_keeps_the_last_good_file`` (tests/s7.rs)."""
        store = self.open()
        store.set_backup_retention(7)
        store.save()
        original = self.path.read_text(encoding="utf-8")
        store.set_backup_retention(9)

        mode = self.home.stat().st_mode
        self.home.chmod(0o555)
        try:
            with self.assertRaises(SettingsError) as caught:
                store.save()
            self.assertEqual(caught.exception.kind, SettingsError.IO)
            self.assertIn("Permission denied", str(caught.exception))
        finally:
            self.home.chmod(stat.S_IMODE(mode))
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)

        store = self.open()
        self.assertEqual(store.snapshot.backup_retention, 7)
        store.set_backup_retention(9)
        self.path.chmod(0o000)
        try:
            self.assertRaises(SettingsError, store.save)
        finally:
            self.path.chmod(0o644)
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)
        self.assertEqual(self.open().load.status, "loaded")
        self.assertEqual(self.open().snapshot.backup_retention, 7)


class AtomicWriteTest(SaveCase):
    """Port-only cases: the server saves from several threads, where Tauri ran one command at a time."""

    def tmp_files(self) -> list[str]:
        return sorted(p.name for p in self.home.iterdir() if p.name.endswith(".tmp"))

    def test_each_save_uses_its_own_temp_file(self) -> None:
        names = {persist.temp_path(self.home) for _ in range(3)}
        self.assertEqual(len(names), 3)
        self.assertNotIn(self.home / persist.TMP_FILE, names)
        # Rust's shared temp name is left alone, and a save leaves no temp file of its own.
        (self.home / persist.TMP_FILE).write_text("rust app mid-save")
        store = self.open()
        store.set_backup_retention(4)
        store.save()
        self.assertEqual(self.tmp_files(), [persist.TMP_FILE])
        self.assertEqual((self.home / persist.TMP_FILE).read_text(), "rust app mid-save")
        self.assertEqual(self.open().snapshot.backup_retention, 4)

    def test_a_stale_temp_file_with_the_same_name_is_skipped(self) -> None:
        stale = self.home / f"settings.toml.{os.getpid()}.{next(persist._TMP_SERIAL) + 1}.tmp"
        stale.write_text("stale")
        store = self.open()
        store.set_backup_retention(4)
        store.save()
        self.assertEqual(stale.read_text(), "stale")
        self.assertEqual(self.tmp_files(), [stale.name])
        self.assertEqual(self.open().snapshot.backup_retention, 4)

    @unittest.skipIf(os.name == "nt", "the remove-then-rename fallback is Windows only")
    def test_a_failed_rename_keeps_the_file_and_drops_the_temp(self) -> None:
        store = self.open()
        store.set_backup_retention(4)
        store.save()
        original = self.path.read_bytes()
        store.set_backup_retention(6)
        with mock.patch("os.rename", side_effect=OSError(16, "Device or resource busy")):
            with self.assertRaises(SettingsError) as caught:
                store.save()
        self.assertEqual(caught.exception.kind, SettingsError.IO)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.tmp_files(), [])

    def test_saves_from_many_threads_never_tear_or_delete_the_file(self) -> None:
        store = self.open()
        store.save()
        gate = threading.Barrier(8)
        failures: list[BaseException] = []

        def saver(n: int) -> None:
            gate.wait()
            for turn in range(25):
                try:
                    mine = self.open()
                    mine.set_backup_retention(1 + (n + turn) % 9)
                    mine.save()
                except BaseException as err:  # noqa: BLE001 - reported below
                    failures.append(err)

        threads = [threading.Thread(target=saver, args=(n,)) for n in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(failures, [])
        self.assertEqual(self.open().load.status, "loaded")
        self.assertEqual(self.tmp_files(), [])

    @unittest.skipUnless(hasattr(os, "symlink"), "needs symlinks")
    def test_a_symlinked_settings_file_is_replaced_not_followed(self) -> None:
        """As Rust's ``fs::rename``: the link becomes a plain file and its target is untouched."""
        target = self.home / "elsewhere.toml"
        target.write_text("schema_version = 1\n\n[storage]\nbackup_retention = 3\n", encoding="utf-8")
        before = target.read_bytes()
        try:
            os.symlink(target, self.path)
        except OSError as err:
            self.skipTest(f"cannot create a symlink: {err}")
        store = self.open()
        self.assertEqual(store.snapshot.backup_retention, 3)
        store.set_backup_retention(5)
        store.save()
        self.assertFalse(self.path.is_symlink())
        self.assertEqual(target.read_bytes(), before)
        self.assertEqual(self.open().snapshot.backup_retention, 5)


class WorkspaceTest(SaveCase):
    WS = "/home/user/project"

    def test_workspace_override_wins_and_round_trips(self) -> None:
        """``workspace_override_wins_over_global_default_and_round_trips``."""
        store = self.open()
        store.set_workspace_backup_retention(self.WS, 9)
        store.save()
        effective = store.effective(self.WS)
        self.assertEqual((effective.backup_retention, effective.backup_retention_status), (9, "override"))
        self.assertEqual(store.snapshot.backup_retention, DEFAULT_BACKUP_RETENTION)
        again = self.open().effective(self.WS)
        self.assertEqual((again.backup_retention, again.backup_retention_status), (9, "override"))

    def test_distinct_workspace_paths_keep_separate_overrides(self) -> None:
        """``distinct_workspace_paths_keep_separate_overrides``."""
        store = self.open()
        store.set_workspace_backup_retention("/repo/checkout-b", 8)
        store.set_workspace_backup_retention("/repo/checkout-a", 4)
        store.save()
        self.assertEqual(store.effective("/repo/checkout-a").backup_retention, 4)
        self.assertEqual(store.effective("/repo/checkout-b").backup_retention, 8)
        self.assertEqual(store.effective("/repo/checkout-c").backup_retention, DEFAULT_BACKUP_RETENTION)
        self.assertEqual(list(store.workspaces), ["/repo/checkout-a", "/repo/checkout-b"])

    def test_reset_workspace_field_removes_empty_entry(self) -> None:
        """``reset_workspace_field_falls_back_to_inherited_and_removes_empty_entry``."""
        store = self.open()
        store.set_workspace_backup_retention(self.WS, 12)
        store.save()
        self.assertIn(self.WS, store.workspaces)
        store.reset_workspace_field(self.WS, "backup_retention")
        store.save()
        self.assertNotIn(self.WS, store.workspaces)
        self.assertNotIn("[[workspace]]", self.path.read_text(encoding="utf-8"))
        effective = store.effective(self.WS)
        self.assertEqual((effective.backup_retention, effective.backup_retention_status), (DEFAULT_BACKUP_RETENTION, "inherited"))

    def test_workspace_override_out_of_bounds_is_rejected(self) -> None:
        """``workspace_override_out_of_bounds_is_rejected``."""
        store = self.open()
        self.assertRaises(SettingsError, store.set_workspace_backup_retention, self.WS, 99)
        self.assertNotIn(self.WS, store.workspaces)

    def test_workspace_overrides_survive_hand_authored_comments(self) -> None:
        """``workspace_overrides_survive_hand_authored_comments`` (tests/workspace.rs)."""
        self.write(
            "schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n"
            '[[workspace]]\n# per-checkout note\npath = "/home/user/project"\nbackup_retention = 5\n'
        )
        store = self.open()
        self.assertEqual(store.effective(self.WS).backup_retention, 5)
        store.set_backup_retention(4)
        store.save()
        raw = self.path.read_text(encoding="utf-8")
        self.assertIn('path = "/home/user/project"', raw)
        self.assertIn("backup_retention = 5", raw)

    def test_workspace_orchestration_override_wins_and_resets_to_inherited(self) -> None:
        """``workspace_orchestration_override_wins_and_resets_to_inherited`` (tests/orchestration.rs)."""
        store = self.open()
        store.set_workspace_confirm_broadcast(self.WS, False)
        store.set_workspace_sandbox_strictness(self.WS, "permissive")
        store.set_workspace_retention_days(self.WS, 14)
        store.set_workspace_memory_recall_enabled(self.WS, False)
        store.set_workspace_memory_recall_limit(self.WS, 3)
        store.save()
        policy = self.open().effective(self.WS).orchestration
        self.assertEqual((policy.confirm_broadcast, policy.confirm_broadcast_status), (False, "override"))
        self.assertEqual(
            (policy.sandbox_strictness, policy.retention_days, policy.memory_recall_enabled, policy.memory_recall_limit),
            ("permissive", 14, False, 3),
        )
        self.assertEqual((policy.confirm_new_enrollment, policy.confirm_new_enrollment_status), (True, "inherited"))
        store.reset_workspace_field(self.WS, "confirm_broadcast")
        store.reset_workspace_field(self.WS, "memory_recall_enabled")
        store.save()
        after = self.open().effective(self.WS).orchestration
        self.assertEqual((after.confirm_broadcast, after.confirm_broadcast_status), (True, "inherited"))
        self.assertEqual(after.sandbox_strictness, "permissive")

    def test_workspace_kimi_mode_round_trips_and_clearing_removes_the_entry(self) -> None:
        """``workspace_kimi_mode_round_trips_and_applies_only_to_kimi`` and
        ``clearing_workspace_kimi_mode_removes_the_empty_override_entry`` (tests/kimi_mode.rs)."""
        store = self.open()
        store.set_workspace_kimi_mode("/repo/ws", "swarm")
        store.save()
        reloaded = self.open()
        with mock.patch.object(harness_ids, "kimi_executable", return_value="/opt/kimi/bin/kimi"):
            kimi = reloaded.effective_harness("/repo/ws", "kimi")
            other = reloaded.effective_harness("/repo/other", "kimi")
            claude = reloaded.effective_harness("/repo/ws", "claude")
        self.assertEqual((kimi.selected_kimi_mode, kimi.selected_kimi_mode_status), ("swarm", "override"))
        self.assertIsNone(claude.selected_kimi_mode)
        self.assertIsNone(other.selected_kimi_mode)
        self.assertIn('kimi_mode = "swarm"', self.path.read_text(encoding="utf-8"))

        store.set_workspace_kimi_mode("/repo/ws", None)
        store.save()
        raw = self.path.read_text(encoding="utf-8")
        self.assertNotIn("kimi_mode", raw)
        self.assertNotIn("[[workspace]]", raw)


class MoreStoreTest(SaveCase):
    @unittest.skipUnless(hasattr(os, "symlink"), "needs symlinks")
    def test_symlink_distinct_workspace_paths_keep_separate_overrides(self) -> None:
        """``symlink_distinct_workspace_paths_keep_separate_overrides`` (tests/s7.rs)."""
        real = self.home / "real-repo"
        real.mkdir()
        link = self.home / "link-repo"
        try:
            os.symlink(real, link)
        except OSError as err:
            self.skipTest(f"cannot create a symlink: {err}")
        real_s, link_s = str(real), str(link)
        self.assertEqual(real.resolve(), link.resolve())
        store = self.open()
        store.set_workspace_backup_retention(real_s, 4)
        store.set_workspace_backup_retention(link_s, 8)
        store.save()
        for found in (store, self.open()):
            via_real, via_link = found.effective(real_s), found.effective(link_s)
            self.assertEqual((via_real.backup_retention, via_real.backup_retention_status, via_real.workspace), (4, "override", real_s))
            self.assertEqual((via_link.backup_retention, via_link.backup_retention_status, via_link.workspace), (8, "override", link_s))
        raw = self.path.read_text(encoding="utf-8")
        self.assertIn(real_s, raw)
        self.assertIn(link_s, raw)

    def test_embedding_provider_defaults_to_local_and_round_trips(self) -> None:
        """``embedding_provider_defaults_to_local_and_round_trips`` (tests/embeddings.rs)."""
        store = self.open()
        self.assertEqual(store.snapshot.embedding_provider, "local")
        store.set_embedding_provider("openai")
        store.save()
        self.assertEqual(self.open().snapshot.embedding_provider, "openai")
        self.assertIn('embedding_provider = "openai"', self.path.read_text(encoding="utf-8"))

    def test_unknown_embedding_provider_is_invalid(self) -> None:
        """``unknown_embedding_provider_is_invalid`` (tests/embeddings.rs)."""
        self.write(
            'schema_version = 1\n[storage]\nbackup_retention = 3\n[memory]\nembedding_provider = "remote"\n'
        )
        self.assertEqual(self.open().load.status, "invalid")

    def test_kimi_mode_is_off_by_default_for_every_harness(self) -> None:
        """``kimi_mode_is_off_by_default_for_every_harness`` (tests/kimi_mode.rs)."""
        store = self.open()
        with mock.patch.object(harness_ids, "kimi_executable", return_value="/opt/kimi/bin/kimi"):
            kimi = store.effective_harness("/repo/ws", "kimi")
            grok = store.effective_harness("/repo/ws", "grok")
        self.assertEqual((kimi.selected_kimi_mode, kimi.selected_kimi_mode_status), (None, "inherited"))
        self.assertIsNone(grok.selected_kimi_mode)

    def test_invalid_kimi_mode_string_is_rejected_on_load(self) -> None:
        """``invalid_kimi_mode_string_is_rejected_on_load`` (tests/kimi_mode.rs)."""
        self.write('schema_version = 1\n\n[[workspace]]\npath = "/repo/ws"\nkimi_mode = "flock"\n')
        self.assertEqual(self.open().load.status, "invalid")


class OrchestrationTest(SaveCase):
    def test_orchestration_policy_defaults_are_safe(self) -> None:
        """``orchestration_policy_defaults_are_safe`` (tests/orchestration.rs)."""
        policy = self.open().effective(None).orchestration
        self.assertEqual(
            (
                policy.confirm_new_enrollment,
                policy.confirm_broadcast,
                policy.auto_enrollment_allowed,
                policy.sandbox_strictness,
                policy.retention_days,
                policy.export_enabled,
                policy.memory_recall_enabled,
                policy.memory_recall_limit,
                policy.allow_metered_quota_probes,
                policy.quota_auto_refresh_enabled,
                policy.quota_auto_refresh_interval_secs,
                policy.confirm_new_enrollment_status,
            ),
            (True, True, True, "standard", None, True, True, 5, True, False, 300, "inherited"),
        )

    def test_allow_metered_quota_probes_round_trips_off(self) -> None:
        """``allow_metered_quota_probes_round_trips_off`` (tests/orchestration.rs)."""
        store = self.open()
        store.set_allow_metered_quota_probes(False)
        store.save()
        self.assertIn("allow_metered_quota_probes = false", self.path.read_text(encoding="utf-8"))
        self.assertFalse(self.open().effective(None).orchestration.allow_metered_quota_probes)

    def test_quota_auto_refresh_round_trips_and_range_checks_the_cadence(self) -> None:
        """``quota_auto_refresh_round_trips_and_range_checks_the_cadence`` (tests/orchestration.rs)."""
        store = self.open()
        store.set_quota_auto_refresh_enabled(True)
        store.set_quota_auto_refresh_interval_secs(120)
        store.save()
        self.assertRaises(SettingsError, store.set_quota_auto_refresh_interval_secs, 5)
        self.assertRaises(SettingsError, store.set_quota_auto_refresh_interval_secs, 7200)
        policy = self.open().effective(None).orchestration
        self.assertTrue(policy.quota_auto_refresh_enabled)
        self.assertEqual(policy.quota_auto_refresh_interval_secs, 120)

    def test_global_orchestration_fields_round_trip_and_validate(self) -> None:
        """``global_orchestration_fields_round_trip_and_validate`` (tests/orchestration.rs)."""
        store = self.open()
        store.set_confirm_new_enrollment(False)
        store.set_confirm_broadcast(False)
        store.set_auto_enrollment_allowed(False)
        store.set_sandbox_strictness("strict")
        store.set_retention_days(30)
        store.set_export_enabled(False)
        store.set_memory_recall_enabled(False)
        store.set_memory_recall_limit(8)
        store.save()
        self.assertRaises(SettingsError, store.set_retention_days, 0)
        policy = self.open().effective(None).orchestration
        self.assertEqual(
            (
                policy.confirm_new_enrollment,
                policy.confirm_broadcast,
                policy.auto_enrollment_allowed,
                policy.sandbox_strictness,
                policy.retention_days,
                policy.export_enabled,
                policy.memory_recall_enabled,
                policy.memory_recall_limit,
            ),
            (False, False, False, "strict", 30, False, False, 8),
        )
        self.assertRaises(SettingsError, store.set_memory_recall_limit, 0)
        self.assertIn('sandbox_strictness = "strict"', self.path.read_text(encoding="utf-8"))

    def test_orchestration_workspace_override_survives_hand_authored_comments(self) -> None:
        """``orchestration_workspace_override_survives_hand_authored_comments`` (tests/orchestration.rs)."""
        self.write(
            "schema_version = 1\n\n[storage]\nbackup_retention = 3\n\n"
            "[orchestration]\n# standing policy\nconfirm_new_enrollment = true\n"
            "confirm_broadcast = true\nauto_enrollment_allowed = true\n"
            'sandbox_strictness = "standard"\nexport_enabled = true\n\n'
            '[[workspace]]\npath = "/home/user/project"\n'
            "orchestration = { confirm_broadcast = false, retention_days = 7 }\n"
        )
        store = self.open()
        self.assertEqual(store.load.status, "loaded")
        policy = store.effective("/home/user/project").orchestration
        self.assertFalse(policy.confirm_broadcast)
        self.assertEqual(policy.retention_days, 7)
        self.assertTrue(policy.auto_enrollment_allowed)


class ProfileTest(SaveCase):
    def sample(self, name: str, provider: str) -> ProviderProfile:
        return ProviderProfile(name, provider, "grok-4", "https://api.x.ai", SecretReference("env_var", "XAI_API_KEY"))

    def test_profiles_round_trip_without_persisting_secrets(self) -> None:
        """``profiles_round_trip_without_persisting_secrets`` (tests/profiles.rs)."""
        store = self.open()
        store.upsert_profile(self.sample("work", "grok"))
        store.upsert_profile(ProviderProfile("login", "claude", None, None, SecretReference("provider_login")))
        store.save()
        raw = self.path.read_text(encoding="utf-8")
        for kept in ('name = "work"', 'secret_source = "env_var"', 'secret_ref = "XAI_API_KEY"'):
            self.assertIn(kept, raw)
        self.assertNotIn("sk-", raw.lower())
        reloaded = self.open()
        work = next(p for p in reloaded.list_profiles() if p.name == "work")
        self.assertEqual(work.to_json()["secret_badge"], "Env Var $XAI_API_KEY")
        self.assertEqual(reloaded.profile("login").secret, SecretReference("provider_login"))

    def test_profile_rename_updates_workspace_default_selection(self) -> None:
        """``profile_rename_updates_workspace_default_selection`` (tests/profiles.rs)."""
        store = self.open()
        store.upsert_profile(self.sample("work", "grok"))
        store.set_workspace_default_profile("/abs/repo", "grok", "work")
        store.rename_profile("work", "office")
        store.save()
        self.assertEqual(store.workspaces["/abs/repo"].default_profiles.get("grok"), "office")
        self.assertIsNone(store.profile("work"))
        self.assertEqual(self.open().workspaces["/abs/repo"].default_profiles, {"grok": "office"})

    def test_profile_remove_clears_workspace_selection(self) -> None:
        """``profile_remove_clears_workspace_selection_and_keeps_no_secret_delete`` (tests/profiles.rs)."""
        store = self.open()
        store.upsert_profile(ProviderProfile("stored", "chat", None, None, SecretReference("keychain", "ca.profile.stored")))
        store.set_workspace_default_profile("/abs/repo", "chat", "stored")
        removed = store.remove_profile("stored")
        self.assertEqual(removed.secret.badge(), "Stored in System Keychain")
        self.assertEqual(store.workspaces["/abs/repo"].default_profiles, {})

    def test_workspace_cannot_select_a_foreign_profile(self) -> None:
        """``workspace_cannot_copy_or_select_a_foreign_profile`` (tests/profiles.rs)."""
        store = self.open()
        store.upsert_profile(self.sample("work", "grok"))
        self.assertRaises(SettingsError, store.set_workspace_default_profile, "/abs/repo", "claude", "work")
        bad = ProviderProfile("bad", "grok", "sk-secret", None, SecretReference("provider_login"))
        self.assertRaises(SettingsError, store.upsert_profile, bad)
        self.assertNotIn("/abs/repo", store.workspaces)


    def test_harness_settings_validate_executable_and_absolute_workdir(self) -> None:
        """``harness_settings_validate_executable_and_absolute_workdir`` (tests/profiles.rs)."""
        store = self.open()
        evil = HarnessSettings("grok", "grok --evil", None, True, True, None, None)
        self.assertRaises(SettingsError, store.set_harness_settings, evil)
        relative = HarnessSettings("grok", "grok", "relative", True, False, None, None)
        self.assertRaises(SettingsError, store.set_harness_settings, relative)
        store.set_harness_settings(HarnessSettings("grok", "/usr/bin/grok", "/abs/ws", False, False, "grok-4.6", "high"))
        store.save()
        harness = self.open().harness_settings("grok")
        self.assertEqual(
            (harness.executable, harness.workdir, harness.capture_polling, harness.inject_permission),
            ("/usr/bin/grok", "/abs/ws", False, False),
        )
        self.assertEqual((harness.default_model, harness.default_effort), ("grok-4.6", "high"))

    def test_workspace_default_profile_is_a_name_reference_not_a_copy(self) -> None:
        """``workspace_default_profile_is_a_name_reference_not_a_copy`` (tests/profiles.rs)."""
        store = self.open()
        store.upsert_profile(self.sample("work", "grok"))
        store.set_workspace_default_profile("/abs/repo", "grok", "work")
        store.save()
        raw = self.path.read_text(encoding="utf-8")
        self.assertTrue('work = "work"' in raw or 'grok = "work"' in raw, raw)
        self.assertEqual(raw.count("https://api.x.ai"), 1)
        store.upsert_profile(
            ProviderProfile("work", "grok", "grok-4.1", "https://api.x.ai", SecretReference("env_var", "XAI_API_KEY"))
        )
        row = store.effective_harness("/abs/repo", "grok")
        self.assertEqual(
            (row.default_profile, row.default_profile_status, row.default_profile_badge),
            ("work", "override", "Env Var $XAI_API_KEY"),
        )
        self.assertEqual(store.profile("work").model, "grok-4.1")

    def test_workspace_default_model_and_effort_overrides_behave_properly(self) -> None:
        """``workspace_default_model_and_effort_overrides_behave_properly`` (tests/profiles.rs)."""
        ws = "/abs/myproject"
        store = self.open()
        before = store.effective_harness(None, "opencode")
        self.assertEqual((before.selected_model, before.selected_model_status), ("opencode-go/glm-5.3", "inherited"))
        store.set_workspace_default_model(ws, "opencode", "deepseek/deepseek-v4-flash")
        store.set_workspace_default_effort(ws, "opencode", "high")
        store.save()
        row = store.effective_harness(ws, "opencode")
        self.assertEqual(
            (row.selected_model, row.selected_model_status, row.selected_effort, row.selected_effort_status),
            ("deepseek/deepseek-v4-flash", "override", "high", "override"),
        )
        store.reset_workspace_default_model(ws, "opencode")
        store.reset_workspace_default_effort(ws, "opencode")
        store.save()
        after = store.effective_harness(ws, "opencode")
        self.assertEqual((after.selected_model, after.selected_model_status), ("opencode-go/glm-5.3", "inherited"))


class HandWrittenLayoutTest(SaveCase):
    def save_after(self, text: str) -> str:
        self.write(text)
        store = self.open()
        self.assertEqual(store.load.status, "loaded")
        store.set_backup_retention(4)
        store.set_default_workspace('/a "q" \\ b')
        store.save()
        return self.path.read_text(encoding="utf-8")

    def test_no_spaces_around_equals_and_no_final_newline(self) -> None:
        out = self.save_after("schema_version=1\n[storage]\nbackup_retention=3")
        self.assertEqual(
            out,
            "schema_version= 1\n[storage]\nbackup_retention= 4\n"
            + TAIL
            + "\n[general]\ndefault_workspace = '/a \"q\" \\ b'\n",
        )

    def test_crlf_lines_and_a_trailing_comment_on_a_replaced_value(self) -> None:
        out = self.save_after("# head\r\nschema_version = 1\r\n\r\n[storage]\r\nbackup_retention = 3 # note\r\n")
        self.assertEqual(
            out,
            "# head\nschema_version = 1\n\n[storage]\nbackup_retention = 4\n"
            + TAIL
            + "\n[general]\ndefault_workspace = '/a \"q\" \\ b'\n",
        )

    def test_literal_strings_and_an_existing_general_table(self) -> None:
        out = self.save_after(
            "schema_version = 1\n[storage]\nbackup_retention = 3\n[general]\ndefault_session = 'lit\\\\x'\n"
        )
        self.assertEqual(
            out,
            "schema_version = 1\n[storage]\nbackup_retention = 4\n[general]\n"
            "default_session = 'lit\\\\x'\ndefault_workspace = '/a \"q\" \\ b'\n" + TAIL,
        )
        self.assertEqual(self.open().snapshot.default_session, "lit\\\\x")
        self.assertEqual(self.open().snapshot.default_workspace, '/a "q" \\ b')


if __name__ == "__main__":
    unittest.main()
