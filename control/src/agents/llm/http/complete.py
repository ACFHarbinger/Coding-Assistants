"""OpenAI-compatible chat completions (``src-tauri/src/client/http/complete.rs``).

Rust used the ``async-openai`` 0.42.3 client over reqwest; this is the same exchange by hand:

* ``POST {normalize_api_base(base)}/chat/completions`` with ``Authorization: Bearer <key>``,
  left out when the key is blank (an attached local endpoint with no credential).
* **Retries** as ``async-openai``'s retry layer: up to 3 more attempts on a connect failure,
  a 429 (not ``insufficient_quota``) or a 5xx, after ``Retry-After`` seconds when the reply
  gives a whole number, else 0.1 s doubling up to 8 s. A timeout is never retried, not even
  one while connecting (reqwest's total timeout is not ``is_connect``).
* **Errors** as ``async-openai`` reads them: a 5xx body is the message as text, any other
  failure status reads ``{"error": {"message": ...}}`` (a body that does not fit is
  ``invalid_response``), then ``map_openai_error``.
* **Streaming** reads the ``text/event-stream`` body as ``eventsource-stream`` does
  (``_wire.SseReader``): ``[DONE]`` ends it, ``keepalive`` events are skipped, every other
  event must be a ``chat.completion.chunk``.

Differences: the cancel token also stops a request in flight and a retry wait (Rust looked at it
only between chunks), and parse errors carry Python's wording, not serde_json's line/column.
The key is never logged and never part of an error.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from dataclasses import dataclass

from src.agents import serde_json
from src.agents.llm import _shape
from src.agents.llm._wire import (
    Exchange,
    SseReader,
    SseUtf8Error,
    WireError,
    is_cancelled,
    sleep_unless_cancelled,
)
from src.agents.llm.http.error import DirectHttpError, OpenAIError, map_openai_error
from src.agents.store.text import trim
from src.agents.workspace.models import OPENAI_FALLBACK_MODELS  # noqa: F401  (one copy, re-exported)

OPENAI_DEFAULT_BASE = "https://api.openai.com/v1"
OPENAI_DEFAULT_MODEL = "gpt-4o"
OPENAI_REQUEST_TIMEOUT_SECS = 120

MAX_RETRIES = 3
INSUFFICIENT_QUOTA = "insufficient_quota"
ROLES = ("system", "user", "assistant", "tool", "function")
FINISH_REASONS = ("stop", "length", "tool_calls", "content_filter", "function_call")
SERVICE_TIERS = ("auto", "default", "flex", "scale", "priority", "fast")
_U64 = re.compile(r"\+?[0-9]+")


@dataclass(frozen=True)
class TokenUsage:
    """Per-request token usage from a chat completion (stream or not)."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int

    @classmethod
    def from_openai(cls, usage: dict) -> TokenUsage:
        """From a ``CompletionUsage`` object (``prompt_tokens``, ``completion_tokens``,
        ``total_tokens``, all u32)."""
        return cls(_shape.u32(_shape.required(usage, "prompt_tokens")),
                   _shape.u32(_shape.required(usage, "completion_tokens")),
                   _shape.u32(_shape.required(usage, "total_tokens")))

    def to_json(self) -> dict:
        return {"prompt_tokens": self.prompt_tokens, "completion_tokens": self.completion_tokens,
                "total_tokens": self.total_tokens}

    def to_json_with_cost(self, cost: float | None) -> dict:
        """Include optional gateway cost without losing tokens (a non-finite cost is null)."""
        value = self.to_json()
        if cost is not None:
            value["cost"] = float(cost) if math.isfinite(cost) else None
        return value


@dataclass
class ChatResult:
    """Assistant text plus optional usage from one chat turn. ``cost`` is gateway credits when
    the upstream reports it."""

    text: str
    usage: TokenUsage | None = None
    cost: float | None = None
    model: str | None = None

    def usage_json(self) -> dict | None:
        return None if self.usage is None else self.usage.to_json_with_cost(self.cost)


def normalize_api_base(endpoint: str) -> str:
    """Trim, strip trailing slashes, and make the base end with ``/v1``."""
    base = trim(endpoint).rstrip("/")
    if not base:
        return OPENAI_DEFAULT_BASE
    return base if base.endswith("/v1") else f"{base}/v1"


# ---------------------------------------------------------------------------- request


def json_bytes(value: object) -> bytes:
    """Compact JSON, UTF-8 (``reqwest::RequestBuilder::json``)."""
    try:
        return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except UnicodeEncodeError:  # a lone surrogate, which a Rust String cannot hold
        return json.dumps(value, separators=(",", ":")).encode("ascii")


