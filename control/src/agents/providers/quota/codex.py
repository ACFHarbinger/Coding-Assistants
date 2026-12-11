"""OpenAI Codex rate limits (``commands/quota/codex.rs``).

``codex app-server --listen stdio://`` answers JSON-RPC: ``initialize``, ``initialized``, then
``account/rateLimits/read`` (id 2), whose ``result.rateLimits`` holds the primary and
secondary windows. The reply is awaited for 10 s; the process is always killed.
"""

from __future__ import annotations

import json

from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.agents.providers.model import quota, unavailable_quota, window

ARGV = ["codex", "app-server", "--listen", "stdio://"]
TIMEOUT = 10.0
REQUESTS = [
    json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"clientInfo": {"name": "coding-assistants", "version": "0.1.0"}}},
               separators=(",", ":")),
    json.dumps({"jsonrpc": "2.0", "method": "initialized", "params": {}}, separators=(",", ":")),
    json.dumps({"jsonrpc": "2.0", "id": 2, "method": "account/rateLimits/read"}, separators=(",", ":")),
]


def _unavailable(detail: str, now: int) -> dict:
    return unavailable_quota("chat", "openai", "OpenAI Codex", detail, now)


def _is_reply(value: object) -> bool:
    found = v.get(value, "id")
    return v.is_int(found) and found == 2


def _reply(line: str) -> object:
    try:
        value = v.loads(line)
    except ValueError:
        return None
    return value if _is_reply(value) else None


def codex_quota_from_response(response: object, now: int) -> dict:
    """The quota for one ``id: 2`` reply."""
    if isinstance(response, dict) and "error" in response:
        return _unavailable(f"Codex quota query failed: {v.to_text(response['error'])}", now)
    snapshot = v.get(v.get(response, "result"), "rateLimits")
    if snapshot is None:
        return _unavailable("Codex returned no account rate limits", now)
    windows = []
    for key, label in (("primary", "Primary"), ("secondary", "Secondary")):
        entry = v.get(snapshot, key)
        if entry is None:
            continue
        used = v.as_i64(v.get(entry, "usedPercent"))
        if used is None:
            continue
        windows.append(window(label, "Chat Model Family", v.clamp_int(used, 0, 100),
                              v.clamp_int(100 - used, 0, 100), v.as_i64(v.get(entry, "resetsAt")),
                              v.as_i64(v.get(entry, "windowDurationMins"))))
    empty = not windows
    return quota("chat", "openai", "OpenAI Codex", "unavailable" if empty else "ok",
                 "Codex returned no populated rate-limit windows" if empty else None, windows, now)


def codex_quota(deps: Deps) -> dict:
    try:
        ran = deps.run(ARGV, stdin_lines=REQUESTS, timeout=TIMEOUT, max_lines=200,
                       stop=lambda line: _reply(line) is not None)
    except BrokenPipeError:
        return _unavailable("codex app-server request failed", deps.now())
    except OSError as err:
        return _unavailable(f"codex unavailable: {v.io_error_text(err)}", deps.now())
    if ran.timed_out:
        return _unavailable("codex app-server did not answer the rate-limit query within 10s", deps.now())
    response = next((reply for reply in map(_reply, ran.lines) if reply is not None), None)
    if response is None:
        return _unavailable("codex app-server returned no quota snapshot", deps.now())
    return codex_quota_from_response(response, deps.now())
