"""The keychain backend through the worker, against the fake keyring (never the real one)."""

from __future__ import annotations

import os

from src.agents import secret, workers
from src.agents.secret.keyring_backend import KEYCHAIN_SERVICE
from test_secret_support import SecretEnv, needs_worker

SYNTHETIC = "synthetic-keychain-value"


@needs_worker
class KeychainTest(SecretEnv):
    def test_set_get_status_delete_through_the_envelope(self) -> None:
        self.use_keychain()
        status = secret.set_secret("OPENAI_API_KEY", SYNTHETIC)
        self.assertEqual((status.source, status.is_set), ("keychain", True))
        self.assertIsInstance(status.updated_at, int)
        stored = self.fake_entries()[f"{KEYCHAIN_SERVICE}\nOPENAI_API_KEY"]
        self.assertEqual(stored, f'{{"secret":"{SYNTHETIC}","updated_at":{status.updated_at}}}')
        self.assertEqual(secret.resolve("OPENAI_API_KEY").expose(), SYNTHETIC)
        self.assertEqual(secret.resolved_source("OPENAI_API_KEY"), "keychain")
        cleared = secret.clear_secret("OPENAI_API_KEY")
        self.assertEqual((cleared.source, cleared.is_set), ("none", False))
        self.assertEqual(self.fake_entries(), {})
        secret.clear_secret("OPENAI_API_KEY")  # idempotent

    def test_a_hand_made_entry_is_the_bare_secret(self) -> None:
        self.use_keychain()
        workers.call("keyring", "set", {"service": KEYCHAIN_SERVICE, "account": "XAI_API_KEY",
                                        "password": "synthetic-bare-value"})
        self.assertEqual(secret.resolve("XAI_API_KEY").expose(), "synthetic-bare-value")
        self.assertEqual(secret.secret_status("XAI_API_KEY"),
                         secret.SecretStatus("XAI_API_KEY", "keychain", True, None))

    def test_a_locked_keychain_is_unavailable(self) -> None:
        self.use_keychain(locked=True)
        with self.assertRaises(secret.SecretError) as ctx:
            secret.set_secret("OPENAI_API_KEY", SYNTHETIC)
        self.assertEqual(str(ctx.exception), "secret store unavailable: keychain refused the request (KeyringLocked)")
        self.assertEqual(secret.secret_status("OPENAI_API_KEY").source, "none")
        os.environ["OPENAI_API_KEY"] = "synthetic-env"
        self.assertEqual(secret.resolve("OPENAI_API_KEY").expose(), "synthetic-env")

    def test_the_probe_picks_the_keychain_only_when_it_answers(self) -> None:
        self.use_keychain()
        del os.environ["CA_SECRET_BACKEND"]
        os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/nonexistent/ca-p10-test-bus"
        self.assertEqual(secret.active_backend().kind(), "keychain")
        secret.reset_probe()
        workers.stop_all()
        os.environ["CA_FAKE_KEYRING_LOCKED"] = "1"
        self.assertEqual(secret.active_backend().kind(), "file")
