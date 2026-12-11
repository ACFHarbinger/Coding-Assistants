"""Cursor Agent plan quota (``commands/quota/cursor.rs``).

``POST https://api2.cursor.sh/aiserver.v1.DashboardService/GetCurrentPeriodUsage`` (Connect
JSON) with ``CURSOR_TOKEN``, else the ``agent login`` token in ``$XDG_CONFIG_HOME/cursor/auth.json``.
A response that does not match the expected schema degrades to ``unavailable``.
"""

from __future__ import annotations

import base64
import binascii
import sys
from dataclasses import dataclass

from src.agents.providers import values as v
from src.agents.providers.deps import Deps, HttpRequest, TransportError
from src.agents.providers.model import balance, quota, unavailable_quota, window
from src.agents.store.text import trim

AGENT_ID = "cursor"
PROVIDER = "cursor"
HARNESS_TITLE = "Cursor Agent"
USAGE_URL = "https://api2.cursor.sh/aiserver.v1.DashboardService/GetCurrentPeriodUsage"
_drift_reported = False


def _unavailable(detail: str, now: int) -> dict:
    return unavailable_quota(AGENT_ID, PROVIDER, HARNESS_TITLE, detail, now)


def _json_f64(value: object) -> float | None:
    number = v.as_f64(value)
    if number is not None:
        return number
    text = v.as_str(value)
    return v.parse_f64(text) if text is not None else None


def _json_percent(value: object) -> int | None:
    used = _json_f64(value)
    return None if used is None else v.as_i32(v.rust_round(v.clamp_f64(used, 0.0, 100.0)))


def _json_cents(value: object) -> int | None:
    number = _json_f64(value)
    return None if number is None else v.to_i64(v.rust_round(number))


def _json_unix_seconds(value: object) -> int | None:
    number = _json_f64(value)
    if number is None:
        return None
    n = v.to_i64(number)
    return n // 1000 if n > 10_000_000_000 else n


