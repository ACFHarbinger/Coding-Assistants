"""Mistral Admin API spend budget (``commands/quota/mistral.rs``).

``GET https://api.mistral.ai/v1/admin/usage`` and ``/spend-limit`` with the raw admin key in
``x-api-key`` (``MISTRAL_ADMIN_API_KEY``). Spend over a monthly cap becomes a ``Monthly spend``
window; without a cap only the spend is reported. Free metadata reads.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass

from src.agents.providers import values as v
from src.agents.providers.deps import Deps, HttpRequest, TransportError
from src.agents.providers.model import balance, window
from src.agents.store.text import trim

ADMIN_BASE = "https://api.mistral.ai/v1/admin"
FAMILY = "Mistral Admin"
_drift_reported = False


class MistralError(Exception):
    """The admin half failed; ``str()`` is the detail."""


def _json_amount(value: object) -> float | None:
    amount = v.as_f64(value)
    if amount is None:
        text = v.as_str(value)
        amount = v.parse_f64(trim(text)) if text is not None else None
    return amount if amount is not None and math.isfinite(amount) and amount >= 0.0 else None


def _spend_entries(body: object) -> list[tuple[str, float]]:
    usage = v.get(body, "usage")
    if isinstance(usage, dict):
        return [(category, amount) for category, spend in v.sorted_items(usage)
                if (amount := _json_amount(spend)) is not None]
    if isinstance(usage, list):
        out = []
        for entry in usage:
            category = v.as_str(v.pick_value(entry, "category", "name"))
            if category is None:
                continue
            spend = _json_amount(v.pick_value(entry, "spend", "amount", "value"))
            if spend is None:
                continue
            out.append((category, spend))
        return out
    return []


@dataclass(frozen=True)
class UsageSummary:
    currency: str
    total_spend: float
    vibe_spend: float | None
    start_date: str | None
    end_date: str | None


def summarize_usage(body: object) -> UsageSummary | None:
    entries = _spend_entries(body)
    if not entries:
        return None
    total = 0.0
    for _, spend in entries:
        total += spend  # Iterator::sum over f64: left to right from 0.0
    vibe = next((spend for category, spend in entries if category == "vibe_usage"), None)
    return UsageSummary(v.trimmed_str(body, "currency") or "USD", total, vibe,
                        v.trimmed_str(body, "start_date"), v.trimmed_str(body, "end_date"))


@dataclass
class MistralAdminBudget:
    windows: list[dict]
    balance: str | None
    balance_info: dict | None
    detail: str | None


# SpendLimitResult: ("capped", amount) | ("uncapped", None) | ("failed", reason)
CAPPED, UNCAPPED, FAILED = "capped", "uncapped", "failed"


def _format_spend(summary: UsageSummary) -> str:
    line = f"Spent ${v.fmt_2(summary.total_spend)} {summary.currency} this period"
    if summary.vibe_spend is not None:
        line += f" (Vibe ${v.fmt_2(summary.vibe_spend)})"
    if summary.start_date is not None and summary.end_date is not None:
        line += f" · {summary.start_date} → {summary.end_date}"
    return line


def budget_from_summary(summary: UsageSummary, limit: tuple[str, object]) -> MistralAdminBudget:
    kind, value = limit
    cap = float(value) if kind == CAPPED else 0.0  # type: ignore[arg-type]
    spend_cap = None if kind == CAPPED else ("uncapped" if kind == UNCAPPED else "unknown")
    info = balance(summary.currency, cap, kind="spend", spent=summary.total_spend, spend_cap=spend_cap)
    line = _format_spend(summary)
    if kind == CAPPED:
        used = v.as_i32(v.rust_round(v.clamp_f64(summary.total_spend / cap * 100.0, 0.0, 100.0)))
        return MistralAdminBudget(
            [window("Monthly spend", FAMILY, used, v.clamp_int(100 - used, 0, 100))], line, info, None)
    if kind == UNCAPPED:
        return MistralAdminBudget(
            [], line, info, "No monthly spend cap is set on this Mistral workspace — reporting spend only.")
    return MistralAdminBudget(
        [], line, info, f"Monthly spend cap could not be read from Mistral Admin API ({value}) — "
                        "reporting spend only.")


def _report_drift(detail: str) -> str:
    global _drift_reported
    if not _drift_reported:
        _drift_reported = True
        print(f"[ca:quota:mistral] Admin API response schema drift: {detail}; degrading safely",
              file=sys.stderr)
    return detail


def _fetch_admin(deps: Deps, path: str, api_key: str) -> object:
    try:
        response = deps.transport(HttpRequest("GET", f"{ADMIN_BASE}{path}", {
            "Accept": "application/json", "x-api-key": api_key}, None, 10.0))
    except TransportError as err:
        raise MistralError(f"Mistral Admin API {path} request failed: {err}") from err
    if not response.ok:
        status = v.status_text(response.status)
        if response.status in (401, 403):
            raise MistralError(f"Mistral Admin API rejected the admin key (HTTP {status}); "
                               "MISTRAL_ADMIN_API_KEY needs a Backoffice admin key, not a "
                               "completion API key")
        if response.status == 429:
            raise MistralError("Mistral Admin API rate-limited the request (HTTP 429); try again shortly")
        raise MistralError(f"Mistral Admin API {path} returned HTTP {status}")
    try:
        return response.json()
    except (ValueError, UnicodeDecodeError) as err:
        raise MistralError(_report_drift(
            f"Unexpected response shape from Mistral Admin API {path}: {err}")) from err


def mistral_admin_budget(deps: Deps) -> MistralAdminBudget:
    """Raises ``MistralError`` with the detail when the admin half is unavailable."""
    api_key = deps.secret("MISTRAL_ADMIN_API_KEY")
    if api_key is None:
        raise MistralError("MISTRAL_ADMIN_API_KEY is not set; add it in Settings → Credentials "
                           "or export it in the environment. Local Vibe session usage still applies.")
    summary = summarize_usage(_fetch_admin(deps, "/usage", api_key))
    if summary is None:
        raise MistralError(_report_drift("Mistral Admin API /usage returned no recognizable spend entries"))
    try:
        body = _fetch_admin(deps, "/spend-limit", api_key)
    except MistralError as err:
        limit: tuple[str, object] = (FAILED, str(err))
    else:
        amount = _json_amount(v.get(body, "amount"))
        if v.as_bool(v.get(body, "no_monthly_limit")) or False:
            limit = (UNCAPPED, None)
        elif amount is not None and amount > 0.0:
            limit = (CAPPED, amount)
        else:
            limit = (FAILED, "Spend limit response contained neither a valid amount nor no_monthly_limit")
    return budget_from_summary(summary, limit)
