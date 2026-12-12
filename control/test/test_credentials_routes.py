"""The credentials family: write-only credential commands and linked accounts.

Ported from ``src-tauri/src/commands/settings/credentials.rs`` ``tests`` and
``crates/hub/src/store/linked_accounts.rs`` ``tests``; the HTTP test runs a real server on
127.0.0.1 port 0.
"""

from __future__ import annotations

import json
import os
from unittest import mock

from src.agents import routes, secret
from src.agents.routes import credentials as family
from src.agents.secret.catalog import CATALOG
from src.agents.settings import credentials, credentials_accounts as accounts
from src.agents.store import open_hub
from src.agents.store.audit import list_settings_audit_events
from src.shared.errors import JobError
from src.shared.request import Request
from support import ServerCase
from test_secret_support import SecretEnv, needs_worker

SYNTHETIC = "synthetic-credential-value-7f3a"


def _row(method: str, path: str):
    return next(r for r in family.ROUTES if (r.method, r.path) == (method, path))


def _post(path: str, body: dict) -> object:
    return _row("POST", path).call(Request(args=(), query={}, json=body))


def _get(path: str, **query: str) -> object:
    result = _row("GET", path).call(Request(args=(), query={k: [v] for k, v in query.items()}))
    json.dumps(result)
    return result


class CredentialNamesTest(SecretEnv):
    def test_rows_are_overseer(self) -> None:
        self.assertEqual([(r.method, r.path, r.role) for r in family.ROUTES], [
            ("GET", "/ca/settings/credentials/fields", routes.OVERSEER),
            ("GET", "/ca/settings/credentials/status", routes.OVERSEER),
            ("POST", "/ca/settings/credentials/set", routes.OVERSEER),
            ("POST", "/ca/settings/credentials/clear", routes.OVERSEER),
            ("GET", "/ca/settings/credentials/accounts", routes.OVERSEER),
            ("POST", "/ca/settings/credentials/accounts/link-cli", routes.OVERSEER),
            ("POST", "/ca/settings/credentials/accounts/unlink", routes.OVERSEER),
        ])
        self.assertTrue(set(family.ROUTES) <= set(routes.all_routes()))

    def test_fields_are_the_catalog_metadata(self) -> None:
        self.assertEqual(_get("/ca/settings/credentials/fields"), [spec.to_json() for spec in CATALOG])

    def test_vault_key_resolves_for_secret_catalog_fields_only(self) -> None:
        # credentials.rs vault_key_resolves_for_secret_catalog_fields_only
        for spec in CATALOG:
            if spec.secret:
                self.assertEqual(credentials.vault_key_for(spec.id), spec.vault_key())

    def test_vault_key_for_configuration_field_returns_error(self) -> None:
        # credentials.rs vault_key_for_configuration_field_returns_error
        with self.assertRaises(JobError) as ctx:
            credentials.vault_key_for("provider.deepseek.base_url")
        self.assertEqual((str(ctx.exception), ctx.exception.status),
                         ("field is configuration, not a credential: provider.deepseek.base_url", 400))

    def test_unknown_fields_fail_before_the_backend(self) -> None:
        # credentials.rs vault_key_for_unknown_id_returns_error, get_status_unknown_field_returns_err,
        # set_credential_unknown_field_returns_err, clear_credential_unknown_field_returns_err
        with mock.patch("src.agents.secret.worker.call", side_effect=AssertionError("backend touched")):
            for call in (lambda: _get("/ca/settings/credentials/status", field_id="no.such.field"),
                         lambda: _post("/ca/settings/credentials/set", {"field_id": "not.a.real.field",
                                                                         "value": "s3cr3t"}),
                         lambda: _post("/ca/settings/credentials/clear", {"field_id": "not.a.real.field"})):
                with self.assertRaises(JobError) as ctx:
                    call()
                self.assertEqual(ctx.exception.status, 404)
                self.assertIn("unknown credential field", str(ctx.exception))

    def test_get_status_known_unset_field_returns_not_set(self) -> None:
        # credentials.rs get_status_known_unset_field_returns_not_set
        self.assertEqual(_get("/ca/settings/credentials/status", field_id="provider.deepseek.api_key"),
                         {"key": "DEEPSEEK_API_KEY", "source": "none", "isSet": False, "updatedAt": None})
        os.environ["DEEPSEEK_API_KEY"] = "synthetic-env"
        self.assertEqual(_get("/ca/settings/credentials/status", field_id="provider.deepseek.api_key")["source"],
                         "env_var")

    def test_body_checks(self) -> None:
        for body, message in (({"value": "x"}, "field_id must be a string"),
                              ({"field_id": "provider.deepseek.api_key"}, "value must be a string"),
                              ({"field_id": "provider.deepseek.api_key", "value": 5}, "value must be a string")):
            with self.assertRaises(JobError) as ctx:
                _post("/ca/settings/credentials/set", body)
            self.assertEqual((str(ctx.exception), ctx.exception.status), (message, 400))
        with self.assertRaises(JobError):
            _get("/ca/settings/credentials/status")


