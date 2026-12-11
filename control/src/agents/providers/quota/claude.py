"""Claude Code subscription quota (``commands/quota/claude.rs``).

The OAuth token in ``~/.claude/.credentials.json`` reads ``GET /api/oauth/usage``, the
undocumented endpoint the ``claude`` CLI's ``/usage`` uses. Every failure degrades to
``unavailable``.
"""

from __future__ import annotations

from datetime import datetime, timezone

from src.agents.providers import values as v
from src.agents.providers.deps import Deps, HttpRequest, TransportError
from src.agents.providers.model import quota, unavailable_quota, window

USAGE_URL = "https://api.anthropic.com/api/oauth/usage"
TITLE = "Anthropic Claude Code"
FAMILY = "Claude Model Family"


def _unavailable(detail: str, now: int) -> dict:
    return unavailable_quota("claude", "anthropic", TITLE, detail, now)


def next_month_first_utc(now: int) -> int:
    today = datetime.fromtimestamp(now, timezone.utc)
    year, month = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    return int(datetime(year, month, 1, tzinfo=timezone.utc).timestamp())


def _credentials(raw: bytes) -> tuple[str, int]:
    """``ClaudeCredentialsFile``: ``claudeAiOauth.accessToken`` (string), ``expiresAt`` (i64)."""
    value = v.loads_bytes(raw)
    oauth = v.get(value, "claudeAiOauth")
    if not isinstance(oauth, dict):
        raise ValueError("missing field `claudeAiOauth`")
    token = oauth.get("accessToken")
    if not isinstance(token, str):
        raise ValueError("missing field `accessToken`")
    expires = v.as_i64(oauth.get("expiresAt"))
    if expires is None:
        raise ValueError("missing field `expiresAt`")
    return token, expires


def _utilization(raw: object, name: str) -> tuple[float | None, str | None] | None:
    """``Option<ClaudeUtilizationWindow>``; raises ``ValueError`` on a wrong type."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError(f"invalid type for `{name}`")
    used = raw.get("utilization")
    if used is not None and v.as_f64(used) is None:
        raise ValueError(f"invalid type for `{name}.utilization`")
    resets = raw.get("resets_at")
    if resets is not None and not isinstance(resets, str):
        raise ValueError(f"invalid type for `{name}.resets_at`")
    return (v.as_f64(used) if used is not None else None), resets


def _push(windows: list[dict], label: str, used: float, resets_at: int | None) -> None:
    used = v.clamp_f64(used, 0.0, 100.0)
    windows.append(window(label, FAMILY, v.as_i32(v.rust_round(used)),
                          v.as_i32(v.rust_round(100.0 - used)), resets_at))


def claude_quota_from_usage(usage: object, now: int) -> dict:
    """The windows of one ``/api/oauth/usage`` body. Raises ``ValueError`` on a bad shape."""
    if not isinstance(usage, dict):
        raise ValueError("invalid type: expected struct ClaudeUsageResponse")
    five = _utilization(usage.get("five_hour"), "five_hour")
    seven = _utilization(usage.get("seven_day"), "seven_day")
    extra = usage.get("extra_usage")
    if extra is not None and not isinstance(extra, dict):
        raise ValueError("invalid type for `extra_usage`")
    extra_used = extra.get("utilization") if isinstance(extra, dict) else None
    if extra_used is not None and v.as_f64(extra_used) is None:
        raise ValueError("invalid type for `extra_usage.utilization`")
    windows: list[dict] = []
    for label, entry in (("Session", five), ("Weekly (all models)", seven)):
        if entry is not None and entry[0] is not None:
            _push(windows, label, entry[0], v.rfc3339_secs(entry[1]) if entry[1] is not None else None)
    if extra_used is not None:
        _push(windows, "Usage credits", v.as_f64(extra_used), next_month_first_utc(now))  # type: ignore[arg-type]
    empty = not windows
    return quota("claude", "anthropic", TITLE, "unavailable" if empty else "ok",
                 "Claude usage endpoint returned no recognizable windows" if empty else None, windows, now)


def claude_quota(deps: Deps) -> dict:
    now = deps.now()
    try:
        raw = (deps.home() / ".claude" / ".credentials.json").read_bytes()
    except OSError:
        return _unavailable("Not logged in to Claude Code (no ~/.claude/.credentials.json)", now)
    try:
        token, expires_at = _credentials(raw)
    except (ValueError, UnicodeDecodeError) as err:
        return _unavailable(f"Could not parse Claude Code credentials: {err}", now)
    if expires_at <= now * 1000:
        return _unavailable("Claude Code OAuth token expired; run `claude` to refresh login", now)
    try:
        response = deps.transport(HttpRequest("GET", USAGE_URL, {
            "Authorization": f"Bearer {token}", "anthropic-beta": "oauth-2025-04-20"}, None, 10.0,
            follow_redirects=True))  # claude.rs keeps reqwest's default redirect policy
    except TransportError as err:
        return _unavailable(f"request failed: {err}", now)
    if not response.ok:
        return _unavailable(f"Claude usage endpoint returned {v.status_text(response.status)}", now)
    try:
        return claude_quota_from_usage(response.json(), now)
    except (ValueError, UnicodeDecodeError) as err:
        return _unavailable(f"Unexpected response shape from Claude usage endpoint: {err}", now)
