"""One orchestrate turn through the Grok Bot consumer API (``src-tauri/src/client/grok_bot_turn.rs``).

The key is ``GROK_BOT_API_KEY``, else ``XAI_API_KEY`` (vault, else environment), sent only in
``Authorization``. A non-blank ``endpoint`` replaces the default base; a blank model is the
default model. Each text fragment is a ``stream`` event as it arrives.
"""

from __future__ import annotations

from src.agents.llm._bus import agent_event
from src.agents.llm.events import emit_http_result
from src.agents.llm.http.complete import chat_stream
from src.agents.llm.http.error import DirectHttpError
from src.agents.llm.http.grok_bot import (
    GROK_BOT_DEFAULT_BASE,
    GROK_BOT_DEFAULT_MODEL,
    GROK_BOT_REQUEST_TIMEOUT_SECS,
    grok_bot_is_authenticated,
    grok_bot_unavailable_unauthenticated,
    resolve_grok_bot_key,
)
from src.agents.store.text import trim


def grok_bot_completion(endpoint: str | None, model: str, prompt: str, bus: object, source: str,
                        token: object) -> str:
    api_key = resolve_grok_bot_key()
    exposed = api_key.expose() if api_key is not None else None
    if not grok_bot_is_authenticated(exposed) or exposed is None:
        raise DirectHttpError.Unauthenticated(grok_bot_unavailable_unauthenticated())
    api_base = trim(endpoint) if endpoint is not None else ""
    model = trim(model) or GROK_BOT_DEFAULT_MODEL
    result = chat_stream(api_base or GROK_BOT_DEFAULT_BASE, exposed, model, prompt,
                         float(GROK_BOT_REQUEST_TIMEOUT_SECS), token,
                         lambda delta: agent_event(bus, source, "stream", delta))
    emit_http_result(bus, source, result, False, "grok-bot", None)
    return result.text