def _format_cents(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}${cents // 100}.{cents % 100:02d}"


def _field(value: object, camel: str, snake: str) -> object:
    return v.pick_value(value, camel, snake)


def _push(windows: list[dict], label: str, used: int, resets_at: int | None) -> None:
    windows.append(window(label, "Cursor Agent", used, v.clamp_int(100 - used, 0, 100), resets_at))


def check_usage_schema(value: object) -> str | None:
    """``None`` when the body has the expected shape, else the drift reason's name."""
    if not isinstance(value, dict):
        return "NotAnObject"
    plan = v.pick(value, "planUsage", "plan_usage")
    if plan is v.MISSING:
        return "MissingPlanUsage"
    if not isinstance(plan, dict):
        return "PlanUsageNotAnObject"
    has_metric = False
    for camel, snake in (("autoPercentUsed", "auto_percent_used"), ("apiPercentUsed", "api_percent_used"),
                         ("totalPercentUsed", "total_percent_used"), ("includedSpend", "included_spend"),
                         ("totalSpend", "total_spend")):
        metric = v.pick(plan, camel, snake)
        if metric is not v.MISSING:
            has_metric = True
            if _json_f64(metric) is None:
                return "InvalidMetricType"
    return None if has_metric else "MissingExpectedFields"


def windows_from_period_usage(value: object) -> list[dict]:
    plan = _field(value, "planUsage", "plan_usage")
    reset_raw = v.pick(value, "billingCycleEnd", "billing_cycle_end")
    if reset_raw is v.MISSING:
        reset_raw = _field(plan, "billingCycleEnd", "billing_cycle_end")
    resets_at = _json_unix_seconds(reset_raw) if reset_raw is not None else None
    windows: list[dict] = []
    if plan is not None:
        for camel, snake, label in (("totalPercentUsed", "total_percent_used", "Included allowance"),
                                    ("autoPercentUsed", "auto_percent_used", "Auto / Composer"),
                                    ("apiPercentUsed", "api_percent_used", "API")):
            raw = _field(plan, camel, snake)
            used = _json_percent(raw) if raw is not None else None
            if used is not None:
                _push(windows, label, used, resets_at)
        if not windows:
            used_raw = _field(plan, "includedSpend", "included_spend")
            limit_raw = _field(plan, "limit", "limit")
            used = _json_cents(used_raw) if used_raw is not None else None
            limit = _json_cents(limit_raw) if limit_raw is not None else None
            if used is not None and limit is not None and limit > 0:
                percent = v.as_i32(v.rust_round(v.clamp_f64(used / limit * 100.0, 0.0, 100.0)))
                _push(windows, "Included allowance", percent, resets_at)
    return windows


def _cents_field(plan: object, camel: str, snake: str) -> int | None:
    raw = _field(plan, camel, snake)
    return _json_cents(raw) if raw is not None else None


def _balance_line(value: object) -> str | None:
    plan = _field(value, "planUsage", "plan_usage")
    if plan is None:
        return None
    limit = _cents_field(plan, "limit", "limit")
    if limit is None:
        return None
    base = f"{_format_cents(limit)} included this cycle"
    on_demand = _cents_field(plan, "onDemandSpend", "on_demand_spend")
    if on_demand is not None and on_demand > 0:
        return f"{base} · {_format_cents(on_demand)} on-demand"
    return base


def balance_info_from_period_usage(value: object) -> dict | None:
    plan = _field(value, "planUsage", "plan_usage")
    if plan is None:
        return None
    limit = _cents_field(plan, "limit", "limit")
    if limit is None:
        return None
    included = _cents_field(plan, "includedSpend", "included_spend") or 0
    on_demand = _cents_field(plan, "onDemandSpend", "on_demand_spend") or 0
    bonus = _cents_field(plan, "bonusSpend", "bonus_spend") or 0
    spent = v.clamp_int(included + on_demand, *v.I64)  # saturating_add
    return balance("USD", limit / 100.0, kind="spend", spent=spent / 100.0, gift=bonus / 100.0)


def cursor_quota_from_period(period: object, now: int) -> dict:
    global _drift_reported
    drift = check_usage_schema(period)
    if drift is not None:
        if not _drift_reported:
            _drift_reported = True
            print(f"[ca:quota:cursor] detected Cursor usage response schema drift: {drift}; "
                  "degrading safely to unavailable", file=sys.stderr)
        return _unavailable(f"Cursor usage response schema drift detected ({drift}); "
                            "degrading safely to unavailable", now)
    windows = windows_from_period_usage(period)
    line = _balance_line(period)
    empty = not windows and line is None
    return quota(AGENT_ID, PROVIDER, HARNESS_TITLE, "unavailable" if empty else "ok",
                 "Cursor usage endpoint returned no recognizable plan windows" if empty else None,
                 windows, now, line, balance_info_from_period_usage(period))


# ---------------------------------------------------------------------------- auth


def cursor_auth_file(deps: Deps):  # noqa: ANN201
    """Linux: ``$XDG_CONFIG_HOME/cursor/auth.json`` (``~/.config`` when unset)."""
    return deps.xdg_config() / "cursor" / "auth.json"


def token_from_auth_file(raw: str) -> str | None:
    try:
        value = v.loads(raw)
    except ValueError:
        return None
    text = v.as_str(v.pick_value(value, "accessToken", "access_token"))
    if text is None:
        return None
    return trim(text) or None


def parse_expiry_value(value: object) -> int | None:
    """``exp`` / ``expiresAt`` / ``expires_at`` / ``expiry`` as seconds; big numbers are ms."""

    def to_secs(num: int) -> int:
        return num // 1000 if num > 100_000_000_000 else num

    for key in ("exp", "expiresAt", "expires_at", "expiry"):
        found = v.get(value, key)
        if found is None:
            continue
        num = v.as_i64(found)
        if num is None and v.as_f64(found) is not None:
            num = v.to_i64(v.as_f64(found))
        if num is not None:
            return to_secs(num)
        text = v.as_str(found)
        if text is not None:
            parsed = v.parse_i64(text)
            if parsed is not None:
                return to_secs(parsed)
            secs = v.rfc3339_secs(text)
            if secs is not None:
                return secs
    return None


_B64URL = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")


def _b64url_decode(text: str, padded: bool) -> bytes | None:
    data = text.encode("ascii", errors="replace")
    body = data.rstrip(b"=") if padded else data
    if any(c not in _B64URL for c in body):
        return None
    if not padded and len(body) % 4 == 1:
        return None
    if padded and len(data) % 4 != 0:
        return None
    try:
        return base64.urlsafe_b64decode(body + b"=" * (-len(body) % 4))
    except (binascii.Error, ValueError):
        return None


def parse_jwt_expiry(token: str) -> int | None:
    """The ``exp`` claim of a JWT. The token itself is never kept or logged."""
    parts = token.split(".")
    if len(parts) != 3:
        return None
    payload = trim(parts[1])
    raw = _b64url_decode(payload.rstrip("="), padded=False)
    if raw is None:
        raw = _b64url_decode(payload, padded=True)
    if raw is None:
        return None
    try:
        value = v.loads_bytes(raw)
    except (ValueError, UnicodeDecodeError):
        return None
    return parse_expiry_value(value)


@dataclass(frozen=True)
class CursorAuthDetails:
    token_present: bool
    auth_expires_at: str | None
    is_expired: bool
    file_present: bool

    def detail(self, installed: bool) -> str:
        if installed and self.token_present and not self.is_expired:
            return "Cursor Agent is logged in"
        if installed and self.token_present:
            return "Cursor Agent access token expired; run `agent login` to refresh login"
        if installed and self.file_present:
            return "Cursor Agent is installed but CLI auth file has no access token; run `agent login`"
        if installed:
            return "Cursor Agent is installed but not logged in; run `agent login`"
        if self.token_present and not self.is_expired:
            return "The Cursor `agent` CLI was not found on PATH (credentials are present)"
        if self.token_present:
            return "The Cursor `agent` CLI was not found on PATH (credentials are expired)"
        return "The Cursor `agent` CLI was not found on PATH"


def cursor_auth_details_from(vault_token: str | None, file_content: str | None,
                             now_epoch: int) -> CursorAuthDetails:
    token = trim(vault_token) if vault_token is not None else ""
    if token:
        expiry = parse_jwt_expiry(token)
        return CursorAuthDetails(True, v.epoch_secs_to_iso(expiry) if expiry is not None else None,
                                 expiry is not None and expiry <= now_epoch, False)
    if file_content is None:
        return CursorAuthDetails(False, None, False, False)
    file_token = token_from_auth_file(file_content)
    if file_token is None:
        return CursorAuthDetails(False, None, False, True)
    expiry = parse_jwt_expiry(file_token)
    if expiry is None:
        try:
            expiry = parse_expiry_value(v.loads(file_content))
        except ValueError:
            expiry = None
    return CursorAuthDetails(True, v.epoch_secs_to_iso(expiry) if expiry is not None else None,
                             expiry is not None and expiry <= now_epoch, True)


def _read_text(path) -> str | None:  # noqa: ANN001
    try:
        return path.read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def cursor_auth_details(deps: Deps) -> CursorAuthDetails:
    return cursor_auth_details_from(deps.secret("CURSOR_TOKEN"), _read_text(cursor_auth_file(deps)),
                                    deps.now())


# ---------------------------------------------------------------------------- live


def _token_from_file(deps: Deps) -> str:
    raw = _read_text(cursor_auth_file(deps))
    if raw is None:
        raise ValueError("Not logged in to Cursor Agent (no CLI auth file). Run `agent login`, "
                         "or add CURSOR_TOKEN in Settings → Credentials.")
    token = token_from_auth_file(raw)
    if token is None:
        raise ValueError("Cursor Agent is signed in but the CLI auth file has no access token. "
                         "Run `agent login`.")
    return token


def _fetch_period_usage(deps: Deps, token: str) -> object:
    try:
        response = deps.transport(HttpRequest(
            "POST", USAGE_URL,
            {"Accept": "application/json", "Content-Type": "application/json",
             "Connect-Protocol-Version": "1", "Authorization": f"Bearer {token}"},
            b"{}", 10.0))
    except TransportError as err:
        raise ValueError(f"Cursor usage request failed: {err}") from err
    if not response.ok:
        raise ValueError(f"Cursor usage endpoint returned {v.status_text(response.status)}")
    try:
        return response.json()
    except (ValueError, UnicodeDecodeError) as err:
        raise ValueError(f"Unexpected response shape from Cursor usage: {err}") from err


def cursor_quota(deps: Deps) -> dict:
    try:
        token = deps.secret("CURSOR_TOKEN") or _token_from_file(deps)
        period = _fetch_period_usage(deps, token)
    except ValueError as err:
        return _unavailable(str(err), deps.now())
    return cursor_quota_from_period(period, deps.now())
