"""The P1 ``keyring_settings`` fixtures: ``keyring.json`` and the Rust-written file vault.

``keyring.json`` is the recorder's own shape (``golden_rec/keyring_settings.rs``
``keyring_names``); the sections this lane owns are rebuilt from the Python code and compared.
The vault must open with the recorded seed and, sealed again with its own salt and nonce, give
the same bytes.
"""

from __future__ import annotations

import json
import shutil

from src.agents import secret
from src.agents.mcp_config import external
from src.agents.secret import catalog, file_crypto
from src.agents.secret.file_backend import FILE_VAULT_DOMAIN, SEED_FILE, VAULT_FILE, FileBackend, entries_text, \
    parse_entries
from src.agents.secret.keyring_backend import KEYCHAIN_SERVICE, PROBE_ACCOUNT, envelope_text, parse_envelope
from test_secret_support import GOLDEN, SecretEnv, needs_worker


def fixture() -> dict:
    return json.loads((GOLDEN / "keyring.json").read_text(encoding="utf-8"))


class KeyringNamesTest(SecretEnv):
    """``keyring_names``: names only, no worker."""

    def test_catalog_rows_and_vault_keys(self) -> None:
        rows = [dict(spec.to_json(), vaultKey=spec.vault_key()) for spec in catalog.CATALOG]
        self.assertEqual(rows, fixture()["catalog"])

    def test_secret_vault_keys_and_env_fallbacks(self) -> None:
        want = fixture()
        self.assertEqual(sorted({f.vault_key() for f in catalog.secret_fields()}), want["secretVaultKeys"])
        self.assertEqual(sorted({f.env_var for f in catalog.CATALOG if f.env_var}), want["envFallbackNames"])

    def test_resolver_keys_are_classified_as_recorded(self) -> None:
        want = fixture()
        for row in want["hubResolverConstants"] + want["tauriLiteralKeys"]:
            self.assertEqual(catalog.field_by_env_var(row["key"]) is not None, row["inCatalog"], row["key"])

    def test_key_validation(self) -> None:
        for row in fixture()["keyValidation"]:
            key = "x" * int(row["key"][2:]) if row["key"].startswith("x*") else row["key"]
            try:
                secret.validate_key(key)
                valid = True
            except secret.SecretError:
                valid = False
            self.assertEqual(valid, row["valid"], row["key"])

    def test_keychain_names_and_password_format(self) -> None:
        keychain = fixture()["keychain"]
        self.assertEqual((keychain["service"], keychain["probeAccount"]), (KEYCHAIN_SERVICE, PROBE_ACCOUNT))
        fmt = keychain["passwordFormat"]
        self.assertEqual(envelope_text("synthetic-value", 1_725_000_000), fmt["writeExample"])
        self.assertEqual(envelope_text("synthetic-value", None), fmt["writeExampleNoTimestamp"])
        for row in fmt["reads"]:
            self.assertEqual(parse_envelope(row["stored"]), (row["secret"], row["updatedAt"]), row["stored"])

    def test_file_vault_constants(self) -> None:
        vault = fixture()["fileVault"]
        self.assertEqual(
            (vault["vaultFile"], vault["seedFile"], vault["kdfContext"], vault["magic"], vault["version"],
             vault["pbkdf2Iterations"], vault["saltLen"], vault["nonceLen"], vault["tagLen"], vault["headerLen"]),
            (VAULT_FILE, SEED_FILE, FILE_VAULT_DOMAIN, file_crypto.VAULT_MAGIC.decode(), file_crypto.VAULT_VERSION,
             file_crypto.DEFAULT_PBKDF2_ITERATIONS, file_crypto.SALT_LEN, file_crypto.NONCE_LEN,
             file_crypto.TAG_LEN, file_crypto.HEADER_LEN))
        self.assertEqual(fixture()["backendSelection"]["overrideEnv"], secret.BACKEND_OVERRIDE_ENV)

    def test_external_mcp_auth(self) -> None:
        golden = fixture()["externalMcpAuth"]
        pinned = {row["key"] for row in golden}
        rows = []
        for server in external.CATALOG:
            if server.key not in pinned:
                # Added after the fixture: a remote OAuth server holds no secret here (the agent CLI does).
                self.assertEqual((server.auth.kind, server.auth.env_var, server.url is not None),
                                 ("oauth", None, True), server.key)
                continue
            auth = {"kind": server.auth.kind}
            if server.auth.env_var is not None:
                auth["envVar"] = server.auth.env_var
            if server.auth.setup_cmd is not None:
                auth["setupCmd"] = server.auth.setup_cmd
            rows.append({"key": server.key, "auth": auth})
        self.assertEqual(rows, golden)

    def test_endpoint_key_pattern(self) -> None:
        self.assertEqual(fixture()["dynamicKeys"]["endpoint"]["pattern"], "endpoint.{fnv1a64(validated_url):016x}")


