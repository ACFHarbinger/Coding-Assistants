"""Secret resolution, key validation, envelopes and the catalog, with no worker.

Ported from ``crates/hub/src/secret/mod.rs`` ``tests``, ``string.rs`` ``tests``,
``keyring_backend.rs`` ``tests`` and ``catalog_tests.rs``.
"""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from src.agents import secret
from src.agents.secret import catalog, endpoint, typed_json
from src.agents.secret.file_backend import entries_text, parse_entries, with_extension
from src.agents.secret.keyring_backend import envelope_text, parse_envelope
from src.agents.secret.string import SecretString
from test_secret_support import SecretEnv


class MockBackend:
    """In memory, so resolver tests touch neither the keychain nor the environment."""

    def __init__(self, kind: str, entries: dict | None = None) -> None:
        self._kind = kind
        self.entries = dict(entries or {})

    def kind(self) -> str:
        return self._kind

    def available(self) -> bool:
        return True

    def set(self, key: str, value: str) -> None:
        self.entries[key] = value

    def get(self, key: str) -> SecretString | None:
        return SecretString(self.entries[key]) if key in self.entries else None

    def delete(self, key: str) -> None:
        self.entries.pop(key, None)

    def status(self, key: str) -> tuple[bool, int | None]:
        return (True, 1_725_000_000) if key in self.entries else (False, None)


class BrokenBackend(MockBackend):
    def get(self, key: str) -> SecretString | None:
        raise secret.SecretError("backend", "boom")

    def status(self, key: str) -> tuple[bool, int | None]:
        raise secret.SecretError("unavailable", "locked")


class ResolveTest(unittest.TestCase):
    def test_backend_entry_wins_over_the_environment(self) -> None:
        # mod.rs backend_entry_wins_over_the_environment
        backend = MockBackend(secret.KEYCHAIN, {"K": "from-vault"})
        self.assertEqual(secret.resolve_with(backend, lambda _k: "from-env", "K").expose(), "from-vault")

    def test_environment_is_the_fallback_when_the_backend_is_empty(self) -> None:
        # mod.rs environment_is_the_fallback_when_the_backend_is_empty
        backend = MockBackend(secret.KEYCHAIN)
        found = secret.resolve_with(backend, lambda k: "from-env" if k == "K" else None, "K")
        self.assertEqual(found.expose(), "from-env")

    def test_a_blank_value_on_either_side_is_treated_as_absent(self) -> None:
        # mod.rs a_blank_value_on_either_side_is_treated_as_absent
        backend = MockBackend(secret.KEYCHAIN, {"K": "   "})
        self.assertIsNone(secret.resolve_with(backend, lambda _k: "  ", "K"))
        self.assertEqual(secret.resolve_with(backend, lambda _k: "real", "K").expose(), "real")

    def test_nothing_anywhere_resolves_to_none(self) -> None:
        # mod.rs nothing_anywhere_resolves_to_none
        self.assertIsNone(secret.resolve_with(MockBackend(secret.FILE), lambda _k: None, "K"))

    def test_a_backend_error_falls_back_to_the_environment(self) -> None:
        self.assertEqual(secret.resolve_with(BrokenBackend(secret.KEYCHAIN), lambda _k: "env", "K").expose(), "env")

    def test_status_from_reads_backend_then_environment(self) -> None:
        backend = MockBackend(secret.FILE, {"K": "v"})
        self.assertEqual(secret.status_from(backend, "K"), secret.SecretStatus("K", "file", True, 1_725_000_000))
        with mock.patch.dict(os.environ, {"CA_P10_STATUS_ENV": "  x "}):
            self.assertEqual(secret.status_from(BrokenBackend(secret.KEYCHAIN), "CA_P10_STATUS_ENV"),
                             secret.SecretStatus("CA_P10_STATUS_ENV", "env_var", True, None))
        with mock.patch.dict(os.environ, {"CA_P10_STATUS_ENV": "   "}):
            self.assertEqual(secret.status_from(MockBackend(secret.FILE), "CA_P10_STATUS_ENV"),
                             secret.SecretStatus("CA_P10_STATUS_ENV", "none", False, None))

    def test_status_json_is_camel_case(self) -> None:
        self.assertEqual(secret.SecretStatus("K", "file", True, 5).to_json(),
                         {"key": "K", "source": "file", "isSet": True, "updatedAt": 5})


