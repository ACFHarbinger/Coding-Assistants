"""xAI Grok Build quota (``commands/quota/grok.rs``).

The session token from ``~/.grok/auth.json`` reads the CLI billing snapshot
(``/v1/billing?format=credits``). Weekly or monthly credit windows are found anywhere in the
payload, ``history`` excepted, and the first of each label is kept.
"""

from __future__ import annotations

from src.agents.providers import values as v
from src.agents.providers.deps import Deps, HttpRequest, TransportError
from src.agents.providers.model import quota, unavailable_quota, window

URLS = (
    "https://cli-chat-proxy.grok.com/v1/billing?format=credits",
    "https://grok.com/rest/billing?format=credits",
)
_SCOPES = ("https://accounts.x.ai/sign-in", "https://auth.x.ai", "https://accounts.x.ai")
_SCOPE_KEYS = ("key", "access_token", "accessToken", "id_token", "idToken", "token", "bearer")
_BEARER_KEYS = ("access_token", "accessToken", "id_token", "idToken", "token", "bearer")
FAMILY = "Grok Model Family"


def _long_secret(value: object) -> str | None:
    # str::len is bytes
    return value if isinstance(value, str) and len(value.encode("utf-8")) > 16 else None


def _token_from_scope(scope: object) -> str | None:
    token = _long_secret(scope)
    if token is not None:
        return token
    if not isinstance(scope, dict):
        return None
    for key in _SCOPE_KEYS:
        token = _long_secret(scope.get(key))
        if token is not None:
            return token
    return None


def _extract_bearer(value: object) -> str | None:
    if isinstance(value, dict):
        for key in _BEARER_KEYS:
            token = _long_secret(value.get(key))
            if token is not None:
                return token
        for _, child in v.sorted_items(value):
            token = _extract_bearer(child)
            if token is not None:
                return token
    elif isinstance(value, list):
        for child in value:
            token = _extract_bearer(child)
            if token is not None:
                return token
    return None


def grok_token_from_auth(value: object) -> str | None:
    for scope in _SCOPES:
        found = v.get(value, scope)
        token = _token_from_scope(found) if found is not None else None
        if token is not None:
            return token
    if isinstance(value, dict):
        for key, scope in v.sorted_items(value):
            if key.startswith("https://"):
                token = _token_from_scope(scope)
                if token is not None:
                    return token
    return _extract_bearer(value)


def _json_i64(value: object) -> int | None:
    number = v.as_i64(value)
    if number is not None:
        return number
    number = v.as_u64(value)
    if number is not None:
        return v.to_i64(float(number))  # n as i64 wraps in Rust; only reachable above i64::MAX
    f = v.as_f64(value)
    return v.to_i64(v.rust_round(f)) if f is not None else None


def _json_percent(value: object) -> int | None:
    used = v.as_f64(value)
    return None if used is None else v.as_i32(v.rust_round(v.clamp_f64(used, 0.0, 100.0)))


def _json_time(value: object) -> int | None:
    n = _json_i64(value)
    if n is not None:
        return n // 1000 if n > 10_000_000_000 else n
    text = v.as_str(value)
    return v.rfc3339_secs(text) if text is not None else None


def _first(mapping: dict, *keys: str) -> object:
    return v.pick_value(mapping, *keys)


def _collect(value: object, out: list[dict]) -> None:
    if isinstance(value, list):
        for item in value:
            _collect(item, out)
        return
    if not isinstance(value, dict):
        return
    raw = _first(value, "creditUsagePercent", "usedPercent", "used_percent")
    used = _json_percent(raw) if raw is not None else None
    if used is not None:
        period = v.as_str(value.get("currentPeriod"))
        if period is None:
            period = v.as_str(value.get("billingCycle"))
        weekly = "WEEK" in (period if period is not None else "WEEKLY").upper()
        label = "Weekly" if weekly else "Monthly"
        minutes = 7 * 24 * 60 if weekly else 30 * 24 * 60
        start_raw = _first(value, "billingPeriodStart", "currentPeriodStart")
        start = _json_time(start_raw) if start_raw is not None else None
        end_raw = _first(value, "billingPeriodEnd", "resetsAt", "resets_at")
        resets_at = _json_time(end_raw) if end_raw is not None else None
        if resets_at is None and start is not None:
            resets_at = start + minutes * 60
        out.append(window(label, FAMILY, used, 100 - used, resets_at, minutes))
    on_used = v.as_f64(value.get("onDemandUsed"))
    on_cap = v.as_f64(value.get("onDemandCap"))
    if on_used is not None and on_cap is not None and on_cap > 0.0:
        percent = v.as_i32(v.rust_round(v.clamp_f64(on_used / on_cap * 100.0, 0.0, 100.0)))
        out.append(window("Extra usage credits", FAMILY, percent, 100 - percent))
    for key, child in v.sorted_items(value):
        if key != "history":
            _collect(child, out)


def grok_windows_from_value(value: object) -> list[dict]:
    found: list[dict] = []
    _collect(value, found)
    seen: set[str] = set()
    windows = []
    for item in found:
        if item["label"] not in seen:
            seen.add(item["label"])
            windows.append(item)
    return windows


def _bearer_token(deps: Deps) -> str:
    try:
        raw = (deps.home() / ".grok" / "auth.json").read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError) as err:
        raise ValueError("Not logged in to Grok (no ~/.grok/auth.json). Run `grok login`, "
                         "then refresh quotas.") from err
    try:
        value = v.loads(raw)
    except ValueError as err:
        raise ValueError(f"Could not parse Grok credentials: {err}") from err
    token = grok_token_from_auth(value)
    if token is None:
        raise ValueError("Grok is signed in but ~/.grok/auth.json has no session token. "
                         "Run `grok login`.")
    return token


def _fetch(deps: Deps, token: str, url: str) -> object:
    try:
        response = deps.transport(HttpRequest("GET", url, {
            "Authorization": f"Bearer {token}", "Accept": "application/json",
            "X-XAI-Token-Auth": "xai-grok-cli", "x-grok-client-mode": "cli",
            "x-grok-client-identifier": "coding-assistants", "x-grok-client-version": "1.0.3",
        }, None, 8.0, follow_redirects=True))  # grok.rs keeps reqwest's default redirect policy
    except TransportError as err:
        raise ValueError(f"request failed: {err}") from err
    if not response.ok:
        raise ValueError(f"{url} returned {v.status_text(response.status)}")
    try:
        return response.json()
    except (ValueError, UnicodeDecodeError) as err:
        raise ValueError(f"Unexpected response shape from Grok billing: {err}") from err


def grok_quota(deps: Deps) -> dict:
    try:
        token = _bearer_token(deps)
    except ValueError as err:
        return unavailable_quota("grok", "xai", "xAI Grok Build", str(err), deps.now())
    last_error = "Grok billing snapshot returned no weekly window"
    for url in URLS:
        try:
            payload = _fetch(deps, token, url)
        except ValueError as err:
            last_error = str(err)
            continue
        windows = grok_windows_from_value(payload)
        if windows:
            return quota("grok", "xai", "xAI Grok Build", "ok", None, windows, deps.now())
        last_error = f"{url} returned no recognizable weekly/monthly windows"
    return unavailable_quota("grok", "xai", "xAI Grok Build", last_error, deps.now())
