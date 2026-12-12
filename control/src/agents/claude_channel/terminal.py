"""Connect a Claude Code session to the Channel bridge (``bridge/channels/claude/terminal.rs``).

``is_channel_session_live``: a ``coding-assistants-claude-channel --workspace <ws>`` process
exists and ``claude agents --json`` lists an interactive session in that workspace.
``launch_claude_channel_session``: make sure the workspace is set up, then open a terminal
running ``claude`` with the Channel loaded. The ``--setup`` step is done here in-process
(``setup_channel_workspace``).

The bridge written into ``.mcp.json`` is the Python port, ``mcp/claude`` (its launcher
has the Rust binary's name). ``CA_CLAUDE_CHANNEL_BRIDGE=rust`` picks a Rust binary already on
``PATH`` instead; ``crates/claude`` was deleted in lane R2 (last at ``fd1d01ee``). A workspace already set up keeps its
entry, except that a bridge entry of the other kind, or one whose file is gone, is pointed at
the chosen bridge when it can be found (``retarget_channel_bridge``).
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from src.agents.claude_channel.context import Channel
from src.agents.claude_channel.sessions import find_active_claude_session, list_active_claude_sessions
from src.agents.claude_channel.workspaces import (
    CHANNEL_SERVER_KEY, _io, _write, merge_workspace_mcp_config, read_mcp_config, setup_claude_channel,
    workspace_servers_path,
)
from src.agents.harness.capture import files
from src.agents.providers import values as v
from src.agents.store.hub import Hub
from src.shared.errors import JobError

CHANNEL_BRIDGE_EXECUTABLE = "coding-assistants-claude-channel"
BRIDGE_CHOICE_ENV = "CA_CLAUDE_CHANNEL_BRIDGE"  # "python" (default) or "rust"
PYTHON_BRIDGE = Path(__file__).resolve().parents[4] / "mcp" / "claude" / "bin" / CHANNEL_BRIDGE_EXECUTABLE
_PYTHON_INTERPRETER = re.compile(r"python[0-9.]*")
TERMINAL_CANDIDATES = ("x-terminal-emulator", "konsole", "gnome-terminal", "xterm")
CLAUDE_ARGS = ("--dangerously-skip-permissions", "--dangerously-load-development-channels",
               f"server:{CHANNEL_SERVER_KEY}")
# Keeps the window open after `claude` exits so a fast startup failure can be read.
HOLD_OPEN_SCRIPT = '''
"$0" "$@"
status=$?
echo
echo "[$0 exited $status] Press Enter to close this terminal."
read -r _ignored
exit "$status"
'''


def workspace_mcp_json_has_channel_server(workspace: str) -> bool:
    try:
        with open(os.path.join(workspace, ".mcp.json"), "rb") as handle:
            value = v.loads(handle.read().decode("utf-8"))
    except (OSError, ValueError):
        return False
    servers = v.get(value, "mcpServers")
    return isinstance(servers, dict) and CHANNEL_SERVER_KEY in servers


def bridge_choice(ch: Channel) -> str:
    """``python`` (the default) or ``rust``, from ``CA_CLAUDE_CHANNEL_BRIDGE``."""
    choice = ch.deps.env.get(BRIDGE_CHOICE_ENV, "").strip() or "python"
    if choice not in ("python", "rust"):
        raise JobError(f"{BRIDGE_CHOICE_ENV} must be python or rust, not {choice}", 400)
    return choice


def bridge_binary(ch: Channel) -> str:
    """The bridge ``.mcp.json`` launches: the Python port's launcher, or with
    ``CA_CLAUDE_CHANNEL_BRIDGE=rust`` the Rust executable on ``PATH`` (Rust looks beside the
    desktop binary)."""
    if bridge_choice(ch) == "python":
        if not PYTHON_BRIDGE.is_file():
            raise JobError(f"Claude Channel bridge not found at {PYTHON_BRIDGE}", 400)
        return str(PYTHON_BRIDGE)
    found = ch.deps.which(CHANNEL_BRIDGE_EXECUTABLE)
    if found is None:
        raise JobError(f"Claude Channel bridge binary {CHANNEL_BRIDGE_EXECUTABLE} not found on PATH — "
                       f"its source was removed in lane R2; unset {BRIDGE_CHOICE_ENV} to use the Python bridge", 400)
    return str(found)


def setup_channel_workspace(hub: Hub, ch: Channel, workspace: str, bridge: str) -> str:
    """``coding-assistants-claude-channel --setup --workspace <ws>``: write the canonical config
    and merge the Channel server into ``<ws>/.mcp.json``. Returns the ``.mcp.json`` path."""
    workspace = files.canonicalize(workspace)
    config = setup_claude_channel(hub, ch, workspace, bridge)
    mcp_path = os.path.join(workspace, ".mcp.json")
    merged = merge_workspace_mcp_config(mcp_path, config)
    with _io():
        _write(mcp_path, merged)
    return mcp_path


def ensure_claude_channel_setup(hub: Hub, ch: Channel, workspace: str) -> None:
    if workspace_mcp_json_has_channel_server(workspace):
        retarget_channel_bridge(hub, ch, workspace)
        return
    setup_channel_workspace(hub, ch, workspace, bridge_binary(ch))


def _bridge_command(config: object) -> str | None:
    """The Channel entry's ``command`` when it names the bridge executable, else None."""
    entry = v.get(v.get(config, "mcpServers"), CHANNEL_SERVER_KEY)
    command = v.as_str(v.get(entry, "command"))
    if command is None or files.lossy(files.file_name(command) or "") != CHANNEL_BRIDGE_EXECUTABLE:
        return None
    return command