@needs_worker
class CredentialWriteTest(SecretEnv):
    def test_set_status_clear_round_trip_and_audit(self) -> None:
        status = _post("/ca/settings/credentials/set", {"field_id": "provider.deepseek.api_key", "value": SYNTHETIC})
        self.assertEqual((status["key"], status["source"], status["isSet"]), ("DEEPSEEK_API_KEY", "file", True))
        self.assertIsInstance(status["updatedAt"], int)
        self.assertEqual(secret.resolve("DEEPSEEK_API_KEY").expose(), SYNTHETIC)
        self.assertEqual(_get("/ca/settings/credentials/status", field_id="provider.deepseek.api_key"), status)
        cleared = _post("/ca/settings/credentials/clear", {"field_id": "provider.deepseek.api_key"})
        self.assertEqual(cleared, {"key": "DEEPSEEK_API_KEY", "source": "none", "isSet": False, "updatedAt": None})
        with open_hub() as hub:
            rows = list_settings_audit_events(hub.conn)
        self.assertEqual([(r["path"], r["operation"], r["status"]) for r in rows],
                         [("provider.deepseek.api_key", "set", "approved"),
                          ("provider.deepseek.api_key", "clear", "approved")])
        texts = json.dumps(rows)
        self.assertIn("provider.deepseek.api_key", texts)
        self.assertNotIn(SYNTHETIC, texts)
        for path in self.home.rglob("*"):
            if path.is_file():
                self.assertNotIn(SYNTHETIC.encode(), path.read_bytes(), path.name)

    def test_blank_value_is_refused(self) -> None:
        with self.assertRaises(JobError) as ctx:
            _post("/ca/settings/credentials/set", {"field_id": "provider.deepseek.api_key", "value": "   "})
        self.assertEqual((str(ctx.exception), ctx.exception.status),
                         ("invalid credential key: DEEPSEEK_API_KEY: empty value", 400))

    def test_audit_failure_does_not_undo_the_write(self) -> None:
        with mock.patch("src.agents.settings.credentials.record_settings_audit_event",
                        side_effect=RuntimeError("audit down")):
            status = _post("/ca/settings/credentials/set", {"field_id": "provider.openrouter.api_key", "value": SYNTHETIC})
        self.assertTrue(status["isSet"])

    def test_locked_keychain_is_503_without_the_value(self) -> None:
        self.use_keychain(locked=True)
        with self.assertRaises(JobError) as ctx:
            _post("/ca/settings/credentials/set", {"field_id": "provider.deepseek.api_key", "value": SYNTHETIC})
        self.assertEqual(ctx.exception.status, 503)
        self.assertNotIn(SYNTHETIC, str(ctx.exception))


