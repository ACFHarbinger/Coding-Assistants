"""Hub event helpers for direct HTTP completions (``src-tauri/src/client/events.rs``).

``emit_http_result`` publishes the turn on ``agent-event`` (``stream`` with the full text when
asked, ``usage`` with the token JSON, then ``response``) and records one ``provider.usage``
audit row when the turn measured something. The row goes to the default hub
(``open_hub()``); a store failure is dropped, as Rust drops it.
"""

from __future__ import annotations

import sqlite3

from src.agents.llm._bus import agent_event
from src.agents.llm.http.complete import ChatResult
from src.agents.providers import usage_store
from src.agents.providers.spend.turns import record_usage_dropping_errors
from src.agents.store import StoreError, open_hub
from src.agents.store.jsontext import to_compact


def emit_http_result(bus: object, source: str, result: ChatResult, emit_full_stream: bool,
                     provider: str, via_gateway: str | None) -> None:
    if emit_full_stream and result.text:
        agent_event(bus, source, "stream", result.text)
    usage = result.usage_json()
    if usage is not None:
        agent_event(bus, source, "usage", to_compact(usage))  # Value::to_string: keys sorted
    agent_event(bus, source, "response", result.text)
    _persist_provider_usage(source, provider, via_gateway, result)


def _persist_provider_usage(source: str, provider: str, via_gateway: str | None,
                            result: ChatResult) -> None:
    if via_gateway is not None:
        upstream, via = usage_store.ProviderUsage.gateway_route(via_gateway, result.model or "")
    else:
        upstream, via = provider, None
    usage = usage_store.ProviderUsage(
        provider=upstream, actor_agent=source,
        prompt_tokens=result.usage.prompt_tokens if result.usage else None,
        completion_tokens=result.usage.completion_tokens if result.usage else None,
        cache_tokens=None, cost=result.cost, via_gateway=via, model=result.model,
        stamp=usage_store.SliceStamp.registered(None, None, source))
    if not usage.has_measurement():
        return
    try:
        with open_hub() as hub:
            record_usage_dropping_errors(hub, usage, None)
    except (StoreError, OSError, sqlite3.Error, ValueError):
        return