class KeyTest(unittest.TestCase):
    def test_key_validation_bounds_the_namespace(self) -> None:
        # mod.rs key_validation_bounds_the_namespace
        for good in ("DEEPSEEK_API_KEY", "provider.deepseek.api_key", "mcp:perplexity-web", "x" * 128):
            secret.validate_key(good)
        for bad in ("", "has space", "evil/../path", "back\\slash", "x" * 129, "é", "k٣"):
            with self.assertRaises(secret.SecretError) as ctx:
                secret.validate_key(bad)
            self.assertEqual(ctx.exception.kind, "invalid_key")
            self.assertEqual(str(ctx.exception), f"invalid credential key: {bad}")

    def test_error_display_matches_rust(self) -> None:
        self.assertEqual(str(secret.SecretError("unavailable", "x")), "secret store unavailable: x")
        self.assertEqual(str(secret.SecretError("backend", "x")), "secret store error: x")
        self.assertEqual(secret.SecretError("unavailable", "x").job_error().status, 503)


class SecretStringTest(unittest.TestCase):
    def test_debug_is_redacted(self) -> None:
        # string.rs debug_is_redacted
        value = SecretString("synthetic-live-abcdef123456")
        for text in (repr(value), str(value), f"{value}", f"{value!r}", f"{[value]}"):
            self.assertNotIn("abcdef", text)
        self.assertEqual(repr(value), "SecretString(***)")
        with self.assertRaises(TypeError):
            json.dumps(value)

    def test_expose_returns_the_value_and_is_empty_detects_blank(self) -> None:
        # string.rs expose_returns_the_value_and_is_empty_detects_blank
        self.assertEqual(SecretString("v").expose(), "v")
        self.assertTrue(SecretString("   ").is_empty())
        self.assertTrue(SecretString("　").is_empty())  # Rust trim is Unicode White_Space
        self.assertFalse(SecretString("\x1f").is_empty())  # Python's strip would remove U+001F
        self.assertFalse(SecretString("x").is_empty())


class EnvelopeTest(unittest.TestCase):
    def test_envelope_round_trips_and_tolerates_a_bare_secret(self) -> None:
        # keyring_backend.rs envelope_round_trips_and_tolerates_a_bare_secret
        self.assertEqual(parse_envelope(envelope_text("sk-1", 1_725_000_000)), ("sk-1", 1_725_000_000))
        self.assertEqual(parse_envelope("plain-api-key"), ("plain-api-key", None))

    def test_typed_reads_fall_back_to_the_bare_secret(self) -> None:
        for raw in ('{"secret":1}', '{"secret":"a","updated_at":1.0}', '{"secret":"a","updated_at":true}',
                    '{"secret":"a","secret":"b"}', '{"secret":"a","updated_at":9223372036854775808}',
                    '{"secret":"a"} x', '[]', '["a",1,2]', '{"secret":"\\ud800"}'):
            self.assertEqual(parse_envelope(raw), (raw, None), raw)
        self.assertEqual(parse_envelope('["a"]'), ("a", None))  # serde reads a struct from an array
        self.assertEqual(parse_envelope('{"updated_at":-1,"secret":"a","x":1,"x":2}'), ("a", -1))

    def test_write_side_escapes_as_serde(self) -> None:
        self.assertEqual(envelope_text('q"\\\n\x01é', None), '{"secret":"q\\"\\\\\\n\\u0001é","updated_at":null}')


