"""``python -m src.agents.workers.keyring``: keychain entries and the vault cipher (see ``__init__.py``)."""

from __future__ import annotations

import base64
import binascii

import keyring
import keyring.errors
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

from src.agents.workers.protocol import serve
from src.shared.errors import JobError

REFUSED = 422
MAX_DUPLICATES = 16
# keyring's "the store is locked or not there" errors: Rust's NoStorageAccess / PlatformFailure.
_UNAVAILABLE = (keyring.errors.KeyringLocked, keyring.errors.NoKeyringError, keyring.errors.InitError)


def _params(params: object) -> dict:
    if not isinstance(params, dict):
        raise JobError("params must be an object", 400)
    return params


def _text(params: dict, name: str) -> str:
    value = params.get(name)
    if not isinstance(value, str):
        raise JobError(f"{name} must be a string", 400)
    return value


def _bytes(params: dict, name: str) -> bytes:
    value = params.get(name)
    if not isinstance(value, str):
        raise JobError(f"{name} must be base64 text", 400)
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise JobError(f"{name} must be base64 text", 400) from exc


def _keychain_error(exc: BaseException) -> JobError:
    """The backend's own text is never forwarded or logged: a backend may quote the password in it.

    Rust's ``map_error`` makes ``NoStorageAccess`` and ``PlatformFailure`` "unavailable" (503).
    Python ``keyring`` raises its own locked/init errors for the first; anything that is not a
    ``KeyringError`` (a D-Bus or OS fault surfacing from the backend) is the second. Other
    ``KeyringError``s are a backend fault (500).
    """
    detail = f"keychain refused the request ({type(exc).__name__})"
    if isinstance(exc, _UNAVAILABLE) or not isinstance(exc, keyring.errors.KeyringError):
        return JobError(detail, 503)
    return JobError(detail, 500)


def backend(params: object) -> dict:
    del params
    current = keyring.get_keyring()
    return {"name": f"{type(current).__module__}.{type(current).__qualname__}"}


def probe(params: object) -> dict:
    params = _params(params)
    service, account = _text(params, "service"), _text(params, "account")
    try:
        keyring.get_password(service, account)
    except Exception as exc:  # noqa: BLE001 — Rust counts only NoStorageAccess / PlatformFailure as "no"
        return {"available": _keychain_error(exc).status != 503}
    return {"available": True}


def get(params: object) -> dict:
    params = _params(params)
    service, account = _text(params, "service"), _text(params, "account")
    try:
        return {"password": keyring.get_password(service, account)}
    except Exception as exc:  # noqa: BLE001 — see _keychain_error
        raise _keychain_error(exc) from None


def _delete_every_match(service: str, account: str) -> None:
    """Remove every entry for ``(service, account)``.

    Rust's ``keyring`` and Python's ``keyring`` tag Secret Service items differently, so the
    same service and account can hold two items (one per library). Python's ``delete_password``
    removes only the first match, so this repeats until ``get_password`` finds nothing.
    """
    for _ in range(MAX_DUPLICATES):
        if keyring.get_password(service, account) is None:
            return
        try:
            keyring.delete_password(service, account)
        except keyring.errors.PasswordDeleteError:
            return  # already gone: Rust's NoEntry
    if keyring.get_password(service, account) is not None:
        raise JobError(f"keychain holds more than {MAX_DUPLICATES} entries for one key", 500)


def set_password(params: object) -> dict:
    """Replace the entry. Any earlier entry for the key goes first, so no stale duplicate is
    left for a later read to find (see ``_delete_every_match``). If the write then fails, the
    value that was read back first is put back (best effort), as Rust's failed set keeps it."""
    params = _params(params)
    service, account, password = _text(params, "service"), _text(params, "account"), _text(params, "password")
    try:
        previous = keyring.get_password(service, account)
        _delete_every_match(service, account)
    except JobError:
        raise
    except Exception as exc:  # noqa: BLE001 — see _keychain_error
        raise _keychain_error(exc) from None
    try:
        keyring.set_password(service, account, password)
    except Exception as exc:  # noqa: BLE001 — see _keychain_error
        if previous is not None:
            try:
                keyring.set_password(service, account, previous)
            except Exception:  # noqa: BLE001, S110 — the first fault is the one to report
                pass
        raise _keychain_error(exc) from None
    return {}


def delete(params: object) -> dict:
    params = _params(params)
    service, account = _text(params, "service"), _text(params, "account")
    try:
        _delete_every_match(service, account)
    except JobError:
        raise
    except Exception as exc:  # noqa: BLE001 — see _keychain_error
        raise _keychain_error(exc) from None
    return {}


def _cipher(params: dict) -> ChaCha20Poly1305:
    key = _bytes(params, "key")
    if len(key) != 32:
        raise JobError("failed to initialize cipher key", 400)
    return ChaCha20Poly1305(key)


def seal(params: object) -> dict:
    params = _params(params)
    cipher = _cipher(params)
    nonce = _bytes(params, "nonce")
    if len(nonce) != 12:
        raise JobError("failed to construct AEAD nonce", 400)
    try:
        sealed = cipher.encrypt(nonce, _bytes(params, "data"), _bytes(params, "aad"))
    except JobError:
        raise
    except Exception as exc:  # noqa: BLE001 — never log a traceback that could hold plaintext
        raise JobError(f"failed to seal vault payload ({type(exc).__name__})", 500) from None
    return {"data": base64.b64encode(sealed).decode("ascii")}


def open_sealed(params: object) -> dict:
    params = _params(params)
    cipher = _cipher(params)
    nonce = _bytes(params, "nonce")
    if len(nonce) != 12:
        raise JobError("failed to construct AEAD nonce", 400)
    try:
        plain = cipher.decrypt(nonce, _bytes(params, "data"), _bytes(params, "aad"))
    except JobError:
        raise
    except InvalidTag:
        raise JobError("vault decryption or integrity check failed (tampered or wrong key)", REFUSED) from None
    except Exception as exc:  # noqa: BLE001 — never log a traceback that could hold plaintext
        raise JobError(f"failed to open vault payload ({type(exc).__name__})", 500) from None
    return {"data": base64.b64encode(plain).decode("ascii")}


serve({"backend": backend, "probe": probe, "get": get, "set": set_password, "delete": delete,
       "seal": seal, "open": open_sealed})
