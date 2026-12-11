"""Functions the MCP registries need from lanes that have not ported them yet.

| Seam | Rust | Owner | Default |
| --- | --- | --- | --- |
| ``servers_dir(hub)`` | ``bridge::channels::claude::workspaces::servers_dir`` | Claude Channel registry | 501 |
| ``workspace_server_name(workspace)`` | ``workspaces::workspace_server_name`` | Claude Channel registry | 501 |
| ``list_process_lines()`` | ``hub::proc::list_process_lines`` | process lane | 501 |

Until ``servers_dir`` and ``workspace_server_name`` are installed, every creative-tool,
external-MCP and MCP-client route answers 501. A failing process listing reads as "nothing
running" (as in Rust), so ``appRunning`` is false until ``list_process_lines`` is installed.
Each ``set_*`` returns the previous callable; ``None`` restores the 501 default.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from src.agents.store.hub import Hub
from src.shared.errors import JobError


def _not_ported(name: str) -> Callable:
    def call(*_args: object) -> object:
        raise JobError(f"not ported yet: {name}", 501)

    call.__name__ = f"not_ported_{name}"
    return call


_servers_dir: Callable[[Hub], Path] = _not_ported("servers_dir")
_workspace_server_name: Callable[[str], str] = _not_ported("workspace_server_name")
_list_process_lines: Callable[[], list[tuple[int, str]]] = _not_ported("list_process_lines")


def servers_dir(hub: Hub) -> Path:
    """The app-owned registry directory (Rust: ``<hub data dir>/servers``)."""
    return Path(_servers_dir(hub))


def workspace_server_name(workspace: str) -> str:
    """The collision-proof file stem for a workspace path."""
    return _workspace_server_name(workspace)


def list_process_lines() -> list[tuple[int, str]]:
    """``(pid, command line)`` for every running process."""
    return _list_process_lines()


def set_servers_dir(func: Callable[[Hub], Path] | None) -> Callable:
    global _servers_dir
    previous, _servers_dir = _servers_dir, func or _not_ported("servers_dir")
    return previous


def set_workspace_server_name(func: Callable[[str], str] | None) -> Callable:
    global _workspace_server_name
    previous, _workspace_server_name = _workspace_server_name, func or _not_ported("workspace_server_name")
    return previous


def set_list_process_lines(func: Callable[[], list[tuple[int, str]]] | None) -> Callable:
    global _list_process_lines
    previous, _list_process_lines = _list_process_lines, func or _not_ported("list_process_lines")
    return previous
