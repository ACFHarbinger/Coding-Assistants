"""Fakes for the orchestrator tests: a scripted LLM client and an event reader. No test here."""

from __future__ import annotations

import threading
from collections.abc import Callable

from src.agents import events

DIRECT_HTTP = frozenset({"openai", "openrouter", "grok_bot", "lm_studio"})


class ScriptedClient:
    """Replies in order. A reply may be a string, an exception to raise, or a callable that gets
    the call record and returns either."""

    def __init__(self, replies: list | None = None, direct: frozenset[str] = DIRECT_HTTP) -> None:
        self.replies = list(replies or [])
        self.direct = direct
        self.calls: list[dict] = []
        self.lock = threading.Lock()

    def chat_completion(self, config: dict, prompt: str, work_dir: str | None, source: str,
                        mcp_config_path: str | None, token: threading.Event | None) -> str:
        call = {"config": config, "prompt": prompt, "work_dir": work_dir, "source": source,
                "mcp": mcp_config_path, "token": token}
        with self.lock:
            self.calls.append(call)
            if not self.replies:
                raise AssertionError(f"no scripted reply for call {len(self.calls)} from {source}")
            reply = self.replies.pop(0)
        if callable(reply) and not isinstance(reply, BaseException):
            reply = reply(call)
        if isinstance(reply, BaseException):
            raise reply
        return reply

    def is_direct_http_provider(self, provider: str, endpoint: str | None) -> bool:
        return bool(endpoint and endpoint.strip()) or provider in self.direct

    def sources(self) -> list[str]:
        return [call["source"] for call in self.calls]


def model(provider: str = "openai", **extra) -> dict:
    return {"provider": provider, "model": "gpt-4o-mini", "endpoint": None, "endpoint_state": "connected",
            "prompt_file": None, "rule_file": None, "workflow_file": None, "skill_file": None, **extra}


def config_json(work_dir: str, *roles: str, provider: str = "openai", **extra) -> dict:
    return {"roles": [{"name": role, "config": model(provider)} for role in roles], "work_dir": work_dir,
            "mcp_config": "", **extra}


def published(topic: str | None = None) -> list[dict]:
    """Every event still in the log (optionally of one topic): ``(topic, payload)`` dicts."""
    out = events.log().since(0)
    return [{"topic": e["topic"], **e["payload"]} if isinstance(e["payload"], dict) else e
            for e in out if topic is None or e["topic"] == topic]


def wait_for(predicate: Callable[[], bool], timeout: float = 5.0) -> bool:
    done = threading.Event()
    deadline = timeout
    step = 0.01
    while deadline > 0:
        if predicate():
            return True
        done.wait(step)
        deadline -= step
    return predicate()
