"""Credential storage and lookup (``crates/hub/src/secret``, plan lane P10).

``resolve(key)`` is how every caller reads a credential: the active backend's entry wins, a
non-blank environment variable is the fallback, and a blank value on either side counts as
missing. Values come back as ``SecretString`` and never cross a route; ``SecretStatus``
(presence, source, last update) is all a caller is told.

| Module | Rust source |
| --- | --- |
| ``errors`` | ``SecretError``, ``SecretSource``, ``SecretStatus``, ``validate_key`` |
| ``string`` | ``SecretString`` |
| ``catalog`` | ``catalog.rs``, ``catalog_tools.rs``, ``catalog_sync.rs``, ``catalog_types.rs`` |
| ``keyring_backend`` | ``keyring_backend.rs`` (OS keychain, through the ``keyring`` worker) |
| ``file_backend``, ``file_crypto`` | ``file_backend.rs``, ``file_crypto.rs`` (``<data root>/secrets.vault``) |
| ``endpoint`` | ``src-tauri/src/client/endpoint_auth.rs`` |

**Which backend.** ``CA_SECRET_BACKEND=file`` or ``keychain`` forces one, read on every call.
Otherwise the keychain is used when its probe answers; the probe runs once per process, so a
keychain that was locked at first use needs a restart. On Linux the probe needs
``DBUS_SESSION_BUS_ADDRESS``.

Nothing here installs itself into other families: sync (``sync.credentials.set_backend``) and
the providers (``providers.deps.Deps.live(secret=...)``) take ``resolve`` when the server wires
them.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Callable

from src.agents.secret.catalog import CATALOG, FieldSpec, field, field_by_env_var, fields_for
from src.agents.secret.errors import (
    ENV_VAR,
    FILE,
    KEYCHAIN,
    NONE,
    SecretBackend,
    SecretError,
    SecretStatus,
    validate_key,
)
from src.agents.secret.file_backend import FileBackend
from src.agents.secret.keyring_backend import KEYCHAIN_SERVICE, KeyringBackend
from src.agents.secret.string import SecretString
from src.agents.serde_json import has_surrogate
from src.agents.store.text import trim

BACKEND_OVERRIDE_ENV = "CA_SECRET_BACKEND"

_probe_lock = threading.Lock()
_keychain_usable: bool | None = None


def reset_probe() -> None:
    """Forget the cached keychain probe (tests)."""
    global _keychain_usable
    with _probe_lock:
        _keychain_usable = None


def active_backend() -> SecretBackend:
    """The backend this process uses right now."""
    global _keychain_usable
    forced = os.environ.get(BACKEND_OVERRIDE_ENV)
    if forced == "file":
        return FileBackend()
    if forced == "keychain":
        return KeyringBackend()
    with _probe_lock:
        if _keychain_usable is None:
            _keychain_usable = KeyringBackend().available()
        usable = _keychain_usable
    return KeyringBackend() if usable else FileBackend()


def env_value(key: str) -> str | None:
    """``std::env::var``: None when unset or not valid Unicode."""
    value = os.environ.get(key)
    return value if value is not None and not has_surrogate(value) else None


def resolve(key: str) -> SecretString | None:
    """The live credential for ``key``: the active backend's entry, else the environment."""
    return resolve_with(active_backend(), env_value, key)


def resolve_with(backend: SecretBackend, env: Callable[[str], str | None], key: str) -> SecretString | None:
    try:
        secret = backend.get(key)
    except SecretError:
        secret = None
    if secret is not None and not secret.is_empty():
        return secret
    value = env(key)
    if value is None:
        return None
    secret = SecretString(value)
    return None if secret.is_empty() else secret


def _env_set(key: str) -> bool:
    value = env_value(key)
    return value is not None and bool(trim(value))


def resolved_source(key: str) -> str:
    """Which source ``resolve`` would use, without fetching the value."""
    backend = active_backend()
    try:
        is_set, _ = backend.status(key)
    except SecretError:
        is_set = False
    if is_set:
        return backend.kind()
    return ENV_VAR if _env_set(key) else NONE


def set_secret(key: str, value: str) -> SecretStatus:
    """Store or replace ``value`` for ``key`` in the active backend. The value is not returned."""
    validate_key(key)
    if not trim(value):
        raise SecretError("invalid_key", f"{key}: empty value")
    backend = active_backend()
    backend.set(key, value)
    return status_from(backend, key)


def clear_secret(key: str) -> SecretStatus:
    """Remove ``key`` from the active backend; the environment then shows through. Idempotent."""
    validate_key(key)
    backend = active_backend()
    backend.delete(key)
    return status_from(backend, key)


def secret_status(key: str) -> SecretStatus:
    """Non-secret status. Never raises: an unreachable store reads as "not set here"."""
    try:
        validate_key(key)
    except SecretError:
        return SecretStatus(key, NONE, False, None)
    return status_from(active_backend(), key)


def status_from(backend: SecretBackend, key: str) -> SecretStatus:
    try:
        is_set, updated_at = backend.status(key)
    except SecretError:
        is_set, updated_at = False, None
    if is_set:
        return SecretStatus(key, backend.kind(), True, updated_at)
    env_set = _env_set(key)
    return SecretStatus(key, ENV_VAR if env_set else NONE, env_set, None)


__all__ = [
    "BACKEND_OVERRIDE_ENV",
    "CATALOG",
    "ENV_VAR",
    "FILE",
    "KEYCHAIN",
    "KEYCHAIN_SERVICE",
    "NONE",
    "FieldSpec",
    "FileBackend",
    "KeyringBackend",
    "SecretBackend",
    "SecretError",
    "SecretStatus",
    "SecretString",
    "active_backend",
    "clear_secret",
    "field",
    "field_by_env_var",
    "fields_for",
    "reset_probe",
    "resolve",
    "resolve_with",
    "resolved_source",
    "secret_status",
    "set_secret",
    "status_from",
    "validate_key",
]
