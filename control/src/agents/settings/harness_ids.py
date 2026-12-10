"""Harness ids and Kimi task modes, as far as settings needs them.

Ported from ``crates/hub/src/harness/mod.rs`` (``HarnessId``), ``harness/spawn.rs``,
``harness/cursor_spawn.rs``, ``harness/kimi_spawn.rs`` and ``bridge/kimi_mode.rs``.
The harness lane (P8) owns these in the end; settings only parses ids and fills in
per-harness defaults.
"""

from __future__ import annotations

import functools
import os
import subprocess
from pathlib import Path

from src.agents.settings.text import rust_debug, trim

# fmt: off
# Canonical ids in Rust's enum order.
HARNESS_IDS = (
    "grok", "chat", "claude", "gemini", "opencode", "deepseek",
    "vibe", "muse", "cursor", "qwen", "kimi", "hermes",
)

_ALIASES = {
    "grok": "grok", "xai": "grok", "supergrok": "grok",
    "chat": "chat", "codex": "chat", "openai": "chat",
    "claude": "claude", "anthropic": "claude",
    "gemini": "gemini", "agy": "gemini", "google": "gemini",
    "opencode": "opencode",
    "deepseek": "deepseek",
    "vibe": "vibe", "mistral": "vibe",
    "muse": "muse", "muse-code": "muse",
    "cursor": "cursor", "cursor-agent": "cursor",
    "qwen": "qwen", "qwen-code": "qwen",
    "kimi": "kimi", "kimi-code": "kimi", "moonshot": "kimi",
    "hermes": "hermes", "hermes-agent": "hermes",
}

# ``HarnessId::executable``: the static label. Cursor and Kimi are resolved at use.
_EXECUTABLES = {
    "grok": "grok", "chat": "codex", "claude": "claude", "gemini": "agy",
    "opencode": "opencode", "deepseek": "opencode", "vibe": "vibe", "muse": "muse",
    "cursor": "agent", "qwen": "qwen", "kimi": "kimi", "hermes": "hermes",
}
# fmt: on

DEFAULT_OPENCODE_MODEL = "opencode-go/glm-5.3"
DEFAULT_DEEPSEEK_MODEL = "deepseek/deepseek-v4-flash"

# ``HarnessSettings::default_for``: harnesses not listed have no default.
DEFAULT_MODELS = {
    "opencode": DEFAULT_OPENCODE_MODEL,
    "deepseek": DEFAULT_DEEPSEEK_MODEL,
    "claude": "claude-3-7-sonnet-20250219",
    "chat": "gpt-4o",
    "gemini": "gemini-3.7-flash-medium",
    "grok": "grok-4.6",
    "vibe": "mistral-medium-3.5",
}
DEFAULT_EFFORTS = {
    h: "medium" for h in ("claude", "chat", "gemini", "grok", "opencode", "deepseek")
}

KIMI_TASK_MODES = ("swarm", "goal")

# Rust gives a CLI probe no time limit; this one stops a hung CLI from hanging a request.
PROBE_TIMEOUT_SECS = 10


def parse_harness(raw: str) -> str:
    """The canonical id for ``raw``; ``ValueError`` with ``HubError::Invalid``'s text if unknown."""
    harness = _ALIASES.get(raw)
    if harness is None:
        raise ValueError(
            f"invalid argument: unknown harness: {raw} (expected grok, chat, claude, gemini, "
            "opencode, deepseek, vibe, muse, cursor, qwen, kimi, or hermes)"
        )
    return harness


def static_executable(harness: str) -> str:
    return _EXECUTABLES[harness]


def _answers(program: str) -> bool:
    """True when ``program --version`` runs and exits 0."""
    try:
        done = subprocess.run(
            [program, "--version"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=PROBE_TIMEOUT_SECS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


@functools.cache
def cursor_executable() -> str:
    """``agent`` or ``cursor-agent``, whichever answers first; resolved once per process."""
    for candidate in ("agent", "cursor-agent"):
        if _answers(candidate):
            return candidate
    return "agent"


def kimi_executable() -> str:
    """``$KIMI_CODE_HOME/bin/kimi``, ``kimi`` on PATH, ``~/.kimi-code/bin/kimi``, else ``kimi``.

    Not cached, as in Rust.
    """
    home = os.environ.get("KIMI_CODE_HOME")
    if home is not None and home.strip():
        candidate = Path(home.strip()) / "bin" / "kimi"
        if candidate.is_file():
            return str(candidate)
    if _answers("kimi"):
        return "kimi"
    candidate = Path(os.environ.get("HOME", ".")) / ".kimi-code" / "bin" / "kimi"
    if candidate.is_file():
        return str(candidate)
    return "kimi"


def default_executable(harness: str) -> str:
    """The executable ``HarnessSettings::default_for`` picks."""
    if harness == "cursor":
        return cursor_executable()
    if harness == "kimi":
        return kimi_executable()
    return static_executable(harness)


def parse_kimi_mode(raw: str) -> str:
    """``KimiTaskMode::parse``: ``ValueError`` with Rust's text if unknown."""
    mode = trim(raw)
    if mode not in KIMI_TASK_MODES:
        raise ValueError(f'unknown kimi mode {rust_debug(mode)} (expected "swarm" or "goal")')
    return mode
