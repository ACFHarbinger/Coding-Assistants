"""Telegram pairing code and allow-list, persisted next to ``hub.db``
(``crates/hub/src/remote/binding.rs``).

``<data root>/telegram_binding.json`` is the serde struct ``BindingFile`` written with
``to_string_pretty``, so Rust's ``ca telegram`` reads what Python writes and back. Errors are
``StoreError`` with ``HubError``'s text (``invalid argument: pairing code does not match``).
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path

from src.agents import serde_json
from src.agents.remote import _typed as t
from src.agents.store.clock import Rfc3339Error, now_ns, parse_rfc3339, rfc3339
from src.agents.store.errors import invalid
from src.agents.store.journal import io_error
from src.agents.store.text import trim

BINDING_FILE = "telegram_binding.json"
PAIRING_MINUTES = 10
NOTIFIED_WAKE_CAP = 64


def new_pairing_code() -> str:
    """``Uuid::new_v4().simple().to_string()[..6].to_uppercase()``."""
    return uuid.uuid4().hex[:6].upper()


def ascii_upper(text: str) -> str:
    """``str::to_ascii_uppercase``."""
    return "".join(chr(ord(c) - 32) if "a" <= c <= "z" else c for c in text)


def pairing_expired(expires_at: str) -> bool:
    """``DateTime::parse_from_rfc3339(expires_at) < Utc::now()``; a bad value is an error."""
    try:
        expires = parse_rfc3339(expires_at)
    except Rfc3339Error as err:
        raise invalid(f"pairing expiry: {err}") from err
    return expires < now_ns()


@dataclass
class BoundUser:
    """Telegram user allowed to command this hub."""

    user_id: int
    chat_id: int
    username: str | None
    bound_at: str

    def to_json(self) -> dict:
        return {"user_id": self.user_id, "chat_id": self.chat_id, "username": self.username,
                "bound_at": self.bound_at}


@dataclass
class Pairing:
    code: str
    expires_at: str


@dataclass
class BindingFile:
    pairing: Pairing | None = None
    bound: list[BoundUser] = field(default_factory=list)
    notified_wake_ids: list[str] = field(default_factory=list)
    # Telegram's exclusive getUpdates offset, persisted so a restart cannot replay a command.
    update_offset: int = 0

    @classmethod
    def from_json(cls, value: object) -> BindingFile:
        obj = t.struct(value, "BindingFile")
        pairing = obj.get("pairing")
        if pairing is not None:
            p = t.struct(pairing, "Pairing")
            pairing = Pairing(t.string(t.required(p, "code")), t.string(t.required(p, "expires_at")))
        bound = []
        for item in t.sequence(obj.get("bound", [])):
            u = t.struct(item, "BoundUser")
            bound.append(BoundUser(t.i64(t.required(u, "user_id")), t.i64(t.required(u, "chat_id")),
                                   t.opt_string(u.get("username")), t.string(t.required(u, "bound_at"))))
        notified = [t.string(i) for i in t.sequence(obj.get("notified_wake_ids", []))]
        return cls(pairing, bound, notified, t.i64(obj.get("update_offset", 0)))

    def to_json(self) -> dict:
        pairing = None if self.pairing is None else {"code": self.pairing.code,
                                                     "expires_at": self.pairing.expires_at}
        return {"pairing": pairing, "bound": [u.to_json() for u in self.bound],
                "notified_wake_ids": list(self.notified_wake_ids), "update_offset": self.update_offset}


class BindingStore:
    """Durable allow-list for one hub. Not thread-safe: one owner at a time."""

    def __init__(self, path: Path, data: BindingFile) -> None:
        self.path = path
        self.data = data

    @classmethod
    def open(cls, data_dir: Path | str) -> BindingStore:
        path = Path(data_dir) / BINDING_FILE
        if not path.exists():
            return cls(path, BindingFile())
        try:
            raw = path.read_bytes()
        except OSError as err:
            raise io_error(err) from err
        try:
            data = BindingFile.from_json(serde_json.loads_bytes(raw))
        except ValueError as err:
            raise invalid(f"telegram binding: {err}") from err
        return cls(path, data)

    def issue_pairing(self) -> str:
        code = new_pairing_code()
        self.data.pairing = Pairing(code, rfc3339(now_ns() + PAIRING_MINUTES * 60 * 1_000_000_000))
        self.save()
        return code

    def is_bound(self, user_id: int) -> bool:
        return any(user.user_id == user_id for user in self.data.bound)

    def bound_users(self) -> list[BoundUser]:
        return self.data.bound

    def update_offset(self) -> int:
        return self.data.update_offset

    def advance_update_offset(self, offset: int) -> None:
        """Advance the durable update cursor after a batch was handled."""
        if offset > self.data.update_offset:
            self.data.update_offset = offset
            self.save()

    def redeem(self, user_id: int, chat_id: int, username: str | None, code: str) -> None:
        pairing = self.data.pairing
        if pairing is None:
            raise invalid("no pairing code is active")
        if pairing.code != ascii_upper(trim(code)):
            raise invalid("pairing code does not match")
        if pairing_expired(pairing.expires_at):
            self.data.pairing = None
            self.save()
            raise invalid("pairing code expired")
        if not self.is_bound(user_id):
            self.data.bound.append(BoundUser(user_id, chat_id, username, rfc3339(now_ns())))
        self.data.pairing = None
        self.save()

    def unbind(self, user_id: int | None) -> int:
        before = len(self.data.bound)
        if user_id is not None:
            self.data.bound = [u for u in self.data.bound if u.user_id != user_id]
        else:
            self.data.bound = []
        self.save()
        return before - len(self.data.bound)

    def mark_wake_notified(self, wake_id: str) -> bool:
        if self.was_wake_notified(wake_id):
            return False
        self.data.notified_wake_ids.append(wake_id)
        if len(self.data.notified_wake_ids) > NOTIFIED_WAKE_CAP:
            del self.data.notified_wake_ids[: len(self.data.notified_wake_ids) - NOTIFIED_WAKE_CAP]
        self.save()
        return True

    def was_wake_notified(self, wake_id: str) -> bool:
        return wake_id in self.data.notified_wake_ids

    def save(self) -> None:
        """``File::create`` then write: truncating, not atomic, as Rust's Telegram store."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as handle:
                handle.write(t.pretty(self.data.to_json()))
        except OSError as err:
            raise io_error(err) from err
