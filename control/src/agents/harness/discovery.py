"""Bridge lookups no other lane ports, so this lane does: the Grok leader socket
(``bridge/grok.rs`` ``grok_home``, ``default_leader_socket``) and the newest Antigravity conversation
(``bridge/gemini.rs`` ``gemini_brain_dir``, ``latest_gemini_session_id``).

Both read the environment when called, as Rust does, so a test's temp ``HOME`` applies. P8 part 2
has twins for the paths (``Capture.grok_home``, ``Capture.grok_leader_socket``,
``Capture.gemini_brain``) that read an injected ``Deps`` instead; one of each pair should go when
the halves merge.
"""

from __future__ import annotations

import os

from src.agents.store.text import trim


def _home() -> str:
    """``std::env::var("HOME").unwrap_or(".")``."""
    return os.environ.get("HOME", ".")


def grok_home() -> str:
    """``$GROK_HOME`` when not blank, else ``$HOME/.grok``."""
    raw = os.environ.get("GROK_HOME")
    if raw is not None and trim(raw):
        return raw
    return os.path.join(_home(), ".grok")


def default_leader_socket() -> str:
    """``$GROK_LEADER_SOCKET`` when not blank (kept untrimmed), else ``<grok home>/leader.sock``."""
    raw = os.environ.get("GROK_LEADER_SOCKET")
    if raw is not None and trim(raw):
        return raw
    return os.path.join(grok_home(), "leader.sock")


def gemini_brain_dir() -> str:
    return os.path.join(_home(), ".gemini", "antigravity-cli", "brain")


def _lossy(name: str) -> str:
    """``to_string_lossy``: undecodable bytes become U+FFFD."""
    return name.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def latest_gemini_session_id(_workspace: str) -> str | None:
    """The newest ``brain/<id>`` conversation: a managed worker's
    ``.system_generated/logs/transcript.jsonl`` or an interactive TUI's ``conversation`` entry.
    The workspace is unused (the brain layout is not per workspace). Never fails."""
    try:
        entries = list(os.scandir(gemini_brain_dir()))
    except OSError:
        return None
    best: tuple[int, str] | None = None
    for entry in entries:
        directory = entry.path
        managed_log = os.path.join(directory, ".system_generated", "logs", "transcript.jsonl")
        marker = managed_log if os.path.isfile(managed_log) else os.path.join(directory, "conversation")
        if not os.path.isfile(marker) and not os.path.isdir(marker):
            continue
        try:
            modified = os.stat(marker).st_mtime_ns
        except OSError:
            continue
        if best is None or modified >= best[0]:  # max_by_key keeps the last of equal keys
            best = (modified, _lossy(entry.name))
    return None if best is None else best[1]
