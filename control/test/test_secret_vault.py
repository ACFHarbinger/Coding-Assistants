"""The file vault through the ``keyring`` worker, ported from
``crates/hub/src/secret/file_backend_tests.rs``."""

from __future__ import annotations

import os
import stat

from src.agents import secret
from src.agents.secret.file_backend import FileBackend
from src.agents.secret.file_crypto import HEADER_LEN, TAG_LEN
from test_secret_support import SecretEnv, needs_worker

SYNTHETIC = "synthetic-vault-value"


@needs_worker
class FileVaultTest(SecretEnv):
    def backend(self, seed: str = ".vault_seed") -> FileBackend:
        return FileBackend(self.root / "secrets.vault", self.root / seed)

    def assert_backend_error(self, call) -> secret.SecretError:
        with self.assertRaises(secret.SecretError) as ctx:
            call()
        self.assertEqual(ctx.exception.kind, "backend")
        return ctx.exception

    def test_file_backend_round_trip_set_get_delete(self) -> None:
        # file_backend_tests.rs file_backend_round_trip_set_get_delete
        backend = self.backend()
        self.assertEqual(backend.kind(), "file")
        self.assertIsNone(backend.get("TEST_KEY"))
        self.assertEqual(backend.status("TEST_KEY"), (False, None))
        backend.set("TEST_KEY", "synthetic-123")
        is_set, updated_at = backend.status("TEST_KEY")
        self.assertTrue(is_set)
        self.assertIsInstance(updated_at, int)
        self.assertEqual(backend.get("TEST_KEY").expose(), "synthetic-123")
        backend.set("ANOTHER_KEY", "synthetic-another")
        self.assertEqual(backend.get("ANOTHER_KEY").expose(), "synthetic-another")
        self.assertEqual(backend.get("TEST_KEY").expose(), "synthetic-123")
        backend.delete("TEST_KEY")
        self.assertIsNone(backend.get("TEST_KEY"))
        self.assertEqual(backend.status("TEST_KEY"), (False, None))
        self.assertEqual(backend.get("ANOTHER_KEY").expose(), "synthetic-another")
        backend.delete("TEST_KEY")
        backend.delete("NON_EXISTENT")

    def test_file_backend_fails_closed_on_truncated_file(self) -> None:
        # file_backend_tests.rs file_backend_fails_closed_on_truncated_file
        backend = self.backend()
        backend.set("K", SYNTHETIC)
        data = backend.vault_path.read_bytes()
        self.assertGreater(len(data), HEADER_LEN + TAG_LEN)
        backend.vault_path.write_bytes(data[:10])
        error = self.assert_backend_error(lambda: backend.get("K"))
        self.assertEqual(str(error), "secret store error: vault file is truncated or too small")
        backend.vault_path.write_bytes(data[:HEADER_LEN + 2])
        self.assert_backend_error(lambda: backend.get("K"))

    def test_file_backend_fails_closed_on_tampered_ciphertext(self) -> None:
        # file_backend_tests.rs file_backend_fails_closed_on_tampered_ciphertext
        backend = self.backend()
        backend.set("KEY1", SYNTHETIC)
        data = bytearray(backend.vault_path.read_bytes())
        data[-1] ^= 0x55
        backend.vault_path.write_bytes(bytes(data))
        error = self.assert_backend_error(lambda: backend.get("KEY1"))
        self.assertEqual(str(error), "secret store error: vault decryption or integrity check failed "
                                     "(tampered or wrong key)")
        status_error = self.assert_backend_error(lambda: backend.status("KEY1"))
        self.assertEqual(str(status_error), str(error))

    def test_file_backend_fails_closed_on_tampered_header(self) -> None:
        # file_backend_tests.rs file_backend_fails_closed_on_tampered_header
        backend = self.backend()
        backend.set("KEY1", SYNTHETIC)
        data = bytearray(backend.vault_path.read_bytes())
        data[10] ^= 0xFF
        backend.vault_path.write_bytes(bytes(data))
        self.assert_backend_error(lambda: backend.get("KEY1"))
        data[10] ^= 0xFF
        data[0] = ord("X")
        backend.vault_path.write_bytes(bytes(data))
        self.assertEqual(str(self.assert_backend_error(lambda: backend.get("KEY1"))),
                         "secret store error: invalid vault file magic bytes")
        data[0], data[4] = ord("C"), 2
        backend.vault_path.write_bytes(bytes(data))
        self.assertEqual(str(self.assert_backend_error(lambda: backend.get("KEY1"))),
                         "secret store error: unsupported vault file version: 2")
        data[4] = 1
        data[5:9] = bytes(4)
        backend.vault_path.write_bytes(bytes(data))
        self.assertEqual(str(self.assert_backend_error(lambda: backend.get("KEY1"))),
                         "secret store error: KDF iterations cannot be zero")

    def test_file_backend_fails_closed_on_wrong_seed(self) -> None:
        # file_backend_tests.rs file_backend_fails_closed_on_wrong_seed
        self.backend(".vault_seed1").set("SEC", SYNTHETIC)
        self.assert_backend_error(lambda: self.backend(".vault_seed2").get("SEC"))

    def test_file_backend_atomic_write_preserves_old_file_on_failure(self) -> None:
        # file_backend_tests.rs file_backend_atomic_write_preserves_old_file_on_failure
        backend = self.backend()
        backend.set("EXISTING", SYNTHETIC)
        before = backend.vault_path.read_bytes()
        with self.assertRaises(secret.SecretError) as ctx:
            backend.set("invalid key with spaces", "synthetic-new")
        self.assertEqual(ctx.exception.kind, "invalid_key")
        self.assertEqual(backend.vault_path.read_bytes(), before)
        self.assertEqual(backend.get("EXISTING").expose(), SYNTHETIC)
        self.assertEqual(sorted(p.name for p in self.root.iterdir() if ".tmp." in p.name), [])

    def test_file_backend_sets_0600_permissions_on_unix(self) -> None:
        # file_backend_tests.rs file_backend_sets_0600_permissions_on_unix
        backend = self.backend()
        backend.set("TEST", SYNTHETIC)
        self.assertEqual(stat.S_IMODE(os.stat(backend.vault_path).st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(os.stat(backend.seed_path).st_mode), 0o600)
        self.assertEqual(len(backend.seed_path.read_bytes()), 32)

    def test_a_short_seed_is_replaced(self) -> None:
        backend = self.backend()
        backend.seed_path.write_bytes(b"short")
        backend.set("K", SYNTHETIC)
        self.assertEqual(len(backend.seed_path.read_bytes()), 32)
        self.assertEqual(backend.get("K").expose(), SYNTHETIC)

    def test_unreadable_vault_is_unavailable_and_status_reads_not_set(self) -> None:
        if os.geteuid() == 0:
            self.skipTest("root reads any file")
        backend = self.backend()
        backend.set("K", SYNTHETIC)
        os.chmod(backend.vault_path, 0)
        self.addCleanup(os.chmod, backend.vault_path, 0o600)
        with self.assertRaises(secret.SecretError) as ctx:
            backend.get("K")
        self.assertEqual(str(ctx.exception), "secret store unavailable: Permission denied (os error 13)")
        self.assertEqual(backend.status("K"), (False, None))

    def test_default_paths_are_in_the_data_root_and_values_stay_out_of_errors(self) -> None:
        secret.set_secret("DEEPSEEK_API_KEY", SYNTHETIC)
        self.assertTrue((self.home / "secrets.vault").is_file())
        self.assertTrue((self.home / ".vault_seed").is_file())
        self.assertNotIn(SYNTHETIC.encode(), (self.home / "secrets.vault").read_bytes())
        status = secret.secret_status("DEEPSEEK_API_KEY")
        self.assertEqual((status.source, status.is_set), ("file", True))
        self.assertEqual(secret.resolved_source("DEEPSEEK_API_KEY"), "file")
        self.assertEqual(secret.resolve("DEEPSEEK_API_KEY").expose(), SYNTHETIC)
        cleared = secret.clear_secret("DEEPSEEK_API_KEY")
        self.assertEqual((cleared.source, cleared.is_set), ("none", False))
        os.environ["DEEPSEEK_API_KEY"] = "synthetic-env-value"
        self.assertEqual(secret.secret_status("DEEPSEEK_API_KEY").source, "env_var")
        self.assertEqual(secret.resolve("DEEPSEEK_API_KEY").expose(), "synthetic-env-value")
        log = self.home / "control" / "workers" / "keyring.log"
        if log.exists():
            self.assertNotIn(SYNTHETIC, log.read_text(encoding="utf-8", errors="replace"))
