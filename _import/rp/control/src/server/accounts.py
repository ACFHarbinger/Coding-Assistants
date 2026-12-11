"""Named dashboard accounts and append-only privileged-action audit records."""

from __future__ import annotations

import argparse
import hmac
import json
import os
import re
import secrets
import threading
from datetime import UTC, datetime
from pathlib import Path

from src.shared.errors import JobError
from src.shared.paths import data_root

_LOCK = threading.RLock()
_ROLES = {"overseer", "partner"}
_GRANTS = {"dataset_export"}


def accounts_path() -> Path:
    return data_root() / "accounts" / "accounts.json"


def _read() -> dict:
    path = accounts_path()
    if not path.exists():
        return {}
    if path.stat().st_mode & 0o777 != 0o600:
        raise JobError("accounts file must have mode 0600", 503)
    return json.loads(path.read_text(encoding="utf-8"))


def _write(rows: dict) -> None:
    path = accounts_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    temporary = path.with_suffix(".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(rows, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def audit(account: str, action: str, outcome: str) -> None:
    """Append metadata only; tokens and request bodies never enter the log."""
    root = Path(os.environ.get("ROGUE_PLAY_HOT") or data_root() / "hot").expanduser()
    root.mkdir(parents=True, exist_ok=True)
    record = {"who": account, "when": datetime.now(UTC).isoformat(),
              "what": action, "outcome": outcome}
    data = (json.dumps(record) + "\n").encode()
    with _LOCK:
        fd = os.open(root / "audit.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "ab", closefd=False) as stream:
                stream.write(data)
                stream.flush()
            os.fsync(fd)
        finally:
            os.close(fd)


def bootstrap_overseer(name: str) -> str:
    """Local-only first-account bootstrap; refuse to replace an existing store."""
    with _LOCK:
        if accounts_path().exists():
            raise JobError("accounts already initialized", 409)
        audit("local-bootstrap", "bootstrap-overseer", "attempt")
        token = save_account(name, "overseer")["token"]
        audit(name, "bootstrap-overseer", "created")
        return token


def save_account(name: str, role: str, enabled: bool = True, *, grants: list[str] | None = None) -> dict:
    """Create or rotate an account; preserve at least one enabled overseer."""
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name):
        raise JobError("invalid account name")
    if not isinstance(role, str) or role not in _ROLES or not isinstance(enabled, bool):
        raise JobError("invalid role or enabled flag")
    if grants is not None and (not isinstance(grants, list)
                               or not all(isinstance(g, str) and g in _GRANTS for g in grants)):
        raise JobError("invalid account grants")
    with _LOCK:
        rows = _read()
        effective_grants = grants if grants is not None else rows.get(name, {}).get("grants", [])
        token = secrets.token_urlsafe(32)
        rows[name] = {"role": role, "enabled": enabled, "token": token}
        if effective_grants:
            rows[name]["grants"] = sorted(set(effective_grants))
        if not any(row["role"] == "overseer" and row["enabled"] for row in rows.values()):
            raise JobError("an enabled overseer is required", 409)
        _write(rows)
        return {"name": name, **rows[name]}


def list_accounts() -> list[dict]:
    with _LOCK:
        return [{"name": name, "role": row["role"], "enabled": row["enabled"],
                 **({"grants": row["grants"]} if row.get("grants") else {})}
                for name, row in _read().items()]


LOCAL_ACCOUNT = {"name": "local", "role": "overseer"}


def accounts_initialized() -> bool:
    return accounts_path().exists()


def authenticate(authorization: str) -> dict:
    """Resolve the caller. Before the first overseer is bootstrapped the dashboard is
    the overseer's own loopback process, so an unauthenticated request acts as the
    implicit local overseer and the audit log names it ``local``. On a non-loopback
    bind that is anyone who can reach the port, so the server warns at startup. Once an
    accounts store exists every request needs a bearer token."""
    if not accounts_initialized():
        if authorization:
            raise JobError("accounts are not initialized; bootstrap an overseer first", 401)
        return dict(LOCAL_ACCOUNT)
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token or not token.isascii():
        raise JobError("bearer token required", 401)
    with _LOCK:
        for name, row in _read().items():
            if hmac.compare_digest(token, row["token"]) and row["enabled"]:
                return {"name": name, "role": row["role"],
                        **({"grants": row["grants"]} if row.get("grants") else {})}
    raise JobError("invalid or disabled account", 401)


def require_role(account: dict, role: str = "overseer") -> None:
    if role not in _ROLES or account.get("role") != role:
        raise JobError(f"{role} role required", 403)


def require_grant(account: dict, grant: str) -> None:
    if grant not in _GRANTS or not (account.get("role") == "overseer"
                                   or account.get("role") == "partner" and grant in account.get("grants", [])):
        raise JobError(f"overseer or {grant} grant required", 403)


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap the first local dashboard overseer.")
    parser.add_argument("name")
    args = parser.parse_args()
    print(bootstrap_overseer(args.name))


if __name__ == "__main__":
    main()
