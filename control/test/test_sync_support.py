"""Shared helpers for the ``test_sync_*`` modules (no tests here).

Ports of the helpers in ``crates/hub/src/golden_rec/sync.rs`` (``tree``, ``content``,
``file_value``, ``layout_of``, relabelling) and ``SyncCase``: a temp ``CA_HOME``, no provider
credentials in the environment, and the ``sync`` worker stopped after each test class. A class
is skipped when the worker's Python has no ``cryptography``.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import events, workers
from src.agents.sync import auth, credentials

# Synthetic key bytes 0x00..0x1f (the fixture's snapshot_key.bin). Never a real key.
TEST_KEY = bytes(range(32))
DEVICE_A = "a1a1a1a1-b2b2-4c3c-8d4d-e5e5e5e5e5e5"
DEVICE_CREATED = "2026-01-01T00:00:00+00:00"

UPLOADED = (
    ("attachments/readme.txt", b"synthetic attachment\n"),
    ("journals/claude.md", b"# claude\n<!--ENC-->gAAAAABsyntheticfernetblock==\nplain line\n"),
    ("markdown/export.md", b"# export\n- item one\n"),
    ("notes/today.txt", b"shared durable note\n"),
)
LEFT_OUT = (
    ("cache/blob.bin", b"cache bytes"),
    ("hub.db-shm", b"synthetic shm"),
    ("hub.db-wal", b"synthetic wal"),
    ("keys/journals/claude.key", b"synthetic-journal-key"),
    ("settings.toml", b"[synthetic]\n"),
    ("sync/notes.txt", b"sync-local only"),
    ("tmp/scratch.txt", b"tmp"),
    ("wake/state.json", b"{}"),
)
_ENV_CLEARED = ("CA_SYNC_FAKE_ROOT", *auth.PROVIDER_TOKEN_KEYS, auth.FIREBASE_API_KEY,
                auth.FIREBASE_STORAGE_BUCKET_KEY, auth.SUPABASE_URL_KEY,
                auth.SUPABASE_STORAGE_BUCKET_KEY, auth.ONEDRIVE_CLIENT_ID_KEY)


@functools.cache
def crypto_ready() -> bool:
    """True when the worker's Python can import ``cryptography``."""
    try:
        done = subprocess.run([workers.python_command(), "-c", "import cryptography"],
                              capture_output=True, timeout=60, check=False)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


class SyncCase(unittest.TestCase):
    """A temp ``CA_HOME`` (``self.data``), a scratch root (``self.root``), clean credentials."""

    needs_worker = True

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        if cls.needs_worker and not crypto_ready():
            raise unittest.SkipTest("the sync worker needs cryptography (set CA_WORKER_PYTHON)")
        cls.addClassCleanup(workers.stop_all)

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-sync-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "ca-home"
        self.data.mkdir()
        clean_sync_env(self, self.data)
        events.reset()


def clean_sync_env(test: unittest.TestCase, ca_home: Path) -> None:
    """Point ``CA_HOME`` at ``ca_home``; unset the fake root and every provider credential."""
    patcher = mock.patch.dict(os.environ, {"CA_HOME": str(ca_home)})
    patcher.start()
    test.addCleanup(patcher.stop)
    for name in _ENV_CLEARED:
        os.environ.pop(name, None)
    previous = credentials.set_backend(None)
    test.addCleanup(credentials.set_backend, previous)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write(root: Path, relative: str, data: bytes) -> None:
    path = Path(root) / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def tree(root: Path) -> dict[str, bytes]:
    """Every regular file under ``root`` by ``/`` path, sorted (the recorder's ``tree``)."""
    out: dict[str, bytes] = {}

    def walk(directory: Path) -> None:
        try:
            entries = list(os.scandir(directory))
        except OSError:
            return
        for entry in entries:
            path = Path(entry.path)
            if path.is_dir():
                walk(path)
            elif path.is_file():
                out[path.relative_to(root).as_posix()] = path.read_bytes()

    walk(Path(root))
    return dict(sorted(out.items()))


def content(data: bytes) -> object:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return {"hex": data.hex()}


def relabel(text: str, labels: dict[str, str]) -> str:
    for blob_id in sorted(labels):
        text = text.replace(blob_id, labels[blob_id])
    return text


def relabel_value(value: object, labels: dict[str, str]) -> object:
    if isinstance(value, str):
        return relabel(value, labels)
    if isinstance(value, list):
        return [relabel_value(item, labels) for item in value]
    if isinstance(value, dict):
        return {relabel(key, labels): relabel_value(item, labels) for key, item in value.items()}
    return value


def field_order(text: str, value: object) -> list[str]:
    """Top-level keys in the order their first ``"key"`` appears in ``text``."""
    if not isinstance(value, dict):
        return []
    found = {}
    for key in value:
        at = text.find(f'"{key}"')
        if at >= 0:
            found[at] = key
    return [found[at] for at in sorted(found)]


def file_value(relative: str, data: bytes, labels: dict[str, str]) -> object:
    if data.startswith(b"SQLite format 3\x00"):
        return "<sqlite hub.db>"
    if relative.startswith("keys/"):
        return "<key>"
    if relative.endswith(".json"):
        try:
            parsed = json.loads(data)
        except ValueError:
            parsed = None
        else:
            text = data.decode("utf-8", errors="replace")
            return {"json": relabel_value(parsed, labels), "field_order": field_order(text, parsed),
                    "compact": "\n" not in text}
    return relabel_value(content(data), labels)


def home_files(home: Path, labels: dict[str, str]) -> dict:
    return {relative: file_value(relative, data, labels) for relative, data in tree(home).items()}


def layout_of(remote: Path, labels: dict[str, str]) -> dict:
    out = {}
    for relative, data in tree(remote).items():
        name = relabel(relative, labels)
        if relative.endswith(".etag"):
            blob_id = relative[: -len(".etag")].rsplit("/", 1)[-1]
            out[name] = {"etag_equals_blob_id": data == blob_id.encode()}
        else:
            blob_id = relative.rsplit("/", 1)[-1]
            out[name] = {"name_is_sha256_of_bytes": sha256_hex(data) == blob_id,
                         "starts_with": data[:4].decode("utf-8", errors="replace")}
    return out
