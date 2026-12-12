"""Transcript capture for the ten CLI harnesses (plan lane P8, part 2).

Each adapter reads the transcript its CLI already writes, records every new assistant text as a
harness capture (a message plus a ``harness_captures`` dedup row) and, where the transcript
reports usage, a ``provider.usage`` audit row once per turn.

| Module | Rust |
| --- | --- |
| ``record`` | ``store/agents/capture.rs`` (``record_harness_capture``, ``mark_harness_capture_seen``) |
| ``context`` | ``harness/mod.rs`` ``resolve_capture_session_id`` and each harness's home dir |
| ``dirnames`` | the four ``encode_workspace_dir_name`` rules |
| ``claude`` ... ``hermes`` | ``src-tauri/src/harness/<harness>.rs`` and its ``bridge/<harness>.rs`` finders |
| ``seams`` | functions other lanes own (harness session rows, disk ids, the process table) |

``capture(hub, cx, harness, workspace, disk_session_id, hub_session_id)`` is the gated entry
point the routes call (``hub_capture_<harness>_session``). Spend parsing is lane P9's
(``providers/spend``).
"""

from __future__ import annotations

from collections.abc import Callable

from src.agents.harness.capture import (
    claude, codex, cursor, gemini, grok, hermes, kimi, muse, qwen, vibe,
)
from src.agents.harness.capture.context import Capture
from src.agents.store.hub import Hub

CAPTURES: dict[str, Callable[..., dict]] = {
    "claude": claude.capture_claude_session,
    "codex": codex.capture_codex_session,
    "cursor": cursor.capture_cursor_session,
    "gemini": gemini.capture_gemini_session,
    "grok": grok.capture_grok_session,
    "muse": muse.capture_muse_session,
    "qwen": qwen.capture_qwen_session,
    "vibe": vibe.capture_vibe_session,
    "kimi": kimi.capture_kimi_session,
    "hermes": hermes.capture_hermes_session,
}
HARNESSES = tuple(CAPTURES)


def capture(hub: Hub, cx: Capture, harness: str, workspace: str, disk_session_id: str | None,
            hub_session_id: str | None) -> dict:
    """One capture poll; the ``<Harness>CaptureOutcome``."""
    return CAPTURES[harness](hub, cx, workspace, disk_session_id, hub_session_id)
