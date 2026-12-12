"""Functions the MCP registries take from other lanes' modules.

| Seam | Rust | Found in | Without it |
| --- | --- | --- | --- |
| ``servers_dir(hub)`` | ``bridge::channels::claude::workspaces::servers_dir`` | ``src.agents.claude_channel.workspaces`` | 501 |
| ``workspace_server_name(workspace)`` | ``workspaces::workspace_server_name`` | ``src.agents.claude_channel.workspaces`` | 501 |
| ``list_process_lines()`` | ``hub::proc::list_process_lines`` | ``src.agents.workspace.processes.proc_process_lines`` | 501 |

Each default imports the owner's function when it is first called, so merging the owner's
lane is all the wiring there is. When the owner's module is not there, the call is a 501
``not ported yet: <name>``, and so is every creative-tool, external-MCP and MCP-client route
(a failing process listing reads as "nothing running", as in Rust, so ``appRunning`` is just
false). Each ``set_*`` installs another callable (tests use fakes) and returns the previous
one; ``None`` restores the default.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from pathlib import Path

from src.agents.store.hub import Hub
from src.shared.errors import JobError

CHANNEL_WORKSPACES = "src.agents.claude_channel.workspaces"
PROCESSES = "src.agents.workspace.processes"


def _from_owner(module: str, attr: str, name: str) -> Callable:
    """A callable that runs ``module.attr``, or answers 501 when that module is not there."""

    def call(*args: object) -> object:
        try:
            owner = importlib.import_module(module)
        except ModuleNotFoundError as err:
            if err.name is None or not (module == err.name or module.startswith(f"{err.name}.")):
                raise  # the owner is there but one of its own imports is broken
            raise JobError(f"not ported yet: {name}", 501) from None
        func = getattr(owner, attr, None)
        if func is None:
            raise JobError(f"not ported yet: {name}", 501)
        return func(*args)

    call.__name__ = f"default_{name}"
    return call


def _default_servers_dir() -> Callable:
    return _from_owner(CHANNEL_WORKSPACES, "servers_dir", "servers_dir")


def _default_workspace_server_name() -> Callable:
    return _from_owner(CHANNEL_WORKSPACES, "workspace_server_name", "workspace_server_name")


def _default_list_process_lines() -> Callable:
    return _from_owner(PROCESSES, "proc_process_lines", "list_process_lines")


_servers_dir: Callable[[Hub], Path | str] = _default_servers_dir()
_workspace_server_name: Callable[[str], str] = _default_workspace_server_name()
_list_process_lines: Callable[[], list[tuple[int, str]]] = _default_list_process_lines()


def servers_dir(hub: Hub) -> Path:
    """The app-owned registry directory (Rust: ``<hub data dir>/servers``)."""
    return Path(_servers_dir(hub))


def workspace_server_name(workspace: str) -> str:
    """The collision-proof file stem for a workspace path."""
    return _workspace_server_name(workspace)


def list_process_lines() -> list[tuple[int, str]]:
    """``(pid, command line)`` for every running process."""
    return _list_process_lines()


def set_servers_dir(func: Callable[[Hub], Path | str] | None) -> Callable:
    global _servers_dir
    previous, _servers_dir = _servers_dir, func or _default_servers_dir()
    return previous


def set_workspace_server_name(func: Callable[[str], str] | None) -> Callable:
    global _workspace_server_name
    previous, _workspace_server_name = _workspace_server_name, func or _default_workspace_server_name()
    return previous


def set_list_process_lines(func: Callable[[], list[tuple[int, str]]] | None) -> Callable:
    global _list_process_lines
    previous, _list_process_lines = _list_process_lines, func or _default_list_process_lines()
    return previous
