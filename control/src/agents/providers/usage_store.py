"""``provider.usage`` and ``quota.snapshot`` audit rows, and the harness spend keys.

Ported from ``crates/hub/src/store/policies/provider_usage.rs`` and ``quota_snapshot.rs``. Rows
go through ``src.agents.store.audit``; keys go to ``harness_spend_keys`` (created by the store
schema). Every function takes an open ``Hub`` (``with open_hub() as hub:``).

Rows carry a slice stamp (``src.agents.store.slice_stamp``).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.agents.store import audit, slice_stamp, sync_lock
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import invalid
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim

COMMITTED, STALE, DUPLICATE = "committed", "stale", "duplicate"


# ---------------------------------------------------------------------------- slice stamp


class SliceStamp:
    """Call-site spelling of the Rust type; returns the stamp dict."""

    registered = staticmethod(slice_stamp.registered)
    unknown = staticmethod(slice_stamp.unknown)


# ---------------------------------------------------------------------------- provider.usage


@dataclass
class ProviderUsage:
    provider: str
    actor_agent: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cache_tokens: int | None = None
    cost: float | None = None
    via_gateway: str | None = None
    model: str | None = None
    stamp: dict = field(default_factory=SliceStamp.unknown)

    def has_measurement(self) -> bool:
        return any(x is not None for x in (self.prompt_tokens, self.completion_tokens,
                                           self.cache_tokens, self.cost))

    def currency_status(self) -> str:
        return "measured" if self.cost is not None else "unknown"

    @staticmethod
    def gateway_route(gateway: str, model: str) -> tuple[str, str]:
        """``(upstream provider, gateway)`` from a ``vendor/model`` id; ``unknown`` without one."""
        upstream, sep, _ = model.partition("/")
        if sep and trim(upstream):
            return trim(upstream), trim(gateway)
        return "unknown", trim(gateway)

    def process(self) -> dict:
        """The stamped ``process_json`` object."""
        out: dict = {"kind": "provider.usage", "provider": self.provider,
                     "actor_agent": self.actor_agent, "currency": self.currency_status()}
        for key in ("prompt_tokens", "completion_tokens", "cache_tokens"):
            if getattr(self, key) is not None:
                out[key] = getattr(self, key)
        if self.cost is not None:
            out["cost"] = float(self.cost)
        if self.via_gateway is not None:
            out["via_gateway"] = self.via_gateway
        if self.model is not None:
            out["model"] = self.model
        return slice_stamp.apply(self.stamp, out)


def _root(hub: Hub) -> str:
    return str(hub.data_dir)


def record_provider_usage(hub: Hub, usage: ProviderUsage) -> dict | None:
    """One ``provider.usage`` row; ``None`` (nothing written) without a measurement."""
    if not usage.has_measurement():
        return None
    root = _root(hub)
    return audit.record_audit_event(hub, root, root, "provider.usage", to_compact(usage.process()))


def _seen(hub: Hub, usage_key: str) -> bool:
    return hub.conn.execute("SELECT 1 FROM harness_spend_keys WHERE usage_key = ?",
                            (usage_key,)).fetchone() is not None


def record_provider_usage_once(hub: Hub, usage: ProviderUsage, usage_key: str) -> dict | None:
    """Like ``record_provider_usage``, but a key already recorded writes nothing."""
    usage_key = trim(usage_key)
    if not usage_key:
        return record_provider_usage(hub, usage)
    if _seen(hub, usage_key):
        return None
    recorded = record_provider_usage(hub, usage)
    if recorded is not None:
        hub.conn.execute("INSERT OR IGNORE INTO harness_spend_keys (usage_key, created_at) VALUES (?, ?)",
                         (usage_key, now_rfc3339()))
    return recorded


_LATEST_ABS = ("SELECT usage_key FROM harness_spend_keys WHERE substr(usage_key, 1, length(?1)) = ?1 "
               "ORDER BY created_at DESC, rowid DESC LIMIT 1")


def latest_absolute_spend_key(hub: Hub, session_id: str) -> str | None:
    session_id = trim(session_id)
    if not session_id:
        return None
    row = hub.conn.execute(_LATEST_ABS, (f"{session_id}:abs:",)).fetchone()
    return row[0] if row else None


def commit_absolute_spend(hub: Hub, session_id: str, expected_previous: str | None,
                          usage: ProviderUsage, usage_key: str) -> str:
    """Write the row and the key only if the session's latest key is still ``expected_previous``.

    Returns ``committed``, ``stale`` (another writer moved the latest key) or ``duplicate``.
    """
    session_id, usage_key = trim(session_id), trim(usage_key)
    if not session_id or not usage_key or not usage.has_measurement():
        raise invalid("absolute spend needs a session, a key, and a measurement")
    sync_lock.ensure_mutable(hub.data_dir)
    conn = hub.conn
    conn.execute("BEGIN IMMEDIATE")
    try:
        row = conn.execute(_LATEST_ABS, (f"{session_id}:abs:",)).fetchone()
        if (row[0] if row else None) != expected_previous:
            outcome = STALE
        elif _seen(hub, usage_key):
            outcome = DUPLICATE
        else:
            root = _root(hub)
            audit.insert_audit_event(conn, root, root, "provider.usage", to_compact(usage.process()), None)
            conn.execute("INSERT INTO harness_spend_keys (usage_key, created_at) VALUES (?, ?)",
                         (usage_key, now_rfc3339()))
            outcome = COMMITTED
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT" if outcome == COMMITTED else "ROLLBACK")
    return outcome


# ---------------------------------------------------------------------------- quota.snapshot


def record_quota_snapshot(hub: Hub, provider: str, balance: float | None = None,
                          used_percent: int | None = None, window_label: str | None = None) -> dict | None:
    """One ``quota.snapshot`` row, skipped when it repeats the provider's latest one."""
    from src.agents.providers.values import loads
    import math

    provider = trim(provider)
    if not provider:
        raise invalid("provider is required")
    if balance is None and used_percent is None:
        return None
    if balance is not None and (not math.isfinite(balance) or balance < 0.0):
        from src.agents.providers.values import f64_display

        raise invalid(f"balance must be a finite non-negative number, got {f64_display(balance)}")
    rows = hub.conn.execute("SELECT process_json FROM audit_events WHERE operation = 'quota.snapshot' "
                            "ORDER BY rowid DESC").fetchall()
    for (raw,) in rows:
        try:
            value = loads(raw)
        except ValueError:
            continue
        if not isinstance(value, dict) or value.get("provider") != provider:
            continue
        from src.agents.providers.values import as_f64, as_i64

        same_balance = as_f64(value.get("balance")) == (float(balance) if balance is not None else None)
        same_percent = as_i64(value.get("used_percent")) == used_percent
        if same_balance and same_percent:
            return None
        break
    process: dict = {"kind": "quota.snapshot", "provider": provider}
    if balance is not None:
        process["balance"] = float(balance)
    if used_percent is not None:
        process["used_percent"] = used_percent
    if window_label is not None and trim(window_label):
        process["window_label"] = trim(window_label)
    root = _root(hub)
    return audit.record_audit_event(hub, root, root, "quota.snapshot", to_compact(process))
