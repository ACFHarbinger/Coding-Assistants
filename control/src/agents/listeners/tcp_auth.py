"""Port 5555 pairing-token checks (``src-tauri/src/server/tcp_auth.rs``, P6 / #332).

The decision is pure so every case is testable without a socket. The expected token is the
secret ``CA_TCP_AUTH_TOKEN`` (the vault entry, else the environment variable); it is never
logged or written to the audit row. The A2A listener uses the same check for its bearer.
"""

from __future__ import annotations

from src.agents import paths
from src.agents.store import open_hub
from src.agents.store.audit import record_audit_event
from src.agents.store.jsontext import to_compact

TOKEN_VAULT_KEY = "CA_TCP_AUTH_TOKEN"
AUDIT_OPERATION = "tcp.auth_rejected"
AUDIT_PATH = "tcp/lan"

NO_SERVER_TOKEN = "no_server_token"
MISSING_PRESENTED = "missing_presented"
MISMATCH = "mismatch"
UNAUTHENTICATED_COMMAND = "unauthenticated_command"
REJECT_REASONS = (NO_SERVER_TOKEN, MISSING_PRESENTED, MISMATCH, UNAUTHENTICATED_COMMAND)


def authorize(expected: str | None, presented: str | None) -> str | None:
    """None when ``presented`` matches; else the reject reason. Empty values count as missing,
    and an unset server token fails closed."""
    if not expected:
        return NO_SERVER_TOKEN
    if not presented:
        return MISSING_PRESENTED
    return None if constant_time_eq(expected.encode("utf-8"), presented.encode("utf-8")) else MISMATCH


def constant_time_eq(left: bytes, right: bytes) -> bool:
    """Compares every byte of the longer input, whatever differs first."""
    diff = len(left) ^ len(right)
    for i in range(max(len(left), len(right))):
        a = left[i] if i < len(left) else 0
        b = right[i] if i < len(right) else 0
        diff |= a ^ b
    return diff == 0


def audit_process_json(peer: str, reason: str) -> str:
    """The audit row's process JSON: peer and reason, never the token."""
    return to_compact({"peer": peer, "reason": reason})


def record_reject(peer: str, reason: str) -> None:
    """Best effort, as Rust: a store that will not open or write loses the row."""
    try:
        with open_hub() as hub:
            record_audit_event(hub, str(paths.data_root()), AUDIT_PATH, AUDIT_OPERATION,
                               audit_process_json(peer, reason), None)
    except Exception:  # noqa: BLE001 — never fail the connection over the audit row
        pass
