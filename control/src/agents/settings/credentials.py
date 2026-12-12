"""Write-only credential commands (``src-tauri/src/commands/settings/credentials.rs``).

No command returns a stored value: each answers a ``SecretStatus``. The value goes straight to
``secret.set_secret`` and is dropped; it never reaches an error, the audit or an event. Every
set and clear writes one approved ``settings`` audit row with the field id and the action only.
The audit is best effort, as in Rust: a store that will not open does not undo the write.
"""

from __future__ import annotations

from src.agents import secret
from src.agents.secret.catalog import CATALOG, field
from src.agents.store import open_hub
from src.agents.store.audit import record_settings_audit_event
from src.shared.errors import JobError


def list_credential_fields() -> list[dict]:
    """``settings_list_credential_fields``: the whole catalog, metadata only."""
    return [spec.to_json() for spec in CATALOG]


def record_credential_audit(field_id: str, action: str) -> None:
    """One approved settings audit row; failures are dropped."""
    try:
        with open_hub() as hub:
            record_settings_audit_event(hub, field_id, "global", action)
    except Exception:  # noqa: BLE001 — Rust ignores every audit failure here
        pass


def vault_key_for(field_id: str) -> str:
    """The vault key of a secret catalog field; an unknown id is 404, a config field 400."""
    spec = field(field_id)
    if spec is None:
        raise JobError(f"unknown credential field: {field_id}", 404)
    if not spec.secret:
        raise JobError(f"field is configuration, not a credential: {field_id}")
    try:
        secret.validate_key(spec.vault_key())
    except secret.SecretError as err:
        raise err.job_error() from None
    return spec.vault_key()


def set_credential(field_id: str, value: str) -> dict:
    """``settings_set_credential``: store or replace; answers the status after the write."""
    key = vault_key_for(field_id)
    try:
        status = secret.set_secret(key, value)
    except secret.SecretError as err:
        raise err.job_error() from None
    record_credential_audit(field_id, "set")
    return status.to_json()


def clear_credential(field_id: str) -> dict:
    """``settings_clear_credential``: idempotent; the environment shows through afterwards."""
    key = vault_key_for(field_id)
    try:
        status = secret.clear_secret(key)
    except secret.SecretError as err:
        raise err.job_error() from None
    record_credential_audit(field_id, "clear")
    return status.to_json()


def credential_status(field_id: str) -> dict:
    """``settings_get_credential_status``: never fails for a known field."""
    return secret.secret_status(vault_key_for(field_id)).to_json()
