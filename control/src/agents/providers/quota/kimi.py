"""Kimi Code ``/usages`` plan budget and booster wallet (``commands/quota/kimi.rs``, ``kimi_auth.rs``).

``GET {base_url}/usages`` with the OAuth token in ``$KIMI_CODE_HOME/credentials/<key>.json``,
refreshed through ``POST {oauth_host}/api/oauth/token`` when it has expired (the refreshed
token is written back to that file, as the CLI does). Without OAuth credentials the
``api_key`` from ``config.toml`` or ``KIMI_API_KEY`` is used. Free metadata reads.
"""

from __future__ import annotations

import json
import math
import os
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.deps import Deps, HttpRequest, TransportError
from src.agents.providers.model import balance, window
from src.agents.providers.quota.kimi_usage import kimi_home
from src.agents.store.text import trim

DEFAULT_GLOBAL_BASE_URL = "https://api.kimi.ai/coding/v1"
DEFAULT_CN_BASE_URL = "https://api.kimi.com/coding/v1"
DEFAULT_GLOBAL_OAUTH_HOST = "https://auth.kimi.ai"
DEFAULT_CN_OAUTH_HOST = "https://auth.kimi.com"
KIMI_OAUTH_CLIENT_ID = "17e5f671-d194-4dfb-9706-5516cb48c098"
USER_AGENT = "kimi-code-cli/2.3.0"
FIXED_POINT_CENTS = 1_000_000.0
FAMILY = "Kimi Code"


@dataclass
class KimiManagedBudget:
    windows: list[dict]
    balance: str | None
    balance_info: dict | None
    detail: str | None


