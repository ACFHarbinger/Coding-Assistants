"""The model client the orchestrator calls (``src-tauri/src/client/llm.rs``).

``LLMClient.chat_completion`` routes one prompt by ``ModelConfig.provider``, in Rust's order:

1. wait for the provider's rate-limit bucket (1 call a second, bursts of 3; ``muse`` and
   ``meta`` share one bucket);
2. an attached endpoint that is disconnected or invalid refuses every provider;
3. ``openrouter`` and ``grok-bot`` go to their gateways (the endpoint is their base override);
4. a connected attached endpoint gets a direct OpenAI-compatible call;
5. ``ollama`` runs ``ollama run <model> <prompt>``; ``lm_studio`` calls LM Studio's default
   address; ``mistral``/``vibe`` run the Vibe CLI; ``muse``/``meta`` call the Meta Model API;
   ``openai`` calls the hosted API with ``OPENAI_API_KEY``;
6. anything else runs ``opencode run``.

Errors raise ``JobError`` (``DirectHttpError`` for the HTTP paths) whose text is Rust's
``Err(String)``. ``bus`` is where events go (``_bus``: ``None`` is the control event stream);
``token`` is the cancel flag (a ``threading.Event``). Children get ``stdin`` from ``/dev/null``
(Rust let them inherit the app's).

**Seam: attached endpoints.** ``attached_endpoint`` and ``EndpointLinkState`` belong to
``client/endpoint_link.rs``, which another lane ports. Until it is wired with
``set_attached_endpoint``, a role with a non-blank endpoint is refused with 501
``not ported yet: attached_endpoint``; roles without one are unaffected.
"""

from __future__ import annotations

import os
import subprocess
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from src.agents import secret
from src.agents.llm import providers as p
from src.agents.llm._bus import agent_event
from src.agents.llm._wire import is_cancelled
from src.agents.llm.events import emit_http_result
from src.agents.llm.grok_bot_turn import grok_bot_completion
from src.agents.llm.http import (
    LM_STUDIO_DEFAULT_BASE,
    OPENAI_DEFAULT_BASE,
    OPENAI_DEFAULT_MODEL,
    OPENAI_REQUEST_TIMEOUT_SECS,
    chat_stream,
    is_grok_bot_provider,
    is_lm_studio_provider,
    is_openai_provider,
    is_openrouter_provider,
    openai_is_authenticated,
    openai_unavailable_unauthenticated,
)
from src.agents.llm.http.error import DirectHttpError
from src.agents.llm.muse_http import muse_chat_turn
from src.agents.llm.openrouter_turn import openrouter_completion
from src.agents.llm.stream import CANCELLED, exit_status_text, stream_cli_child
from src.agents.providers.values import io_error_text
from src.agents.secret.endpoint import http_api_key
from src.agents.serde_json import has_surrogate
from src.agents.store.text import trim
from src.agents.workspace import models as workspace_models
from src.shared.errors import JobError

ENDPOINT_STATES = ("connected", "disconnected")  # EndpointLinkState, serde snake_case
VIBE_HELP_TIMEOUT = 30.0  # Rust waits for `vibe --help` without a limit


# ---------------------------------------------------------------------------- rate limit


class ProviderLimiter:
    """``governor``'s keyed GCRA limiter: ``per_second`` cells a second, bursts of ``burst``."""

    def __init__(self, per_second: int = 1, burst: int = 3,
                 clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], object] = time.sleep) -> None:
        self._t = 1.0 / per_second
        self._tau = self._t * (burst - 1)
        self._clock = clock
        self._sleep = sleep
        self._tat: dict[str, float] = {}
        self._lock = threading.Lock()

    def check_key(self, key: str) -> float | None:
        """None when a call may go now (and counts it); else seconds until it may."""
        with self._lock:
            now = self._clock()
            tat = self._tat.get(key, now)
            earliest = tat - self._tau
            if now < earliest:
                return earliest - now
            self._tat[key] = max(tat, now) + self._t
            return None

    def wait(self, key: str) -> None:
        while (wait := self.check_key(key)) is not None:
            self._sleep(wait)