class VaultTextTest(unittest.TestCase):
    def test_entries_round_trip_in_read_order(self) -> None:
        text = '{"B":{"secret":"x","updated_at":2},"A":{"secret":"y","updated_at":null}}'
        self.assertEqual(entries_text(parse_entries(text)), text)
        self.assertEqual(parse_entries('{"A":{"secret":"y"}}'), {"A": ("y", None)})
        for bad in ('[]', '{"A":{}}', '{"A":{"secret":"y","secret":"z"}}', '{"A":"y"}'):
            with self.assertRaises(ValueError):
                parse_entries(bad)

    def test_with_extension_matches_rust(self) -> None:
        from pathlib import Path
        self.assertEqual(with_extension(Path("/d/secrets.vault"), "tmp.u").name, "secrets.tmp.u")
        self.assertEqual(with_extension(Path("/d/.vault_seed"), "tmp.u").name, ".vault_seed.tmp.u")
        self.assertEqual(with_extension(Path("/d/a.b.c"), "tmp.u").name, "a.b.tmp.u")

    def test_typed_json_refuses_serde_errors(self) -> None:
        for bad in ('{"a":NaN}', '{"a":1e400}', '"\\udc00"'):
            with self.assertRaises(ValueError):
                typed_json.pairs(bad)


class BackendSelectionTest(SecretEnv):
    def test_file_backend_is_available_and_forced_by_env(self) -> None:
        # mod.rs file_backend_is_available_and_forced_by_env
        self.assertTrue(secret.FileBackend().available())
        self.assertEqual(secret.FileBackend().kind(), "file")
        self.assertEqual(secret.active_backend().kind(), "file")
        os.environ["CA_SECRET_BACKEND"] = "keychain"
        self.assertEqual(secret.active_backend().kind(), "keychain")

    def test_without_a_session_bus_the_keychain_is_not_probed(self) -> None:
        # keyring_backend.rs available_never_panics_without_a_session_keychain
        del os.environ["CA_SECRET_BACKEND"]
        with mock.patch("src.agents.secret.worker.call", side_effect=AssertionError("probed")):
            self.assertFalse(secret.KeyringBackend().available())
            self.assertEqual(secret.active_backend().kind(), "file")

    def test_the_probe_is_cached_per_process(self) -> None:
        del os.environ["CA_SECRET_BACKEND"]
        os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/nonexistent/ca-p10-test-bus"
        calls = []
        with mock.patch("src.agents.secret.worker.call",
                        side_effect=lambda m, p: calls.append(m) or {"available": True}):
            self.assertEqual(secret.active_backend().kind(), "keychain")
            self.assertEqual(secret.active_backend().kind(), "keychain")
        self.assertEqual(calls, ["probe"])
        secret.reset_probe()
        with mock.patch("src.agents.secret.worker.call", side_effect=lambda m, p: {"available": False}):
            self.assertEqual(secret.active_backend().kind(), "file")

    def test_unknown_key_status_is_not_set_and_never_errors(self) -> None:
        # mod.rs unknown_key_status_is_not_set_and_never_errors
        status = secret.secret_status("CA_P12_DEFINITELY_UNSET_KEY")
        self.assertEqual(status, secret.SecretStatus("CA_P12_DEFINITELY_UNSET_KEY", "none", False, None))
        self.assertEqual(secret.secret_status("bad key"), secret.SecretStatus("bad key", "none", False, None))

    def test_blank_values_are_refused_before_the_backend(self) -> None:
        with mock.patch("src.agents.secret.worker.call", side_effect=AssertionError("backend touched")):
            with self.assertRaises(secret.SecretError) as ctx:
                secret.set_secret("DEEPSEEK_API_KEY", " \t ")
            self.assertEqual(str(ctx.exception), "invalid credential key: DEEPSEEK_API_KEY: empty value")
            with self.assertRaises(secret.SecretError):
                secret.set_secret("bad key", "synthetic-value")


