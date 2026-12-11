"""``python -m src.agents.workers.sync``: CAS1 seal and open (see ``__init__.py``)."""

from __future__ import annotations

import base64
import binascii
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

from src.agents.workers.protocol import serve
from src.shared.errors import JobError

MAGIC = b"CAS1"
VERSION = 1
KINDS = (0, 1, 2)
NONCE_LEN = 12
TAG_LEN = 16
HEADER_LEN = 18
AAD_LEN = 6
REFUSED = 422


def _bytes(params: dict, name: str) -> bytes:
    value = params.get(name)
    if not isinstance(value, str):
        raise JobError(f"{name} must be base64 text", 400)
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise JobError(f"{name} must be base64 text", 400) from exc


def _cipher(params: object) -> tuple[dict, ChaCha20Poly1305]:
    if not isinstance(params, dict):
        raise JobError("params must be an object", 400)
    key = _bytes(params, "key")
    if len(key) != 32:
        raise JobError("cloud-sync.key must be 32 bytes", REFUSED)
    return params, ChaCha20Poly1305(key)


def seal(params: object) -> dict:
    params, cipher = _cipher(params)
    kind = params.get("kind")
    if isinstance(kind, bool) or kind not in KINDS:
        raise JobError("unknown object kind", REFUSED)
    nonce = os.urandom(NONCE_LEN)
    header = MAGIC + bytes([VERSION, kind]) + nonce
    sealed = header + cipher.encrypt(nonce, _bytes(params, "data"), header[:AAD_LEN])
    return {"object": base64.b64encode(sealed).decode("ascii")}


def open_object(params: object) -> dict:
    params, cipher = _cipher(params)
    data = _bytes(params, "data")
    if len(data) < HEADER_LEN + TAG_LEN:
        raise JobError("sync object is truncated", REFUSED)
    if data[:4] != MAGIC:
        raise JobError("sync object magic mismatch", REFUSED)
    if data[4] != VERSION:
        raise JobError("unsupported sync object version", REFUSED)
    if data[5] not in KINDS:
        raise JobError("unknown object kind", REFUSED)
    try:
        plain = cipher.decrypt(data[6:HEADER_LEN], data[HEADER_LEN:], data[:AAD_LEN])
    except InvalidTag as exc:
        raise JobError("sync object decryption failed", REFUSED) from exc
    return {"kind": data[5], "data": base64.b64encode(plain).decode("ascii")}


serve({"seal": seal, "open": open_object})
