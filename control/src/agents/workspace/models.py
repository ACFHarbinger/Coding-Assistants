"""The model list behind ``get_available_models`` (``LLMClient::list_models`` in
``src-tauri/src/client/llm.rs``, with ``client/providers.rs`` and ``client/http/mod.rs``).

Sources, in Rust's order: ``opencode models`` lines, ``ollama list`` names, the Vibe fallback
models when ``vibe --help`` shows the programmatic flags, then fixed rows for each provider
whose API key is set (Muse, OpenAI, OpenRouter, Grok Bot). A source that is missing or fails
adds nothing. Lines are grouped by the text before the first ``/`` (lowercased); a line
without one goes under ``opencode``.

Both outside reads are parameters: ``run(argv) -> (exit code, stdout, stderr)`` (raises
``OSError`` when the program cannot start) and ``secret(name) -> value | None``. The default
``secret`` reads the environment only, as ``providers.deps`` does, until lane P10 supplies the
keyring half of ``hub::secret::resolve``.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable, Sequence

from src.agents.providers.deps import env_secret
from src.agents.store.text import rust_lines, split_whitespace, trim

VIBE_FALLBACK_MODELS = ("mistral-medium-3.5", "devstral-small", "local")
VIBE_HELP_FLAGS = ("-p", "--workdir", "--output", "--trust")
MUSE_FALLBACK_MODELS = ("muse-spark-1.3",)
OPENAI_FALLBACK_MODELS = ("gpt-4o", "gpt-4o-mini")
OPENROUTER_FALLBACK_MODELS = ("openai/gpt-4o-mini", "openai/gpt-4o", "anthropic/claude-3.5-sonnet")
GROK_BOT_FALLBACK_MODELS = ("grok-4.6", "grok-4", "grok-3-mini")
# Rust waits for each CLI without a limit; a hung CLI must not hold a request thread forever.
RUN_TIMEOUT = 30.0

Run = Callable[[Sequence[str]], tuple[int | None, bytes, bytes]]
Secret = Callable[[str], str | None]


def run_cli(argv: Sequence[str]) -> tuple[int | None, bytes, bytes]:
    """``Command::output``: stdin closed, both streams captured. A timeout counts as a failure."""
    try:
        done = subprocess.run(list(argv), stdin=subprocess.DEVNULL, capture_output=True, timeout=RUN_TIMEOUT)
    except subprocess.TimeoutExpired:
        return None, b"", b""
    return done.returncode, done.stdout, done.stderr


def _output(run: Run, argv: Sequence[str]) -> tuple[bool, bytes, bytes] | None:
    try:
        code, out, err = run(argv)
    except (OSError, ValueError):
        return None
    return code == 0, out, err


def _utf8(raw: bytes) -> str | None:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def parse_opencode_models(output: str) -> list[str]:
    """Lines of ``opencode models``, trimmed, blanks dropped."""
    return [line for line in (trim(raw) for raw in rust_lines(output)) if line]


def vibe_programmatic_supported(help_text: str) -> bool:
    return all(flag in help_text for flag in VIBE_HELP_FLAGS)


def _authenticated(key: str | None) -> bool:
    return key is not None and bool(trim(key))


def list_models(run: Run = run_cli, secret: Secret | None = None) -> list[str]:
    """``LLMClient::list_models``: ``provider/model`` lines, in source order."""
    secret = secret or env_secret(os.environ)
    models: list[str] = []
    found = _output(run, ["opencode", "models"])
    if found and found[0] and (text := _utf8(found[1])) is not None:
        models.extend(parse_opencode_models(text))
    found = _output(run, ["ollama", "list"])
    if found and found[0] and (text := _utf8(found[1])) is not None:
        for line in rust_lines(text)[1:]:
            words = split_whitespace(line)
            if words:
                models.append(f"ollama/{words[0]}")
    found = _output(run, ["vibe", "--help"])
    if found and found[0]:
        out = found[1].decode("utf-8", errors="replace")
        err = found[2].decode("utf-8", errors="replace")
        if vibe_programmatic_supported(out) or vibe_programmatic_supported(err):
            models.extend(f"mistral/{model}" for model in VIBE_FALLBACK_MODELS)
    if _authenticated(secret("MODEL_API_KEY")):
        models.extend(f"muse/{model}" for model in MUSE_FALLBACK_MODELS)
    if _authenticated(secret("OPENAI_API_KEY")):
        models.extend(f"openai/{model}" for model in OPENAI_FALLBACK_MODELS)
    if _authenticated(secret("OPENROUTER_API_KEY")):
        models.extend(f"openrouter/{model}" for model in OPENROUTER_FALLBACK_MODELS)
    grok_key = secret("GROK_BOT_API_KEY") or secret("XAI_API_KEY")
    if _authenticated(grok_key):
        models.extend(f"grok-bot/{model}" for model in GROK_BOT_FALLBACK_MODELS)
    return models


def group_models(lines: list[str]) -> dict[str, list[str]]:
    """``get_available_models``: provider (lowercased) -> models, in line order."""
    out: dict[str, list[str]] = {}
    for line in lines:
        provider, slash, model = line.partition("/")
        if slash:
            out.setdefault(provider.lower(), []).append(model)
        else:
            out.setdefault("opencode", []).append(line)
    return out


def available_models(run: Run = run_cli, secret: Secret | None = None) -> dict[str, list[str]]:
    return group_models(list_models(run, secret))
