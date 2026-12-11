"""OpenRouter model-routing gateway (``src-tauri/src/client/http/gateway.rs``).

One ``OPENROUTER_API_KEY`` and base URL reach many upstream models as plain strings. A
fallback chain tries the next model on a retryable error (transport, timeout, API, invalid
response); unauthenticated and cancelled stop it. Cost is read from ``usage.cost``. Each turn
is one non-streaming request over plain reqwest in Rust, so there are no retries inside a
model. The key travels only in ``Authorization``.
"""

from __future__ import annotations

from src.agents import serde_json
from src.agents.llm import _shape
from src.agents.llm._wire import Exchange, WireError, is_cancelled, response_text
from src.agents.llm.http.complete import ChatResult, TokenUsage, json_bytes, normalize_api_base
from src.agents.llm.http.error import DirectHttpError
from src.agents.providers.values import as_f64, as_u64
from src.agents.store.text import trim
from src.agents.workspace.models import OPENROUTER_FALLBACK_MODELS  # noqa: F401  (one copy, re-exported)

OPENROUTER_DEFAULT_BASE = "https://openrouter.ai/api/v1"
OPENROUTER_DEFAULT_MODEL = "openai/gpt-4o-mini"
OPENROUTER_REQUEST_TIMEOUT_SECS = 120

APP_REFERER = "https://github.com/ACFHarbinger/Coding-Assistants"
APP_TITLE = "Coding Assistants"


def is_openrouter_provider(provider: str) -> bool:
    return trim(provider) == "openrouter"


def openrouter_is_authenticated(api_key: str | None) -> bool:
    return api_key is not None and bool(trim(api_key))


def openrouter_unavailable_unauthenticated() -> str:
    return ("OpenRouter unavailable: not authenticated. Add OPENROUTER_API_KEY in Settings → "
            "Credentials or export it in the environment.")


def split_fallback_models(model: str) -> list[str]:
    """Comma-separated model ids, first wins; empty parts dropped; the default when none."""
    models = [part for part in (trim(raw) for raw in model.split(",")) if part]
    return models or [OPENROUTER_DEFAULT_MODEL]


def usage_from_openrouter_json(usage: object) -> tuple[TokenUsage, float | None] | None:
    """Tokens (``as u32``, so wider values wrap) and ``cost`` from OpenRouter's ``usage``."""
    prompt = as_u64(usage.get("prompt_tokens")) if isinstance(usage, dict) else None
    completion = as_u64(usage.get("completion_tokens")) if isinstance(usage, dict) else None
    if prompt is None or completion is None:
        return None
    assert isinstance(usage, dict)
    prompt &= 0xFFFFFFFF
    completion &= 0xFFFFFFFF
    total = as_u64(usage.get("total_tokens"))
    total = total & 0xFFFFFFFF if total is not None else min(prompt + completion, 0xFFFFFFFF)
    return TokenUsage(prompt, completion, total), as_f64(usage.get("cost"))


def _assistant_text(body: object) -> str:
    text = _shape.pointer(body, "choices", "0", "message", "content")
    if not isinstance(text, str) or not text:
        raise DirectHttpError.InvalidResponse("response had no choices[0].message.content text")
    return text


def _map_wire(error: WireError) -> DirectHttpError:
    if error.cancelled:
        return DirectHttpError.Cancelled()
    if error.timeout:
        return DirectHttpError.Timeout()
    return DirectHttpError.Transport(error.display())


def openrouter_chat_url(api_base: str) -> str:
    return f"{normalize_api_base(api_base)}/chat/completions"


def openrouter_chat_to(url: str, api_key: str, model: str, prompt: str, timeout: float,
                       token: object = None) -> ChatResult:
    """One non-streaming OpenRouter turn. ``token`` (not in Rust) aborts it in flight."""
    body = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False}
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}",
               "HTTP-Referer": APP_REFERER, "X-Title": APP_TITLE}
    try:
        with Exchange(url, "POST", headers, json_bytes(body), timeout, token) as exchange:
            status = exchange.status
            content_type = exchange.header("Content-Type")
            raw = exchange.read()
    except WireError as error:
        raise _map_wire(error) from None
    text = response_text(raw, content_type)
    if not 200 <= status <= 299:
        message = None
        try:
            message = _shape.pointer(serde_json.loads(text), "error", "message")
        except ValueError:
            pass
        raise DirectHttpError.Api(message if isinstance(message, str) else text)
    try:
        payload = serde_json.loads(text)  # Rust parses reqwest's lossy text()
    except ValueError as exc:
        raise DirectHttpError.InvalidResponse(str(exc)) from None
    found = usage_from_openrouter_json(payload.get("usage")) if isinstance(payload, dict) else None
    usage, cost = found if found is not None else (None, None)
    return ChatResult(_assistant_text(payload), usage, cost, model)


def chat_with_fallback(api_base: str, api_key: str, models: list[str], prompt: str, timeout: float,
                       token: object) -> ChatResult:
    """Try each model in order until one succeeds; unauthenticated and cancelled stop the chain."""
    if isinstance(models, str):  # Rust's &[String] cannot be a single string
        raise TypeError("models must be a list of model names, not a str")
    if is_cancelled(token):
        raise DirectHttpError.Cancelled()
    url = openrouter_chat_url(api_base)
    last_error: DirectHttpError | None = None
    for model in models:
        if is_cancelled(token):
            raise DirectHttpError.Cancelled()
        try:
            return openrouter_chat_to(url, api_key, model, prompt, timeout, token)
        except DirectHttpError as error:
            if not error.is_retryable():
                raise
            last_error = error
    raise last_error or DirectHttpError.InvalidResponse("OpenRouter fallback chain was empty")
