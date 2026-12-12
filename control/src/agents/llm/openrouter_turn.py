"""One orchestrate turn through the OpenRouter gateway (``src-tauri/src/client/openrouter_turn.rs``).

The key is ``OPENROUTER_API_KEY`` (vault, else environment), read at call time and sent only
in ``Authorization``. A non-blank ``endpoint`` replaces the default base. ``model`` may be a
comma-separated fallback chain. The full text, usage and response are published after the
call, and the usage is recorded with the gateway as ``via_gateway``.
"""

from __future__ import annotations

from src.agents import secret
from src.agents.llm.events import emit_http_result
from src.agents.llm.http.error import DirectHttpError
from src.agents.llm.http.gateway import (
    OPENROUTER_DEFAULT_BASE,
    OPENROUTER_REQUEST_TIMEOUT_SECS,
    chat_with_fallback,
    openrouter_is_authenticated,
    openrouter_unavailable_unauthenticated,
    split_fallback_models,
)
from src.agents.store.text import trim


def openrouter_completion(endpoint: str | None, model: str, prompt: str, bus: object, source: str,
                          token: object) -> str:
    api_key = secret.resolve("OPENROUTER_API_KEY")
    exposed = api_key.expose() if api_key is not None else None
    if not openrouter_is_authenticated(exposed) or exposed is None:
        raise DirectHttpError.Unauthenticated(openrouter_unavailable_unauthenticated())
    api_base = trim(endpoint) if endpoint is not None else ""
    result = chat_with_fallback(api_base or OPENROUTER_DEFAULT_BASE, exposed,
                                split_fallback_models(model), prompt,
                                float(OPENROUTER_REQUEST_TIMEOUT_SECS), token)
    emit_http_result(bus, source, result, True, "openrouter", "openrouter")
    return result.text
