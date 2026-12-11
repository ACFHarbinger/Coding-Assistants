"""The ``--setup`` / ``--list`` / ``--rename`` / ``--delete`` subcommands (``crates/claude`` ``cli.rs``).

Thin wrappers over CA control's ``claude_channel.workspaces`` (lane P8 part 2), with the Rust
binary's output and error lines. ``--setup`` registers a managed Claude session through
control's seams; until lane P8 part 1 ports ``register_managed_harness_session`` it fails with
``not ported yet: register_managed_harness_session``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from control_path import hub_error_text
from src.agents import paths
from src.agents.claude_channel import workspaces
from src.agents.claude_channel.context import Channel
from src.agents.harness.capture import files
from src.agents.store.hub import open_hub
from src.agents.store.jsontext import to_fixture_text

LAUNCHER = Path(__file__).resolve().parents[1] / "bin" / "coding-assistants-claude-channel"


def _out(line: str) -> None:
    sys.stdout.write(line + "\n")


def _err(line: str) -> int:
    sys.stderr.write(line + "\n")
    return 1


def _flag(args: list[str], flag: str) -> str | None:
    """The value after the first ``flag`` (``args.windows(2).find``)."""
    for name, value in zip(args, args[1:]):
        if name == flag:
            return value
    return None


def workspace_arg(args: list[str]) -> str:
    found = _flag(args, "--workspace")
    return found if found is not None else os.getcwd()


def canonical_workspace_arg(args: list[str]) -> str:
    """Registrations are keyed by the canonical path, so every lookup resolves the same way."""
    return files.canonicalize(workspace_arg(args))


class _HubOpenFailed(Exception):
    pass


def _open():  # noqa: ANN202
    """``HubStore::open(default_hub_home()).expect("open Hub store")``."""
    try:
        return open_hub(paths.data_root())
    except Exception as err:  # noqa: BLE001
        raise _HubOpenFailed(f"open Hub store: {hub_error_text(err)}") from err


def run_list() -> int:
    with _open() as hub:
        try:
            found = workspaces.list_channel_workspaces(hub)
        except Exception as err:  # noqa: BLE001
            return _err(f"failed to list Channel workspaces: {hub_error_text(err)}")
    if not found:
        _out("No workspaces configured yet. Run --setup --workspace <abs path> first.")
    for row in found:
        _out(f"{row['display_name']}\t{row['workspace']}")
    return 0


def run_rename(args: list[str]) -> int:
    workspace = canonical_workspace_arg(args)
    name = _flag(args, "--name")
    if name is None:
        return _err("--rename requires --workspace <abs path> --name <new display name>")
    with _open() as hub:
        try:
            workspaces.rename_channel_workspace(hub, workspace, name)
        except Exception as err:  # noqa: BLE001
            return _err(f"failed to rename: {hub_error_text(err)}")
    _out(f'Renamed {workspace} to "{name}".')
    return 0


def run_delete(args: list[str], channel: Channel | None = None) -> int:
    workspace = canonical_workspace_arg(args)
    with _open() as hub:
        try:
            workspaces.delete_channel_workspace(hub, channel or Channel(), workspace)
        except Exception as err:  # noqa: BLE001
            return _err(f"failed to delete: {hub_error_text(err)}")
    _out(f"Removed the Channel configuration for {workspace}. Its own .mcp.json is untouched "
         f"— remove the \"{workspaces.CHANNEL_SERVER_KEY}\" entry there yourself if you no longer want it.")
    return 0


def run_setup(args: list[str], channel: Channel | None = None) -> int:
    workspace = canonical_workspace_arg(args)
    with _open() as hub:
        try:
            config = workspaces.setup_claude_channel(hub, channel or Channel(), workspace, str(LAUNCHER))
        except Exception as err:  # noqa: BLE001
            return _err(f"Claude Channel setup failed: {hub_error_text(err)}")
    mcp_path = os.path.join(workspace, ".mcp.json")
    merged = workspaces.merge_workspace_mcp_config(mcp_path, config)
    try:
        with open(mcp_path, "w", encoding="utf-8", newline="") as handle:
            handle.write(to_fixture_text(merged))
    except OSError as err:
        return _err(f"failed to write {mcp_path}: {hub_error_text(err)[len('io: '):]}")
    _out(f"Claude Channel configured for {workspace}.")
    _out(f"Wrote {mcp_path}.")
    _out("Start Claude Code in this workspace with: claude --channels")
    _out("(research preview; requires Claude Code 2.1.231+, Anthropic authentication, and "
         "--dangerously-load-development-channels until this bridge is allowlisted)")
    return 0


def run(command: str, args: list[str]) -> int:
    try:
        if command == "--setup":
            return run_setup(args)
        if command == "--list":
            return run_list()
        if command == "--rename":
            return run_rename(args)
        return run_delete(args)
    except _HubOpenFailed as err:
        sys.stderr.write(f"{err}\n")
        return 101
