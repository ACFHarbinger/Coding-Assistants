"""Where each harness keeps its transcripts, and the capture-identity gate (``harness/mod.rs``).

Every path comes from a ``Deps`` (``HOME`` and the harness home variables), so a test that
passes ``Deps.offline(tmp)`` never reads the real home directory.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field

from src.agents.harness.capture import files
from src.agents.harness.capture.seams import Seams
from src.agents.providers.deps import Deps
from src.agents.store.hub import Hub
from src.agents.store.text import trim


@dataclass(frozen=True)
class Capture:
    """What a capture poll reaches outside the hub: the environment and the seams."""

    deps: Deps = field(default_factory=Deps.live)
    seams: Seams = field(default_factory=Seams)
    # ``hermes sessions export`` for one session id: its text, or ``ExportError``. ``None`` runs
    # the real CLI through ``deps`` (``hermes.export_session_text``).
    hermes_export: Callable[[str], str] | None = None

    def home(self) -> str:
        return self.deps.env.get("HOME", ".")

    # -- transcript roots (the Rust ``*_home`` / ``*_root`` functions) ---------------------

    def claude_projects(self) -> str:
        return os.path.join(self.home(), ".claude", "projects")

    def codex_sessions(self) -> str:
        return os.path.join(self.home(), ".codex", "sessions")

    def cursor_projects(self) -> str:
        return os.path.join(self.home(), ".cursor", "projects")

    def gemini_brain(self) -> str:
        return os.path.join(self.home(), ".gemini", "antigravity-cli", "brain")

    def grok_capture_sessions(self) -> str:
        """``harness/grok.rs``'s own ``grok_home``: always ``$HOME/.grok`` (no ``GROK_HOME``)."""
        return os.path.join(self.home(), ".grok", "sessions")

    def grok_home(self) -> str:
        """``bridge/grok.rs`` ``grok_home``: ``$GROK_HOME`` when not blank, else ``$HOME/.grok``."""
        raw = self.deps.env.get("GROK_HOME")
        if raw is not None and trim(raw):
            return raw
        return os.path.join(self.home(), ".grok")

    def grok_leader_socket(self) -> str:
        """``default_leader_socket``: ``$GROK_LEADER_SOCKET`` when not blank."""
        raw = self.deps.env.get("GROK_LEADER_SOCKET")
        if raw is not None and trim(raw):
            return raw
        return os.path.join(self.grok_home(), "leader.sock")

    def muse_sessions(self) -> str:
        """``${XDG_DATA_HOME:-$HOME/.local/share}/muse/sessions``; a relative value is ignored."""
        raw = self.deps.env.get("XDG_DATA_HOME")
        base = raw if raw is not None and raw.startswith("/") else os.path.join(self.home(), ".local", "share")
        return os.path.join(base, "muse", "sessions")

    def qwen_projects(self) -> str:
        return os.path.join(self.home(), ".qwen", "projects")

    def qwen_usage_record(self) -> str:
        from src.agents.providers.spend.qwen import usage_record_path

        return str(usage_record_path(self.deps))

    def vibe_sessions(self) -> str:
        raw = self.deps.env.get("VIBE_HOME")
        base = trim(raw) if raw is not None and trim(raw) else os.path.join(self.home(), ".vibe")
        return os.path.join(base, "logs", "session")

    def kimi_sessions(self) -> str:
        raw = self.deps.env.get("KIMI_CODE_HOME")
        base = trim(raw) if raw is not None and trim(raw) else os.path.join(self.home(), ".kimi-code")
        return os.path.join(base, "sessions")

    def hermes_usage_dir(self) -> str:
        from src.agents.providers.quota.hermes import hermes_usage_dir

        return str(hermes_usage_dir(self.deps))


def outcome(found: bool = False, scanned: int = 0, captured: list | None = None) -> dict:
    """The ``<Harness>CaptureOutcome`` every adapter returns."""
    return {"transcript_found": found, "scanned": scanned, "captured": captured or []}


def resolve_capture_session_id(hub: Hub, cx: Capture, harness: str, workspace: str,
                               explicit: str | None) -> str | None:
    """Which disk session a poll may read (#165): an explicit id wins; else the registered one.

    The registration is looked up by the raw workspace, then the canonical one. ``None`` means
    the app never opted into capturing this (harness, workspace), so the caller captures
    nothing. A managed start still ``queued`` is not armed yet.
    """
    if explicit is not None and trim(explicit):
        return trim(explicit)
    disk_id = _registered_disk_session(hub, cx, harness, workspace)
    if disk_id is None:
        return None
    row = cx.seams.get_harness_session(hub, harness, files.lossy(workspace))
    if row is not None and row.get("mode") == "managed" and row.get("state") == "queued":
        return None
    return disk_id


def _registered_disk_session(hub: Hub, cx: Capture, harness: str, workspace: str) -> str | None:
    raw = files.lossy(workspace)
    row = cx.seams.get_harness_session(hub, harness, raw)
    if row is not None:
        return row["disk_session_id"]
    canonical = files.canonicalize(workspace)
    if canonical != raw:
        row = cx.seams.get_harness_session(hub, harness, canonical)
        if row is not None:
            return row["disk_session_id"]
    return None
