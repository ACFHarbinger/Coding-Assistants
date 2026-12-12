"""Discord pairing code and allow-list, persisted next to ``hub.db``
(``crates/hub/src/remote/discord_binding.rs``).

Like the Telegram store, with snowflake (u64) ids and a per-channel message cursor. Every
mutation takes a cross-process lock (``flock`` on ``.discord_binding.json.lock``, the kernel
lock Rust's ``File::try_lock`` takes), reloads the file inside it, applies the change and
writes atomically (temp file, fsync, rename). A reload that fails clears the in-memory
allow-list, so a stale authorization cannot be used (fail closed).
"""

from __future__ import annotations

import errno
import fcntl
import json
import os
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import TypeVar

from src.agents import serde_json
from src.agents.remote import _typed as t
from src.agents.remote.binding import PAIRING_MINUTES, NOTIFIED_WAKE_CAP, ascii_upper, new_pairing_code, pairing_expired
from src.agents.store.clock import now_ns, rfc3339
from src.agents.store.errors import invalid
from src.agents.store.journal import io_error
from src.agents.store.text import trim

BINDING_FILE = "discord_binding.json"
LOCK_TIMEOUT_SECS = 5.0
LOCK_POLL_SECS = 0.01

T = TypeVar("T")


@dataclass
class BoundUser:
    """Discord user allowed to command this hub."""

    user_id: int
    channel_id: int  # the channel the user paired in; replies and wake pushes go here
    username: str | None
    bound_at: str

    def to_json(self) -> dict:
        return {"user_id": self.user_id, "channel_id": self.channel_id, "username": self.username,
                "bound_at": self.bound_at}


@dataclass
class Pairing:
    code: str
    expires_at: str
    channel_id: int  # the channel the runner polls while waiting for /start <code>


@dataclass
class BindingFile:
    pairing: Pairing | None = None
    bound: list[BoundUser] = field(default_factory=list)
    notified_wake_ids: list[str] = field(default_factory=list)
    # Highest message snowflake already handled, per channel.
    channel_cursors: dict[int, int] = field(default_factory=dict)

    @classmethod
    def from_json(cls, value: object) -> BindingFile:
        obj = t.struct(value, "BindingFile")
        pairing = obj.get("pairing")
        if pairing is not None:
            p = t.struct(pairing, "Pairing")
            pairing = Pairing(t.string(t.required(p, "code")), t.string(t.required(p, "expires_at")),
                              t.u64(t.required(p, "channel_id")))
        bound = []
        for item in t.sequence(obj.get("bound", [])):
            u = t.struct(item, "BoundUser")
            bound.append(BoundUser(t.u64(t.required(u, "user_id")), t.u64(t.required(u, "channel_id")),
                                   t.opt_string(u.get("username")), t.string(t.required(u, "bound_at"))))
        notified = [t.string(i) for i in t.sequence(obj.get("notified_wake_ids", []))]
        cursors_raw = obj.get("channel_cursors", {})
        if not isinstance(cursors_raw, dict):
            raise t.invalid_type(cursors_raw, "a map")
        cursors = {t.u64_key(k): t.u64(v) for k, v in cursors_raw.items()}
        return cls(pairing, bound, notified, cursors)

    def to_json(self) -> dict:
        pairing = None if self.pairing is None else {
            "code": self.pairing.code, "expires_at": self.pairing.expires_at, "channel_id": self.pairing.channel_id}
        return {"pairing": pairing, "bound": [u.to_json() for u in self.bound],
                "notified_wake_ids": list(self.notified_wake_ids),
                "channel_cursors": {str(k): self.channel_cursors[k] for k in sorted(self.channel_cursors)}}


