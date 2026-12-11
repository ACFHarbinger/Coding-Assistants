"""The file vault's format (``crates/hub/src/secret/file_crypto.rs``).

::

    0   4   magic "CAVT"
    4   1   version 1
    5   4   PBKDF2 iterations, u32 big-endian
    9   16  salt, fresh per write
    25  12  nonce, fresh per write
    37  n   ChaCha20-Poly1305 ciphertext of the JSON entry map, then the 16-byte tag

The whole 37-byte header is the AEAD's additional data. The key is PBKDF2-HMAC-SHA256 over
``seed + b":" + context`` (stdlib ``hashlib``); the cipher runs in the ``keyring`` worker.
"""

from __future__ import annotations

import hashlib
import os

from src.agents.secret import worker
from src.agents.secret.errors import SecretError

VAULT_MAGIC = b"CAVT"
VAULT_VERSION = 1
DEFAULT_PBKDF2_ITERATIONS = 100_000
SALT_LEN = 16
NONCE_LEN = 12
TAG_LEN = 16
HEADER_LEN = 4 + 1 + 4 + SALT_LEN + NONCE_LEN  # 37
OPEN_FAILED = "vault decryption or integrity check failed (tampered or wrong key)"


def derive_key(seed: bytes, user_info: str, salt: bytes, iterations: int) -> bytes:
    """A 256-bit key from the seed and the fixed context."""
    if iterations == 0:
        raise SecretError("backend", "KDF iterations cannot be zero")
    ikm = seed + b":" + user_info.encode("utf-8")
    return hashlib.pbkdf2_hmac("sha256", ikm, salt, iterations, dklen=32)


def encrypt_payload(seed: bytes, user_info: str, plaintext: bytes,
                    salt: bytes | None = None, nonce: bytes | None = None) -> bytes:
    """The whole file: header, ciphertext and tag. ``salt`` and ``nonce`` are fresh random
    bytes unless given (only to re-seal a recorded vault byte for byte)."""
    salt = os.urandom(SALT_LEN) if salt is None else salt
    nonce = os.urandom(NONCE_LEN) if nonce is None else nonce
    if len(salt) != SALT_LEN or len(nonce) != NONCE_LEN:
        raise SecretError("backend", "failed to construct AEAD nonce")
    key = derive_key(seed, user_info, salt, DEFAULT_PBKDF2_ITERATIONS)
    header = VAULT_MAGIC + bytes([VAULT_VERSION]) + DEFAULT_PBKDF2_ITERATIONS.to_bytes(4, "big") + salt + nonce
    reply = worker.call("seal", {"key": worker.b64(key), "nonce": worker.b64(nonce),
                                 "aad": worker.b64(header), "data": worker.b64(plaintext)})
    return header + worker.unb64(reply, "data")


def decrypt_payload(seed: bytes, user_info: str, data: bytes) -> bytes:
    """The plaintext; fails closed on truncation, tampering or a wrong seed."""
    if len(data) < HEADER_LEN + TAG_LEN:
        raise SecretError("backend", "vault file is truncated or too small")
    header = data[:HEADER_LEN]
    if header[:4] != VAULT_MAGIC:
        raise SecretError("backend", "invalid vault file magic bytes")
    if header[4] != VAULT_VERSION:
        raise SecretError("backend", f"unsupported vault file version: {header[4]}")
    iterations = int.from_bytes(header[5:9], "big")
    salt = header[9:9 + SALT_LEN]
    nonce = header[9 + SALT_LEN:HEADER_LEN]
    key = derive_key(seed, user_info, salt, iterations)
    try:
        reply = worker.call("open", {"key": worker.b64(key), "nonce": worker.b64(nonce),
                                     "aad": worker.b64(header), "data": worker.b64(data[HEADER_LEN:])})
    except SecretError as err:
        if err.kind == "unavailable":
            raise
        raise SecretError("backend", OPEN_FAILED) from None
    return worker.unb64(reply, "data")