PROVIDER_LIMITER = ProviderLimiter()


def provider_limiter() -> ProviderLimiter:
    return PROVIDER_LIMITER


def wait_for_rate_limit(provider: str) -> None:
    """Block until ``provider`` is under its rate limit."""
    provider_limiter().wait(provider)


# ---------------------------------------------------------------------------- endpoint seam

AttachedEndpoint = Callable[[str | None, str], str | None]
"""``(endpoint, endpoint_state) -> url | None``: the address to call, None when the role has no
endpoint; raises ``JobError`` with the refusal text when the endpoint is blocked."""


def _attached_endpoint_not_ported(endpoint: str | None, endpoint_state: str) -> str | None:
    if endpoint is None or not trim(endpoint):
        return None
    raise JobError("not ported yet: attached_endpoint", 501)


_attached_endpoint: AttachedEndpoint = _attached_endpoint_not_ported


def set_attached_endpoint(fn: AttachedEndpoint | None) -> AttachedEndpoint:
    """Install ``endpoint_link``'s ``attached_endpoint`` (None restores the 501 default);
    returns the previous one."""
    global _attached_endpoint
    previous, _attached_endpoint = _attached_endpoint, fn or _attached_endpoint_not_ported
    return previous


# ---------------------------------------------------------------------------- config


