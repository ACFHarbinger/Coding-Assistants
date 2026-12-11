"""Shared ``remember`` / ``recall`` tools (Rust ``mcp_core::MemoryTools``).

Argument checks and result text follow the Rust code. The store behind them
is a seam: hub memory (rows, vectors, hybrid search) is ported by lane P5,
so until a backend is wired in, both tools report the store as unavailable,
the same way Rust does when ``hub.db`` cannot be opened.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any, Protocol

from . import serde_text

REMEMBER_SCHEMA: dict[str, Any] = {
    "name": "remember",
    "description": "Save a short-term memory scoped to this creative tool and workspace.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "body": {"type": "string", "description": "Memory text to retain."},
            "tags": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Optional searchable tags.",
            },
        },
        "required": ["body"],
    },
}

RECALL_SCHEMA: dict[str, Any] = {
    "name": "recall",
    "description": "Search memories previously saved by this creative-tool server.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "limit": {"type": "integer", "minimum": 1, "maximum": 20, "default": 5},
        },
        "required": ["query"],
    },
}

STORE_NOT_PORTED = "the Python hub memory store is not ported yet (lane P5)"


class MemoryStoreError(Exception):
    """A store failure; the text follows ``could not remember:`` / ``could not recall:``."""


@dataclass(frozen=True)
class Memory:
    id: str
    title: str | None
    body: str
    score: float


class MemoryBackend(Protocol):
    def remember(
        self, tool: str, scope: str, workspace: str | None, body: str, tags: list[str]
    ) -> str:
        """Store one short-term memory and return its id."""

    def recall(
        self, tool: str, workspace: str | None, query: str, limit: int
    ) -> list[Memory]:
        """Hybrid search over this tool's memories, best first."""


class UnavailableBackend:
    """Default until P5: every call fails as an unopenable store does in Rust."""

    def remember(
        self, tool: str, scope: str, workspace: str | None, body: str, tags: list[str]
    ) -> str:
        raise MemoryStoreError(f"memory store unavailable: {STORE_NOT_PORTED}")

    def recall(
        self, tool: str, workspace: str | None, query: str, limit: int
    ) -> list[Memory]:
        raise MemoryStoreError(f"memory store unavailable: {STORE_NOT_PORTED}")


def clean_workspace(path: str | None) -> str | None:
    """Keep an absolute workspace path; drop blank ones and warn on relative ones."""
    if path is None or not serde_text.trim(path):
        return None
    if PurePosixPath(path).is_absolute():
        return path
    print(
        f"ignoring non-absolute MCP workspace path {serde_text.debug_str(path)}",
        file=sys.stderr,
    )
    return None


class MemoryTools:
    """``remember`` and ``recall`` for one creative tool."""

    def __init__(
        self,
        tool: str,
        workspace: str | None,
        backend: MemoryBackend | None = None,
    ) -> None:
        self.tool = tool
        self.workspace = clean_workspace(workspace)
        self.backend: MemoryBackend = backend or UnavailableBackend()

    def tools(self) -> list[dict[str, Any]]:
        return [REMEMBER_SCHEMA, RECALL_SCHEMA]

    def call(self, name: str, arguments: Any) -> tuple[str, bool] | None:
        """``(text, is_error)``, or ``None`` when ``name`` is not a memory tool."""
        if name == "remember":
            return self._remember(arguments)
        if name == "recall":
            return self._recall(arguments)
        return None

    def _remember(self, arguments: Any) -> tuple[str, bool]:
        body = serde_text.as_str(serde_text.get(arguments, "body"))
        if body is None:
            return "remember requires a string body", True
        tags = _tags(arguments)
        if tags is None:
            return "remember tags must be an array of strings", True
        scope = "workspace" if self.workspace is not None else "global"
        try:
            memory_id = self.backend.remember(self.tool, scope, self.workspace, body, tags)
        except MemoryStoreError as exc:
            return f"could not remember: {exc}", True
        return f"Remembered {memory_id} ({scope})", False

    def _recall(self, arguments: Any) -> tuple[str, bool]:
        query = serde_text.as_str(serde_text.get(arguments, "query"))
        if query is None:
            return "recall requires a string query", True
        limit = serde_text.as_u64(serde_text.get(arguments, "limit"))
        if limit is None:
            limit = 5
        elif not 1 <= limit <= 20:
            return "recall limit must be an integer between 1 and 20", True
        try:
            memories = self.backend.recall(self.tool, self.workspace, query, limit)
        except MemoryStoreError as exc:
            return f"could not recall: {exc}", True
        if not memories:
            return "No matching memories.", False
        return "\n\n".join(_render(memory) for memory in memories), False


def _tags(arguments: Any) -> list[str] | None:
    if not isinstance(arguments, dict) or "tags" not in arguments:
        return []
    tags = arguments["tags"]
    if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
        return None
    return list(tags)


def _render(memory: Memory) -> str:
    title = memory.title if memory.title is not None else "(untitled)"
    return f"{memory.id} | {title} | {memory.score:.3f}\n{memory.body}"
