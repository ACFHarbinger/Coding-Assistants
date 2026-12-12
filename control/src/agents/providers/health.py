"""Cheap provider health (``commands/health/*.rs``).

Is the CLI on ``PATH``, is a credential on disk or in the secret lookup, and (where the
credential carries one) has it expired. No usage call and no network. A credential value never
enters ``detail``. ``ProviderHealth`` is camelCase and omits ``authExpiresAt`` and
``endpointReachable`` when unknown.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.agents.providers.quota import cursor as quota_cursor
from src.agents.providers.quota import vibe_usage
from src.agents.store.clock import now_rfc3339
from src.agents.store.text import trim


@dataclass(frozen=True)
class Ids:
    agent_id: str
    provider: str
    title: str


CLAUDE = Ids("claude", "anthropic", "Anthropic Claude Code")
CODEX = Ids("chat", "openai", "OpenAI Codex")
GEMINI = Ids("gemini", "google", "Google Antigravity CLI")
GROK = Ids("grok", "xai", "xAI Grok Build")
OPENCODE = Ids("opencode", "opencode-go", "OpenCode Go")
DEEPSEEK = Ids("deepseek", "deepseek", "DeepSeek")
MISTRAL = Ids("mistral", "mistral", "Mistral Vibe")
MUSE = Ids("muse", "meta", "Meta Muse")
CURSOR = Ids("cursor", "cursor", "Cursor Agent")
OLLAMA = Ids("ollama", "local", "Local Ollama")
LLAMACPP = Ids("llamacpp", "local", "Local Llama.cpp")
KIMI = Ids("kimi", "moonshot", "Moonshot Kimi")
QWEN = Ids("qwen", "alibaba", "Qwen Code")
HERMES = Ids("hermes", "nous", "Hermes Agent")
OPENAI = Ids("openai", "openai", "OpenAI")
OPENROUTER = Ids("openrouter", "openrouter", "OpenRouter")
GROK_BOT = Ids("grok-bot", "grok-bot", "Grok Bot")
IDS = {name: ids for name, ids in globals().items() if isinstance(ids, Ids)}

LLAMACPP_BINS = ("llama-server", "llama-cli", "llama-run", "llama")
ALL_AGENT_IDS = ("claude", "grok", "chat", "cursor", "gemini", "opencode", "deepseek", "muse",
                 "mistral", "qwen", "kimi", "hermes", "llamacpp", "ollama", "openai", "openrouter",
                 "grok-bot")

# Logged-in states of the Qwen probe.
LOGGED_IN, LOGGED_OUT, UNKNOWN = "LoggedIn", "LoggedOut", "Unknown"


def health(ids: Ids, installed: bool, authenticated: bool | None, auth_expires_at: str | None,
           detail: str, checked_at: str | None = None) -> dict:
    out: dict = {
        "agentId": ids.agent_id,
        "provider": ids.provider,
        "harnessTitle": ids.title,
        "installed": installed,
        "authenticated": authenticated,
        "detail": detail,
        "checkedAt": checked_at if checked_at is not None else now_rfc3339(),
    }
    if auth_expires_at is not None:
        out["authExpiresAt"] = auth_expires_at
    return out


def not_installed(ids: Ids, binary: str) -> dict:
    return health(ids, False, False, None, f"`{binary}` was not found on PATH")


def binary_only(deps: Deps, ids: Ids, binary: str) -> dict:
    if deps.which(binary) is not None:
        return health(ids, True, None, None, f"`{binary}` is installed; run it once to confirm login")
    return health(ids, False, None, None, f"`{binary}` was not found on PATH")


def _read_json(path: Path) -> object:
    """The parsed file, ``None`` when it is missing, unreadable or not JSON."""
    try:
        return v.loads_bytes(path.read_bytes())
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def _env_dir(deps: Deps, name: str, default: Path) -> Path:
    raw = deps.var(name)
    return Path(raw) if raw is not None and trim(raw) else default


# ---------------------------------------------------------------------------- Claude


def _div_trunc(a: int, b: int) -> int:
    """Rust integer ``/``: truncates toward zero."""
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b > 0) else -q


def claude_health_from(installed: bool, creds: object, now_ms: int | None = None) -> dict:
    oauth = v.get(creds, "claudeAiOauth")
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms

    def field_ms(name: str) -> int | None:
        return v.as_i64(v.get(oauth, name))

    refresh = v.as_str(v.get(oauth, "refreshToken"))
    if refresh is not None and trim(refresh):
        refresh_ms = field_ms("refreshTokenExpiresAt")
        iso = v.epoch_secs_to_iso(_div_trunc(refresh_ms, 1000)) if refresh_ms is not None else None
        if refresh_ms is not None and refresh_ms <= now_ms:
            return health(CLAUDE, installed, False, iso,
                          "Claude Code login has fully expired; run `claude` to sign in again")
        return health(CLAUDE, installed, True, iso,
                      "Claude Code is logged in (the access token refreshes automatically)")
    expires_ms = field_ms("expiresAt")
    if expires_ms is None:
        return health(CLAUDE, installed, True, None,
                      "Claude Code credential present (no expiry field to check)")
    expired = expires_ms <= now_ms
    return health(CLAUDE, installed, not expired, v.epoch_secs_to_iso(_div_trunc(expires_ms, 1000)),
                  "Claude Code access token expired and no refresh token is stored; run `claude` "
                  "to sign in again" if expired else "Claude Code is logged in")


def claude_health(deps: Deps) -> dict:
    installed = deps.which("claude") is not None
    try:
        raw = (deps.home() / ".claude" / ".credentials.json").read_bytes()
    except OSError:
        return health(CLAUDE, installed, False, None,
                      "Not logged in to Claude Code (no ~/.claude/.credentials.json)")
    try:
        creds = v.loads_bytes(raw)
    except (ValueError, UnicodeDecodeError):
        return health(CLAUDE, installed, None, None,
                      "~/.claude/.credentials.json is present but unparseable")
    return claude_health_from(installed, creds, int(deps.clock() * 1000))


# ---------------------------------------------------------------------------- simple CLIs


def codex_health(deps: Deps) -> dict:
    if deps.which("codex") is None:
        return not_installed(CODEX, "codex")
    present = (deps.home() / ".codex" / "auth.json").is_file()
    return health(CODEX, True, present, None,
                  "codex is installed and ~/.codex/auth.json is present" if present else
                  "codex is installed but not logged in (no ~/.codex/auth.json); run `codex login`")


def gemini_health(deps: Deps) -> dict:
    return binary_only(deps, GEMINI, "agy")


_GROK_KEYS = ("key", "access_token", "accessToken", "id_token", "idToken", "token", "bearer")


def grok_token_present(value: object) -> bool:
    def long_str(item: object) -> bool:
        return isinstance(item, str) and len(item.encode("utf-8")) > 16

    if not isinstance(value, dict):
        return False
    for key, scope in value.items():
        if not key.startswith("https://"):
            continue
        if long_str(scope):
            return True
        if isinstance(scope, dict) and any(long_str(scope.get(k)) for k in _GROK_KEYS):
            return True
    return False


def grok_health(deps: Deps) -> dict:
    installed = deps.which("grok") is not None
    auth = _read_json(deps.home() / ".grok" / "auth.json")
    has_token = auth is not None and grok_token_present(auth)
    return health(GROK, installed, has_token, None, "Grok is logged in" if has_token else
                  "Not logged in to Grok (no session token in ~/.grok/auth.json); run `grok login`")


def opencode_health(deps: Deps) -> dict:
    if deps.which("opencode") is None:
        return not_installed(OPENCODE, "opencode")
    present = (deps.home() / ".local/share/opencode/auth.json").is_file()
    return health(OPENCODE, True, present, None,
                  "opencode is installed and has stored credentials" if present else
                  "opencode is installed but has no stored credentials; run `opencode auth login`")


# ---------------------------------------------------------------------------- key-only providers


def _key_health(ids: Ids, has_key: bool, name: str) -> dict:
    return health(ids, True, has_key, None, f"{name} is configured" if has_key else
                  f"{name} is not set; add it in Settings → Credentials or export it")


def deepseek_health_with(installed: bool, has_key: bool) -> dict:
    """Official ``dsh`` plus ``DEEPSEEK_API_KEY``. The key value is never read here."""
    if not installed:
        return health(DEEPSEEK, False, has_key, None,
                      "dsh is not installed. Install @deepseek-ai/dsh or build vendor/deepseek-harness.")
    return health(DEEPSEEK, True, has_key, None,
                  "dsh is installed and DEEPSEEK_API_KEY is configured" if has_key else
                  "dsh is installed; DEEPSEEK_API_KEY is not set; add it in Settings → Credentials "
                  "or export it")


def deepseek_health(deps: Deps) -> dict:
    from src.agents.harness.deepseek_spawn import dsh_checkout_bin
    installed = deps.which("dsh") is not None or dsh_checkout_bin().is_file()
    return deepseek_health_with(installed, deps.secret("DEEPSEEK_API_KEY") is not None)


def openai_health_with(has_key: bool) -> dict:
    return _key_health(OPENAI, has_key, "OPENAI_API_KEY")


def openrouter_health_with(has_key: bool) -> dict:
    return _key_health(OPENROUTER, has_key, "OPENROUTER_API_KEY")


def grok_bot_health_with(has_key: bool) -> dict:
    return health(GROK_BOT, True, has_key, None,
                  "GROK_BOT_API_KEY or XAI_API_KEY is configured" if has_key else
                  "GROK_BOT_API_KEY is not set (XAI_API_KEY also accepted); add it in Settings → "
                  "Credentials")


# ---------------------------------------------------------------------------- Mistral, Muse, Cursor


def mistral_health_with(installed: bool, facts: vibe_usage.VibeWhoamiFacts) -> dict:
    return health(MISTRAL, installed, facts.authenticated, None, facts.detail(installed))


def mistral_health(deps: Deps) -> dict:
    return mistral_health_with(deps.which("vibe") is not None, vibe_usage.vibe_whoami_facts(deps))


_MUSE_DETAIL = {
    (True, True): "Muse Code is installed and logged in",
    (True, False): "muse is installed but not logged in; run `muse` and sign in",
    (False, True): "a Muse login exists but the `muse` CLI is not on PATH",
    (False, False): "`muse` is not on PATH and no Muse login was found",
}


def muse_health_with(installed: bool, logged_in: bool) -> dict:
    return health(MUSE, installed, logged_in, None, _MUSE_DETAIL[(installed, logged_in)])


def muse_logged_in(deps: Deps) -> bool:
    config = _env_dir(deps, "XDG_CONFIG_HOME", deps.home() / ".config")
    providers = v.get(_read_json(config / "muse" / "auth.json"), "providers")
    return isinstance(providers, dict) and bool(providers)


def muse_health(deps: Deps) -> dict:
    return muse_health_with(deps.which("muse") is not None, muse_logged_in(deps))


def cursor_health_with(installed: bool, auth: quota_cursor.CursorAuthDetails) -> dict:
    authenticated = not auth.is_expired if auth.token_present else False
    return health(CURSOR, installed, authenticated, auth.auth_expires_at, auth.detail(installed))


def cursor_health(deps: Deps) -> dict:
    installed = deps.which("agent") is not None or deps.which("cursor-agent") is not None
    return cursor_health_with(installed, quota_cursor.cursor_auth_details(deps))


# ---------------------------------------------------------------------------- local runtimes


def local_runtime_health(deps: Deps, ids: Ids, binaries: tuple[str, ...]) -> dict:
    found = next((name for name in binaries if deps.which(name) is not None), None)
    if found is not None:
        return health(ids, True, None, None,
                      f"Local runtime binary `{found}` is present; models run offline and unmetered")
    return health(ids, False, None, None,
                  f"No local runtime binary found on PATH (looked for: {', '.join(binaries)})")


# ---------------------------------------------------------------------------- Kimi


_KIMI_DETAIL = {
    (True, True): "Kimi Code is installed and authenticated",
    (True, False): "Kimi Code is installed but not authenticated; run `kimi login`",
    (False, True): "Kimi credentials exist but `kimi` binary was not found",
    (False, False): "`kimi` is not installed and no Kimi credentials were found",
}


def kimi_health_with(installed: bool, authenticated: bool) -> dict:
    return health(KIMI, installed, authenticated, None, _KIMI_DETAIL[(installed, authenticated)])


def kimi_config_dir(deps: Deps) -> Path:
    return _env_dir(deps, "KIMI_CODE_HOME", deps.home() / ".kimi-code")


def kimi_authenticated(deps: Deps) -> bool:
    base = kimi_config_dir(deps)

    def has_file(directory: Path) -> bool:
        try:
            return any(Path(entry.path).is_file() for entry in os.scandir(directory))
        except OSError:
            return False

    if has_file(base / "oauth") or has_file(base / "credentials"):
        return True
    try:
        raw = (base / "config.toml").read_bytes().decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    return any(line.startswith("api_key") and '""' not in line and "''" not in line
               for line in (trim(part) for part in v.rust_lines(raw)))


def kimi_health(deps: Deps) -> dict:
    installed = deps.which("kimi") is not None or (kimi_config_dir(deps) / "bin" / "kimi").is_file()
    return kimi_health_with(installed, kimi_authenticated(deps))


# ---------------------------------------------------------------------------- Qwen


_QWEN_IN = ("Qwen Code is installed and a login marker is present",
            "a Qwen login marker exists but the `qwen` CLI is not on PATH")
_QWEN_OUT = ("qwen is installed but not logged in; set the provider env key or re-login",
             "`qwen` is not on PATH and no Qwen login was found")


def qwen_health_with(installed: bool, auth: str) -> dict:
    if auth == LOGGED_IN:
        return health(QWEN, installed, True, None, _QWEN_IN[0] if installed else _QWEN_IN[1])
    if auth == LOGGED_OUT:
        return health(QWEN, installed, False, None, _QWEN_OUT[0] if installed else _QWEN_OUT[1])
    if installed:
        return health(QWEN, True, None, None, "`qwen` is installed; run it once to confirm login")
    return not_installed(QWEN, "qwen")


def _non_blank(value: object) -> bool:
    return isinstance(value, str) and bool(trim(value))


def qwen_oauth_logged_in(creds: object) -> bool:
    return any(_non_blank(v.get(creds, key)) for key in ("access_token", "refresh_token", "token"))


def qwen_env_key_configured(deps: Deps, settings: object) -> bool | None:
    providers = v.get(settings, "modelProviders")
    if not isinstance(providers, dict):
        return None
    saw_key = False
    for _, value in v.sorted_items(providers):
        for entry in value if isinstance(value, list) else [value]:
            name = v.as_str(v.get(entry, "envKey"))
            name = trim(name) if name is not None else ""
            if not name:
                continue
            saw_key = True
            if _non_blank(deps.var(name)) or _non_blank(v.get(v.get(settings, "env"), name)):
                return True
    return False if saw_key else None


def qwen_auth_state(deps: Deps) -> str:
    home = deps.home() / ".qwen"
    if qwen_oauth_logged_in(_read_json(home / "oauth_creds.json")):
        return LOGGED_IN
    settings = _read_json(home / "settings.json")
    configured = qwen_env_key_configured(deps, settings) if settings is not None else None
    if configured is None:
        return UNKNOWN
    return LOGGED_IN if configured else LOGGED_OUT


def qwen_health(deps: Deps) -> dict:
    return qwen_health_with(deps.which("qwen") is not None, qwen_auth_state(deps))


# ---------------------------------------------------------------------------- Hermes


def logged_in_providers(auth: object) -> list[str]:
    providers = v.get(auth, "providers")
    if not isinstance(providers, dict):
        return []
    return [name for name, entry in v.sorted_items(providers)
            if _non_blank(v.get(entry, "access_token"))]


def hermes_health_from(installed: bool, auth: object) -> dict:
    if not logged_in_providers(auth):
        return health(HERMES, installed, False, None,
                      "hermes is installed but no provider holds an access token; log in via the "
                      "Nous Portal" if installed else
                      "`hermes` is not on PATH and no Hermes login was found")
    return health(HERMES, installed, True, None, "Hermes Agent is installed and logged in" if installed
                  else "a Hermes login exists but the `hermes` CLI is not on PATH")


def hermes_health(deps: Deps) -> dict:
    installed = deps.which("hermes") is not None
    try:
        raw = (deps.home() / ".hermes" / "auth.json").read_bytes()
    except OSError:
        return health(HERMES, installed, None, None,
                      "`hermes` is installed; no ~/.hermes/auth.json yet — run `hermes login` or use "
                      "it once" if installed else "`hermes` is not on PATH and no Hermes login was found")
    try:
        auth = v.loads_bytes(raw)
    except (ValueError, UnicodeDecodeError):
        return health(HERMES, installed, None, None, "~/.hermes/auth.json is present but unparseable")
    return hermes_health_from(installed, auth)


# ---------------------------------------------------------------------------- dispatch


def probe(deps: Deps, agent_id: str) -> dict:
    """``hub_refresh_provider_health``: one provider by agent id, aliases as in Rust."""
    probes = {
        "claude": claude_health, "chat": codex_health, "codex": codex_health,
        "gemini": gemini_health, "grok": grok_health, "opencode": opencode_health,
        "deepseek": deepseek_health,
        "mistral": mistral_health, "vibe": mistral_health, "muse": muse_health,
        "cursor": cursor_health, "qwen": qwen_health, "kimi": kimi_health, "kimi-code": kimi_health,
        "hermes": hermes_health, "hermes-agent": hermes_health,
        "ollama": lambda d: local_runtime_health(d, OLLAMA, ("ollama",)),
        "llamacpp": lambda d: local_runtime_health(d, LLAMACPP, LLAMACPP_BINS),
        "openai": lambda d: openai_health_with(d.secret("OPENAI_API_KEY") is not None),
        "openrouter": lambda d: openrouter_health_with(d.secret("OPENROUTER_API_KEY") is not None),
        "grok-bot": lambda d: grok_bot_health_with(d.secret("GROK_BOT_API_KEY") is not None
                                                   or d.secret("XAI_API_KEY") is not None),
    }
    probes["grok_bot"] = probes["grok-bot"]
    found = probes.get(agent_id)
    if found is None:
        return health(Ids(agent_id, "unknown", agent_id), False, None, None, "Unknown provider agent id")
    return found(deps)


def all_health(deps: Deps) -> list[dict]:
    """``hub_get_provider_health``, in the Rust order."""
    return [probe(deps, agent_id) for agent_id in ALL_AGENT_IDS]
