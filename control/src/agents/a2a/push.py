"""Per-task A2A webhook configs (``crates/hub/src/a2a/push.rs``, issue #364).

They live in ``<data root>/a2a_push_configs.json`` next to ``hub.db``. Writes are atomic (temp
file, then rename) and go through one process-wide lock, so listener threads and the notifier
never interleave a read-modify-write. A webhook credential is never stored here: it goes to
the secret store under ``a2a.push.<task>.<config>`` and the entry only says
``has_credentials``.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import threading
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from src.agents.serde_json import loads as serde_loads
from src.agents.providers.values import io_error_text
from src.agents.store.errors import StoreError, invalid
from src.agents.store.text import trim

T = TypeVar("T")

PUSH_CONFIG_FILE = "a2a_push_configs.json"
MAX_CONFIGS_PER_TASK = 10
MAX_CONFIGS_TOTAL = 256
MAX_URL_LEN = 2048
MAX_ID_LEN = 64

# One entry in serde's field order; the file is ``{"configs": [entry, ...]}``.
ENTRY_FIELDS = ("task_id", "config_id", "url", "token", "auth_schemes", "has_credentials", "enabled",
                "created_at", "last_notified_state")

_LOCK = threading.RLock()


def vault_key_for(task_id: str, config_id: str) -> str:
    """The secret-store key of one config's webhook credential."""
    return f"a2a.push.{task_id}.{config_id}"


def is_valid_id(value: str) -> bool:
    """Task and config ids must fit a secret-store key: ``[A-Za-z0-9_.-]``, 1..=64 bytes."""
    return 0 < len(value) <= MAX_ID_LEN and all(c.isascii() and (c.isalnum() or c in "_-.") for c in value)


def entry(task_id: str, config_id: str, url: str, created_at: str, *, token: str | None = None,
          auth_schemes: list[str] | None = None, has_credentials: bool = False, enabled: bool = True,
          last_notified_state: str | None = None) -> dict:
    """A ``PushConfigEntry`` in field order."""
    return {"task_id": task_id, "config_id": config_id, "url": url, "token": token,
            "auth_schemes": list(auth_schemes or []), "has_credentials": has_credentials,
            "enabled": enabled, "created_at": created_at, "last_notified_state": last_notified_state}


def _entry_from_json(value: object) -> dict:
    if not isinstance(value, dict):
        raise ValueError("invalid type: expected struct PushConfigEntry")
    for key in ("task_id", "config_id", "url", "created_at"):
        if key not in value:
            raise ValueError(f"missing field `{key}`")
        if not isinstance(value[key], str):
            raise ValueError(f"invalid type: expected a string for `{key}`")
    token = value.get("token")
    state = value.get("last_notified_state")
    schemes = value.get("auth_schemes", [])
    has = value.get("has_credentials", False)
    enabled = value.get("enabled", True)
    if token is not None and not isinstance(token, str) or state is not None and not isinstance(state, str):
        raise ValueError("invalid type: expected a string or null")
    if not isinstance(schemes, list) or not all(isinstance(s, str) for s in schemes):
        raise ValueError("invalid type: expected a sequence of strings for `auth_schemes`")
    if not isinstance(has, bool) or not isinstance(enabled, bool):
        raise ValueError("invalid type: expected a boolean")
    return entry(value["task_id"], value["config_id"], value["url"], value["created_at"], token=token,
                 auth_schemes=schemes, has_credentials=has, enabled=enabled, last_notified_state=state)


