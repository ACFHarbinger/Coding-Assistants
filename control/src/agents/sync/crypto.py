"""CAS1 sync objects (``crypto.rs``): framing here, the cipher in the ``sync`` worker.

``fixtures/golden/sync/format.md`` has the format::

    0   4   magic "CAS1"
    4   1   version 1
    5   1   kind (0 blob, 1 manifest, 2 snapshot)
    6   12  nonce, fresh per object
    18  n   ChaCha20-Poly1305 ciphertext, then the 16-byte tag; AAD = bytes 0..6

The server is standard-library only, so sealing and opening run in the long-lived worker
``src/agents/workers/sync`` (``cryptography`` under the repo ``.venv``). The header checks run
here first, in Rust's order and with Rust's messages. A worker that is down or times out raises
``JobError`` (503/504), never ``SyncError``, so a reader never mistakes it for a bad object.
"""

from __future__ import annotations

import base64

from src.agents import workers
from src.agents.sync.errors import invalid
from src.agents.sync.key import CloudSyncKey
from src.agents.sync.types import KIND_NAMES, OBJECT_KINDS
from src.shared.errors import JobError

MAGIC = b"CAS1"
VERSION = 1
NONCE_LEN = 12
TAG_LEN = 16
HEADER_LEN = 4 + 1 + 1 + NONCE_LEN
AAD_LEN = 6
WORKER = "sync"
DECRYPT_FAILED = "sync object decryption failed"
# A worker reply with this status is a refused object, not a broken worker.
REFUSED_STATUS = 422


def check_header(data: bytes) -> str:
    """The object's kind name, or the ``SyncError`` ``decrypt_object`` fails with first."""
    if len(data) < HEADER_LEN + TAG_LEN:
        raise invalid("sync object is truncated")
    if data[:4] != MAGIC:
        raise invalid("sync object magic mismatch")
    if data[4] != VERSION:
        raise invalid("unsupported sync object version")
    if data[5] not in KIND_NAMES:
        raise invalid("unknown object kind")
    return KIND_NAMES[data[5]]


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def encrypt_object(key: CloudSyncKey, kind: str, plaintext: bytes) -> bytes:
    """Seal ``plaintext`` as a CAS1 object. A fresh nonce every call."""
    if kind not in OBJECT_KINDS:
        raise invalid("unknown object kind")
    try:
        reply = workers.call(WORKER, "seal", {"key": _b64(key.expose()), "kind": OBJECT_KINDS[kind],
                                              "data": _b64(plaintext)})
    except JobError as error:
        if error.status == REFUSED_STATUS:
            raise invalid(str(error)) from error
        raise
    sealed = base64.b64decode(reply["object"]) if isinstance(reply, dict) else b""
    if len(sealed) != len(plaintext) + HEADER_LEN + TAG_LEN or check_header(sealed) != kind:
        raise JobError(f"worker {WORKER} sent a bad object", 502)
    return sealed


def decrypt_object(key: CloudSyncKey, data: bytes) -> tuple[str, bytes]:
    """Open a CAS1 object: ``(kind, plaintext)``. Fails closed on truncation, wrong key, tamper."""
    kind = check_header(data)
    try:
        reply = workers.call(WORKER, "open", {"key": _b64(key.expose()), "data": _b64(data)})
    except JobError as error:
        if error.status == REFUSED_STATUS:
            raise invalid(str(error)) from error
        raise
    if not isinstance(reply, dict) or reply.get("kind") != OBJECT_KINDS[kind]:
        raise JobError(f"worker {WORKER} sent a bad reply", 502)
    return kind, base64.b64decode(reply["data"])