class LinkedAccountTest(SecretEnv):
    def test_linked_accounts_lists_known_providers(self) -> None:
        # credentials.rs linked_accounts_lists_known_providers
        rows = _get("/ca/settings/credentials/accounts")
        self.assertEqual([r["provider"] for r in rows],
                         ["openai", "anthropic", "google", "deepseek", "meta", "xai", "mistral", "perplexity"])
        self.assertEqual(rows[0], {"provider": "openai", "externalLabel": None, "connectionKind": "oauth_device",
                                   "isLinked": False, "linkedAt": None, "source": "none"})

    def test_link_and_unlink_account_cli_round_trip(self) -> None:
        # credentials.rs link_and_unlink_account_cli_round_trip
        linked = _post("/ca/settings/credentials/accounts/link-cli",
                       {"provider": " Anthropic ", "external_label": " test-user "})
        self.assertEqual({k: linked[k] for k in ("provider", "externalLabel", "connectionKind", "isLinked", "source")},
                         {"provider": "anthropic", "externalLabel": "test-user", "connectionKind": "vendor_cli_login",
                          "isLinked": True, "source": "vendor_cli"})
        found = next(r for r in _get("/ca/settings/credentials/accounts") if r["provider"] == "anthropic")
        self.assertEqual((found["isLinked"], found["externalLabel"]), (True, "test-user"))
        self.assertIsInstance(found["linkedAt"], int)
        self.assertIs(_post("/ca/settings/credentials/accounts/unlink", {"provider": "anthropic"}), True)
        found = next(r for r in _get("/ca/settings/credentials/accounts") if r["provider"] == "anthropic")
        self.assertFalse(found["isLinked"])
        self.assertIs(_post("/ca/settings/credentials/accounts/unlink", {"provider": "anthropic"}), False)
        with open_hub() as hub:
            texts = json.dumps(list_settings_audit_events(hub.conn))
        self.assertIn("account.anthropic", texts)

    def test_refusals(self) -> None:
        for body, message in (({"provider": "myspace"}, "unsupported account provider"),
                              ({"provider": "openai", "external_label": "a\u0007b"}, "invalid external account label"),
                              ({"provider": "openai", "external_label": "é" * 129},
                               "invalid external account label")):
            with self.assertRaises(JobError) as ctx:
                _post("/ca/settings/credentials/accounts/link-cli", body)
            self.assertEqual((str(ctx.exception), ctx.exception.status), (message, 400))
        with self.assertRaises(JobError):
            _post("/ca/settings/credentials/accounts/unlink", {"provider": "myspace"})
        blank = _post("/ca/settings/credentials/accounts/link-cli", {"provider": "openai", "external_label": "  "})
        self.assertIsNone(blank["externalLabel"])

    def test_store_link_and_unlink(self) -> None:
        # linked_accounts.rs can_link_and_list_accounts, can_unlink_account
        with open_hub() as hub:
            self.assertEqual(accounts.list_linked_accounts(hub.conn, "local"), [])
            accounts.link_account(hub.conn, "local", "anthropic", "claude-pro@example.com", "vendor_cli_login", None)
            rows = accounts.list_linked_accounts(hub.conn, "local")
            self.assertEqual([(r["provider"], r["external_label"], r["connection_kind"]) for r in rows],
                             [("anthropic", "claude-pro@example.com", "vendor_cli_login")])
            self.assertEqual(accounts.get_linked_account(hub.conn, "local", "anthropic")["provider"], "anthropic")
            accounts.link_account(hub.conn, "local", "openai", None, "oauth_device", None)
            self.assertTrue(accounts.unlink_account(hub.conn, "local", "openai"))
            self.assertFalse(accounts.unlink_account(hub.conn, "local", "openai"))
            with self.assertRaises(Exception) as ctx:
                accounts.link_account(hub.conn, " ", "openai", None, "oauth_device", None)
            self.assertEqual(str(ctx.exception), "invalid argument: owner and provider must not be empty")

    def test_unknown_provider_rows_follow_the_known_ones(self) -> None:
        with open_hub() as hub:
            accounts.link_account(hub.conn, "local", "aaa-custom", None, "oauth_device", "TOKEN_REF_KEY")
        rows = _get("/ca/settings/credentials/accounts")
        self.assertEqual(rows[-1], {"provider": "aaa-custom", "externalLabel": None, "connectionKind": "oauth_device",
                                    "isLinked": True, "linkedAt": rows[-1]["linkedAt"], "source": "vault"})


@needs_worker
class UnlinkClearsTokenTest(SecretEnv):
    def test_unlink_clears_the_token_ref_secret(self) -> None:
        secret.set_secret("account.openai.token", SYNTHETIC)
        with open_hub() as hub:
            accounts.link_account(hub.conn, "local", "openai", None, "oauth_device", "account.openai.token")
        self.assertEqual(next(r for r in _get("/ca/settings/credentials/accounts")
                              if r["provider"] == "openai")["source"], "vault")
        self.assertIs(_post("/ca/settings/credentials/accounts/unlink", {"provider": "OpenAI"}), True)
        self.assertIsNone(secret.resolve("account.openai.token"))


@needs_worker
class CredentialHttpTest(SecretEnv, ServerCase):
    def test_set_over_http_never_echoes_the_value(self) -> None:
        self.start(rows=family.ROUTES)
        status, _, payload = self.call("POST", "/ca/settings/credentials/set",
                                       {"field_id": "provider.deepseek.api_key", "value": SYNTHETIC})
        self.assertEqual((status, payload["isSet"], payload["source"]), (200, True, "file"))
        self.assertNotIn(SYNTHETIC, json.dumps(payload))
        status, _, payload = self.call("GET", "/ca/settings/credentials/status?field_id=provider.deepseek.api_key")
        self.assertEqual((status, payload["isSet"]), (200, True))
        status, _, payload = self.call("POST", "/ca/settings/credentials/set",
                                       {"field_id": "nope", "value": SYNTHETIC})
        self.assertEqual(status, 404)
        self.assertNotIn(SYNTHETIC, json.dumps(payload))
        for path in self.home.rglob("*"):
            if path.is_file():
                self.assertNotIn(SYNTHETIC.encode(), path.read_bytes(), str(path.relative_to(self.home)))

    def test_falsy_answers_survive_the_server(self) -> None:
        self.start(rows=family.ROUTES)
        status, _, payload = self.call("POST", "/ca/settings/credentials/accounts/unlink", {"provider": "openai"})
        self.assertEqual((status, payload), (200, False))
        status, _, payload = self.call("POST", "/ca/settings/credentials/accounts/link-cli", {"provider": "nope"})
        self.assertEqual((status, payload), (400, {"error": "unsupported account provider"}))
