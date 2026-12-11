"""``settings.toml`` writes against fixtures/golden/keyring_settings, byte for byte.

Each test runs the same setter sequence on one store as its recorder test in
``crates/hub/src/golden_rec/keyring_settings.rs`` (named in each docstring) and compares the
saved file, and the recorded JSON, with the fixture.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import golden_support as g
from src.agents.settings import SettingsStore
from src.agents.settings.model import HarnessSettings, ProviderProfile, SecretReference, SettingsError
from src.agents.settings.standing import list_agent_budgets
from src.agents.store import budgets, open_hub, wakes
from src.agents.store.clock import is_rfc3339
from src.agents.store.errors import StoreError

AREA = "keyring_settings"
FIXTURES = g.GOLDEN_ROOT / AREA
WS_ALPHA = "/work/alpha"
WS_BETA = "/work/beta"


def profile(name: str, provider: str, secret: SecretReference) -> ProviderProfile:
    return ProviderProfile(
        name, provider, f"{provider}-synthetic-model", "https://api.example.invalid/v1", secret
    )


def keychain(ref: str) -> SecretReference:
    return SecretReference("keychain", ref)


def env(ref: str) -> SecretReference:
    return SecretReference("env_var", ref)


def error(call, *args) -> str:
    try:
        call(*args)
    except SettingsError as err:
        return str(err)
    raise AssertionError(f"{call.__name__}{args} did not fail")


class GoldenCase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="ca-settings-")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def store(self) -> SettingsStore:
        return SettingsStore.open(self.home / "settings.toml")

    def assertSaved(self, store: SettingsStore, name: str) -> None:
        self.assertEqual(store.path.read_text(encoding="utf-8"), g.fixture_text(AREA, name), name)

    def assertJson(self, value: object, name: str) -> None:
        self.assertEqual(g.to_fixture_text(value), g.fixture_text(AREA, name), name)


class SettingsFilesTest(GoldenCase):
    def test_default(self) -> None:
        """``settings_default``."""
        store = self.store()
        self.assertEqual(store.load.status, "missing")
        store.save()
        self.assertSaved(store, "settings-default.toml")

    def test_harness(self) -> None:
        """``settings_harness``."""
        store = self.store()
        store.set_harness_settings(
            HarnessSettings(
                "claude", "/opt/synthetic/bin/claude", WS_ALPHA, False, True,
                "claude-synthetic-model", "high",
            )
        )
        current = store.harness_settings("gemini")
        store.set_harness_settings(dataclasses.replace(current, inject_permission=False))
        store.save()
        self.assertSaved(store, "settings-harness.toml")

    def test_orchestration_and_setter_rejections(self) -> None:
        """``settings_orchestration``, then ``setter-rejections.json``."""
        store = self.store()
        store.set_confirm_new_enrollment(False)
        store.set_confirm_broadcast(False)
        store.set_auto_enrollment_allowed(False)
        store.set_sandbox_strictness("strict")
        store.set_export_enabled(False)
        store.set_memory_recall_enabled(False)
        store.set_memory_recall_limit(9)
        store.set_allow_metered_quota_probes(False)
        store.set_quota_auto_refresh_enabled(True)
        store.set_a2a_enabled(True)
        store.set_quota_auto_refresh_interval_secs(600)
        store.set_scorecard_visibility("all_agents")
        store.set_workspace_confirm_new_enrollment(WS_ALPHA, True)
        store.set_workspace_confirm_broadcast(WS_ALPHA, True)
        store.set_workspace_auto_enrollment_allowed(WS_ALPHA, True)
        store.set_workspace_sandbox_strictness(WS_ALPHA, "permissive")
        store.set_workspace_export_enabled(WS_ALPHA, True)
        store.set_workspace_memory_recall_enabled(WS_ALPHA, True)
        store.set_workspace_memory_recall_limit(WS_ALPHA, 3)
        store.save()
        self.assertSaved(store, "settings-orchestration.toml")
        saved = store.path.read_bytes()

        rejected = {
            "memoryRecallLimit0": error(store.set_memory_recall_limit, 0),
            "memoryRecallLimit21": error(store.set_memory_recall_limit, 21),
            "quotaInterval29": error(store.set_quota_auto_refresh_interval_secs, 29),
            "quotaInterval3601": error(store.set_quota_auto_refresh_interval_secs, 3601),
            "workspaceRecallLimit0": error(store.set_workspace_memory_recall_limit, WS_ALPHA, 0),
            "backupRetention0": error(store.set_backup_retention, 0),
            "backupRetention21": error(store.set_backup_retention, 21),
            "workspaceBlankPath": error(store.set_workspace_export_enabled, "  ", True),
        }
        self.assertJson(rejected, "setter-rejections.json")
        # Rejected values leave the file and the model as they were.
        self.assertEqual(store.path.read_bytes(), saved)
        self.assertEqual(store.snapshot.orchestration.memory_recall_limit, 9)
        store.save()
        self.assertSaved(store, "settings-orchestration.toml")

    def test_profiles(self) -> None:
        """``settings_profiles``: upsert, rename, remove, then ``profile-errors.json``."""
        store = self.store()
        store.upsert_profile(profile("work", "claude", keychain("profile.work")))
        store.upsert_profile(profile("grok-env", "grok", env("XAI_API_KEY")))
        store.upsert_profile(ProviderProfile("login", "gemini", None, None, SecretReference("provider_login")))
        store.set_workspace_default_profile(WS_ALPHA, "claude", "work")
        store.set_workspace_default_profile(WS_ALPHA, "grok", "grok-env")
        store.save()
        self.assertSaved(store, "settings-profiles-upsert.toml")

        store.upsert_profile(
            dataclasses.replace(
                profile("work", "claude", keychain("profile.work")), model="claude-synthetic-model-2"
            )
        )
        store.rename_profile("work", "work-renamed")
        store.save()
        self.assertSaved(store, "settings-profiles-rename.toml")

        store.remove_profile("grok-env")
        store.save()
        self.assertSaved(store, "settings-profiles-remove.toml")

        login = SecretReference("provider_login")
        errors = {
            "renameToExisting": error(store.rename_profile, "work-renamed", "login"),
            "renameUnknown": error(store.rename_profile, "nope", "other"),
            "removeUnknown": error(store.remove_profile, "nope"),
            "nameWithSpace": error(store.upsert_profile, profile("has space", "claude", login)),
            "secretLookingName": error(store.upsert_profile, profile("sk-live", "claude", login)),
            "envVarValueNotName": error(store.upsert_profile, profile("bad-env", "claude", env("not a name"))),
            "keychainTokenEquals": error(
                store.upsert_profile, profile("bad-kc", "claude", keychain("token=abc"))
            ),
            "baseUrlNotHttp": error(
                store.upsert_profile,
                dataclasses.replace(profile("ftp", "claude", login), base_url="ftp://example.invalid"),
            ),
            "unknownProvider": error(store.upsert_profile, profile("x", "notaharness", login)),
            "workspaceProfileWrongProvider": error(
                store.set_workspace_default_profile, WS_BETA, "grok", "login"
            ),
            "workspaceProfileUnknown": error(store.set_workspace_default_profile, WS_BETA, "claude", "nope"),
            "profiles": [row.to_json() for row in store.list_profiles()],
        }
        self.assertJson(errors, "profile-errors.json")

    def test_retention_days(self) -> None:
        """``settings_retention_days``."""
        store = self.store()
        store.set_retention_days(30)
        store.set_workspace_retention_days(WS_ALPHA, 7)
        store.save()
        self.assertSaved(store, "settings-retention-days.toml")
        store.set_retention_days(None)
        store.reset_workspace_field(WS_ALPHA, "retention_days")
        store.save()
        self.assertSaved(store, "settings-retention-days-cleared.toml")

    def test_workspace_defaults(self) -> None:
        """``settings_workspace_defaults``: the reset leaves an empty ``[general]``."""
        store = self.store()
        store.upsert_profile(profile("work", "claude", keychain("profile.work")))
        store.set_default_workspace(WS_ALPHA)
        store.set_default_session("session-global")
        store.set_workspace_default_session(WS_BETA, "session-beta")
        store.set_workspace_backup_retention(WS_BETA, 5)
        store.set_workspace_default_profile(WS_BETA, "claude", "work")
        store.save()
        self.assertSaved(store, "settings-workspace-defaults.toml")

        store.reset_workspace_default_profile(WS_BETA, "claude")
        store.reset_workspace_field(WS_BETA, "default_session")
        store.set_default_workspace(None)
        store.set_default_session(None)
        store.save()
        self.assertSaved(store, "settings-workspace-defaults-reset.toml")

        store.reset_workspace_field(WS_BETA, "backup_retention")
        store.save()
        self.assertSaved(store, "settings-workspace-defaults-empty.toml")

    def test_harness_model_and_effort(self) -> None:
        """``settings_harness_model_and_effort``, then ``harness-model.json``."""
        store = self.store()
        store.set_harness_default_model("claude", " claude-synthetic-2 ")
        store.set_harness_default_effort("claude", "low")
        store.set_harness_default_model("gemini", None)
        store.set_harness_default_effort("opencode", "")
        store.set_workspace_default_model(WS_ALPHA, "claude", "claude-ws-model")
        store.set_workspace_default_effort(WS_ALPHA, "claude", "max")
        store.set_workspace_default_model(WS_ALPHA, "grok", "grok-ws-model")
        store.save()
        self.assertSaved(store, "settings-harness-model.toml")

        store.reset_workspace_default_model(WS_ALPHA, "claude")
        store.reset_workspace_default_effort(WS_ALPHA, "claude")
        store.save()
        self.assertSaved(store, "settings-harness-model-reset.toml")

        effective = {
            "global": {h: store.effective_harness(None, h).to_json() for h in ("claude", "gemini", "opencode")},
            "workspace": {h: store.effective_harness(WS_ALPHA, h).to_json() for h in ("claude", "grok")},
            "errors": {
                "emptyWorkspaceModel": error(store.set_workspace_default_model, WS_ALPHA, "claude", "  "),
                "emptyWorkspaceEffort": error(store.set_workspace_default_effort, WS_ALPHA, "claude", ""),
                "unknownHarness": error(store.set_harness_default_model, "notaharness", "m"),
            },
        }
        self.assertJson(effective, "harness-model.json")

    def test_embedding_provider(self) -> None:
        """``settings_embedding_provider``."""
        store = self.store()
        store.set_embedding_provider("openai")
        store.save()
        self.assertSaved(store, "settings-embedding-provider.toml")
        self.assertEqual(self.store().snapshot.embedding_provider, "openai")

    def test_effective_source(self) -> None:
        """``populated_store`` and ``settings_effective``."""
        store = self.store()
        store.set_backup_retention(6)
        store.set_default_workspace(WS_ALPHA)
        store.set_default_session("session-global")
        store.set_embedding_provider("openai")
        store.set_retention_days(90)
        store.set_confirm_broadcast(False)
        store.set_tui_high_contrast(True)
        store.upsert_profile(profile("work", "claude", keychain("profile.work")))
        store.upsert_profile(profile("grok-env", "grok", env("XAI_API_KEY")))
        store.set_harness_default_model("claude", "claude-global-model")
        store.set_workspace_backup_retention(WS_ALPHA, 2)
        store.set_workspace_default_session(WS_ALPHA, "session-alpha")
        store.set_workspace_default_profile(WS_ALPHA, "claude", "work")
        store.set_workspace_default_model(WS_ALPHA, "grok", "grok-ws-model")
        store.set_workspace_default_effort(WS_ALPHA, "claude", "high")
        store.set_workspace_retention_days(WS_ALPHA, 14)
        store.set_workspace_confirm_broadcast(WS_ALPHA, True)
        store.set_workspace_sandbox_strictness(WS_ALPHA, "strict")
        store.save()
        self.assertSaved(store, "settings-effective-source.toml")

        reloaded = self.store()
        self.assertEqual(reloaded.load.status, "loaded")
        for workspace in (None, WS_ALPHA):
            self.assertEqual(reloaded.effective(workspace).to_json(), store.effective(workspace).to_json())
        effective = g.load_fixture(AREA, "effective.json")
        self.assertEqual(store.effective(None).to_json(), effective["global"])
        self.assertEqual(store.effective(WS_ALPHA).to_json(), effective["workspace"])

    def test_comments_and_unknown_keys(self) -> None:
        """``settings_comments_and_unknown_keys`` and ``round-trip.json``."""
        source = FIXTURES / "settings-comments-input.toml"
        shutil.copyfile(source, self.home / "settings.toml")
        store = self.store()
        self.assertEqual(store.load.status, "loaded")
        store.set_backup_retention(4)
        store.save()
        self.assertSaved(store, "settings-comments-after-save.toml")

        after = store.path.read_text(encoding="utf-8")
        backups = store.list_backups()
        self.assertRegex(backups[0].name, r"^settings-\d{8}T\d{6}\d{3}Z\.toml$")
        markers = {
            "harnessComment": "# Harness comment.",
            "inlineCommentOnRewrittenValue": "# inline note",
            "orchestrationComment": "# Orchestration comment.",
            "profileComment": "# Profile comment.",
            "storageTableComment": "# Storage comment.",
            "topOfFileComment": "# Top-of-file comment kept by toml_edit.",
            "trailingCommentOnUnknownKey": "# trailing comment",
            "unknownHarnessKey": "future_harness_key",
            "unknownOrchestrationKey": "future_flag",
            "unknownProfileKey": "future_profile_key",
            "unknownStorageKey": "future_storage_key",
            "unknownTable": "[future_table]",
            "unknownTopLevelKey": "future_top_level",
            "unknownWorkspaceKey": "future_workspace_key",
            "workspaceComment": "# Workspace comment.",
        }
        recorded = {
            "input": "settings-comments-input.toml",
            "afterSave": "settings-comments-after-save.toml",
            "change": "set_backup_retention(4) then save()",
            "survives": {key: text in after for key, text in markers.items()},
            "backupCount": len(backups),
            "backupMatchesPreviousFile": backups[0].read_bytes() == source.read_bytes(),
            "backupNamePattern": "settings-backups/settings-<YYYYMMDDTHHMMSS><mmm>Z.toml",
        }
        self.assertJson(recorded, "round-trip.json")

    def test_saved_fixtures_are_a_fixed_point(self) -> None:
        """Opening any file Rust wrote and saving it unchanged gives the same bytes."""
        for path in sorted(FIXTURES.glob("settings-*.toml")):
            if path.name == "settings-comments-input.toml":
                continue  # the one hand-written input: saving adds the missing keys
            with self.subTest(path.name):
                shutil.copyfile(path, self.home / "settings.toml")
                store = self.store()
                self.assertEqual(store.load.status, "loaded")
                store.save()
                self.assertEqual(store.path.read_bytes(), path.read_bytes())


class StandingPolicyTest(GoldenCase):
    def test_standing_policy(self) -> None:
        """``standing_policy``: the wake gate and budgets live in hub.db, not settings.toml."""
        import os
        from unittest import mock

        with mock.patch.dict(os.environ, {"CA_HOME": str(self.home)}):
            settings = self.store()
            with open_hub() as hub:
                default_policy = wakes.get_wake_policy(hub)
                policy = wakes.get_wake_policy(hub)
                policy["default_requires_human_gate"] = False
                wakes.set_wake_policy(hub, policy)
                after_confirm = wakes.get_wake_policy(hub)
                policy = wakes.get_wake_policy(hub)
                policy["allow_auto_wake"] = False
                wakes.set_wake_policy(hub, policy)
                after_auto = wakes.get_wake_policy(hub)
                budgets.set_agent_budget(hub, "agent-beta", 10.5)
                budgets.set_agent_budget(hub, "agent-alpha", 25.0)
                with self.assertRaises(StoreError) as caught:
                    budgets.set_agent_budget(hub, "agent-gamma", 0.0)
                meta_row = hub.conn.execute("SELECT value FROM meta WHERE key = 'wake_policy'").fetchone()[0]
                rows = []
                for row in list_agent_budgets(hub):
                    self.assertTrue(is_rfc3339(row["updated_at"]))
                    rows.append({**row, "updated_at": "<rfc3339>"})
        value = {
            "wakePolicyDefault": default_policy,
            "afterSetConfirmWakesFalse": after_confirm,
            "afterSetAllowAutoWakeFalse": after_auto,
            "metaWakePolicyRow": meta_row,
            "snapshot": {
                "confirm_wakes": after_auto["default_requires_human_gate"],
                "allow_auto_wake": after_auto["allow_auto_wake"],
                "orchestration": settings.effective(None).orchestration.to_json(),
            },
            "agentBudgets": rows,
            "budgetZeroLimitError": str(caught.exception),
            "settingsTomlWritten": (self.home / "settings.toml").exists(),
        }
        self.assertJson(json.loads(json.dumps(value)), "standing-policy.json")


if __name__ == "__main__":
    unittest.main()