def _headers(api_key: str) -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if trim(api_key):
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _request_body(model: str, prompt: str, stream: bool) -> dict:
    body: dict = {"messages": [{"role": "user", "content": prompt}], "model": model}
    if stream:
        body["stream"] = True
        body["stream_options"] = {"include_usage": True}
    return body


def _reqwest(error: WireError) -> OpenAIError:
    return OpenAIError("reqwest", error.display(), timeout=error.timeout, connect=error.connect)


def _retry_after(exchange: Exchange) -> float | None:
    value = exchange.header("Retry-After")
    if value is None or _U64.fullmatch(value) is None:
        return None
    seconds = int(value)
    return float(seconds) if seconds < 2**64 else None


def _wrapped_error(raw: bytes) -> dict:
    """``serde_json::from_slice::<WrappedError>``: the ``error`` object, or ``json_deserialize``."""
    try:
        value = serde_json.loads_bytes(raw)
        wrapped = _shape.obj(value, "WrappedError")
        error = _shape.obj(_shape.required(wrapped, "error"), "ApiError")
        _shape.string(_shape.required(error, "message"))
        for key in ("type", "param", "code"):
            _shape.opt_string(error, key)
    except (ValueError, UnicodeDecodeError) as exc:
        raise OpenAIError("json_deserialize", str(exc)) from None
    return error


def _read(exchange: Exchange) -> bytes:
    try:
        return exchange.read()
    except WireError as error:
        if error.cancelled:
            raise DirectHttpError.Cancelled() from None
        raise _reqwest(error) from None


def _error_response(exchange: Exchange) -> OpenAIError:
    """``read_error_response``."""
    status = exchange.status
    raw = _read(exchange)
    if 500 <= status <= 599:
        return OpenAIError("api", raw.decode("utf-8", errors="replace"), status=status)
    try:
        error = _wrapped_error(raw)
    except OpenAIError as exc:
        return exc
    return OpenAIError("api", error["message"], status=status)


def _execute_response(url: str, api_key: str, body: dict, timeout: float, token: object) -> Exchange:
    """Send with ``OpenAIRetry`` and return a 2xx reply; raises ``OpenAIError`` or
    ``DirectHttpError.Cancelled``."""
    payload = json_bytes(body)
    headers = _headers(api_key)
    attempts = 0
    backoff = 0
    while True:
        pending_error: OpenAIError | None = None
        exchange: Exchange | None = None
        retry_after: float | None = None
        try:
            exchange = Exchange(url, "POST", headers, payload, timeout, token)
        except WireError as error:
            if error.cancelled:
                raise DirectHttpError.Cancelled() from None
            if error.kind != "request" or not error.connect or error.timeout:
                raise _reqwest(error) from None
            pending_error = _reqwest(error)
        if exchange is not None:
            status = exchange.status
            if status == 429:
                retry_after = _retry_after(exchange)
                try:
                    raw = _read(exchange)
                finally:  # a body that fails to read must not leak the socket or the watcher
                    exchange.close()
                exchange = None
                error_obj = _wrapped_error(raw)
                pending_error = OpenAIError("api", error_obj["message"], status=429)
                if error_obj.get("type") == INSUFFICIENT_QUOTA:
                    raise pending_error
            elif 500 <= status <= 599:
                retry_after = _retry_after(exchange)
            else:
                return _checked(exchange)
        if attempts >= MAX_RETRIES:
            if pending_error is not None:
                raise pending_error
            assert exchange is not None
            return _checked(exchange)
        if exchange is not None:
            exchange.close()
        if retry_after is None:
            retry_after = min(0.1 * 2**backoff, 8.0)
            backoff += 1
        attempts += 1
        if not sleep_unless_cancelled(retry_after, token):
            raise DirectHttpError.Cancelled()


def _checked(exchange: Exchange) -> Exchange:
    """``execute_response``: a failure status becomes its error."""
    if 200 <= exchange.status <= 299:
        return exchange
    try:
        raise _error_response(exchange)
    finally:
        exchange.close()


# ---------------------------------------------------------------------------- replies


def _check_usage(value: object) -> TokenUsage | None:
    if value is None:
        return None
    return TokenUsage.from_openai(_shape.obj(value, "CompletionUsage"))


def _check_head(value: object, name: str) -> dict:
    payload = _shape.obj(value, name)
    _shape.string(_shape.required(payload, "id"))
    _shape.seq(_shape.required(payload, "choices"))
    _shape.u32(_shape.required(payload, "created"))
    _shape.string(_shape.required(payload, "model"))
    _shape.opt_variant(payload, "service_tier", SERVICE_TIERS)
    _shape.opt_string(payload, "system_fingerprint")
    _shape.string(_shape.required(payload, "object"))
    return payload


