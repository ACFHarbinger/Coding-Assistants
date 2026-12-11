"""The one place the orchestrator reaches the LLM clients (lane P11 part 1, ``src.agents.llm``).

Part 1 mirrors ``src-tauri/src/client/**.rs`` file by file, blocking instead of async. This
module imports it lazily, so the orchestrator loads and its tests pass before part 1 merges.
Until then each call raises ``JobError(..., 501)``.

What this module assumes of part 1 (each assumption lives only here):

* ``src.agents.llm.llm.LLMClient().chat_completion(...)`` takes the Rust arguments by name:
  ``config``, ``prompt``, ``work_dir``, ``bus``, ``source``, ``mcp_config_path`` and ``token``
  (a ``threading.Event`` set on cancel). ``bus`` is ``None``: part 1 then publishes
  ``agent-event`` on the control event stream, where Rust's ``&InProcessBus`` sent it. A
  parameter this module does not know, without a default, is a 501. It returns the reply text
  and raises on a provider error.
* ``config`` is the ``ModelConfig`` serde dict, or ``ModelConfig.from_json(dict)`` when
  part 1 defines that.
* ``src.agents.llm.http.is_direct_http_provider(provider, endpoint)`` is ``client/http/mod.rs``.

Tests install a fake client with ``set_client``.
"""

from __future__ import annotations

import importlib
import importlib.util
import inspect
import threading
from typing import Protocol

from src.shared.errors import JobError


class Client(Protocol):
    def chat_completion(self, config: dict, prompt: str, work_dir: str | None, source: str,
                        mcp_config_path: str | None, token: threading.Event | None) -> str: ...

    def is_direct_http_provider(self, provider: str, endpoint: str | None) -> bool: ...


def not_ported(name: str) -> JobError:
    return JobError(f"not ported yet: {name}", 501)


def _module(name: str, what: str):
    if importlib.util.find_spec("src.agents.llm") is None:
        raise not_ported(what)
    try:
        return importlib.import_module(name)
    except ImportError as err:
        raise not_ported(what) from err


def _bind(call, known: dict) -> dict:
    """The keyword arguments of ``call`` taken from ``known``; a required one this module does
    not know is a 501."""
    kwargs = {}
    for name, param in inspect.signature(call).parameters.items():
        if param.kind in (param.VAR_POSITIONAL, param.VAR_KEYWORD):
            continue
        if name in known:
            kwargs[name] = known[name]
        elif param.default is param.empty:
            raise JobError(f"not ported yet: chat_completion argument {name}", 501)
    return kwargs


_KNOWN_ARGS = ("config", "prompt", "work_dir", "bus", "source", "mcp_config_path", "token")


class PortedClient:
    """Calls ``src.agents.llm`` (part 1)."""

    def chat_completion(self, config: dict, prompt: str, work_dir: str | None, source: str,
                        mcp_config_path: str | None, token: threading.Event | None) -> str:
        llm = _module("src.agents.llm.llm", "chat_completion")
        client_type = getattr(llm, "LLMClient", None)
        if client_type is None:
            raise not_ported("LLMClient")
        model_type = getattr(llm, "ModelConfig", None)
        from_json = getattr(model_type, "from_json", None)
        model = from_json(config) if callable(from_json) else config
        call = client_type().chat_completion
        known = {"config": model, "prompt": prompt, "work_dir": work_dir, "bus": None,
                 "source": source, "mcp_config_path": mcp_config_path, "token": token}
        reply = call(**_bind(call, known))
        if not isinstance(reply, str):
            raise JobError("chat_completion returned no text", 502)
        return reply

    def is_direct_http_provider(self, provider: str, endpoint: str | None) -> bool:
        http = _module("src.agents.llm.http", "is_direct_http_provider")
        check = getattr(http, "is_direct_http_provider", None)
        if check is None:
            raise not_ported("is_direct_http_provider")
        return bool(check(provider, endpoint))


def check_wired() -> None:
    """Raise the 501 a call would raise when part 1 is missing or its signature does not fit,
    without calling it (the wiring audit uses this)."""
    llm = _module("src.agents.llm.llm", "chat_completion")
    client_type = getattr(llm, "LLMClient", None)
    if client_type is None:
        raise not_ported("LLMClient")
    _bind(client_type.chat_completion, dict.fromkeys(("self", *_KNOWN_ARGS)))
    http = _module("src.agents.llm.http", "is_direct_http_provider")
    if getattr(http, "is_direct_http_provider", None) is None:
        raise not_ported("is_direct_http_provider")


_override: Client | None = None
_lock = threading.Lock()


def set_client(client: Client | None) -> None:
    """Install a client (tests); None restores the part 1 client."""
    global _override
    with _lock:
        _override = client


def client() -> Client:
    with _lock:
        return _override if _override is not None else PortedClient()


def summarizer(model_config: object, prompt: str, workspace: str | None) -> str:
    """``hub_consolidate_memories``' LLM call, for ``memory.consolidation.consolidate``."""
    return client().chat_completion(model_config, prompt, workspace, "Memory consolidation",  # type: ignore[arg-type]
                                    None, None)


def error_text(err: BaseException) -> str:
    """The ``String`` a Rust ``Err`` would carry."""
    return str(err) or type(err).__name__