def _serde_text(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise JobError(f"invalid type for `{field}`: expected a string", 400)
    if has_surrogate(value):
        raise JobError(f"invalid value for `{field}`: lone surrogate", 400)
    return value


@dataclass
class ModelConfig:
    """A role's model. ``endpoint`` is an OpenAI-compatible service that is already running: a
    connected one gets the chat completions and no child is spawned or stopped; a disconnected
    one keeps the draft and refuses the call. Saved roles without ``endpoint_state`` stay
    connected."""

    provider: str = "opencode"
    model: str = "big-pickle"
    endpoint: str | None = None
    endpoint_state: str = "connected"
    prompt_file: str | None = None
    rule_file: str | None = None
    workflow_file: str | None = None
    skill_file: str | None = None

    @classmethod
    def from_json(cls, value: object) -> ModelConfig:
        """``serde`` ``Deserialize``: ``provider`` and ``model`` are required, the rest optional;
        unknown keys are ignored. A bad value is ``JobError`` 400."""
        if not isinstance(value, dict):
            raise JobError("invalid type: expected struct ModelConfig", 400)
        for name in ("provider", "model"):
            if name not in value:
                raise JobError(f"missing field `{name}`", 400)
        fields: dict = {"provider": _serde_text(value["provider"], "provider"),
                        "model": _serde_text(value["model"], "model")}
        for name in ("endpoint", "prompt_file", "rule_file", "workflow_file", "skill_file"):
            item = value.get(name)
            fields[name] = None if item is None else _serde_text(item, name)
        state = value.get("endpoint_state", "connected")
        if state not in ENDPOINT_STATES:
            raise JobError(f"unknown variant for `endpoint_state`: expected `connected` or "
                           f"`disconnected`", 400)
        fields["endpoint_state"] = state
        return cls(**fields)

    def to_json(self) -> dict:
        return asdict(self)


def is_vibe_provider(provider: str) -> bool:
    return provider in ("mistral", "vibe")


# ---------------------------------------------------------------------------- client


def _exposed(value: secret.SecretString | None) -> str | None:
    return None if value is None else value.expose()


def _secret_text(name: str) -> str | None:
    return _exposed(secret.resolve(name))


class LLMClient:
    """Routes one prompt to the configured provider."""

    @classmethod
    def new(cls) -> LLMClient:
        return cls()

    def chat_completion(self, config: ModelConfig, prompt: str, work_dir: str | None, bus: object,
                        source: str, mcp_config_path: str | None, token: object) -> str:
        wait_for_rate_limit(p.canonical_rate_limit_key(config.provider))

        # A disconnected or invalid endpoint blocks every provider, including the gateways,
        # which would otherwise send a paid request before the generic check.
        attached = _attached_endpoint(config.endpoint, config.endpoint_state)

        if is_openrouter_provider(config.provider):
            return openrouter_completion(config.endpoint, config.model, prompt, bus, source, token)
        if is_grok_bot_provider(config.provider):
            return grok_bot_completion(config.endpoint, config.model, prompt, bus, source, token)
        if attached is not None:
            return direct_http_completion(attached, False, config, prompt, bus, source, token)
        if config.provider == "ollama":
            child = _spawn(["ollama", "run", config.model, prompt], work_dir, None,
                           lambda error: f"Failed to spawn ollama: {error}")
            return stream_cli_child(child, bus, source, token, "Ollama")
        if is_lm_studio_provider(config.provider):
            return direct_http_completion(LM_STUDIO_DEFAULT_BASE, False, config, prompt, bus, source,
                                          token)
        if is_vibe_provider(config.provider):
            return vibe_completion(config, prompt, work_dir, bus, source, token)
        if p.is_muse_provider(config.provider):
            return muse_completion(config, prompt, work_dir, bus, source, token)
        if is_openai_provider(config.provider):
            return direct_http_completion(OPENAI_DEFAULT_BASE, True, config, prompt, bus, source, token)
        if config.provider == "deepseek":
            return deepseek_completion(config, prompt, work_dir, bus, source, token)
        return opencode_completion(config, prompt, work_dir, bus, source, mcp_config_path, token)

    def list_models(self) -> list[str]:
        """``provider/model`` rows: ``opencode models``, ``ollama list``, the Vibe models when
        ``vibe --help`` shows the programmatic flags, then each provider whose key is set.
        The workspace lane's port (``workspace.models.list_models``) does the work."""
        return workspace_models.list_models(workspace_models.run_cli, _secret_text)


# ---------------------------------------------------------------------------- paths


def _spawn(argv: list[str], work_dir: str | None, env: dict[str, str] | None,
           spawn_error: Callable[[str], str]) -> subprocess.Popen:
    try:
        return subprocess.Popen(argv, cwd=work_dir, env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as exc:
        raise JobError(spawn_error(io_error_text(exc)), 503) from None


def direct_http_completion(api_base: str, require_key: bool, config: ModelConfig, prompt: str,
                           bus: object, source: str, token: object) -> str:
    """Direct OpenAI-compatible chat. Only hosted OpenAI (``require_key``) reads
    ``OPENAI_API_KEY``; an attached endpoint or LM Studio reads the key saved for its address
    and may run without one."""
    api_key = http_api_key(require_key, api_base)
    exposed = _exposed(api_key)
    if require_key and not openai_is_authenticated(exposed):
        raise DirectHttpError.Unauthenticated(openai_unavailable_unauthenticated())
    key = exposed if exposed is not None and trim(exposed) else ""
    model = trim(config.model) or OPENAI_DEFAULT_MODEL
    result = chat_stream(api_base, key, model, prompt, float(OPENAI_REQUEST_TIMEOUT_SECS), token,
                         lambda delta: agent_event(bus, source, "stream", delta))
    emit_http_result(bus, source, result, False, config.provider, None)
    return result.text


def muse_completion(config: ModelConfig, prompt: str, work_dir: str | None, bus: object,
                    source: str, token: object) -> str:
    """Muse Spark through the Meta Model API. ``MODEL_API_KEY`` is read at call time and sent
    only in ``Authorization``; a blank model is the cookbook default. ``work_dir`` is unused."""
    if is_cancelled(token):
        raise JobError(CANCELLED, 409)
    api_key = _secret_text("MODEL_API_KEY")
    if not p.muse_is_authenticated(api_key) or api_key is None:
        raise JobError(p.muse_unavailable_unauthenticated(), 503)
    model = trim(config.model) or p.MUSE_DEFAULT_MODEL
    return muse_chat_turn(api_key, model, prompt, bus, source, token)


def _env_var(name: str) -> str | None:
    value = os.environ.get(name)
    return None if value is None or has_surrogate(value) else value


def vibe_completion(config: ModelConfig, prompt: str, work_dir: str | None, bus: object,
                    source: str, token: object) -> str:
    try:
        done = subprocess.run(["vibe", "--help"], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=VIBE_HELP_TIMEOUT)
    except subprocess.TimeoutExpired:
        raise JobError(p.vibe_unavailable_not_installed(
            f"vibe --help did not exit within {VIBE_HELP_TIMEOUT:g} s"), 503) from None
    except OSError as exc:
        raise JobError(p.vibe_unavailable_not_installed(io_error_text(exc)), 503) from None
    if done.returncode != 0:
        raise JobError(p.vibe_unavailable_not_installed(
            f"vibe --help exited {exit_status_text(done.returncode)}"), 503)
    help_text = (done.stdout.decode("utf-8", errors="replace")
                 + done.stderr.decode("utf-8", errors="replace"))
    if not p.vibe_programmatic_supported(help_text):
        raise JobError(p.vibe_unavailable_unsupported(), 503)

    home = p.vibe_home_from_env(_env_var("VIBE_HOME"), _env_var("HOME"))
    # Presence only; the vibe CLI manages the key, but a vault-only key must reach the child.
    env_key = _secret_text("MISTRAL_API_KEY")
    if not p.vibe_is_authenticated(config.model, home, env_key):
        raise JobError(p.vibe_unavailable_unauthenticated(), 503)

    args = p.vibe_run_args(prompt, work_dir)
    env = dict(os.environ)
    if env_key is not None:
        env["MISTRAL_API_KEY"] = env_key
    if trim(config.model):
        env["VIBE_ACTIVE_MODEL"] = config.model
    child = _spawn(["vibe", *args], work_dir, env, p.vibe_unavailable_not_installed)
    return stream_cli_child(child, bus, source, token, "Mistral Vibe")


def deepseek_completion(config: ModelConfig, prompt: str, work_dir: str | None, bus: object,
                        source: str, token: object) -> str:
    """``dsh --profile headless <prompt>``. The API key is in the child environment only."""
    from src.agents.harness.deepseek_spawn import child_env, deepseek_headless_args, dsh_command
    from src.agents.llm import deepseek as dsh

    del config
    try:
        args = deepseek_headless_args(prompt, None)
    except ValueError as err:
        raise JobError(str(err), 400) from None
    program, prefix = dsh_command()
    extra = child_env()
    env = dict(os.environ, **extra) if extra else None
    child = _spawn([program, *prefix, *args], work_dir, env, dsh.deepseek_unavailable)
    return stream_cli_child(child, bus, source, token, "DeepSeek")


def opencode_completion(config: ModelConfig, prompt: str, work_dir: str | None, bus: object,
                        source: str, mcp_config_path: str | None, token: object) -> str:
    args = p.opencode_run_args(config.provider, config.model, prompt, work_dir)
    env = None
    if work_dir is not None and mcp_config_path is not None:
        mcp_path = Path(mcp_config_path)
        full = mcp_path if mcp_path.is_absolute() else Path(work_dir) / mcp_config_path
        env = dict(os.environ)
        env["MCP_CONFIG_FILE"] = str(full)

    def spawn_error(error: str) -> str:
        return f"Failed to spawn opencode: {error}"

    child = _spawn(["opencode", *args], work_dir, env, spawn_error)
    return stream_cli_child(child, bus, source, token, "Opencode")
