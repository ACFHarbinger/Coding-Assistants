"""DeepSeek account balance (``commands/quota/deepseek.rs``).

``GET https://api.deepseek.com/user/balance`` with ``DEEPSEEK_API_KEY``. The balance fields
are JSON strings (``"12.34"``) and are parsed explicitly. Free metadata read.
"""

from __future__ import annotations

import math

from src.agents.providers import values as v
from src.agents.providers.deps import Deps, HttpRequest, TransportError
from src.agents.providers.model import balance, quota, unavailable_quota
from src.agents.store.text import trim

AGENT_ID = "deepseek"
PROVIDER = "deepseek"
HARNESS_TITLE = "DeepSeek"
BALANCE_URL = "https://api.deepseek.com/user/balance"
MISSING_KEY = ("DEEPSEEK_API_KEY is not set; add it in Settings → Credentials or export it "
               "in the environment")


def _unavailable(detail: str, now: int) -> dict:
    return unavailable_quota(AGENT_ID, PROVIDER, HARNESS_TITLE, detail, now)


def _balance_infos(body: object) -> list[dict]:
    """``BalanceResponse`` as serde reads it; raises ``ValueError`` on a wrong shape."""
    if not isinstance(body, dict):
        raise ValueError("invalid type: expected struct BalanceResponse")
    available = body.get("is_available")
    if available is not None and not isinstance(available, bool):
        raise ValueError("invalid type for `is_available`")
    infos = body.get("balance_infos")
    if not isinstance(infos, list):
        raise ValueError("missing field `balance_infos`")
    for info in infos:
        if not isinstance(info, dict):
            raise ValueError("invalid type: expected struct BalanceInfo")
        for key in ("currency", "total_balance"):
            if not isinstance(info.get(key), str):
                raise ValueError(f"missing field `{key}`")
        for key in ("granted_balance", "topped_up_balance"):
            if info.get(key) is not None and not isinstance(info[key], str):
                raise ValueError(f"invalid type for `{key}`")
    return infos


def format_balance(info: dict) -> str:
    parts = [f"Balance ${info['total_balance']} {info['currency']}"]
    breakdown = []
    if info.get("granted_balance"):
        breakdown.append(f"granted ${info['granted_balance']}")
    if info.get("topped_up_balance"):
        breakdown.append(f"topped-up ${info['topped_up_balance']}")
    if breakdown:
        parts.append(" + ".join(breakdown))
    return " — ".join(parts)


def _valid_amount(text: str) -> bool:
    amount = v.parse_f64(text)
    return amount is not None and math.isfinite(amount) and amount >= 0.0


def validate_balance(info: dict) -> str | None:
    if not trim(info["currency"]):
        return "DeepSeek returned an empty balance currency"
    if not _valid_amount(trim(info["total_balance"])):
        return "DeepSeek returned an invalid total balance"
    for key in ("granted_balance", "topped_up_balance"):
        if info.get(key) is not None and not _valid_amount(trim(info[key])):
            return "DeepSeek returned an invalid balance breakdown"
    return None


def deepseek_quota_from_body(body: object, now: int) -> dict:
    try:
        infos = _balance_infos(body)
    except ValueError as err:
        return _unavailable(f"Unexpected response shape from DeepSeek balance: {err}", now)
    if body.get("is_available") is False:  # type: ignore[union-attr]
        return _unavailable("DeepSeek reports the account is unavailable", now)
    if not infos:
        return _unavailable("DeepSeek returned no balance info", now)
    info = infos[0]
    problem = validate_balance(info)
    if problem is not None:
        return _unavailable(problem, now)

    def amount(key: str) -> float | None:
        raw = info.get(key)
        return v.parse_f64(trim(raw)) if raw is not None else None

    parsed = v.parse_f64(trim(info["total_balance"]))
    total = parsed if parsed is not None else 0.0  # unwrap_or(0.0): "-0" stays -0.0
    granted, topped_up = amount("granted_balance"), amount("topped_up_balance")
    info_json = balance(info["currency"], total, kind="balance", granted=granted, topped_up=topped_up,
                        paid=topped_up, gift=granted)
    return quota(AGENT_ID, PROVIDER, HARNESS_TITLE, "ok", None, [], now, format_balance(info), info_json)


def deepseek_quota(deps: Deps) -> dict:
    api_key = deps.secret("DEEPSEEK_API_KEY")
    if api_key is None:
        return _unavailable(MISSING_KEY, deps.now())
    try:
        response = deps.transport(HttpRequest("GET", BALANCE_URL, {
            "Accept": "application/json", "Authorization": f"Bearer {api_key}"}, None, 10.0))
    except TransportError as err:
        return _unavailable(f"DeepSeek balance request failed: {err}", deps.now())
    if not response.ok:
        return _unavailable(f"DeepSeek balance endpoint returned {v.status_text(response.status)}",
                            deps.now())
    try:
        body = response.json()
    except (ValueError, UnicodeDecodeError) as err:
        return _unavailable(f"Unexpected response shape from DeepSeek balance: {err}", deps.now())
    return deepseek_quota_from_body(body, deps.now())
