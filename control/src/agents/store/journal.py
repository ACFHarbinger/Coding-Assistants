"""Private agent journals (``append_private_journal`` in ``store/messages/wakes.rs``).

A journal is a markdown file, ``<data dir>/journals/<agent>/journal.md``; nothing goes into
SQLite. Each entry is appended as ``\\n## <rfc3339>\\n\\n<entry>\\n``.

One deliberate difference: Rust joins the agent id onto the path unchecked, so ``../x``
writes outside the journals folder. Over HTTP any account could do that, so an id that is
absolute or has an empty, ``.`` or ``..`` segment is refused here.
"""

from __future__ import annotations

from pathlib import Path

from src.agents.store import sync_lock
from src.agents.store.clock import now_rfc3339
from src.agents.store.errors import StoreError, invalid
from src.agents.store.hub import Hub
from src.agents.store.text import trim


def io_error(exc: OSError) -> StoreError:
    """``HubError::Io``: Rust's ``io::Error`` text, e.g. ``Is a directory (os error 21)``."""
    if exc.errno is not None and exc.strerror:
        return StoreError("io", f"{exc.strerror} (os error {exc.errno})")
    return StoreError("io", str(exc))


def journal_path(data_dir: Path, agent_id: str) -> Path:
    """``<data dir>/journals/<agent_id>/journal.md``; refuses an id that leaves the folder."""
    segments = agent_id.split("/")
    if (
        not agent_id
        or "\0" in agent_id
        or any(seg in ("", ".", "..") for seg in segments)
    ):
        raise invalid(f"journal agent id is not a plain relative name: {agent_id}")
    return Path(data_dir) / "journals" / agent_id / "journal.md"


def append_private_journal(hub: Hub, agent_id: str, entry: str) -> Path:
    """Append one timestamped entry and return the journal's path."""
    sync_lock.ensure_mutable(hub.data_dir)
    if not trim(entry):
        raise invalid("journal entry must not be empty")
    path = journal_path(hub.data_dir, agent_id)
    block = f"\n## {now_rfc3339()}\n\n{entry}\n"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8", newline="") as handle:
            handle.write(block)
    except OSError as exc:
        raise io_error(exc) from exc
    return path
