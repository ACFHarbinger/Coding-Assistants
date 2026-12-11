"""``SecretError``, ``SecretSource``, ``SecretStatus`` and ``validate_key`` (``secret/mod.rs``)."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol

from src.agents.secret.string import SecretString
from src.shared.errors import JobError

# Where a resolved credential came from (serde snake_case). The value never crosses a route.
KEYCHAIN = "keychain"
FILE = "file"
ENV_VAR = "env_var"
NONE = "none"

_DISPLAY = {
    "unavailable": "secret store unavailable: {}",
    "backend": "secret store error: {}",
    "invalid_key": "invalid credential key: {}",
}
_STATUS = {"unavailable": 503, "backend": 500, "invalid_key": 400}


class SecretError(Exception):
    """``SecretError``: ``unavailable`` (locked or unreachable; the credential may still be
    set), ``backend`` (a real fault) or ``invalid_key``. ``str()`` is Rust's ``Display``."""

    def __init__(self, kind: str, detail: str) -> None:
        if kind not in _DISPLAY:
            raise ValueError(f"unknown secret error kind {kind!r}")
        super().__init__(_DISPLAY[kind].format(detail))
        self.kind = kind
        self.detail = detail

    def job_error(self) -> JobError:
        return JobError(str(self), _STATUS[self.kind])


@dataclass(frozen=True)
class SecretStatus:
    """All a caller is ever told about a stored secret."""

    key: str
    source: str
    is_set: bool
    updated_at: int | None = None

    def to_json(self) -> dict:
        return {"key": self.key, "source": self.source, "isSet": self.is_set, "updatedAt": self.updated_at}


class SecretBackend(Protocol):
    """A secret store: the keychain or the file vault."""

    def kind(self) -> str: ...
    def available(self) -> bool: ...
    def set(self, key: str, secret: str) -> None: ...
    def get(self, key: str) -> SecretString | None: ...
    def delete(self, key: str) -> None: ...
    def status(self, key: str) -> tuple[bool, int | None]: ...


_KEY_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-.:")


def validate_key(key: str) -> None:
    """An env-var name or a catalog id: 1 to 128 bytes of ASCII letters, digits and ``_-.:``."""
    if key and len(key.encode("utf-8", "surrogatepass")) <= 128 and all(c in _KEY_CHARS for c in key):
        return
    raise SecretError("invalid_key", key)


def now_unix() -> int:
    return int(time.time())