class KimiError(Exception):
    """A managed-half failure; ``str()`` is the detail. ``status`` is the HTTP code, if any."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


# ---------------------------------------------------------------------------- config.toml


@dataclass
class KimiProviderConfig:
    base_url: str | None = None
    oauth_key: str | None = None
    oauth_host: str | None = None
    api_key: str | None = None


def _unquote(raw: str) -> str | None:
    t = trim(raw)
    if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'":
        inner = trim(t[1:-1])
        return inner or None
    return None


_PROVIDER = ('providers."managed:kimi-code"', "providers.'managed:kimi-code'")
_OAUTH = ('providers."managed:kimi-code".oauth', "providers.'managed:kimi-code'.oauth")


def parse_kimi_config_toml(raw: str) -> KimiProviderConfig:
    """The few keys ``/usage`` needs, read line by line as the Rust adapter does."""
    section = ""
    cfg = KimiProviderConfig()
    for line in (trim(part) for part in v.rust_lines(raw)):
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]") and len(line) >= 2:
            section = trim(line[1:-1])
            continue
        key, sep, rest = line.partition("=")
        if not sep:
            continue
        value = _unquote(rest)
        if value is None:
            continue
        key = trim(key)
        if section in _PROVIDER and key == "base_url":
            cfg.base_url = value
        elif section in _PROVIDER and key == "api_key":
            cfg.api_key = value
        elif section in _OAUTH and key == "key":
            cfg.oauth_key = value
        elif section in _OAUTH and key == "oauth_host":
            cfg.oauth_host = value
    return cfg


def resolve_token_storage_name(oauth_key: str | None) -> str | None:
    key = trim(oauth_key if oauth_key is not None else "oauth/kimi-code")
    if key in ("kimi-code", "oauth/kimi-code"):
        return "kimi-code"
    stem = key.removeprefix("oauth/")
    return stem if stem and "/" not in stem and not stem.startswith(".") else None


def find_credential_file(home: Path, oauth_key: str | None) -> Path | None:
    creds = home / "credentials"
    stem = resolve_token_storage_name(oauth_key)
    if stem is not None and (creds / f"{stem}.json").is_file():
        return creds / f"{stem}.json"
    if (creds / "kimi-code.json").is_file():
        return creds / "kimi-code.json"
    try:
        entries = list(os.scandir(creds))
    except OSError:
        return None
    candidates = []
    for entry in entries:
        path = Path(entry.path)
        if v.extension(path) != "json":
            continue
        try:
            if not entry.is_file():
                continue
            modified = entry.stat().st_mtime_ns
        except OSError:
            continue
        candidates.append((modified, path))
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1] if candidates else None


def resolve_base_urls(deps: Deps, home: Path, cfg: KimiProviderConfig) -> list[str]:
    for candidate in (deps.var("KIMI_CODE_BASE_URL"), cfg.base_url):
        if candidate is None:
            continue
        trimmed = trim(candidate).rstrip("/")
        if trimmed:
            return [trimmed]
    if cfg.oauth_host is not None:
        cn_first = "kimi.com" in cfg.oauth_host
    else:
        try:
            region = (home / "region").read_bytes().decode("utf-8")
            cn_first = v.eq_ascii(trim(region), "mainland-cn")
        except (OSError, UnicodeDecodeError):
            cn_first = False
    if cn_first:
        return [DEFAULT_CN_BASE_URL, DEFAULT_GLOBAL_BASE_URL]
    return [DEFAULT_GLOBAL_BASE_URL, DEFAULT_CN_BASE_URL]


def resolve_oauth_host(deps: Deps, cfg: KimiProviderConfig, base_url: str) -> str:
    for candidate in (deps.var("KIMI_CODE_OAUTH_HOST"), deps.var("KIMI_OAUTH_HOST"), cfg.oauth_host):
        if candidate is None:
            continue
        trimmed = trim(candidate).rstrip("/")
        if trimmed:
            return trimmed
    return DEFAULT_CN_OAUTH_HOST if "kimi.com" in base_url else DEFAULT_GLOBAL_OAUTH_HOST


# ---------------------------------------------------------------------------- stored token


@dataclass
class KimiStoredToken:
    access_token: str = ""
    refresh_token: str = ""
    expires_at: int = 0
    scope: str = ""
    token_type: str = "Bearer"
    expires_in: int = 0

    @classmethod
    def parse(cls, raw: str) -> KimiStoredToken:
        value = v.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("invalid type: expected struct KimiStoredToken")
        out = cls()
        for key in ("access_token", "refresh_token", "scope", "token_type"):
            if key in value:
                if not isinstance(value[key], str):
                    raise ValueError(f"invalid type for {key}: expected a string")
                setattr(out, key, value[key])
        for key in ("expires_at", "expires_in"):
            if key in value:
                number = v.as_i64(value[key])
                if number is None:
                    raise ValueError(f"invalid type for {key}: expected i64")
                setattr(out, key, number)
        return out

    def to_json(self) -> dict:
        return {"access_token": self.access_token, "refresh_token": self.refresh_token,
                "expires_at": self.expires_at, "scope": self.scope,
                "token_type": self.token_type, "expires_in": self.expires_in}


def save_refreshed_token(path: Path, token: KimiStoredToken) -> None:
    """Best effort, as Rust: a temp file (0600) renamed over the credential file."""
    tmp = path.with_name(f"{v.file_stem(path)}.json.tmp.{os.getpid()}")  # with_extension
    text = json.dumps(token.to_json(), indent=2, ensure_ascii=False) + "\n"
    try:
        tmp.write_text(text, encoding="utf-8")
    except OSError:
        return
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass  # Rust ignores a failed set_permissions and still renames
    try:
        os.replace(tmp, path)
    except OSError:
        return


def refresh_oauth_token(deps: Deps, oauth_host: str, refresh_token: str) -> KimiStoredToken:
    url = f"{oauth_host.rstrip('/')}/api/oauth/token"
    body = urllib.parse.urlencode({"client_id": KIMI_OAUTH_CLIENT_ID, "grant_type": "refresh_token",
                                   "refresh_token": refresh_token}).encode()
    try:
        response = deps.transport(HttpRequest("POST", url, {
            "Accept": "application/json", "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": USER_AGENT, "X-Msh-Platform": "kimi_cli"}, body, 8.0))
    except TransportError as err:
        raise KimiError(f"Kimi OAuth token refresh failed: {err}") from err
    if not response.ok:
        if response.status in (401, 403):
            raise KimiError("Kimi Code OAuth session expired or was revoked; run `kimi login` "
                            "to re-authenticate")
        raise KimiError(f"Kimi OAuth token refresh returned HTTP {v.status_text(response.status)}")
    try:
        payload = response.json()
    except (ValueError, UnicodeDecodeError) as err:
        raise KimiError(f"Unexpected Kimi OAuth refresh response: {err}") from err
    access = v.trimmed_str(payload, "access_token")
    if access is None:
        raise KimiError("Kimi OAuth refresh response missing access_token")
    next_refresh = v.trimmed_str(payload, "refresh_token") or refresh_token
    raw_in = v.get(payload, "expires_in")
    expires_in = v.as_i64(raw_in)
    if expires_in is None and v.as_f64(raw_in) is not None:
        expires_in = v.to_i64(v.as_f64(raw_in))
    if expires_in is None or expires_in <= 0:
        expires_in = 900
    return KimiStoredToken(
        access_token=access, refresh_token=next_refresh, expires_at=deps.now() + expires_in,
        scope=v.as_str(v.get(payload, "scope")) or "",
        token_type=v.as_str(v.get(payload, "token_type")) or "Bearer", expires_in=expires_in)


# ---------------------------------------------------------------------------- /usages payload


def _json_f64(value: object) -> float | None:
    number = v.as_f64(value)
    if number is None:
        text = v.as_str(value)
        number = v.parse_f64(trim(text)) if text is not None else None
    return number if number is not None and math.isfinite(number) else None


def _json_i64(value: object) -> int | None:
    number = _json_f64(value)
    return None if number is None else v.to_i64(math.trunc(number))


def _rfc3339(raw: object) -> int | None:
    text = v.as_str(raw)
    return v.rfc3339_secs(trim(text)) if text is not None else None


def _ratio_percent(ratio: float) -> int:
    return v.as_i32(v.rust_round(v.clamp_f64(ratio, 0.0, 1.0) * 100.0))


def _quota_entry(raw: object) -> tuple[float, int | None] | None:
    if not isinstance(raw, dict):
        return None
    ratio = _json_f64(v.pick_value(raw, "used_ratio", "usedRatio"))
    if ratio is None:
        return None
    return v.clamp_f64(ratio, 0.0, 1.0), _rfc3339(v.pick_value(raw, "reset_time", "resetAt"))


def _push_ratio(windows: list[dict], label: str, ratio: float, resets_at: int | None,
                minutes: int | None) -> None:
    used = _ratio_percent(ratio)
    windows.append(window(label, FAMILY, used, v.clamp_int(100 - used, 0, 100), resets_at, minutes))


def _fixed_point_to_cents(value: int) -> int:
    cents = value / FIXED_POINT_CENTS
    return 1 if 0.0 < cents < 1.0 else v.to_i64(v.rust_round(cents))


def _money_cents(raw: object) -> tuple[int, str] | None:
    if not isinstance(raw, dict):
        return None
    cents = _json_i64(raw.get("priceInCents"))
    if cents is None:
        return None
    currency = v.as_str(raw.get("currency"))
    return cents, trim(currency) if currency is not None else ""


def _format_currency(cents: int, currency: str) -> str:
    amount = max(cents, 0) / 100.0
    code = trim(currency).encode("utf-8").upper().decode("utf-8")  # to_ascii_uppercase
    if code in ("USD", "$", ""):
        return f"${v.fmt_2(amount)}"
    if code in ("CNY", "¥"):
        return f"¥{v.fmt_2(amount)}"
    if code in ("EUR", "€"):
        return f"€{v.fmt_2(amount)}"
    if code in ("GBP", "£"):
        return f"£{v.fmt_2(amount)}"
    return f"{v.fmt_2(amount)} {code}"


def parse_booster_wallet(raw: object) -> tuple[str, dict] | None:
    if not isinstance(raw, dict):
        return None
    wallet = raw.get("balance")
    if not isinstance(wallet, dict) or v.as_str(wallet.get("type")) != "BOOSTER":
        return None
    amount = _json_i64(wallet.get("amount"))
    if amount is None or amount <= 0:
        return None
    left = _json_i64(wallet.get("amountLeft"))
    balance_cents = _fixed_point_to_cents(left) if left is not None else 0
    limit = _money_cents(raw.get("monthlyChargeLimit"))
    used = _money_cents(raw.get("monthlyUsed"))
    limit_enabled = v.as_bool(raw.get("monthlyChargeLimitEnabled")) or False
    first = limit if limit is not None else used
    currency = first[1] if first is not None and first[1] else "USD"
    used_cents = max(used[0], 0) if used is not None else 0
    limit_cents = max(limit[0], 0) if limit is not None else 0
    if limit_enabled and limit_cents > 0:
        line = (f"Extra usage: {_format_currency(used_cents, currency)} / "
                f"{_format_currency(limit_cents, currency)} this month · "
                f"Balance {_format_currency(balance_cents, currency)}")
        return line, balance(currency, limit_cents / 100.0, kind="spend", spent=used_cents / 100.0,
                             gift=balance_cents / 100.0 if balance_cents > 0 else None)
    line = (f"Extra usage balance {_format_currency(balance_cents, currency)} · "
            f"Used {_format_currency(used_cents, currency)} this month")
    return line, balance(currency, balance_cents / 100.0, kind="balance",
                         spent=used_cents / 100.0 if used_cents > 0 else None,
                         paid=balance_cents / 100.0)


def _limits_fallback(raw: object) -> list[dict]:
    if not isinstance(raw, list):
        return []
    windows: list[dict] = []
    for item in raw:
        detail = v.get(item, "detail")
        if not isinstance(detail, dict):
            continue
        limit = _json_f64(detail.get("limit"))
        used = _json_f64(detail.get("used"))
        if limit is None or not limit > 0.0 or used is None:
            continue
        minutes = None
        win = v.get(item, "window")
        if isinstance(win, dict):
            duration = _json_i64(win.get("duration"))
            if duration is not None:
                unit = v.as_str(win.get("timeUnit")) or ""
                if unit == "TIME_UNIT_HOUR":
                    minutes = duration * 60
                elif unit == "TIME_UNIT_DAY":
                    minutes = duration * 24 * 60
                else:
                    minutes = duration
        if minutes == 300:
            label = "5h limit"
        elif minutes == 10_080:
            label = "Weekly limit"
        elif minutes is not None and minutes >= 28 * 24 * 60:
            label = "Monthly limit"
        elif minutes is not None and minutes % 60 == 0:
            label = f"{minutes // 60}h limit"
        elif minutes is not None:
            label = f"{minutes}m limit"
        else:
            label = "Rate limit"
        resets_at = _rfc3339(v.pick_value(detail, "resetTime", "reset_time"))
        _push_ratio(windows, label, used / limit, resets_at, minutes)
    return windows


def parse_managed_usage_payload(payload: object) -> KimiManagedBudget:
    """Raises ``KimiError`` when nothing usable is in the payload."""
    if not isinstance(payload, dict):
        raise KimiError("Kimi /usages response is not a JSON object")
    windows: list[dict] = []
    usages = payload.get("usages")
    if isinstance(usages, dict):
        entry = _quota_entry(v.pick_value(usages, "limit_5h", "limit5h"))
        if entry is not None:
            _push_ratio(windows, "5h limit", entry[0], entry[1], 300)
        entry = _quota_entry(v.pick_value(usages, "limit_7d", "limit7d"))
        if entry is not None:
            _push_ratio(windows, "Weekly limit", entry[0], entry[1], 10_080)
        month_total = _quota_entry(v.pick_value(usages, "limit_month_total", "monthTotal"))
        month_code = _quota_entry(v.pick_value(usages, "limit_month_code", "monthCode"))
        if month_total is not None:
            total_ratio, resets_at = month_total
            if month_code is not None:
                kimi_ratio = v.clamp_f64(v.rust_round((total_ratio - month_code[0]) * 1_000_000.0)
                                         / 1_000_000.0, 0.0, 1.0)
                label = (f"Monthly limit (kimi {_ratio_percent(kimi_ratio)}% · "
                         f"code {_ratio_percent(month_code[0])}%)")
            else:
                label = "Monthly limit"
            _push_ratio(windows, label, total_ratio, resets_at, 43_200)
        if month_code is not None:
            _push_ratio(windows, "Monthly code", month_code[0], month_code[1], 43_200)
    if not windows:
        windows = _limits_fallback(payload.get("limits"))
    wallet = parse_booster_wallet(v.pick_value(payload, "boosterWallet", "extraUsage"))
    line, info = wallet if wallet is not None else (None, None)
    if not windows and line is None:
        raise KimiError("Kimi /usages endpoint returned no recognizable quota windows")
    return KimiManagedBudget(windows, line, info, None)


# ---------------------------------------------------------------------------- live


def _fetch_usages(deps: Deps, base_url: str, token: str) -> object:
    url = f"{base_url.rstrip('/')}/usages"
    try:
        response = deps.transport(HttpRequest("GET", url, {
            "Accept": "application/json", "User-Agent": USER_AGENT,
            "Authorization": f"Bearer {token}"}, None, 8.0))
    except TransportError as err:
        raise KimiError(f"Kimi /usages request failed: {err}") from err
    if not response.ok:
        if response.status in (401, 403):
            message = ("Kimi /usages rejected the credentials (HTTP 401); run `kimi login` "
                       "to authenticate")
        elif response.status == 404:
            message = "Kimi /usages endpoint not available for this account (HTTP 404)"
        else:
            message = f"Kimi /usages endpoint returned HTTP {v.status_text(response.status)}"
        raise KimiError(message, response.status)
    try:
        return response.json()
    except (ValueError, UnicodeDecodeError) as err:
        raise KimiError(f"Unexpected Kimi /usages response shape: {err}") from err


def kimi_managed_budget_from(deps: Deps, home: Path) -> KimiManagedBudget:
    """Raises ``KimiError`` with the detail when the managed half is unavailable."""
    try:
        cfg = parse_kimi_config_toml((home / "config.toml").read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError):
        cfg = KimiProviderConfig()
    base_urls = resolve_base_urls(deps, home, cfg)
    oauth_host = resolve_oauth_host(deps, cfg, base_urls[0] if base_urls else DEFAULT_GLOBAL_BASE_URL)
    cred_path = find_credential_file(home, cfg.oauth_key)
    if cred_path is not None:
        try:
            raw = cred_path.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError) as err:
            raise KimiError(f"Could not read Kimi credentials: {err}") from err
        try:
            stored = KimiStoredToken.parse(raw)
        except ValueError as err:
            raise KimiError(f"Could not parse Kimi credentials: {err}") from err
        expired = 0 < stored.expires_at <= deps.now()
        if (not trim(stored.access_token) or expired) and trim(stored.refresh_token):
            try:
                refreshed = refresh_oauth_token(deps, oauth_host, trim(stored.refresh_token))
            except KimiError:
                pass
            else:
                save_refreshed_token(cred_path, refreshed)
                stored = refreshed
        if not trim(stored.access_token):
            raise KimiError("Kimi Code OAuth credentials have no access token; run `kimi login`")
        last_err = "Kimi /usages returned no recognizable quota windows"
        for base_url in base_urls:
            try:
                payload = _fetch_usages(deps, base_url, trim(stored.access_token))
            except KimiError as err:
                if err.status != 401 or not trim(stored.refresh_token):
                    last_err = str(err)
                    continue
                refreshed = refresh_oauth_token(deps, oauth_host, trim(stored.refresh_token))
                save_refreshed_token(cred_path, refreshed)
                stored = refreshed
                try:
                    payload = _fetch_usages(deps, base_url, trim(stored.access_token))
                except KimiError as again:
                    last_err = str(again)
                    continue
            # A payload that parses to nothing ends the search, as in Rust.
            return parse_managed_usage_payload(payload)
        raise KimiError(last_err)
    token = cfg.api_key if cfg.api_key is not None and trim(cfg.api_key) else deps.secret("KIMI_API_KEY")
    if token is None:
        raise KimiError("Not logged in to Kimi Code (no ~/.kimi-code/credentials/*.json); run "
                        "`kimi login` to enable `/usage` plan-budget windows.")
    last_err = "Kimi /usages returned no recognizable quota windows"
    for base_url in base_urls:
        try:
            payload = _fetch_usages(deps, base_url, trim(token))
        except KimiError as err:
            last_err = str(err)
            continue
        return parse_managed_usage_payload(payload)
    raise KimiError(last_err)


def kimi_managed_budget(deps: Deps) -> KimiManagedBudget:
    return kimi_managed_budget_from(deps, kimi_home(deps))
