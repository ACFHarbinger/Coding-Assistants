"""Linked external accounts (``store/linked_accounts.rs`` and the ``hub_*_account*`` commands in
``src-tauri/src/commands/settings/credentials.rs``).

A row holds metadata only: provider, label, connection kind, link time and an optional vault
key name (``token_ref``); a token never lands in ``hub.db``. Rows belong to the provisional
owner ``local``. The list merges the rows with the eight known providers, known ones first.
"""

from __future__ import annotations

import sqlite3
import time
import unicodedata

from src.agents import secret
from src.agents.routes._body import with_hub
from src.agents.settings.credentials import record_credential_audit
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.text import trim
from src.shared.errors import JobError

OWNER = "local"
KNOWN_LINKABLE_PROVIDERS: tuple[tuple[str, str], ...] = (
    ("openai", "oauth_device"),
    ("anthropic", "vendor_cli_login"),
    ("google", "vendor_cli_login"),
    ("deepseek", "oauth_device"),
    ("meta", "oauth_device"),
    ("xai", "oauth_device"),
    ("mistral", "oauth_device"),
    ("perplexity", "vendor_cli_login"),
)
MAX_LABEL_BYTES = 256

_COLUMNS = "owner, provider, external_label, connection_kind, linked_at, token_ref"


def _record(row: tuple) -> dict:
    owner, provider, label, kind, linked_at, token_ref = row
    return {"owner": owner, "provider": provider, "external_label": label,
            "connection_kind": kind, "linked_at": linked_at, "token_ref": token_ref}


# ---------------------------------------------------------------------------- store


def list_linked_accounts(conn: sqlite3.Connection, owner: str) -> list[dict]:
    rows = conn.execute(f"SELECT {_COLUMNS} FROM linked_account WHERE owner = ? ORDER BY provider ASC",
                        (owner,)).fetchall()
    return [_record(row) for row in rows]


def get_linked_account(conn: sqlite3.Connection, owner: str, provider: str) -> dict | None:
    row = conn.execute(f"SELECT {_COLUMNS} FROM linked_account WHERE owner = ? AND provider = ?",
                       (owner, provider)).fetchone()
    return None if row is None else _record(row)


def link_account(conn: sqlite3.Connection, owner: str, provider: str, external_label: str | None,
                 connection_kind: str, token_ref: str | None) -> None:
    owner, provider = trim(owner), trim(provider)
    if not owner or not provider:
        raise StoreError("invalid", "owner and provider must not be empty")
    conn.execute(
        "INSERT INTO linked_account(owner, provider, external_label, connection_kind, linked_at, token_ref)"
        " VALUES (?, ?, ?, ?, ?, ?)"
        " ON CONFLICT(owner, provider) DO UPDATE SET external_label = excluded.external_label,"
        " connection_kind = excluded.connection_kind, linked_at = excluded.linked_at,"
        " token_ref = excluded.token_ref",
        (owner, provider, external_label, connection_kind, int(time.time()), token_ref))


def unlink_account(conn: sqlite3.Connection, owner: str, provider: str) -> bool:
    cur = conn.execute("DELETE FROM linked_account WHERE owner = ? AND provider = ?",
                       (trim(owner), trim(provider)))
    return cur.rowcount > 0


# ---------------------------------------------------------------------------- commands


def _status(record: dict) -> dict:
    return {
        "provider": record["provider"],
        "externalLabel": record["external_label"],
        "connectionKind": record["connection_kind"],
        "isLinked": True,
        "linkedAt": record["linked_at"],
        "source": "vault" if record["token_ref"] is not None else "vendor_cli",
    }


def linked_account_statuses(hub: Hub) -> list[dict]:
    """``hub_list_linked_accounts``."""
    records = list_linked_accounts(hub.conn, OWNER)
    statuses: list[dict] = []
    known = {provider for provider, _ in KNOWN_LINKABLE_PROVIDERS}
    for provider, default_kind in KNOWN_LINKABLE_PROVIDERS:
        record = next((r for r in records if r["provider"] == provider), None)
        if record is not None:
            statuses.append(_status(record))
        else:
            statuses.append({"provider": provider, "externalLabel": None, "connectionKind": default_kind,
                             "isLinked": False, "linkedAt": None, "source": "none"})
    statuses.extend(_status(r) for r in records if r["provider"] not in known)
    return statuses


def _provider(raw: str) -> str:
    provider = trim(raw).lower()
    if provider not in {known for known, _ in KNOWN_LINKABLE_PROVIDERS}:
        raise JobError("unsupported account provider")
    return provider


def link_account_cli(provider: str, external_label: str | None) -> dict:
    """``hub_link_account_cli``: record a vendor-CLI login (no token)."""
    provider = _provider(provider)
    label = trim(external_label) if external_label is not None else None
    label = label or None
    if label is not None and (len(label.encode("utf-8")) > MAX_LABEL_BYTES
                              or any(unicodedata.category(c) == "Cc" for c in label)):
        raise JobError("invalid external account label")
    with_hub(lambda hub: link_account(hub.conn, OWNER, provider, label, "vendor_cli_login", None))
    record_credential_audit(f"account.{provider}", "link_cli")
    return {"provider": provider, "externalLabel": label, "connectionKind": "vendor_cli_login",
            "isLinked": True, "linkedAt": int(time.time()), "source": "vendor_cli"}


def unlink_account_cmd(provider: str) -> bool:
    """``hub_unlink_account``: clears the vault entry the row names, then deletes the row."""
    provider = _provider(provider)

    def work(hub: Hub) -> bool:
        try:
            record = get_linked_account(hub.conn, OWNER, provider)
        except sqlite3.Error:
            record = None
        if record is not None and record["token_ref"] is not None:
            try:
                secret.clear_secret(record["token_ref"])
            except secret.SecretError:
                pass
        return unlink_account(hub.conn, OWNER, provider)

    unlinked = with_hub(work)
    record_credential_audit(f"account.{provider}", "unlink")
    return unlinked
