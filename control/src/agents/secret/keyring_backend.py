"""The OS-keychain backend (``crates/hub/src/secret/keyring_backend.rs``).

Each credential is one keychain entry: service ``coding-assistants``, account the credential
key. The stored password is a small JSON envelope, ``{"secret":"...","updated_at":<unix
seconds>}``, so ``status`` can report when it was set. A password that is not our envelope (an
entry made by hand) is the bare secret with no timestamp.

The keychain calls run in the ``keyring`` worker (Python ``keyring`` under the repo ``.venv``).
A locked or unreachable keychain is ``unavailable``, which ``status`` reads as "not set".

**Interop with Rust's entries (Linux Secret Service).** Rust's ``keyring`` 3.6 tags an item
``{service, username, target=default, application=rust-keyring}``; Python's tags it ``{service,
username, application=Python keyring library}``, so a Python write next to a Rust item adds a
second item instead of replacing it. The worker's ``set`` and ``delete`` therefore remove every
item for the key first. Python finds items by service and account, so it reads Rust's; Rust
searches by ``target`` first and, when nothing matches, by service and account in the default
collection, so it reads the one item a Python ``set`` leaves. Between the removal and the write
of a ``set`` the key is briefly unset; a write that fails puts the old value back (best
effort, as a Python-tagged item). Only a fake backend has run this; the real Secret Service
has not.
"""

from __future__ import annotations

import os
import sys

from src.agents.secret import typed_json, worker
from src.agents.secret.errors import KEYCHAIN, SecretError, now_unix
from src.agents.secret.string import SecretString
from src.agents.store.jsontext import string_text

KEYCHAIN_SERVICE = "coding-assistants"
PROBE_ACCOUNT = "__ca_probe__"


def parse_envelope(raw: str) -> tuple[str, int | None]:
    """``Envelope::parse``: our envelope's ``(secret, updated_at)``, else ``(raw, None)``."""
    try:
        found = typed_json.fields(typed_json.pairs(raw), ("secret", "updated_at"))
        if "secret" not in found:
            raise ValueError("missing field `secret`")
        return (typed_json.string(found["secret"], "secret"),
                typed_json.opt_i64(found.get("updated_at"), "updated_at"))
    except ValueError:
        return (raw, None)


def envelope_text(secret: str, updated_at: int | None) -> str:
    """The envelope as serde writes it: ``secret`` first, a missing time as ``null``."""
    stamp = "null" if updated_at is None else str(updated_at)
    return f'{{"secret":{string_text(secret)},"updated_at":{stamp}}}'


class KeyringBackend:
    """The OS keychain, through the worker."""

    def kind(self) -> str:
        return KEYCHAIN

    def available(self) -> bool:
        """Whether the keychain answers. On Linux, no session bus means no (libdbus would try
        to start one and stall), so the worker is not even asked."""
        if sys.platform.startswith("linux") and "DBUS_SESSION_BUS_ADDRESS" not in os.environ:
            return False
        try:
            reply = worker.call("probe", {"service": KEYCHAIN_SERVICE, "account": PROBE_ACCOUNT})
        except SecretError:
            return False
        return reply.get("available") is True

    def set(self, key: str, secret: str) -> None:
        worker.call("set", {"service": KEYCHAIN_SERVICE, "account": key,
                            "password": envelope_text(secret, now_unix())})

    def _password(self, key: str) -> str | None:
        reply = worker.call("get", {"service": KEYCHAIN_SERVICE, "account": key})
        password = reply.get("password")
        if password is not None and not isinstance(password, str):
            raise SecretError("backend", f"worker {worker.WORKER} sent a bad reply")
        return password

    def get(self, key: str) -> SecretString | None:
        password = self._password(key)
        return None if password is None else SecretString(parse_envelope(password)[0])

    def delete(self, key: str) -> None:
        worker.call("delete", {"service": KEYCHAIN_SERVICE, "account": key})

    def status(self, key: str) -> tuple[bool, int | None]:
        try:
            password = self._password(key)
        except SecretError as err:
            if err.kind == "unavailable":
                return (False, None)
            raise
        return (False, None) if password is None else (True, parse_envelope(password)[1])
