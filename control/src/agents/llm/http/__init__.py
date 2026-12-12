"""Direct HTTP model providers and gateways (``src-tauri/src/client/http/mod.rs``).

OpenAI-compatible ``chat/completions`` over plain HTTP: hosted OpenAI, attached endpoints and
LM Studio (``complete``), the OpenRouter gateway (``gateway``) and xAI Grok Bot (``grok_bot``).
Distinct from the CLI harnesses and from the Muse Model API adapter (``llm.muse_http``).
This package holds ``mod.rs``'s own items and re-exports its ``pub use`` names.
"""

from __future__ import annotations

from src.agents import secret
from src.agents.llm.http.complete import (
    OPENAI_DEFAULT_BASE,
    OPENAI_DEFAULT_MODEL,
    OPENAI_FALLBACK_MODELS,
    OPENAI_REQUEST_TIMEOUT_SECS,
    ChatResult,
    chat_stream,
)
from src.agents.llm.http.gateway import (
    OPENROUTER_DEFAULT_BASE,
    OPENROUTER_FALLBACK_MODELS,
    OPENROUTER_REQUEST_TIMEOUT_SECS,
    chat_with_fallback,
    is_openrouter_provider,
    openrouter_is_authenticated,
    openrouter_unavailable_unauthenticated,
    split_fallback_models,
)
from src.agents.llm.http.grok_bot import (
    GROK_BOT_DEFAULT_BASE,
    GROK_BOT_DEFAULT_MODEL,
    GROK_BOT_FALLBACK_MODELS,
    GROK_BOT_REQUEST_TIMEOUT_SECS,
    grok_bot_is_authenticated,
    grok_bot_unavailable_unauthenticated,
    is_grok_bot_provider,
    resolve_grok_bot_key,
)
from src.agents.store.text import trim

# Default LM Studio OpenAI-compatible listen address.
LM_STUDIO_DEFAULT_BASE = "http://127.0.0.1:1234"


def _exposed(value: secret.SecretString | None) -> str | None:
    return None if value is None else value.expose()


def http_catalog_models() -> list[str]:
    """Model rows for each authenticated direct-HTTP provider (openai, openrouter, grok-bot)."""
    models: list[str] = []
    if openai_is_authenticated(_exposed(secret.resolve("OPENAI_API_KEY"))):
        models.extend(f"openai/{model}" for model in OPENAI_FALLBACK_MODELS)
    if openrouter_is_authenticated(_exposed(secret.resolve("OPENROUTER_API_KEY"))):
        models.extend(f"openrouter/{model}" for model in OPENROUTER_FALLBACK_MODELS)
    if grok_bot_is_authenticated(_exposed(resolve_grok_bot_key())):
        models.extend(f"grok-bot/{model}" for model in GROK_BOT_FALLBACK_MODELS)
    return models


def is_openai_provider(provider: str) -> bool:
    return trim(provider) == "openai"


def is_lm_studio_provider(provider: str) -> bool:
    return trim(provider) in ("lm_studio", "lm-studio")


def is_direct_http_provider(provider: str, endpoint: str | None) -> bool:
    """The in-process HTTP path (sub-orchestrators); CLI harnesses are not."""
    return ((endpoint is not None and bool(trim(endpoint)))
            or is_openai_provider(provider)
            or is_openrouter_provider(provider)
            or is_grok_bot_provider(provider)
            or is_lm_studio_provider(provider))


def openai_is_authenticated(api_key: str | None) -> bool:
    """Presence only: a non-blank ``OPENAI_API_KEY``."""
    return api_key is not None and bool(trim(api_key))


def openai_unavailable_unauthenticated() -> str:
    return ("OpenAI unavailable: not authenticated. Add OPENAI_API_KEY in Settings → Credentials "
            "or export it in the environment.")


__all__ = [
    "GROK_BOT_DEFAULT_BASE",
    "GROK_BOT_DEFAULT_MODEL",
    "GROK_BOT_FALLBACK_MODELS",
    "GROK_BOT_REQUEST_TIMEOUT_SECS",
    "LM_STUDIO_DEFAULT_BASE",
    "OPENAI_DEFAULT_BASE",
    "OPENAI_DEFAULT_MODEL",
    "OPENAI_FALLBACK_MODELS",
    "OPENAI_REQUEST_TIMEOUT_SECS",
    "OPENROUTER_DEFAULT_BASE",
    "OPENROUTER_FALLBACK_MODELS",
    "OPENROUTER_REQUEST_TIMEOUT_SECS",
    "ChatResult",
    "chat_stream",
    "chat_with_fallback",
    "grok_bot_is_authenticated",
    "grok_bot_unavailable_unauthenticated",
    "http_catalog_models",
    "is_direct_http_provider",
    "is_grok_bot_provider",
    "is_lm_studio_provider",
    "is_openai_provider",
    "is_openrouter_provider",
    "openai_is_authenticated",
    "openai_unavailable_unauthenticated",
    "openrouter_is_authenticated",
    "openrouter_unavailable_unauthenticated",
    "resolve_grok_bot_key",
    "split_fallback_models",
]