class BindingLockGuard:
    """Cross-process mutex for binding mutations: the kernel lock on the lock file, held until
    ``release``. The timeout bounds how long a waiter polls; a live owner is never expired, and
    the lock file is never unlinked."""

    def __init__(self, fd: int) -> None:
        self._fd: int | None = fd

    @classmethod
    def acquire(cls, lock_path: Path, timeout: float = LOCK_TIMEOUT_SECS) -> BindingLockGuard:
        try:
            lock_path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o644)
        except OSError as err:
            raise io_error(err) from err
        start = time.monotonic()
        try:
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError as err:
                    if err.errno not in (errno.EWOULDBLOCK, errno.EAGAIN):
                        raise io_error(err) from err
                    if time.monotonic() - start >= timeout:
                        raise invalid("discord binding lock timeout") from None
                    time.sleep(LOCK_POLL_SECS)
            record = {"pid": os.getpid(), "nonce": str(uuid.uuid4()), "created_at_ms": time.time_ns() // 1_000_000}
            encoded = json.dumps(record, separators=(",", ":")).encode()
            try:
                os.ftruncate(fd, 0)
                os.lseek(fd, 0, os.SEEK_SET)
                os.write(fd, encoded)
                os.fsync(fd)
            except OSError as err:
                raise io_error(err) from err
        except BaseException:
            os.close(fd)  # closing drops the flock too
            raise
        return cls(fd)

    def release(self) -> None:
        fd, self._fd = self._fd, None
        if fd is not None:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    def __enter__(self) -> BindingLockGuard:
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()


class BindingStore:
    """Durable Discord allow-list for one hub."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.data = BindingFile()

    @classmethod
    def open(cls, data_dir: Path | str) -> BindingStore:
        store = cls(Path(data_dir) / BINDING_FILE)
        store.reload()
        return store

    def reload(self) -> None:
        """Read the file again so an external unbind or pair takes effect at once. On any
        failure the in-memory allow-list is cleared and the error raised (fail closed)."""
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            raw = None
        except OSError as err:
            self.data.bound = []
            raise io_error(err) from err
        if raw is None:
            self.data = BindingFile()
            return
        try:
            self.data = BindingFile.from_json(serde_json.loads_bytes(raw))
        except ValueError as err:
            self.data.bound = []
            raise invalid(f"discord binding: {err}") from err

    def issue_pairing(self, channel_id: int) -> str:
        code = new_pairing_code()
        expires_at = rfc3339(now_ns() + PAIRING_MINUTES * 60 * 1_000_000_000)

        def apply(store: BindingStore) -> str:
            store.data.pairing = Pairing(code, expires_at, channel_id)
            return code

        return self._with_mutation(apply)

    def is_bound(self, user_id: int) -> bool:
        return any(user.user_id == user_id for user in self.data.bound)

    def bound_users(self) -> list[BoundUser]:
        return self.data.bound

    def poll_channels(self) -> list[int]:
        """Every bound channel plus the active pairing's channel, sorted, without repeats."""
        channels = {user.channel_id for user in self.data.bound}
        if self.data.pairing is not None:
            channels.add(self.data.pairing.channel_id)
        return sorted(channels)

    def cursor(self, channel_id: int) -> int | None:
        return self.data.channel_cursors.get(channel_id)

    def advance_cursor(self, channel_id: int, message_id: int) -> None:
        """Advance the durable per-channel cursor after a message was handled."""

        def apply(store: BindingStore) -> None:
            cursors = store.data.channel_cursors
            cursors[channel_id] = max(cursors.get(channel_id, 0), message_id)

        self._with_mutation(apply)

    def redeem(self, user_id: int, channel_id: int, username: str | None, code: str) -> None:
        def apply(store: BindingStore) -> None:
            pairing = store.data.pairing
            if pairing is None:
                raise invalid("no pairing code is active")
            if pairing.code != ascii_upper(trim(code)):
                raise invalid("pairing code does not match")
            if pairing_expired(pairing.expires_at):
                store.data.pairing = None
                try:
                    store.save()
                except Exception:  # noqa: BLE001 — `let _ = store.save()` in Rust
                    pass
                raise invalid("pairing code expired")
            if not store.is_bound(user_id):
                store.data.bound.append(BoundUser(user_id, channel_id, username, rfc3339(now_ns())))
            store.data.pairing = None

        self._with_mutation(apply)

    def unbind(self, user_id: int | None) -> int:
        def apply(store: BindingStore) -> int:
            before = len(store.data.bound)
            if user_id is not None:
                store.data.bound = [u for u in store.data.bound if u.user_id != user_id]
            else:
                store.data.bound = []
            return before - len(store.data.bound)

        return self._with_mutation(apply)

    def mark_wake_notified(self, wake_id: str) -> bool:
        if self.was_wake_notified(wake_id):
            return False

        def apply(store: BindingStore) -> bool:
            if store.was_wake_notified(wake_id):
                return False
            ids = store.data.notified_wake_ids
            ids.append(wake_id)
            if len(ids) > NOTIFIED_WAKE_CAP:
                del ids[: len(ids) - NOTIFIED_WAKE_CAP]
            return True

        return self._with_mutation(apply)

    def was_wake_notified(self, wake_id: str) -> bool:
        return wake_id in self.data.notified_wake_ids

    def lock_path(self) -> Path:
        return self.path.parent / f".{self.path.name}.lock"

    def _with_mutation(self, apply: Callable[[BindingStore], T]) -> T:
        with BindingLockGuard.acquire(self.lock_path()):
            self.reload()
            result = apply(self)
            self.save()
            return result

    def save(self) -> None:
        """Write a temp file beside the binding file, fsync it, then rename it over."""
        parent = self.path.parent
        tmp = parent / f".{self.path.name}.tmp-{uuid.uuid4().hex}"
        try:
            parent.mkdir(parents=True, exist_ok=True)
            with open(tmp, "w", encoding="utf-8") as handle:
                handle.write(t.pretty(self.data.to_json()))
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self.path)
        except OSError as err:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise io_error(err) from err