def parse_chunk(data: str) -> tuple[list[str | None], TokenUsage | None]:
    """One ``CreateChatCompletionStreamResponse``: each choice's ``delta.content`` and the usage."""
    try:
        payload = _check_head(serde_json.loads(data), "CreateChatCompletionStreamResponse")
        contents: list[str | None] = []
        for choice in payload["choices"]:
            choice = _shape.obj(choice, "ChatChoiceStream")
            _shape.u32(_shape.required(choice, "index"))
            delta = _shape.obj(_shape.required(choice, "delta"), "ChatCompletionStreamResponseDelta")
            _shape.opt_variant(delta, "role", ROLES)
            _shape.opt_string(delta, "refusal")
            _shape.opt_variant(choice, "finish_reason", FINISH_REASONS)
            contents.append(_shape.opt_string(delta, "content"))
        usage = _check_usage(payload.get("usage"))
        _shape.opt_string(payload, "obfuscation")
    except ValueError as exc:
        raise OpenAIError("json_deserialize", str(exc)) from None
    return contents, usage


def parse_response(raw: bytes) -> tuple[str | None, TokenUsage | None]:
    """A ``CreateChatCompletionResponse``: ``choices[0].message.content`` and the usage."""
    try:
        payload = _check_head(serde_json.loads_bytes(raw), "CreateChatCompletionResponse")
        first: str | None = None
        for index, choice in enumerate(payload["choices"]):
            choice = _shape.obj(choice, "ChatChoice")
            _shape.u32(_shape.required(choice, "index"))
            message = _shape.obj(_shape.required(choice, "message"), "ChatCompletionResponseMessage")
            _shape.variant(_shape.required(message, "role"), ROLES)
            content = _shape.opt_string(message, "content")
            _shape.opt_variant(choice, "finish_reason", FINISH_REASONS)
            if index == 0:
                first = content
        usage = _check_usage(payload.get("usage"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise OpenAIError("json_deserialize", str(exc)) from None
    return first, usage


# ---------------------------------------------------------------------------- calls


def chat(api_base: str, api_key: str, model: str, prompt: str, timeout: float) -> ChatResult:
    """Non-streaming chat completion (Rust keeps it for tests; the live path streams)."""
    url = f"{normalize_api_base(api_base)}/chat/completions"
    try:
        exchange = _execute_response(url, api_key, _request_body(model, prompt, False), timeout, None)
        with exchange:
            raw = _read(exchange)
        text, usage = parse_response(raw)
    except OpenAIError as error:
        raise map_openai_error(error) from None
    if not text:
        raise DirectHttpError.InvalidResponse("response had no choices[0].message.content text")
    return ChatResult(text, usage, None, model)


def chat_stream(api_base: str, api_key: str, model: str, prompt: str, timeout: float,
                token: object, on_delta: Callable[[str], object]) -> ChatResult:
    """Streaming chat completion. ``on_delta`` gets each assistant text fragment; usage, when
    the server honours ``stream_options.include_usage``, is on the result."""
    if is_cancelled(token):
        raise DirectHttpError.Cancelled()
    url = f"{normalize_api_base(api_base)}/chat/completions"
    text: list[str] = []
    usage: TokenUsage | None = None
    try:
        exchange = _execute_response(url, api_key, _request_body(model, prompt, True), timeout, token)
        with exchange:
            reader = SseReader()
            for event in _events(exchange, reader, token):
                if event.data == "[DONE]":
                    break
                if event.event == "keepalive":
                    continue
                if is_cancelled(token):
                    raise DirectHttpError.Cancelled()
                contents, reported = parse_chunk(event.data)
                if reported is not None:
                    usage = reported
                for delta in contents:
                    if delta:
                        on_delta(delta)
                        text.append(delta)
    except OpenAIError as error:
        raise map_openai_error(error) from None
    if not text:
        raise DirectHttpError.InvalidResponse("stream produced no assistant text")
    return ChatResult("".join(text), usage, None, model)


def _events(exchange: Exchange, reader: SseReader, token: object):  # noqa: ANN202
    """Events as they complete; a read failure is ``StreamError::EventStream``."""
    try:
        for chunk in exchange.chunks():
            yield from reader.feed(chunk)
        reader.finish()
    except WireError as error:
        if error.cancelled or is_cancelled(token):
            raise DirectHttpError.Cancelled() from None
        raise OpenAIError("stream", f"EventStream error: Transport error: {error.display()}") from None
    except SseUtf8Error as error:
        raise OpenAIError("stream", f"EventStream error: UTF8 error: {error}") from None
