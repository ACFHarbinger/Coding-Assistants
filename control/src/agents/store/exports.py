"""The shared-memory markdown export (``store/exports/mod.rs``, ``agents/capture.rs``).

``export_markdown`` writes ``<data dir>/markdown/shared_memory.md``: episodic and semantic
memories (not stale, newest first, at most 200 each) and the handoffs among the newest 200
messages. ``export_markdown_git`` then commits that file when its folder is inside a Git
work tree, and says why not otherwise; only a failure to start ``git`` is an error.

Both Tauri commands refused to run while ``orchestration.export_enabled`` is false in
``settings.toml`` (``export_enabled``).
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from src.agents.settings import SettingsStore
from src.agents.store.clock import now_rfc3339
from src.agents.store.hub import Hub
from src.agents.store.journal import io_error
from src.agents.store.text import trim

FILE_NAME = "shared_memory.md"
DEFAULT_COMMIT_MESSAGE = "chore(hub): update shared memory export"
DISABLED = "export is disabled by orchestration policy"
# Rust waits on git for as long as it takes; a hung git (a signing prompt, a lock) would hold
# a request thread forever here, so each git call gets this long.
GIT_TIMEOUT_SECONDS = 120.0

_MEMORY_COLUMNS = (
    "id, scope, workspace_path, tier, agent_id, title, body, tags_json, created_at, updated_at, "
    "stale, source_event_id, tool"
)
_MESSAGE_COLUMNS = (
    "id, from_agent, to_agent, workspace_path, task_id, kind, status, subject, body, created_at, acked_at"
)


def export_enabled() -> bool:
    """The global ``orchestration.export_enabled`` (default true; a broken file gives true)."""
    return SettingsStore.open().snapshot.orchestration.export_enabled


def _borrowed_list_memories(hub: Hub, tier: str) -> list[dict]:
    """``list_memories(None, Some(tier), None, false)`` (lane P5 owns memories)."""
    rows = hub.conn.execute(
        f"SELECT {_MEMORY_COLUMNS} FROM memories WHERE 1=1 AND stale = 0 AND tier = ?"
        " ORDER BY created_at DESC LIMIT 200",
        (tier,),
    ).fetchall()
    names = [c.strip() for c in _MEMORY_COLUMNS.split(",")]
    return [dict(zip(names, row)) for row in rows]


def _borrowed_list_messages(hub: Hub) -> list[dict]:
    """``list_messages(None, None)`` (the messaging lane owns messages): newest 200."""
    rows = hub.conn.execute(
        f"SELECT {_MESSAGE_COLUMNS} FROM messages WHERE 1=1 ORDER BY created_at DESC LIMIT 200"
    ).fetchall()
    names = [c.strip() for c in _MESSAGE_COLUMNS.split(",")]
    return [dict(zip(names, row)) for row in rows]


def _memory_block(m: dict) -> str:
    return (
        f"### {m['title'] if m['title'] is not None else '(untitled)'} ({m['created_at']})\n\n"
        f"- id: `{m['id']}`\n- scope: {m['scope']}\n"
        f"- agent: {m['agent_id'] if m['agent_id'] is not None else '-'}\n\n{m['body']}\n\n"
    )


def export_markdown(hub: Hub, out_dir: Path | None = None) -> Path:
    """Write the export and return its path."""
    out = Path(out_dir) if out_dir is not None else Path(hub.data_dir) / "markdown"
    try:
        out.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise io_error(exc) from exc
    episodic = _borrowed_list_memories(hub, "episodic")
    semantic = _borrowed_list_memories(hub, "semantic")
    handoffs = [m for m in _borrowed_list_messages(hub) if m["kind"] == "handoff"]

    parts = ["# Coding-Assistants Shared Memory Export\n\n", f"Generated: {now_rfc3339()}\n\n"]
    parts.append("## Episodic\n\n")
    parts.extend(_memory_block(m) for m in episodic)
    parts.append("## Semantic\n\n")
    parts.extend(_memory_block(m) for m in semantic)
    parts.append("## Handoffs\n\n")
    if not handoffs:
        parts.append("_No handoff messages._\n\n")
    for m in handoffs:
        parts.append(
            f"### {m['from_agent']} → {m['to_agent']} ({m['created_at']})\n\n"
            f"- id: `{m['id']}`\n- status: {m['status']}\n"
            f"- task: {m['task_id'] if m['task_id'] is not None else '-'}\n\n{m['body']}\n\n"
        )
    path = out / FILE_NAME
    try:
        path.write_bytes("".join(parts).encode("utf-8"))
    except OSError as exc:
        raise io_error(exc) from exc
    return path


def _git(args: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ["git", *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=GIT_TIMEOUT_SECONDS, check=False
    )


def export_markdown_git(hub: Hub, out_dir: Path | None = None, message: str | None = None) -> dict:
    """Export, then ``git add`` and ``git commit`` the file when it sits in a work tree.

    Returns ``GitExportOutcome`` (``path``, ``committed``, ``detail``).
    """
    path = export_markdown(hub, out_dir)
    folder = str(path.parent)

    def outcome(committed: bool, detail: str) -> dict:
        return {"path": str(path), "committed": committed, "detail": detail}

    try:
        in_work_tree = _git(["-C", folder, "rev-parse", "--is-inside-work-tree"]).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        in_work_tree = False
    if not in_work_tree:
        return outcome(False, "not inside a Git work tree; commit skipped")
    try:
        add = _git(["-C", folder, "add", "--", str(path)])
        if add.returncode != 0:
            return outcome(False, f"git add failed: {add.stderr.decode('utf-8', errors='replace')}")
        commit = _git(["-C", folder, "commit", "-m", message if message is not None else DEFAULT_COMMIT_MESSAGE,
                       "--", str(path)])
    except OSError as exc:
        raise io_error(exc) from exc
    except subprocess.TimeoutExpired as exc:
        raise io_error(TimeoutError(f"git timed out after {GIT_TIMEOUT_SECONDS:g} s")) from exc
    if commit.returncode == 0:
        return outcome(True, "committed")
    # Commonly "nothing to commit" when the export is unchanged.
    return outcome(False, trim(commit.stderr.decode("utf-8", errors="replace")))
