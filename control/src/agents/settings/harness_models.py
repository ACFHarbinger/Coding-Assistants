"""Model and effort choices per harness (``src-tauri/src/commands/settings/harness_models.rs``).

A catalog is the models a harness CLI lists (``opencode models``, ``agy models``,
``grok models``; 2.5 s each), then the built-in fallbacks it did not list, plus the effort
options. Catalogs are cached per raw harness string for the life of the process;
``refresh`` probes again. An unknown harness gets empty lists, not an error.

One difference from Rust: on timeout Python kills the probe's process group, where tokio's
``timeout`` drops the future and leaves the child running.
"""

from __future__ import annotations

import os
import signal
import subprocess
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from src.agents.settings.text import trim

PROBE_TIMEOUT_SECS = 2.5

FALLBACK_MODELS: dict[str, tuple[str, ...]] = {
    "opencode": (
        "opencode-go/glm-5.3",
        "opencode-go/glm-4-plus",
        "anthropic/claude-3-7-sonnet",
        "openai/gpt-4o",
    ),
    "deepseek": (
        "deepseek/deepseek-v4-flash",
        "deepseek/deepseek-chat",
        "deepseek/deepseek-reasoner",
    ),
    "claude": (
        "claude-3-7-sonnet-20250219",
        "claude-3-5-sonnet-20241022",
        "claude-3-5-haiku-20241022",
        "claude-3-opus-20240229",
    ),
    "chat": ("gpt-4o", "gpt-4o-mini", "o1", "o3-mini", "gpt-4-turbo"),
    "gemini": (
        "gemini-3.7-flash-medium",
        "gemini-3.7-flash-high",
        "gemini-2.5-flash",
        "gemini-2.5-pro",
        "gemini-1.5-pro",
        "gemini-1.5-flash",
    ),
    "grok": ("grok-4.6", "grok-4", "grok-3", "grok-3-mini", "grok-2"),
    "vibe": (
        "mistral-medium-3.5",
        "devstral-small",
        "mistral-large-latest",
        "codestral-latest",
        "local",
    ),
}
FALLBACK_MODELS["codex"] = FALLBACK_MODELS["chat"]

_THREE = ("low", "medium", "high")
EFFORT_OPTIONS: dict[str, tuple[str, ...]] = {
    "claude": ("low", "medium", "high", "max"),
    **{name: _THREE for name in ("chat", "codex", "gemini", "grok", "opencode", "deepseek")},
}

# The harnesses ``settings_get_all_harness_options`` probes, in its BTreeMap (sorted) order.
ALL_HARNESSES = ("chat", "claude", "deepseek", "gemini", "grok", "opencode", "vibe")

# argv for each probe; deepseek reads opencode's list and keeps its own models.
_PROBES: dict[str, tuple[str, ...]] = {
    "opencode": ("opencode", "models"),
    "deepseek": ("opencode", "models"),
    "gemini": ("agy", "models"),
    "grok": ("grok", "models"),
}

Runner = Callable[[tuple[str, ...], float], "bytes | None"]

_cache: dict[str, dict] = {}
_cache_lock = threading.Lock()


def fallback_models(harness: str) -> list[str]:
    return list(FALLBACK_MODELS.get(harness, ()))


def effort_options(harness: str) -> list[str]:
    return list(EFFORT_OPTIONS.get(harness, ()))


def run_probe(argv: tuple[str, ...], timeout: float) -> bytes | None:
    """stdout of ``argv`` when it exits 0 within ``timeout``; ``None`` otherwise.

    The probe runs in its own process group, killed whole on timeout, so a child it forked
    cannot hold the pipe open past the window."""
    try:
        proc = subprocess.Popen(
            list(argv),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        return None
    try:
        stdout, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        proc.communicate()
        return None
    return stdout if proc.returncode == 0 else None


def model_lines(output: str) -> list[str]:
    """Rust ``lines().map(str::trim).filter(non-empty)``: one ``\\r`` before ``\\n`` goes too."""
    lines = output.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    out = []
    for line in lines:
        if line.endswith("\r"):
            line = line[:-1]
        line = trim(line)
        if line:
            out.append(line)
    return out


def query_cli_models(harness: str, runner: Runner | None = None) -> list[str] | None:
    """``query_cli_models``: the CLI's list, or ``None`` if it is absent, fails or lists nothing."""
    argv = _PROBES.get(harness)
    if argv is None:
        return None
    stdout = (runner or run_probe)(argv, PROBE_TIMEOUT_SECS)
    if stdout is None:
        return None
    models = model_lines(stdout.decode("utf-8", "replace"))
    if harness == "deepseek":
        models = [m for m in models if m.startswith("deepseek/")]
    return models or None


def catalog(harness: str, refresh: bool = False, runner: Runner | None = None) -> dict:
    """``get_catalog_for_harness``: ``{harness, models, effort_options}``."""
    if not refresh:
        with _cache_lock:
            cached = _cache.get(harness)
        if cached is not None:
            return _copy(cached)
    models = query_cli_models(harness, runner) or []
    for fallback in fallback_models(harness):
        if fallback not in models:
            models.append(fallback)
    found = {"harness": harness, "models": models, "effort_options": effort_options(harness)}
    with _cache_lock:
        _cache[harness] = found
    return _copy(found)


def all_catalogs(refresh: bool = False, runner: Runner | None = None) -> dict[str, dict]:
    """``settings_get_all_harness_options``: the probes run together, so a missing CLI costs
    one timeout window, not one per harness."""
    with ThreadPoolExecutor(max_workers=len(ALL_HARNESSES)) as pool:
        found = list(pool.map(lambda h: catalog(h, refresh, runner), ALL_HARNESSES))
    return dict(zip(ALL_HARNESSES, found))


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _copy(found: dict) -> dict:
    return {"harness": found["harness"], "models": list(found["models"]), "effort_options": list(found["effort_options"])}
