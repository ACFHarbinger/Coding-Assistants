"""Named control accounts and the append-only logs of privileged calls.

One account store serves both route families. CA's ``/ca/`` routes log to the access log
(``access_log``, ``<data root>/control/access.jsonl``), which is not the hub's ``audit_events``
hash chain (lane P6). Rogue Play's routes keep their own audit file (``audit``,
``<hot folder>/audit.jsonl``). Both record who called what and how it ended, nothing more."""

from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import threading
from datetime import UTC, datetime
from pathlib import Path

from src.agents.paths import data_root
from src.shared.errors import JobError

_LOCK = threading.RLock()
_ROLES = {"overseer", "partner"}
_GRANTS = {"dataset_export"}


def accounts_path() -> Path:
    """CA's store, ``<data root>/control/accounts.json``; it is the only store anything reads.

    A Rogue Play install that has no CA store yet keeps its accounts in
    ``$ROGUE_PLAY_DATA/accounts/accounts.json``. The first merged start copies that file once into
    the CA store (mode 0600, the original is left alone), so the install does not drop back to
    "no accounts, every caller is the overseer" and the dashboard, which reads only the CA store,
    sees the same accounts the server does. The copy happens only when ``CA_HOME`` is unset (a CA
    home names its own store). A legacy file with the wrong mode or unreadable JSON is refused (503),
    never skipped."""
    own = data_root() / "control" / "accounts.json"
    if own.exists() or os.environ.get("CA_HOME", "").strip():
        return own
    legacy = _rp_data_root() / "accounts" / "accounts.json"
    if legacy.exists():
        _migrate_legacy(legacy, own)
    return own


def _migrate_legacy(legacy: Path, own: Path) -> None:
    if legacy.stat().st_mode & 0o777 != 0o600:
        raise JobError("accounts file must have mode 0600", 503)
    try:
        rows = json.loads(legacy.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise JobError(f"the Rogue Play accounts file cannot be read: {exc}", 503) from exc
    own.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        fd = os.open(own, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)  # a racing start made it first: keep theirs
    except FileExistsError:
        return
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(rows, stream)
        stream.flush()
        os.fsync(stream.fileno())


def _rp_data_root() -> Path:
    from src.shared.paths import data_root as rp_data_root

    return rp_data_root()


def access_log_path() -> Path:
    return data_root() / "control" / "access.jsonl"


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


def _append(path: Path, account: str, action: str, outcome: str) -> None:
    record = {"who": account, "when": datetime.now(UTC).isoformat(),
              "what": action, "outcome": outcome}
    data = (json.dumps(record) + "\n").encode()
    with _LOCK:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "ab", closefd=False) as stream:
                stream.write(data)
                stream.flush()
            os.fsync(fd)
        finally:
            os.close(fd)


def access_log(account: str, action: str, outcome: str) -> None:
    """Append metadata only; tokens and request bodies never enter the log."""
    path = access_log_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    _append(path, account, action, outcome)


def audit_log_path() -> Path:
    """Rogue Play's audit file: ``$ROGUE_PLAY_HOT``, else ``<data>/hot``, ``audit.jsonl``."""
    return Path(os.environ.get("ROGUE_PLAY_HOT") or _rp_data_root() / "hot").expanduser() / "audit.jsonl"


def audit(account: str, action: str, outcome: str) -> None:
    """Rogue Play's privileged-action record: metadata only, as ``access_log``."""
    path = audit_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    _append(path, account, action, outcome)


def bootstrap_overseer(name: str) -> str:
    """Local-only first-account bootstrap; refuse to replace an existing store."""
    with _LOCK:
        if accounts_path().exists():
            raise JobError("accounts already initialized", 409)
        access_log("local-bootstrap", "bootstrap-overseer", "attempt")
        token = save_account(name, "overseer")["token"]
        access_log(name, "bootstrap-overseer", "created")
        return token


def save_account(name: str, role: str, enabled: bool = True, *, grants: list[str] | None = None) -> dict:
    """Create or rotate an account; preserve at least one enabled overseer.

    ``grants`` (Rogue Play's ``dataset_export``) are kept across a rotation unless given."""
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


def set_enabled(name: str, enabled: bool) -> dict:
    """Enable or disable an existing account (its token rotates, as with every save)."""
    with _LOCK:
        row = _read().get(name)
        if row is None:
            raise JobError("no such account", 404)
        return save_account(name, row["role"], enabled)


def role_of(name: str) -> str | None:
    """The account's role, or None when there is no such account."""
    with _LOCK:
        row = _read().get(name)
        return row["role"] if row else None


def list_accounts() -> list[dict]:
    with _LOCK:
        return [{"name": name, "role": row["role"], "enabled": row["enabled"],
                 **({"grants": row["grants"]} if row.get("grants") else {})}
                for name, row in _read().items()]


LOCAL_ACCOUNT = {"name": "local", "role": "overseer"}


def accounts_initialized() -> bool:
    return accounts_path().exists()


def authenticate(authorization: str) -> dict:
    """Resolve the caller. Before the first overseer is bootstrapped the server is the
    overseer's own loopback process, so an unauthenticated request acts as the
    implicit local overseer and the logs name it ``local``. On a non-loopback bind that is
    anyone who can reach the port: the server refuses to start there until an account exists
    (``src.server.serving.check_start``). Once an accounts store exists every request needs a
    bearer token."""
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


def main(argv: list[str] | None = None) -> int:
    """``python3 -m controllers accounts <name>``: bootstrap the first overseer (Rogue Play's form).

    The CA form, ``python3 -m src.main accounts bootstrap|list|add|enable|disable``, is
    ``src.main``; both write this store."""
    import argparse

    parser = argparse.ArgumentParser(description="Bootstrap the first local overseer.")
    parser.add_argument("name")
    args = parser.parse_args(argv)
    print(bootstrap_overseer(args.name))
    return 0


if __name__ == "__main__":
    main()
