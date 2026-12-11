"""The encrypted-file backend (``crates/hub/src/secret/file_backend.rs``).

``<data root>/secrets.vault`` holds the entry map, encrypted (``file_crypto``); the random
32-byte ``<data root>/.vault_seed`` supplies the key material. Both are written to a temp file
in the same directory, set to mode 0600, synced and renamed into place. The PBKDF2 context is
the fixed ``FILE_VAULT_DOMAIN``, so a changed ``USER`` never locks a vault.

The plaintext is the entry map as compact JSON: ``{"<key>": {"secret": "...", "updated_at":
<unix seconds> | null}}``. Rust writes a ``HashMap``, so its key order is arbitrary; this port
keeps the order it read.

One lock serialises every vault read-modify-write in this process, as ``VAULT_IO_LOCK`` does.
"""

from __future__ import annotations

import os
import threading
import uuid
from pathlib import Path

from src.agents import paths
from src.agents.secret import file_crypto, typed_json
from src.agents.secret.errors import FILE, SecretError, now_unix, validate_key
from src.agents.secret.string import SecretString
from src.agents.store.jsontext import string_text

FILE_VAULT_DOMAIN = "coding-assistants:file-vault:v1"
VAULT_FILE = "secrets.vault"
SEED_FILE = ".vault_seed"
SEED_LEN = 32
MIN_SEED_LEN = 16

_VAULT_IO_LOCK = threading.Lock()

Entries = dict[str, tuple[str, int | None]]


def io_text(err: OSError) -> str:
    """Rust's ``io::Error`` display: ``<strerror> (os error <n>)``."""
    if err.errno:
        return f"{os.strerror(err.errno)} (os error {err.errno})"
    return str(err)


def with_extension(path: Path, extension: str) -> Path:
    """``Path::with_extension``: replace the text after the stem's last dot (a leading dot
    starts the stem, so ``.vault_seed`` has no extension)."""
    name = path.name
    dot = name.rfind(".")
    stem = name if dot <= 0 else name[:dot]
    return path.with_name(f"{stem}.{extension}")


def parse_entries(text: str) -> Entries:
    """``HashMap<String, FileVaultEntry>``; raises ``ValueError``."""
    root = typed_json.pairs(text)
    if not isinstance(root, typed_json.Pairs):
        raise ValueError("expected a map")
    entries: Entries = {}
    for key, raw in root:
        found = typed_json.fields(raw, ("secret", "updated_at"))
        if "secret" not in found:
            raise ValueError("missing field `secret`")
        entries[key] = (typed_json.string(found["secret"], "secret"),
                        typed_json.opt_i64(found.get("updated_at"), "updated_at"))
    return entries


def entries_text(entries: Entries) -> str:
    """``serde_json::to_vec`` of the entry map (struct fields in declaration order)."""
    parts = []
    for key, (secret, updated_at) in entries.items():
        stamp = "null" if updated_at is None else str(updated_at)
        parts.append(f'{string_text(key)}:{{"secret":{string_text(secret)},"updated_at":{stamp}}}')
    return "{" + ",".join(parts) + "}"


def _atomic_write(path: Path, data: bytes, what: str, mode_what: str) -> None:
    """Temp file beside ``path``, mode 0600, synced, renamed; Rust's messages on failure."""
    tmp = with_extension(path, f"tmp.{uuid.uuid4()}")
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_CLOEXEC, 0o666)
    except OSError as err:
        raise SecretError("backend", f"failed to create {what} temp file: {io_text(err)}") from None
    try:
        try:
            os.fchmod(fd, 0o600)
        except OSError as err:
            raise SecretError("backend", f"failed to set {mode_what} permissions: {io_text(err)}") from None
        try:
            view = memoryview(data)
            while view:
                view = view[os.write(fd, view):]
        except OSError as err:
            raise SecretError("backend", f"failed to write {what}{'' if what == 'seed' else ' temp'}: "
                                         f"{io_text(err)}") from None
        try:
            os.fsync(fd)
        except OSError as err:
            raise SecretError("backend", f"failed to sync {what}{'' if what == 'seed' else ' temp'}: "
                                         f"{io_text(err)}") from None
    finally:
        os.close(fd)
    try:
        os.rename(tmp, path)
    except OSError as err:
        target = "vault seed" if what == "seed" else "vault"
        raise SecretError("backend", f"failed to atomically save {target}: {io_text(err)}") from None
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


