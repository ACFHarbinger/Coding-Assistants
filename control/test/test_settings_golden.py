"""Settings read side against fixtures/golden/keyring_settings (recorded from Rust).

The recorder is ``crates/hub/src/golden_rec/keyring_settings.rs``. Its JSON is
``serde_json::to_string_pretty`` with sorted keys and a trailing newline; ``_text``
below writes the same. Each test rebuilds the recorder's value from the
``settings-*.toml`` file Rust saved at that point and compares the text.
"""

from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from src.agents.settings import ProviderProfile, SecretReference, SettingsError, SettingsStore
from src.agents.settings.validation import validate_profile

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "golden" / "keyring_settings"
WS_ALPHA = "/work/alpha"
WS_BETA = "/work/beta"


def _text(value: object) -> str:
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _error(fn, *args) -> str:
    try:
        fn(*args)
    except SettingsError as err:
        return str(err)
    raise AssertionError(f"{fn.__name__}{args} did not refuse")


def _profile(name: str, provider: str, secret: SecretReference) -> ProviderProfile:
    """The recorder's ``profile()`` helper."""
    return ProviderProfile(
        name, provider, f"{provider}-synthetic-model", "https://api.example.invalid/v1", secret
    )


class GoldenSettingsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def open_copy(self, fixture: str) -> SettingsStore:
        """Open a copy of a fixture as ``settings.toml`` in a temp home."""
        target = self.home / "settings.toml"
        shutil.copyfile(FIXTURES / fixture, target)
        store = SettingsStore.open(target)
        self.assertEqual(store.load.to_json(), {"status": "loaded"}, fixture)
        return store

    def test_effective(self) -> None:
        store = self.open_copy("settings-effective-source.toml")
        value = {
            "source": "settings-effective-source.toml",
            "global": store.effective(None).to_json(),
            "workspace": store.effective(WS_ALPHA).to_json(),
            "unknownWorkspace": store.effective("/work/unknown").to_json(),
            "missingFile": SettingsStore.open(self.home / "empty" / "settings.toml")
            .effective(None)
            .to_json(),
        }
        self.assertEqual(_text(value), _fixture("effective.json"))

    def test_harness_model(self) -> None:
        store = self.open_copy("settings-harness-model-reset.toml")
        value = {
            "global": {
                h: store.effective_harness(None, h).to_json()
                for h in ("claude", "gemini", "opencode")
            },
            "workspace": {
                h: store.effective_harness(WS_ALPHA, h).to_json() for h in ("claude", "grok")
            },
            "errors": {
                "emptyWorkspaceModel": _error(
                    store.check_workspace_default_value, WS_ALPHA, "claude", "  ", "model"
                ),
                "emptyWorkspaceEffort": _error(
                    store.check_workspace_default_value, WS_ALPHA, "claude", "", "effort"
                ),
                "unknownHarness": _error(store.harness_settings, "notaharness"),
            },
        }
        self.assertEqual(_text(value), _fixture("harness-model.json"))

    def test_profile_errors(self) -> None:
        store = self.open_copy("settings-profiles-remove.toml")
        login = SecretReference("provider_login")
        ftp = ProviderProfile(
            "ftp", "claude", "claude-synthetic-model", "ftp://example.invalid", login
        )
        value = {
            "renameToExisting": _error(store.check_rename_profile, "work-renamed", "login"),
            "renameUnknown": _error(store.check_rename_profile, "nope", "other"),
            "removeUnknown": _error(store.check_remove_profile, "nope"),
            "nameWithSpace": _error(validate_profile, _profile("has space", "claude", login)),
            "secretLookingName": _error(validate_profile, _profile("sk-live", "claude", login)),
            "envVarValueNotName": _error(
                validate_profile,
                _profile("bad-env", "claude", SecretReference("env_var", "not a name")),
            ),
            "keychainTokenEquals": _error(
                validate_profile,
                _profile("bad-kc", "claude", SecretReference("keychain", "token=abc")),
            ),
            "baseUrlNotHttp": _error(validate_profile, ftp),
            "unknownProvider": _error(validate_profile, _profile("x", "notaharness", login)),
            "workspaceProfileWrongProvider": _error(
                store.check_workspace_default_profile, WS_BETA, "grok", "login"
            ),
            "workspaceProfileUnknown": _error(
                store.check_workspace_default_profile, WS_BETA, "claude", "nope"
            ),
            "profiles": [p.to_json() for p in store.list_profiles()],
        }
        self.assertEqual(_text(value), _fixture("profile-errors.json"))

    def test_load_errors(self) -> None:
        """Each case's ``load`` status. ``save``, ``afterSave`` and ``quarantine`` are lane P10."""
        recorded = json.loads(_fixture("load-errors.json"))["cases"]
        expected, actual = [], []
        for case in recorded:
            expected.append({k: case[k] for k in ("name", "input", "load")})
            with tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp) / "settings.toml"
                if case["input"] is None:  # unreadable_is_a_directory
                    target.mkdir()
                else:
                    target.write_bytes(case["input"].encode("utf-8"))
                load = SettingsStore.open(target).load.to_json()
                if case["input"] is not None:
                    self.assertEqual(
                        target.read_bytes(), case["input"].encode("utf-8"), "load never writes"
                    )
            actual.append({"name": case["name"], "input": case["input"], "load": load})
        self.assertEqual(len(actual), 39)
        self.assertEqual(_text(actual), _text(expected))

    def test_every_rust_written_file_loads(self) -> None:
        names = sorted(p.name for p in FIXTURES.glob("settings-*.toml"))
        self.assertEqual(len(names), 17)
        for name in names:
            with self.subTest(name):
                store = self.open_copy(name)
                json.dumps(store.effective(WS_ALPHA).to_json())

    def test_fresh_default_file_equals_missing_file(self) -> None:
        loaded = self.open_copy("settings-default.toml").effective(None)
        missing = SettingsStore.open(self.home / "none.toml")
        self.assertEqual(missing.load.to_json(), {"status": "missing"})
        self.assertEqual(loaded, missing.effective(None))

    def test_setter_results_read_back(self) -> None:
        """What each setter family left in the file, read back."""
        orch = self.open_copy("settings-orchestration.toml").effective(WS_ALPHA).orchestration
        self.assertEqual(
            (orch.sandbox_strictness, orch.sandbox_strictness_status), ("permissive", "override")
        )
        self.assertEqual(
            (orch.memory_recall_limit, orch.memory_recall_limit_status), (3, "override")
        )
        self.assertEqual(
            (orch.scorecard_visibility, orch.quota_auto_refresh_interval_secs), ("all_agents", 600)
        )
        self.assertTrue(orch.a2a_enabled and orch.quota_auto_refresh_enabled)
        self.assertFalse(orch.allow_metered_quota_probes)

        self.assertEqual(
            self.open_copy("settings-embedding-provider.toml").snapshot.embedding_provider, "openai"
        )

        days = self.open_copy("settings-retention-days.toml").effective(WS_ALPHA).orchestration
        self.assertEqual((days.retention_days, days.retention_days_status), (7, "override"))
        cleared = self.open_copy("settings-retention-days-cleared.toml")
        self.assertEqual(cleared.effective(WS_ALPHA).orchestration.retention_days, None)
        self.assertEqual(cleared.workspaces, {})

        harness = self.open_copy("settings-harness.toml")
        claude = harness.harness_settings("claude")
        self.assertEqual(
            (claude.executable, claude.workdir, claude.capture_polling),
            ("/opt/synthetic/bin/claude", WS_ALPHA, False),
        )
        gemini = harness.harness_settings("gemini")
        self.assertEqual(
            (gemini.inject_permission, gemini.default_model), (False, "gemini-3.7-flash-medium")
        )

        beta = self.open_copy("settings-workspace-defaults.toml").effective(WS_BETA)
        self.assertEqual((beta.backup_retention, beta.default_session), (5, "session-beta"))
        self.assertEqual(beta.harnesses[0].default_profile_badge, "Stored in System Keychain")
        reset = self.open_copy("settings-workspace-defaults-reset.toml")
        self.assertEqual(reset.effective(WS_BETA).default_session, None)
        self.assertEqual(self.open_copy("settings-workspace-defaults-empty.toml").workspaces, {})

        upsert = self.open_copy("settings-profiles-upsert.toml")
        self.assertEqual([p.name for p in upsert.list_profiles()], ["grok-env", "login", "work"])
        renamed = self.open_copy("settings-profiles-rename.toml")
        self.assertEqual(
            renamed.workspaces[WS_ALPHA].default_profiles,
            {"claude": "work-renamed", "grok": "grok-env"},
        )

    def test_unknown_keys_are_kept_but_not_surfaced(self) -> None:
        store = self.open_copy("settings-comments-input.toml")
        self.assertEqual(store.document["future_top_level"], "kept")
        self.assertEqual(store.document["future_table"], {"answer": 42})
        self.assertTrue(store.document["orchestration"]["future_flag"])
        self.assertNotIn("future", json.dumps(store.effective(WS_ALPHA).to_json()))
        self.assertEqual(store.effective(WS_ALPHA).backup_retention, 2)


if __name__ == "__main__":
    unittest.main()