@needs_worker
class FileVaultGoldenTest(SecretEnv):
    def setUp(self) -> None:
        super().setUp()
        self.meta = json.loads((GOLDEN / "file-vault.json").read_text(encoding="utf-8"))
        self.seed = (GOLDEN / "file-vault.seed").read_bytes()
        self.stored = (GOLDEN / "file-vault.vault").read_bytes()

    def test_layout(self) -> None:
        layout = self.meta["layout"]
        self.assertEqual(self.seed.decode(), self.meta["seedText"])
        self.assertEqual((self.stored[:4].decode(), self.stored[4], len(self.stored)),
                         (layout["magic"], layout["version"], layout["totalLen"]))
        self.assertEqual(int.from_bytes(self.stored[5:9], "big"), self.meta["kdf"]["iterations"])
        self.assertEqual(self.meta["kdf"]["kdfContext"], FILE_VAULT_DOMAIN)

    def test_rust_vault_reads_back(self) -> None:
        vault, seed = self.root / "secrets.vault", self.root / ".vault_seed"
        shutil.copyfile(GOLDEN / "file-vault.vault", vault)
        shutil.copyfile(GOLDEN / "file-vault.seed", seed)
        backend = FileBackend(vault, seed)
        for key, entry in self.meta["plaintextEntries"].items():
            self.assertEqual(backend.get(key).expose(), entry["secret"])
            self.assertEqual(backend.status(key), (True, entry["updated_at"]))
        self.assertIsNone(backend.get("NOT_IN_VAULT"))
        self.assertEqual(vault.read_bytes(), self.stored, "a read must not rewrite the vault")

    def test_plaintext_and_reseal_are_byte_identical(self) -> None:
        plaintext = file_crypto.decrypt_payload(self.seed, FILE_VAULT_DOMAIN, self.stored)
        entries = parse_entries(plaintext.decode("utf-8"))
        self.assertEqual({k: {"secret": s, "updated_at": t} for k, (s, t) in entries.items()},
                         self.meta["plaintextEntries"])
        self.assertEqual(entries_text(entries).encode("utf-8"), plaintext)
        salt = self.stored[9:9 + file_crypto.SALT_LEN]
        nonce = self.stored[9 + file_crypto.SALT_LEN:file_crypto.HEADER_LEN]
        resealed = file_crypto.encrypt_payload(self.seed, FILE_VAULT_DOMAIN, plaintext, salt=salt, nonce=nonce)
        self.assertEqual(resealed, self.stored)

    def test_resolve_cases(self) -> None:
        # keyring.json resolveCases, run against a file backend in a temp dir as the recorder does
        backend = FileBackend(self.root / "secrets.vault", self.root / ".vault_seed")
        key = "CA_GOLDEN_SYNTHETIC_KEY"
        values = {"set": "synthetic-vault-value", "blank": "   ", "absent": None}
        env_values = {"set": "synthetic-env-value", "blank": "  ", "absent": None}
        for case in fixture()["resolveCases"]:
            vault_value, env_value = values[case["vault"]], env_values[case["env"]]
            if vault_value is None:
                backend.delete(key)
            else:
                backend.set(key, vault_value)
            found = secret.resolve_with(backend, lambda k, v=env_value: v if k == key else None, key)
            source = ("none" if found is None else "vault" if found.expose() == vault_value
                      else "env" if found.expose() == env_value else "unexpected")
            self.assertEqual(source, case["resolved_from"], case)
