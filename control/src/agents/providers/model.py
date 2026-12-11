"""The quota shapes the Tauri commands returned (``commands/quota/codex.rs``), as JSON dicts.

``ProviderQuota`` omits ``balance``, ``balance_info`` and ``local_usage`` when they are
absent; ``ProviderQuotaBalance`` omits each optional field; ``ProviderQuotaLocalUsage`` omits
``since``. Money and ``total`` are floats; percents, times and counts are ints.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.providers import values

METERED_PROBE_DISABLED_DETAIL = (
    "Usage read skipped — this provider has no free usage endpoint, so checking it costs a "
    'model turn. Turn on "Allow metered usage probes" in Settings → Orchestration to enable it.'
)


def window(label: str, family: str | None, used_percent: int, remaining_percent: int,
           resets_at: int | None = None, window_minutes: int | None = None) -> dict:
    return {
        "label": label,
        "family": family,
        "used_percent": used_percent,
        "remaining_percent": remaining_percent,
        "resets_at": resets_at,
        "window_minutes": window_minutes,
    }


def quota(agent_id: str, provider: str, harness_title: str, status: str, detail: str | None,
          windows: list[dict], fetched_at: int, balance: str | None = None,
          balance_info: dict | None = None, local_usage: LocalUsage | dict | None = None) -> dict:
    out: dict = {
        "agent_id": agent_id,
        "provider": provider,
        "harness_title": harness_title,
        "status": status,
        "detail": detail,
        "windows": windows,
        "fetched_at": fetched_at,
    }
    if balance is not None:
        out["balance"] = balance
    if balance_info is not None:
        out["balance_info"] = balance_info
    if local_usage is not None:
        out["local_usage"] = local_usage.to_json() if isinstance(local_usage, LocalUsage) else local_usage
    return out


def unavailable_quota(agent_id: str, provider: str, harness_title: str, detail: str,
                      fetched_at: int) -> dict:
    return quota(agent_id, provider, harness_title, "unavailable", detail, [], fetched_at)


def balance(currency: str, total: float, *, kind: str | None = None, spent: float | None = None,
            granted: float | None = None, topped_up: float | None = None,
            paid: float | None = None, gift: float | None = None,
            spend_cap: str | None = None) -> dict:
    out: dict = {"currency": currency, "total": float(total)}
    for key, value in (("kind", kind), ("spent", spent), ("granted", granted),
                       ("topped_up", topped_up), ("paid", paid), ("gift", gift)):
        if value is not None:
            out[key] = value if isinstance(value, str) else float(value)
    if spend_cap is not None:
        out["spend_cap"] = spend_cap
    return out


@dataclass
class LocalUsage:
    """``ProviderQuotaLocalUsage``: raw counts from a harness's own on-disk accounting."""

    sessions: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cached_tokens: int = 0
    tool_calls_succeeded: int = 0
    tool_calls_failed: int = 0
    tool_calls_rejected: int = 0
    since: int | None = None

    def earliest(self, started: int) -> None:
        self.since = started if self.since is None else min(self.since, started)

    def to_json(self) -> dict:
        out: dict = {
            "sessions": self.sessions,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "cached_tokens": self.cached_tokens,
            "tool_calls_succeeded": self.tool_calls_succeeded,
            "tool_calls_failed": self.tool_calls_failed,
            "tool_calls_rejected": self.tool_calls_rejected,
        }
        if self.since is not None:
            out["since"] = self.since
        return out

    @classmethod
    def from_json(cls, value: dict) -> LocalUsage:
        """``serde_json::from_value``: every counter required, ``since`` optional."""
        counters = {}
        for key in ("sessions", "prompt_tokens", "completion_tokens", "cached_tokens",
                    "tool_calls_succeeded", "tool_calls_failed", "tool_calls_rejected"):
            number = values.as_u64(value.get(key))
            if number is None:
                raise ValueError(f"local_usage.{key} must be an unsigned integer")
            counters[key] = number
        since = value.get("since")
        if since is not None and values.as_i64(since) is None:
            raise ValueError("local_usage.since must be an integer or null")
        return cls(**counters, since=since)
