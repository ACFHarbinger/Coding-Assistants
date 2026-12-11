"""Shared set-up for the P10 secret, credential, endpoint and MCP tests.

``SecretEnv`` gives each test a temp ``CA_HOME``, ``HOME`` and ``XDG_*`` dirs, forces the file
vault (``CA_SECRET_BACKEND=file``), removes ``DBUS_SESSION_BUS_ADDRESS`` (so no probe can reach
a real Secret Service) and every catalog env var, and points ``keyring`` at the fake backend in
``FAKE_KEYRING_SOURCE`` (written into the temp dir) through a temp ``keyringrc.cfg``. The worker
is stopped before and after each test, because it keeps the environment it was started with.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.agents import events, secret, workers

TEST_DIR = Path(__file__).resolve().parent
FAKE_KEYRING_SOURCE = r'''"""A fake keyring backend (written by test_secret_support.SecretEnv). Entries live in the
JSON file CA_FAKE_KEYRING_FILE as ``{"<service>\\n<account>": [password, ...]}``: like Secret
Service, one key can hold several items; get returns the first and delete removes the first.

Modes (env): CA_FAKE_KEYRING_LOCKED=1 fails every call as a locked keychain does;
CA_FAKE_KEYRING_APPEND=1 makes set add an item instead of replacing (Python over a Rust-written
Secret Service item); CA_FAKE_KEYRING_LEAKY=get,set,delete (any of them) makes those calls
raise RuntimeError quoting the password or the stored value ("set-once": only the first set). The real OS keychain is never touched."""

from __future__ import annotations

import json
import os
from pathlib import Path

from keyring.backend import KeyringBackend
from keyring.errors import KeyringLocked, PasswordDeleteError


class FakeKeyring(KeyringBackend):
    priority = 1  # type: ignore[assignment]

    def _path(self) -> Path:
        return Path(os.environ["CA_FAKE_KEYRING_FILE"])

    def _load(self) -> dict:
        if os.environ.get("CA_FAKE_KEYRING_LOCKED") == "1":
            raise KeyringLocked("fake keychain is locked")
        path = self._path()
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

    def _save(self, entries: dict) -> None:
        self._path().write_text(json.dumps(entries, sort_keys=True), encoding="utf-8")

    failed_once = False

    def _leak(self, call: str, value: object) -> None:
        modes = os.environ.get("CA_FAKE_KEYRING_LEAKY", "").split(",")
        if call == "set" and "set-once" in modes and not FakeKeyring.failed_once:
            FakeKeyring.failed_once = True
            raise RuntimeError(f"backend rejected {value}")
        if call in modes:
            raise RuntimeError(f"backend rejected {value}")

    def get_password(self, service: str, username: str) -> str | None:
        items = self._load().get(f"{service}\n{username}") or [None]
        self._leak("get", items[0])
        return items[0]

    def set_password(self, service: str, username: str, password: str) -> None:
        self._leak("set", password)
        entries = self._load()
        key = f"{service}\n{username}"
        if os.environ.get("CA_FAKE_KEYRING_APPEND") == "1":
            entries[key] = [*entries.get(key, []), password]
        else:
            entries[key] = [password]
        self._save(entries)

    def delete_password(self, service: str, username: str) -> None:
        entries = self._load()
        key = f"{service}\n{username}"
        if not entries.get(key):
            raise PasswordDeleteError("no such password")
        self._leak("delete", entries[key][0])
        entries[key] = entries[key][1:]
        if not entries[key]:
            del entries[key]
        self._save(entries)
'''
FAKE_BACKEND = "ca_fake_keyring.FakeKeyring"
GOLDEN = TEST_DIR.parents[1] / "fixtures" / "golden" / "keyring_settings"

_SCRUB = (
    "CA_SECRET_BACKEND", "DBUS_SESSION_BUS_ADDRESS", "PYTHON_KEYRING_BACKEND",
    "CA_FAKE_KEYRING_LOCKED", "CA_FAKE_KEYRING_APPEND", "CA_FAKE_KEYRING_LEAKY", "KIMI_API_KEY", "STEAM_ID", "CA_GOLDEN_SYNTHETIC_KEY",
)

_ready: bool | None = None


def worker_ready() -> bool:
    """True when the worker's Python can import ``keyring`` and ``cryptography``."""
    global _ready
    if _ready is None:
        try:
            done = subprocess.run([workers.python_command(), "-c", "import cryptography, keyring"],
                                  capture_output=True, timeout=60, check=False)
            _ready = done.returncode == 0
        except (OSError, subprocess.SubprocessError):
            _ready = False
    return _ready