class PushConfigStore:
    """The configs of one data root."""

    def __init__(self, path: Path, configs: list[dict]) -> None:
        self.path = path
        self._configs = configs

    @classmethod
    def open(cls, data_dir: Path | str) -> PushConfigStore:
        path = Path(data_dir) / PUSH_CONFIG_FILE
        if not path.exists():
            return cls(path, [])
        try:
            raw = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise StoreError("io", "stream did not contain valid UTF-8") from None
        except OSError as err:
            raise StoreError("io", io_error_text(err)) from None
        try:
            # Field-level texts are close to serde's, without its line and column.
            data = serde_loads(raw)
            if not isinstance(data, dict):
                raise ValueError("invalid type: expected struct PushConfigFile")
            configs = data.get("configs", [])
            if not isinstance(configs, list):
                raise ValueError("invalid type: expected a sequence for `configs`")
            parsed = [_entry_from_json(item) for item in configs]
        except ValueError as err:
            raise invalid(f"a2a push configs: {err}") from None
        return cls(path, parsed)

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps({"configs": self._configs}, indent=2, ensure_ascii=False)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, self.path)

    def configs(self) -> list[dict]:
        return list(self._configs)

    def count_for_task(self, task_id: str) -> int:
        return sum(1 for item in self._configs if item["task_id"] == task_id)

    def find(self, task_id: str, config_id: str) -> dict | None:
        for item in self._configs:
            if item["task_id"] == task_id and item["config_id"] == config_id:
                return item
        return None

    def list_for_task(self, task_id: str) -> list[dict]:
        return [dict(item) for item in self._configs if item["task_id"] == task_id]

    def upsert(self, new: dict) -> None:
        """Insert or replace the ``(task_id, config_id)`` slot."""
        for index, item in enumerate(self._configs):
            if item["task_id"] == new["task_id"] and item["config_id"] == new["config_id"]:
                self._configs[index] = new
                return
        self._configs.append(new)

    def remove(self, task_id: str, config_id: str) -> dict | None:
        for index, item in enumerate(self._configs):
            if item["task_id"] == task_id and item["config_id"] == config_id:
                return self._configs.pop(index)
        return None


def read_store(data_dir: Path | str, read: Callable[[PushConfigStore], T]) -> T:
    """A consistent snapshot under the mutation lock."""
    with _LOCK:
        return read(PushConfigStore.open(data_dir))


def update_store(data_dir: Path | str, mutate: Callable[[PushConfigStore], T]) -> T:
    """Open under the lock, mutate, save: the only write path. ``mutate`` raising saves nothing."""
    with _LOCK:
        store = PushConfigStore.open(data_dir)
        out = mutate(store)
        store.save()
        return out


# ---------------------------------------------------------------------------- callback URLs

# What the ``http`` crate's ``Uri`` parser accepts, closely enough: printable ASCII without
# space, ``"``, ``<``, ``>``, ``\``, ``^``, `````, ``{``, ``|`` and ``}``.
_URI_CHAR = re.compile(r"[A-Za-z0-9\-._~:/?#\[\]@!$&'()*+,;=%]*")
_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.\-]*")


def _authority_host(authority: str) -> str | None:
    """The host of ``authority`` (userinfo already refused); None when the port is bad."""
    if authority.startswith("["):
        close = authority.find("]")
        if close < 0:
            return None
        host, rest = authority[1:close], authority[close + 1:]
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            return None
        if rest and not (rest.startswith(":") and _port_ok(rest[1:])):
            return None
        return host
    host, colon, port = authority.rpartition(":") if ":" in authority else (authority, "", "")
    if colon and not _port_ok(port):
        return None
    if "[" in host or "]" in host:
        return None
    return host


def _port_ok(port: str) -> bool:
    return port == "" or port.isascii() and port.isdigit() and int(port) <= 65535


def validate_callback_url(url: str) -> None:
    """http(s) only, a host, no userinfo, at most 2048 bytes; raises ``ValueError`` with the
    reason. Loopback and private addresses are allowed (the caller holds the pairing token)."""
    trimmed = trim(url)
    if not trimmed:
        raise ValueError("callback url must not be empty")
    if len(trimmed.encode("utf-8", "surrogatepass")) > MAX_URL_LEN:
        raise ValueError(f"callback url exceeds {MAX_URL_LEN} chars")
    not_uri = ValueError("callback url is not a valid URI")
    if not trimmed.isascii() or _URI_CHAR.fullmatch(trimmed) is None:
        raise not_uri
    scheme, sep, rest = trimmed.partition("://")
    if not sep:
        # Origin form ("/path"), "*" or authority form ("host:port") parse but have no scheme.
        if trimmed.startswith("/") or trimmed == "*" or _authority_host(trimmed) is not None and "/" not in trimmed:
            raise ValueError("callback url must use http or https")
        raise not_uri
    if _SCHEME.fullmatch(scheme) is None:
        raise not_uri
    authority = re.split(r"[/?#]", rest, maxsplit=1)[0]
    if not authority:
        raise not_uri
    if scheme.lower() not in ("http", "https"):
        raise ValueError("callback url must use http or https")
    if "@" in authority:
        raise ValueError("callback url must not embed userinfo credentials")
    host = _authority_host(authority)
    if host is None:
        raise not_uri
    if not host:
        raise ValueError("callback url needs a host")
