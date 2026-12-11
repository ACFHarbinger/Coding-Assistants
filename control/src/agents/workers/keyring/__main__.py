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


def _keychain_error(exc: Exception) -> JobError:
    """The backend's own text is not forwarded: a third-party backend may put anything in it."""
    detail = f"keychain refused the request ({type(exc).__name__})"
    if isinstance(exc, _UNAVAILABLE):
        return JobError(detail, 503)
    return JobError(detail, 500)


def backend(params: object) -> dict:
    del params
    current = keyring.get_keyring()
    return {"name": f"{type(current).__module__}.{type(current).__qualname__}"}


def probe(params: object) -> dict:
    params = _params(params)
    try:
        keyring.get_password(_text(params, "service"), _text(params, "account"))
    except _UNAVAILABLE:
        return {"available": False}
    except keyring.errors.KeyringError:
        return {"available": True}  # Rust counts only NoStorageAccess / PlatformFailure as "no"
    return {"available": True}


def get(params: object) -> dict:
    params = _params(params)
    try:
        return {"password": keyring.get_password(_text(params, "service"), _text(params, "account"))}
    except keyring.errors.KeyringError as exc:
        raise _keychain_error(exc) from None


def set_password(params: object) -> dict:
    params = _params(params)
    try:
        keyring.set_password(_text(params, "service"), _text(params, "account"), _text(params, "password"))
    except keyring.errors.KeyringError as exc:
        raise _keychain_error(exc) from None
    return {}


def delete(params: object) -> dict:
    params = _params(params)
    service, account = _text(params, "service"), _text(params, "account")
    try:
        keyring.delete_password(service, account)
    except keyring.errors.PasswordDeleteError:
        pass  # already gone: Rust's NoEntry
    except keyring.errors.KeyringError as exc:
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
    sealed = cipher.encrypt(nonce, _bytes(params, "data"), _bytes(params, "aad"))
    return {"data": base64.b64encode(sealed).decode("ascii")}


def open_sealed(params: object) -> dict:
    params = _params(params)
    cipher = _cipher(params)
    nonce = _bytes(params, "nonce")
    if len(nonce) != 12:
        raise JobError("failed to construct AEAD nonce", 400)
    try:
        plain = cipher.decrypt(nonce, _bytes(params, "data"), _bytes(params, "aad"))
    except InvalidTag:
        raise JobError("vault decryption or integrity check failed (tampered or wrong key)", REFUSED) from None
    return {"data": base64.b64encode(plain).decode("ascii")}


serve({"backend": backend, "probe": probe, "get": get, "set": set_password, "delete": delete,
       "seal": seal, "open": open_sealed})