def needs_worker(cls):
    """Skip a test class when the worker cannot run here (set ``CA_WORKER_PYTHON``)."""
    return unittest.skipUnless(worker_ready(), "the keyring worker needs keyring and cryptography "
                                               "(set CA_WORKER_PYTHON)")(cls)


def catalog_env_names() -> set[str]:
    names = {spec.env_var for spec in secret.CATALOG if spec.env_var}
    names.update(json.loads((GOLDEN / "keyring.json").read_text(encoding="utf-8"))["envFallbackNames"])
    return names


class SecretEnv(unittest.TestCase):
    """A scrubbed environment; see the module docstring."""

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory(prefix="ca-p10-test-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "ca-home"
        self.user_home = self.root / "home"
        for path in (self.home, self.user_home):
            path.mkdir()
        config = self.root / "xdg-config"
        (config / "python_keyring").mkdir(parents=True)
        fake_dir = self.root / "keyring-path"
        fake_dir.mkdir()
        (fake_dir / "ca_fake_keyring.py").write_text(FAKE_KEYRING_SOURCE, encoding="utf-8")
        (config / "python_keyring" / "keyringrc.cfg").write_text(
            f"[backend]\ndefault-keyring = {FAKE_BACKEND}\nkeyring-path = {fake_dir}\n", encoding="utf-8")
        self.keyring_file = self.root / "fake-keyring.json"
        patcher = mock.patch.dict(os.environ, {
            "CA_HOME": str(self.home),
            "HOME": str(self.user_home),
            "XDG_CONFIG_HOME": str(config),
            "XDG_DATA_HOME": str(self.root / "xdg-data"),
            "XDG_CACHE_HOME": str(self.root / "xdg-cache"),
            "XDG_RUNTIME_DIR": str(self.root / "xdg-runtime"),
            "CA_FAKE_KEYRING_FILE": str(self.keyring_file),
        })
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in (*_SCRUB, *catalog_env_names()):
            os.environ.pop(name, None)
        os.environ["CA_SECRET_BACKEND"] = "file"
        workers.stop_all()
        self.addCleanup(workers.stop_all)
        secret.reset_probe()
        self.addCleanup(secret.reset_probe)
        events.reset()

    def use_keychain(self, locked: bool = False) -> None:
        """Force the keychain backend (the fake) and check the worker really loaded the fake."""
        workers.stop_all()
        os.environ["CA_SECRET_BACKEND"] = "keychain"
        if locked:
            os.environ["CA_FAKE_KEYRING_LOCKED"] = "1"
        name = workers.call("keyring", "backend", {})["name"]
        self.assertEqual(name, FAKE_BACKEND, "the keyring worker must use the fake backend")

    def fake_entries(self) -> dict:
        """``{"<service>\\n<account>": password}``, or a list where a key holds several items."""
        if not self.keyring_file.exists():
            return {}
        raw = json.loads(self.keyring_file.read_text(encoding="utf-8"))
        return {key: items[0] if len(items) == 1 else items for key, items in raw.items()}

    def seed_fake_items(self, key: str, *passwords: str) -> None:
        """Put items in the fake keychain directly, as another app (the Rust one) would."""
        raw = json.loads(self.keyring_file.read_text(encoding="utf-8")) if self.keyring_file.exists() else {}
        raw[key] = [*raw.get(key, []), *passwords]
        self.keyring_file.write_text(json.dumps(raw, sort_keys=True), encoding="utf-8")
