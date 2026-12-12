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


LEAKED = "synthetic-leak-canary-7731"


@needs_worker
class KeychainSafetyTest(SecretEnv):
    """Backend faults whose own text quotes the secret (fidelity review, fix round 1)."""

    def _files_hold(self, value: str) -> list[str]:
        workers.stop_all()  # flush and close the worker log
        needle = value.encode("utf-8")
        return [str(path) for path in self.home.rglob("*") if path.is_file() and needle in path.read_bytes()]

    def test_a_backend_error_that_quotes_the_password_reaches_no_reply_and_no_file(self) -> None:
        for call in ("set", "get", "delete"):
            with self.subTest(call=call):
                self.seed_fake_items(f"{KEYCHAIN_SERVICE}\nOPENAI_API_KEY", LEAKED)
                os.environ["CA_FAKE_KEYRING_LEAKY"] = call
                self.use_keychain()
                with self.assertRaises(secret.SecretError) as ctx:
                    if call == "get":
                        secret.active_backend().get("OPENAI_API_KEY")
                    elif call == "set":
                        secret.set_secret("OPENAI_API_KEY", LEAKED)
                    else:
                        secret.clear_secret("OPENAI_API_KEY")
                self.assertFalse(self._files_hold(LEAKED), f"the secret reached a file under CA_HOME ({call})")
                self.assertFalse(LEAKED in str(ctx.exception), "the secret reached the reply")
                self.assertEqual(str(ctx.exception),
                                 "secret store unavailable: keychain refused the request (RuntimeError)")
                os.environ.pop("CA_FAKE_KEYRING_LEAKY")
                self.keyring_file.unlink(missing_ok=True)

    def test_a_failed_set_keeps_the_old_value(self) -> None:
        # Rust's set writes in place, so a refused write leaves the old secret readable.
        self.seed_fake_items(f"{KEYCHAIN_SERVICE}\nOPENAI_API_KEY", '{"secret":"synthetic-old","updated_at":1}')
        os.environ["CA_FAKE_KEYRING_LEAKY"] = "set-once"
        self.use_keychain()
        with self.assertRaises(secret.SecretError) as ctx:
            secret.set_secret("OPENAI_API_KEY", LEAKED)
        self.assertFalse(LEAKED in str(ctx.exception), "the secret reached the reply")
        self.assertEqual(secret.resolve("OPENAI_API_KEY").expose(), "synthetic-old")
        self.assertFalse(self._files_hold(LEAKED), "the secret reached a file under CA_HOME")

    def test_a_fault_below_keyring_reads_as_unavailable(self) -> None:
        # keyring_backend.rs available(): only NoStorageAccess / PlatformFailure say "no".
        self.seed_fake_items(f"{KEYCHAIN_SERVICE}\n__ca_probe__", LEAKED)
        os.environ["CA_FAKE_KEYRING_LEAKY"] = "get"
        self.use_keychain()
        self.assertEqual(workers.call("keyring", "probe", {"service": KEYCHAIN_SERVICE, "account": "__ca_probe__"}),
                         {"available": False})
        self.assertEqual(secret.active_backend().status("OPENAI_API_KEY"), (False, None))
        self.assertFalse(self._files_hold(LEAKED), "the probe value reached a file under CA_HOME")


@needs_worker
class KeychainDuplicateTest(SecretEnv):
    """Secret Service can hold a Rust-written and a Python-written item for one key (fidelity
    review, fix round 1): set must not leave the stale one, and clear must remove both."""

    KEY = f"{KEYCHAIN_SERVICE}\nOPENAI_API_KEY"

    def test_set_over_a_rust_written_item_leaves_one_item_with_the_new_value(self) -> None:
        self.seed_fake_items(self.KEY, '{"secret":"synthetic-rust-old","updated_at":1}')
        os.environ["CA_FAKE_KEYRING_APPEND"] = "1"  # a set adds an item, as Python over Rust's does
        self.use_keychain()
        secret.set_secret("OPENAI_API_KEY", SYNTHETIC)
        self.assertEqual(secret.resolve("OPENAI_API_KEY").expose(), SYNTHETIC)
        self.assertIsInstance(self.fake_entries()[self.KEY], str, "one item left for the key")

    def test_clear_removes_every_item_for_the_key(self) -> None:
        self.seed_fake_items(self.KEY, "synthetic-rust-old", "synthetic-python-old")
        self.use_keychain()
        cleared = secret.clear_secret("OPENAI_API_KEY")
        self.assertEqual((cleared.source, cleared.is_set), ("none", False))
        self.assertEqual(self.fake_entries(), {})