def _is_python_bridge(command: str) -> bool:
    tail = Path(command).parts[-3:]
    # ``claude-channel`` is the directory's old name; a checkout that still has it counts.
    return tail in (("claude", "bin", CHANNEL_BRIDGE_EXECUTABLE), ("claude-channel", "bin", CHANNEL_BRIDGE_EXECUTABLE))


def retarget_channel_bridge(hub: Hub, ch: Channel, workspace: str) -> None:
    """Not in Rust (lane P8 part 3): move an existing workspace to the chosen bridge.

    Only the Channel entry's ``command`` changes, in ``<ws>/.mcp.json`` and in the workspace's
    canonical config, and only when it names the bridge executable and either its file is gone
    or it is the other kind (Rust binary vs Python launcher). Args, other servers and the
    display name stay. A hand-written command, or a working bridge of the chosen kind (from
    another checkout, say), is left alone, and so is a working entry of the other kind when
    the chosen bridge cannot be found (the launch then runs as it did before this lane).
    """
    mcp_path = os.path.join(workspace, ".mcp.json")
    current = _bridge_command(read_mcp_config(mcp_path))
    if current is None:
        return
    wants_python = bridge_choice(ch) == "python"
    working = os.path.isfile(current)
    if working and _is_python_bridge(current) == wants_python:
        return
    try:
        bridge = bridge_binary(ch)
    except JobError:
        if working:  # the chosen bridge is not there: a working entry of the other kind stays
            return
        raise
    canonical = workspace_servers_path(hub, files.canonicalize(workspace))
    for path in (mcp_path, canonical):
        config = read_mcp_config(path)
        command = _bridge_command(config)
        if command is None or command == bridge:
            continue
        config["mcpServers"][CHANNEL_SERVER_KEY]["command"] = files.lossy(bridge)
        with _io():
            _write(path, config)


def command_is_channel_bridge_for(command: str, workspace: str) -> bool:
    """The process is the bridge (by executable name) with ``--workspace <ws>`` exactly.

    The Python launcher runs as ``python3 <path>/coding-assistants-claude-channel ...``, so
    after a Python interpreter the script's name is checked instead.
    """
    parts = command.split()
    if len(parts) > 1 and _PYTHON_INTERPRETER.fullmatch(files.lossy(files.file_name(parts[0]) or "")):
        parts = parts[1:]
    if not parts:
        return False
    name = files.file_name(parts[0])
    if name is None or files.lossy(name).removesuffix(".exe") != CHANNEL_BRIDGE_EXECUTABLE:
        return False
    wanted = files.lossy(workspace)
    args = parts[1:]
    return any(flag == "--workspace" and value == wanted for flag, value in zip(args, args[1:]))


def channel_bridge_pids(ch: Channel, workspace: str) -> list[int]:
    return [pid for pid, command in ch.seams.list_process_lines() if command_is_channel_bridge_for(command, workspace)]


def is_channel_session_live(ch: Channel, workspace: str) -> bool:
    if not channel_bridge_pids(ch, workspace):
        return False
    return find_active_claude_session(list_active_claude_sessions(ch.deps), workspace) is not None


def terminal_exec_prefix(terminal: str) -> tuple[str, ...]:
    return ("--",) if terminal == "gnome-terminal" else ("-e",)


def launch_in_terminal(ch: Channel, workspace: str, command: list[str]) -> int:
    """The first terminal emulator that starts runs ``command`` in ``workspace``; its pid."""
    errors = []
    for terminal in TERMINAL_CANDIDATES:
        try:
            return ch.spawn([terminal, *terminal_exec_prefix(terminal), *command], workspace, ch.deps.env)
        except OSError as err:
            errors.append(f"{terminal}: {v.io_error_text(err)}")
    raise JobError(f"could not find a terminal emulator to launch (tried {', '.join(TERMINAL_CANDIDATES)}): "
                   f"{'; '.join(errors)}", 502)


def launch_claude_channel_session(hub: Hub, ch: Channel, workspace: str) -> int:
    ensure_claude_channel_setup(hub, ch, workspace)
    return launch_in_terminal(ch, workspace, ["sh", "-c", HOLD_OPEN_SCRIPT, "claude", *CLAUDE_ARGS])
