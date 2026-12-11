"""Sync domain types, categories and layout (``types.rs``, ``policy.rs``, ``layout.rs``).

Values are plain Python: a blob id or device id is a ``str``, a category or policy is its serde
name. Remote names are hashed only. Nothing here encrypts or talks to a provider.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from src.agents.store.clock import now_rfc3339
from src.agents.store.text import trim
from src.agents.sync.errors import invalid, io_error

# ObjectKind: serde name -> CAS1 kind byte
OBJECT_KINDS = {"blob": 0, "manifest": 1, "snapshot": 2}
KIND_NAMES = {byte: name for name, byte in OBJECT_KINDS.items()}

CATEGORIES = (
    "hub_database", "shared_durable", "private_journal", "audit", "markdown_export", "cache",
    "wake", "secret_config", "cloud_sync_key", "journal_key", "sync_local",
)
POLICIES = ("include", "download_only", "exclude", "snapshot", "local_only")
PROVIDERS = ("fake", "google_drive", "firebase", "supabase", "one_drive", "dropbox")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------- ids


def blob_id_of(encrypted: bytes) -> str:
    """``BlobId::from_encrypted_bytes``: SHA-256 hex of the ciphertext."""
    return sha256_hex(encrypted)


_HEX64 = re.compile(r"[0-9A-Fa-f]{64}")


def parse_blob_id(value: str) -> str:
    """``BlobId::parse``: 64 ASCII hex digits, lower-cased."""
    if isinstance(value, str) and _HEX64.fullmatch(value):
        return value.lower()
    raise invalid("blob id must be 64 hex chars")


_UUID_HYPHENATED = r"[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}"
_UUID_FORMS = re.compile(
    rf"[0-9A-Fa-f]{{32}}|{_UUID_HYPHENATED}|\{{{_UUID_HYPHENATED}\}}|urn:uuid:{_UUID_HYPHENATED}"
)


def parse_device_id(value: str) -> str:
    """``DeviceId::parse``: trimmed, and a form ``Uuid::parse_str`` (uuid 1.x) accepts.

    The trimmed text is kept as given, not normalised, as Rust keeps it.
    """
    trimmed = trim(value) if isinstance(value, str) else ""
    if not _UUID_FORMS.fullmatch(trimmed):
        raise invalid("device id must be a UUID")
    return trimmed


def generate_device_id() -> str:
    return str(uuid.uuid4())


def remote_folder_name(device_id: str) -> str:
    """32-char hex prefix of SHA-256(uuid text). Safe as a Drive folder name."""
    return sha256_hex(device_id.encode("utf-8"))[:32]


def remote_prefix(value: str) -> str:
    """``RemotePrefix::new``: slash-terminated, no ``..``, no backslash."""
    if not value or ".." in value or "\\" in value or not value.endswith("/"):
        raise invalid("remote prefix must be a slash-terminated path without ..")
    return value


def device_prefix(device_id: str) -> str:
    return remote_prefix(f"devices/{remote_folder_name(device_id)}/")


REPLICA_PREFIX = "replica/"
MANIFESTS_PREFIX = "manifests/"


def replica_prefix() -> str:
    return REPLICA_PREFIX


def manifests_prefix() -> str:
    return MANIFESTS_PREFIX


# ---------------------------------------------------------------------------- relative paths


def components(relative: str) -> list[str]:
    """``Path::components`` on Unix, as text: ``/`` for a root, ``.`` only when leading."""
    out: list[str] = []
    if relative.startswith("/"):
        out.append("/")
    for index, part in enumerate(relative.split("/")):
        if part == "" or (part == "." and (index > 0 or relative.startswith("/"))):
            continue
        out.append(part)
    return out


def is_unsafe_relative(relative: str) -> bool:
    """True for an absolute path or one with a ``..`` component."""
    return relative.startswith("/") or ".." in components(relative)


def path_sort_key(relative: str) -> tuple[bytes, ...]:
    """``PathBuf`` order: component by component, bytewise (``notes/x`` < ``notes.old/x``)."""
    return tuple(os.fsencode(part) for part in components(relative))


def lossy(name: str) -> str:
    """``to_string_lossy`` for a name read from the file system."""
    return os.fsencode(name).decode("utf-8", errors="replace")


def walk_files(root: Path) -> Iterator[str]:
    """Relative ``/`` paths of the regular files under ``root``; symlinks are skipped.

    Rust takes every entry that is neither a directory nor a symlink; this takes regular files
    only, so a FIFO or socket in the data dir is never opened. Unreadable directories are skipped.
    """
    def visit(directory: Path, prefix: str) -> Iterator[str]:
        try:
            entries = list(os.scandir(directory))
        except OSError:
            return
        for entry in entries:
            try:
                if entry.is_symlink():
                    continue
                if entry.is_dir(follow_symlinks=False):
                    yield from visit(Path(entry.path), f"{prefix}{entry.name}/")
                elif entry.is_file(follow_symlinks=False):
                    yield f"{prefix}{entry.name}"
            except OSError:
                continue

    yield from visit(root, "")


# ---------------------------------------------------------------------------- categories


def classify(relative: str) -> str:
    """Map a path relative to the hub home onto a category (``policy::classify``, plus ``control``)."""
    parts = components(relative)
    first = parts[0] if parts else None
    if first == "keys":
        second = parts[1] if len(parts) > 1 else None
        if second == "cloud-sync.key":
            return "cloud_sync_key"
        if second == "journals":
            return "journal_key"
        return "secret_config"
    if first == "sync":
        return "sync_local"
    if first is not None and first.startswith("hub.db"):
        return "hub_database"
    if first == "journals":
        return "private_journal"
    if first == "markdown":
        return "markdown_export"
    if first == "wake":
        return "wake"
    if first in ("cache", "caches", "tmp"):
        return "cache"
    if first in ("secrets.vault", "settings.toml"):
        return "secret_config"
    if first == "control":
        # Not in Rust: the Python control server keeps accounts.json, access logs and worker
        # logs under <data dir>/control. They are local-only, never uploaded.
        return "secret_config"
    return "shared_durable"


def default_policy(category: str) -> str:
    if category in ("hub_database", "shared_durable"):
        return "snapshot"
    if category in ("private_journal", "audit", "markdown_export"):
        return "include"
    if category in ("cache", "wake"):
        return "exclude"
    return "local_only"


def may_upload(policy: str) -> bool:
    return policy in ("include", "snapshot", "download_only")


@dataclass
class SyncConfig:
    """``SyncConfig``: provider, account and per-category policies."""

    provider: str = "fake"
    account_ref: str | None = None
    policies: dict[str, str] = field(default_factory=dict)

    @classmethod
    def v1_defaults(cls) -> SyncConfig:
        return cls(policies={category: default_policy(category) for category in CATEGORIES})

    def policy_for(self, category: str) -> str:
        return self.policies.get(category) or default_policy(category)


def is_live_db(relative: str) -> bool:
    return relative in ("hub.db", "hub.db-wal", "hub.db-shm")


# ---------------------------------------------------------------------------- results


@dataclass
class SyncResult:
    """Outcome of a run. Never holds tokens, keys, or plaintext paths of secrets."""

    uploaded: int = 0
    downloaded: int = 0
    pruned: int = 0
    conflicts: int = 0
    warnings: list[str] = field(default_factory=list)

    def to_json(self) -> dict:
        return {"uploaded": self.uploaded, "downloaded": self.downloaded, "pruned": self.pruned,
                "conflicts": self.conflicts, "warnings": list(self.warnings)}


def device_identity() -> dict:
    """``DeviceIdentity::generate``."""
    return {"id": generate_device_id(), "created_at": now_rfc3339()}


# ---------------------------------------------------------------------------- JSON files


def struct_bytes(value: object, pretty: bool = False) -> bytes:
    """serde_json of a struct: fields in declaration order (the dict's order), not sorted.

    Compact is ``to_vec``; pretty is ``to_vec_pretty`` (two-space indent). Non-ASCII is kept.
    """
    if pretty:
        text = json.dumps(value, ensure_ascii=False, indent=2)
    else:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return text.encode("utf-8")


def atomic_write(path: Path, data: bytes) -> None:
    """Write ``<path>.tmp`` and rename it over ``path``."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except OSError as error:
        raise io_error(error) from error


def write_file(path: Path, data: bytes) -> None:
    """``fs::write`` (not atomic) as a ``SyncError``."""
    try:
        path.write_bytes(data)
    except OSError as error:
        raise io_error(error) from error


def read_optional(path: Path) -> bytes | None:
    """``fs::read(..).ok()``."""
    try:
        return path.read_bytes()
    except OSError:
        return None


def is_u64(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 2**64


def is_u32(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value < 2**32
