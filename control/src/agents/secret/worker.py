"""Calls into the ``keyring`` worker (``src/agents/workers/keyring``), as ``SecretError``s.

The worker holds the two pieces that need packages outside the standard library: the OS
keychain (``keyring``) and the ChaCha20-Poly1305 cipher (``cryptography``). It answers a
refusal with a status this module turns back into Rust's error kind:

| Worker status | ``SecretError`` kind |
| --- | --- |
| 503, 504 (keychain locked or unreachable; worker down or timed out) | ``unavailable`` |
| 422 (a vault that does not open: tampered or wrong key) | ``backend`` |
| anything else | ``backend`` |
"""

from __future__ import annotations

import base64
import binascii

from src.agents import workers
from src.agents.secret.errors import SecretError
from src.shared.errors import JobError

WORKER = "keyring"
UNAVAILABLE_STATUSES = (503, 504)


def call(method: str, params: dict) -> dict:
    try:
        reply = workers.call(WORKER, method, params)
    except JobError as err:
        kind = "unavailable" if err.status in UNAVAILABLE_STATUSES else "backend"
        raise SecretError(kind, str(err)) from None
    if not isinstance(reply, dict):
        raise SecretError("backend", f"worker {WORKER} sent a bad reply")
    return reply


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def unb64(reply: dict, name: str) -> bytes:
    value = reply.get(name)
    try:
        if not isinstance(value, str):
            raise ValueError(name)
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise SecretError("backend", f"worker {WORKER} sent a bad reply") from None