class CatalogTest(unittest.TestCase):
    def test_catalog_ids_are_unique_and_valid(self) -> None:
        # catalog_tests.rs catalog_ids_are_unique_and_valid
        ids = [spec.id for spec in catalog.CATALOG]
        self.assertEqual(len(ids), len(set(ids)))
        for spec in catalog.CATALOG:
            secret.validate_key(spec.id)
            self.assertTrue(spec.id.startswith(spec.owner_kind), spec.id)
            self.assertIn(spec.owner_kind, catalog.OWNER_KINDS)
            self.assertIn(spec.scope, catalog.SCOPES)

    def test_catalog_fields_have_non_empty_metadata(self) -> None:
        # catalog_tests.rs catalog_fields_have_non_empty_metadata
        for spec in catalog.CATALOG:
            self.assertTrue(spec.display_name.strip() and spec.owner_key.strip(), spec.id)

    def test_catalog_env_vars_are_consistent_and_valid(self) -> None:
        # catalog_tests.rs catalog_env_vars_are_consistent_and_valid
        for spec in catalog.CATALOG:
            if spec.env_var is not None:
                secret.validate_key(spec.env_var)
                self.assertRegex(spec.env_var, r"\A[A-Z0-9_]+\Z")

    def test_catalog_accessors_find_expected_fields(self) -> None:
        # catalog_tests.rs catalog_accessors_find_expected_fields
        deepseek = catalog.field("provider.deepseek.api_key")
        self.assertEqual((deepseek.owner_kind, deepseek.owner_key, deepseek.env_var, deepseek.secret,
                          deepseek.scope, deepseek.vault_key()),
                         ("provider", "deepseek", "DEEPSEEK_API_KEY", True, "global", "DEEPSEEK_API_KEY"))
        self.assertIsNone(catalog.field("non_existent_field_id"))
        self.assertEqual({f.id for f in catalog.fields_for("provider", "deepseek")},
                         {"provider.deepseek.api_key", "provider.deepseek.base_url", "provider.deepseek.model"})
        self.assertTrue(all(f.owner_kind == "provider" for f in catalog.fields_by_owner_kind("provider")))
        secrets = {f.id for f in catalog.secret_fields()}
        for wanted in ("provider.deepseek.api_key", "provider.openrouter.api_key", "provider.grok-bot.api_key",
                       "harness.cursor.login_token", "mcp.perplexity.api_key", "tool.telegram.bot_token",
                       "tool.tcp.auth_token", "tool.sync.google_refresh_token",
                       "tool.sync.firebase_refresh_token", "tool.sync.firebase_api_key"):
            self.assertIn(wanted, secrets)
        self.assertEqual(len(catalog.fields_for("provider", "openrouter")), 3)
        self.assertEqual(len(catalog.fields_for("provider", "grok-bot")), 2)
        bucket = catalog.field("tool.sync.firebase_storage_bucket")
        self.assertEqual((bucket.env_var, bucket.secret), ("FIREBASE_STORAGE_BUCKET", False))
        self.assertEqual(catalog.field_by_env_var("DEEPSEEK_API_KEY").id, "provider.deepseek.api_key")
        self.assertIsNone(catalog.field_by_env_var("NON_EXISTENT_VAR"))

    def test_external_mcp_catalog_consistency(self) -> None:
        # catalog_tests.rs external_mcp_catalog_consistency
        from src.agents.mcp_config import external
        for server in external.CATALOG:
            if server.auth.kind == "api_key":
                found = catalog.field_by_env_var(server.auth.env_var)
                self.assertIsNotNone(found, server.key)
                self.assertEqual((found.owner_kind, found.owner_key, found.secret), ("mcp", server.key, True))
            elif server.auth.kind == "session_login":
                fields = catalog.fields_for("mcp", server.key)
                self.assertTrue(fields, server.key)
                self.assertTrue(any(not f.secret for f in fields), server.key)

    def test_vault_key_fallback_works_when_no_env_var(self) -> None:
        # catalog_tests.rs vault_key_fallback_works_when_no_env_var
        self.assertEqual(catalog.field("harness.muse.model").vault_key(), "harness.muse.model")

    def test_field_spec_serde_camel_case_serialization(self) -> None:
        # catalog_tests.rs field_spec_serde_camel_case_serialization
        row = catalog.field("provider.deepseek.api_key").to_json()
        self.assertEqual(list(row), ["id", "displayName", "ownerKind", "ownerKey", "envVar", "secret",
                                     "scope", "docsUrl", "notes"])
        self.assertEqual(row["ownerKind"], "provider")


class FnvTest(unittest.TestCase):
    def test_fnv1a64_known_vectors(self) -> None:
        self.assertEqual(endpoint.fnv1a64(b""), 0xCBF29CE484222325)
        self.assertEqual(endpoint.fnv1a64(b"a"), 0xAF63DC4C8601EC8C)
        self.assertEqual(endpoint.fnv1a64(b"foobar"), 0x85944171F73967E8)


if __name__ == "__main__":
    unittest.main()
