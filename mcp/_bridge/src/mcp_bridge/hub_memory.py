"""Hub memory behind ``remember`` / ``recall`` (Rust ``mcp_core::MemoryTools`` over ``HubStore``).

The Rust bundle opened ``hub.db`` itself, so this does too: it puts the checkout's
``control/`` on ``sys.path`` (found from this file, not the working directory) and calls
``src.agents.store`` in-process. No control server is needed. The data dir is the one
control uses (``CA_HOME``, else ``$ROGUE_PLAY_DATA/ca``).

Vectors come from the memory worker (``control/src/agents/workers/memory``), a child
process under ``CA_WORKER_PYTHON`` or the repo ``.venv``. When it cannot run or has no
model, the store behaves as Rust did without embeddings: a write keeps its row and has no
vector, and a search returns the keyword leg alone (rank score ``1/61`` for the best hit).
Nothing here is an error unless ``hub.db`` itself cannot be used.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from . import serde_text
from .memory import Memory, MemoryStoreError

# <repo>/mcp/_bridge/src/mcp_bridge/hub_memory.py
CONTROL_DIR = Path(__file__).resolve().parents[4] / "control"
AGENT_PREFIX = "mcp-"


def load_store(control_dir: Path = CONTROL_DIR) -> SimpleNamespace:
    """The store modules, imported from ``control_dir``.

    ``control/`` goes at the end of ``sys.path``: it only has to provide ``src``, and a
    regular package wins over the namespace ``src`` directories of the MCP servers.
    """
    if not (control_dir / "src" / "agents" / "store" / "hub.py").is_file():
        raise MemoryStoreError(f"memory store unavailable: hub store not found under {control_dir}")
    if str(control_dir) not in sys.path:
        sys.path.append(str(control_dir))
    try:
        from src.agents.store import errors, memories, memory_vectors, open_hub
        from src.shared.errors import JobError
    except Exception as exc:  # an old Python, a broken checkout: the store is unusable
        raise MemoryStoreError(
            f"memory store unavailable: cannot load the hub store ({type(exc).__name__}: {exc})"
        ) from exc
    return SimpleNamespace(
        open_hub=open_hub,
        memories=memories,
        vectors=memory_vectors,
        failures=(errors.StoreError, JobError, sqlite3.Error, OSError),
    )


def error_text(exc: BaseException) -> str:
    """``HubError``'s Display; an io error reads as Rust's ``io::Error`` (``... (os error N)``)."""
    cause = exc.__cause__
    if getattr(exc, "kind", None) == "io" and isinstance(cause, OSError):
        return f"io: {serde_text.io_error(cause)}"
    return str(exc)


class HubMemoryBackend:
    """``MemoryBackend`` over ``hub.db``. One hub connection per call, as control does."""

    def __init__(self, control_dir: Path = CONTROL_DIR) -> None:
        self.control_dir = control_dir
        self._store: SimpleNamespace | None = None

    def _modules(self) -> SimpleNamespace:
        if self._store is None:
            self._store = load_store(self.control_dir)
        return self._store

    def _open(self, store: SimpleNamespace) -> Any:
        """``HubStore::open``; its failure reads ``memory store unavailable: <error>``."""
        try:
            return store.open_hub()
        except store.failures as exc:
            raise MemoryStoreError(f"memory store unavailable: {error_text(exc)}") from exc

    def remember(
        self, tool: str, scope: str, workspace: str | None, body: str, tags: list[str]
    ) -> str:
        """``write_memory_with_tool``: short-term, agent ``mcp-<tool>``, no title."""
        store = self._modules()
        hub = self._open(store)
        try:
            with hub:
                written = store.memories.write_memory(
                    hub,
                    store.memories.SHORT_TERM,
                    scope,
                    AGENT_PREFIX + tool,
                    workspace,
                    None,
                    body,
                    tags,
                )
                if tool.strip():
                    hub.conn.execute(
                        "UPDATE memories SET tool = ? WHERE id = ?", (tool, written["id"])
                    )
                return written["id"]
        except store.failures as exc:
            raise MemoryStoreError(error_text(exc)) from exc

    def recall(
        self, tool: str, workspace: str | None, query: str, limit: int
    ) -> list[Memory]:
        """``search_memories_hybrid_with_tool``: this tool's rows, this workspace if one is set."""
        store = self._modules()
        hub = self._open(store)
        try:
            with hub:
                hits = store.vectors.search_memories_hybrid(
                    hub, query, limit, None, None, workspace, tool
                )
        except store.failures as exc:
            raise MemoryStoreError(error_text(exc)) from exc
        return [Memory(found["id"], found["title"], found["body"], score) for found, score in hits]
