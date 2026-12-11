"""Local-only device identity and trust list (``trust.rs``).

``sync/device.json`` is this device; ``sync/trust.json`` says who may sync going forward.
Revoke does not rotate ``keys/cloud-sync.key``. Unknown and revoked devices fail closed.
"""

from __future__ import annotations

import json
from pathlib import Path

from src.agents.store.clock import now_rfc3339
from src.agents.sync.errors import invalid, io_error
from src.agents.sync.types import atomic_write, device_identity, is_u32, remote_folder_name, struct_bytes

SCHEMA = 1
STATUSES = ("trusted", "revoked")


def device_path(home: Path) -> Path:
    return Path(home) / "sync" / "device.json"


def trust_path(home: Path) -> Path:
    return Path(home) / "sync" / "trust.json"


def _read_json(path: Path, what: str) -> object:
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise io_error(error) from error
    try:
        return json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise invalid(f"{what} is not valid JSON") from error


def _entry(row: object) -> dict:
    """``TrustEntry`` in field order."""
    if not isinstance(row, dict):
        raise invalid("sync/trust.json: a device must be an object")
    for name in ("id", "folder", "registered_at"):
        if not isinstance(row.get(name), str):
            raise invalid(f"sync/trust.json: device {name} must be a string")
    if row.get("status") not in STATUSES:
        raise invalid("sync/trust.json: device status must be trusted or revoked")
    revoked_at = row.get("revoked_at")
    if revoked_at is not None and not isinstance(revoked_at, str):
        raise invalid("sync/trust.json: device revoked_at must be a string or null")
    return {"id": row["id"], "folder": row["folder"], "status": row["status"],
            "registered_at": row["registered_at"], "revoked_at": revoked_at}


def load_trust(home: Path) -> dict:
    path = trust_path(home)
    if not path.is_file():
        return {"schema": SCHEMA, "devices": []}
    value = _read_json(path, "sync/trust.json")
    if not isinstance(value, dict) or not is_u32(value.get("schema")) or not isinstance(value.get("devices"), list):
        raise invalid("sync/trust.json must have a schema and a devices list")
    return {"schema": value["schema"], "devices": [_entry(row) for row in value["devices"]]}


def _write_trust(home: Path, trust: dict) -> None:
    atomic_write(trust_path(home), struct_bytes(trust))


def list_trust(home: Path) -> dict:
    return load_trust(home)


def load_local_device(home: Path) -> dict | None:
    path = device_path(home)
    if not path.is_file():
        return None
    value = _read_json(path, "sync/device.json")
    if not isinstance(value, dict) or not isinstance(value.get("id"), str) \
            or not isinstance(value.get("created_at"), str):
        raise invalid("sync/device.json must have an id and created_at")
    return {"id": value["id"], "created_at": value["created_at"]}


def ensure_local_device(home: Path) -> dict:
    """This device's identity, created on first use; it is always (re-)registered as trusted."""
    existing = load_local_device(home)
    if existing is not None:
        register(home, existing["id"])
        return existing
    identity = device_identity()
    atomic_write(device_path(home), struct_bytes(identity))
    register(home, identity["id"])
    return identity


def register(home: Path, device_id: str) -> dict:
    """Trust a device, adding it when new. A known device is re-trusted and keeps its dates."""
    trust = load_trust(home)
    now = now_rfc3339()
    for entry in trust["devices"]:
        if entry["id"] == device_id:
            entry["status"] = "trusted"
            entry["revoked_at"] = None
            _write_trust(home, trust)
            return dict(entry)
    entry = {"id": device_id, "folder": remote_folder_name(device_id), "status": "trusted",
             "registered_at": now, "revoked_at": None}
    trust["devices"].append(entry)
    _write_trust(home, trust)
    return dict(entry)


def revoke(home: Path, device_id: str) -> dict:
    """Mark a device revoked. Does not read or write ``keys/cloud-sync.key``."""
    trust = load_trust(home)
    for entry in trust["devices"]:
        if entry["id"] == device_id:
            entry["status"] = "revoked"
            entry["revoked_at"] = now_rfc3339()
            _write_trust(home, trust)
            return dict(entry)
    raise invalid("device is not registered")


def retrust(home: Path, device_id: str) -> dict:
    """Owner re-trust of a revoked (or newly named) device."""
    return register(home, device_id)


def may_accept(home: Path, device_id: str) -> bool:
    """Unknown or revoked devices are rejected; so is any unreadable trust list."""
    try:
        trust = load_trust(home)
    except Exception:  # noqa: BLE001 — Rust's .ok(): fail closed
        return False
    for entry in trust["devices"]:
        if entry["id"] == device_id:
            return entry["status"] == "trusted"
    return False