class FileBackend:
    """The vault at ``vault_path``, keyed by the seed at ``seed_path``."""

    def __init__(self, vault_path: Path | str | None = None, seed_path: Path | str | None = None) -> None:
        root = paths.data_root()
        self.vault_path = Path(vault_path) if vault_path is not None else root / VAULT_FILE
        self.seed_path = Path(seed_path) if seed_path is not None else root / SEED_FILE

    def kind(self) -> str:
        return FILE

    def available(self) -> bool:
        return True

    # ------------------------------------------------------------------ seed and entries

    def _load_or_create_seed(self) -> bytes:
        if self.seed_path.exists():
            try:
                seed = self.seed_path.read_bytes()
            except OSError as err:
                raise SecretError("backend", f"failed to read vault seed: {io_text(err)}") from None
            if len(seed) >= MIN_SEED_LEN:
                return seed
        try:
            self.seed_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as err:
            raise SecretError("backend", f"failed to create vault dir: {io_text(err)}") from None
        seed = os.urandom(SEED_LEN)
        _atomic_write(self.seed_path, seed, "seed", "seed")
        return seed

    def _read_entries(self) -> Entries:
        if not os.path.exists(self.vault_path):
            return {}
        try:
            data = self.vault_path.read_bytes()
        except FileNotFoundError:
            return {}
        except PermissionError as err:
            raise SecretError("unavailable", io_text(err)) from None
        except OSError as err:
            raise SecretError("backend", f"failed to read vault: {io_text(err)}") from None
        seed = self._load_or_create_seed()
        plaintext = file_crypto.decrypt_payload(seed, FILE_VAULT_DOMAIN, data)
        try:
            return parse_entries(plaintext.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as err:
            reason = "invalid UTF-8" if isinstance(err, UnicodeDecodeError) else str(err)
            raise SecretError("backend", f"failed to deserialize vault entries: {reason}") from None

    def _write_entries(self, entries: Entries) -> None:
        seed = self._load_or_create_seed()
        plaintext = entries_text(entries).encode("utf-8")
        encrypted = file_crypto.encrypt_payload(seed, FILE_VAULT_DOMAIN, plaintext)
        try:
            self.vault_path.parent.mkdir(parents=True, exist_ok=True)
        except OSError as err:
            raise SecretError("backend", f"failed to create vault dir: {io_text(err)}") from None
        _atomic_write(self.vault_path, encrypted, "vault", "vault temp file")

    # ------------------------------------------------------------------ SecretBackend

    def set(self, key: str, secret: str) -> None:
        validate_key(key)
        with _VAULT_IO_LOCK:
            entries = self._read_entries()
            entries[key] = (secret, now_unix())
            self._write_entries(entries)

    def get(self, key: str) -> SecretString | None:
        validate_key(key)
        with _VAULT_IO_LOCK:
            entry = self._read_entries().get(key)
        return None if entry is None else SecretString(entry[0])

    def delete(self, key: str) -> None:
        validate_key(key)
        with _VAULT_IO_LOCK:
            if not os.path.exists(self.vault_path):
                return
            entries = self._read_entries()
            if entries.pop(key, None) is not None:
                self._write_entries(entries)

    def status(self, key: str) -> tuple[bool, int | None]:
        validate_key(key)
        with _VAULT_IO_LOCK:
            if not os.path.exists(self.vault_path):
                return (False, None)
            try:
                entries = self._read_entries()
            except SecretError as err:
                if err.kind == "unavailable":
                    return (False, None)
                raise
        entry = entries.get(key)
        return (False, None) if entry is None else (True, entry[1])

