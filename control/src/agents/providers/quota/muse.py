"""Muse Code (Meta) subscription usage (``commands/quota/muse.rs``).

The ``muse login`` token in ``$XDG_CONFIG_HOME/muse/auth.json`` streams one minimal
``POST {base}/responses`` (16 output tokens); its ``response.subscription_usage`` frame holds
the weekly and rolling windows. It costs a completion, so it runs only when metered probes
are on.
"""

from __future__ import annotations

import json

from src.agents.providers import values as v
from src.agents.providers.deps import Deps, HttpRequest, TransportError
from src.agents.providers.model import METERED_PROBE_DISABLED_DETAIL, quota, unavailable_quota, window
from src.agents.store.text import trim

AGENT_ID = "muse"
PROVIDER = "muse"
HARNESS_TITLE = "Muse"
DEFAULT_BASE_URL = "https://api.meta.ai/v1"
PROBE_MODEL = "muse-spark-1.3"
USER_AGENT = "muse-code/launcher-2"
WEEKLY_MINUTES = 7 * 24 * 60
FAMILY = "Muse subscription"


def _unavailable(detail: str, now: int) -> dict:
    return unavailable_quota(AGENT_ID, PROVIDER, HARNESS_TITLE, detail, now)


def muse_api_creds_from(raw: str) -> tuple[str, str] | None:
    try:
        value = v.loads(raw)
    except ValueError:
        return None
    providers = v.get(value, "providers")
    if providers is None:
        return None
    meta = v.get(providers, "meta")
    if meta is None:
        return None
    key = v.trimmed_str(meta, "api_key")
    if key is None:
        return None
    base = v.as_str(v.get(meta, "api_base_url"))
    base = trim(base) if base is not None else None
    if base is None or not base.startswith("https://"):
        base = DEFAULT_BASE_URL
    return key, base.rstrip("/")


def subscription_from_stream(body: str) -> object:
    for line in v.rust_lines(body):
        if not line.startswith("data:"):
            continue
        try:
            value = v.loads(trim(line[len("data:"):]))
        except ValueError:
            continue
        if v.as_str(v.get(value, "type")) == "response.subscription_usage":
            return v.get(value, "subscription")
    return None


def _clamp_percent(value: object) -> int | None:
    pct = v.as_f64(value)
    return None if pct is None else v.as_i32(v.rust_round(v.clamp_f64(pct, 0.0, 100.0)))


def _epoch_secs(value: object) -> int | None:
    n = v.as_i64(value)
    if n is None and v.as_f64(value) is not None:
        n = v.to_i64(v.as_f64(value))
    return n if n is not None and n > 0 else None


def _rolling_label(minutes: int | None) -> str:
    if minutes is not None and minutes > 0 and minutes % 60 == 0:
        return f"{minutes // 60}-hour rolling limit"
    if minutes is not None and minutes > 0:
        return f"{minutes}-minute rolling limit"
    return "Rolling limit"


def _window(label: str, used: int, resets_at: int | None, minutes: int | None) -> dict:
    return window(label, FAMILY, used, v.clamp_int(100 - used, 0, 100), resets_at, minutes)


def _windows(subscription: object) -> list[dict]:
    windows = []
    weekly = v.get(subscription, "weekly")
    if weekly is not None:
        used = _clamp_percent(v.get(weekly, "used_percent"))
        if used is not None:
            windows.append(_window("Weekly limit", used, _epoch_secs(v.get(weekly, "resets_at")),
                                   WEEKLY_MINUTES))
    rolling = v.get(subscription, "window")
    if rolling is not None:
        used = _clamp_percent(v.get(rolling, "used_percent"))
        if used is not None:
            minutes = _epoch_secs(v.get(rolling, "window_duration_mins"))
            windows.append(_window(_rolling_label(minutes), used,
                                   _epoch_secs(v.get(rolling, "resets_at")), minutes))
    return windows


def muse_quota_from_subscription(subscription: object, now: int) -> dict:
    windows = _windows(subscription)
    if not windows:
        return _unavailable("Muse returned a subscription_usage frame with no weekly or rolling window", now)
    return quota(AGENT_ID, PROVIDER, HARNESS_TITLE, "ok", None, windows, now)


def _fetch_subscription(deps: Deps, base_url: str, api_key: str) -> object:
    body = json.dumps({"model": PROBE_MODEL, "input": ".", "max_output_tokens": 16, "stream": True,
                       "store": False, "reasoning": {"effort": "minimal"}}).encode()
    try:
        response = deps.transport(HttpRequest("POST", f"{base_url}/responses", {
            "Accept": "text/event-stream", "Content-Type": "application/json",
            "User-Agent": USER_AGENT, "Authorization": f"Bearer {api_key}"}, body, 12.0))
    except TransportError as err:
        raise ValueError(f"Muse usage request failed: {err}") from err
    if not response.ok:
        if response.status in (401, 403):
            raise ValueError("Muse harness login was rejected by api.meta.ai; run `muse` and sign in again")
        if response.status == 429:
            raise ValueError("Muse rate-limited the usage probe (HTTP 429); try again shortly")
        raise ValueError(f"Muse usage endpoint returned HTTP {response.status}")
    subscription = subscription_from_stream(response.text())
    if subscription is None:
        raise ValueError("Muse response carried no subscription_usage frame")
    return subscription


def muse_quota(deps: Deps, allow_metered: bool) -> dict:
    if not allow_metered:
        return _unavailable(METERED_PROBE_DISABLED_DETAIL, deps.now())
    try:
        raw = (deps.xdg_config() / "muse" / "auth.json").read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return _unavailable("No Muse harness login found (~/.config/muse/auth.json); run `muse` and sign in",
                            deps.now())
    creds = muse_api_creds_from(raw)
    if creds is None:
        return _unavailable("Muse login at ~/.config/muse/auth.json has no Meta api_key; run `muse` and "
                            "sign in again", deps.now())
    try:
        subscription = _fetch_subscription(deps, creds[1], creds[0])
    except ValueError as err:
        return _unavailable(str(err), deps.now())
    return muse_quota_from_subscription(subscription, deps.now())
