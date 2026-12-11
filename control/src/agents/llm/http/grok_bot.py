"""xAI Grok Bot consumer API (``src-tauri/src/client/http/grok_bot.rs``).

Not the Grok CLI harness (``grok``): a direct OpenAI-compatible provider against ``api.x.ai``.
The key is ``GROK_BOT_API_KEY``, else ``XAI_API_KEY``; auth checks presence only.
"""

from __future__ import annotations

from src.agents import secret
from src.agents.llm.http.complete import OPENAI_REQUEST_TIMEOUT_SECS
from src.agents.secret import SecretString
from src.agents.store.text import trim
from src.agents.workspace.models import GROK_BOT_FALLBACK_MODELS  # noqa: F401  (one copy, re-exported)

GROK_BOT_DEFAULT_BASE = "https://api.x.ai/v1"
GROK_BOT_DEFAULT_MODEL = "grok-4.6"
GROK_BOT_REQUEST_TIMEOUT_SECS = OPENAI_REQUEST_TIMEOUT_SECS


def is_grok_bot_provider(provider: str) -> bool:
    return trim(provider) in ("grok-bot", "grok_bot")


def grok_bot_is_authenticated(api_key: str | None) -> bool:
    return api_key is not None and bool(trim(api_key))


def grok_bot_unavailable_unauthenticated() -> str:
    return ("Grok Bot unavailable: not authenticated. Add GROK_BOT_API_KEY or XAI_API_KEY in "
            "Settings → Credentials or export it.")


def resolve_grok_bot_key() -> SecretString | None:
    """The dedicated grok-bot key, else the existing xAI key."""
    return secret.resolve("GROK_BOT_API_KEY") or secret.resolve("XAI_API_KEY")
