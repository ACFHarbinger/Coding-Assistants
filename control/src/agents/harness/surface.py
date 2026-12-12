"""How a harness is attended by a person.

CLI and TUI harnesses are processes: a one-shot argv, or an interactive program hosted in a
PTY. A web-app harness is a local HTTP server embedded in the desktop dashboard. DeepSeek's
official ``dsh --profile web`` is the first of that kind; it is not an OpenCode session and it
is not a terminal.
"""

from __future__ import annotations

CLI, TUI, WEB_APP = "cli", "tui", "web_app"

# OpenCode's wired path is ``opencode run`` (one shot). Its TUI is not resumed by the
# embedded relaunch adapter. DeepSeek is the official web app.
_SURFACES = {
    "grok": TUI, "chat": TUI, "claude": TUI, "gemini": TUI, "vibe": TUI, "muse": TUI,
    "cursor": TUI, "qwen": TUI, "kimi": TUI, "hermes": TUI, "opencode": CLI, "deepseek": WEB_APP,
}


def surface(harness: str) -> str:
    """``cli``, ``tui`` or ``web_app`` for a canonical harness id."""
    return _SURFACES[harness]


def is_web_app(harness: str) -> bool:
    return surface(harness) == WEB_APP


def surface_label(kind: str) -> str:
    return {"cli": "CLI", "tui": "TUI", "web_app": "web"}.get(kind, kind)
