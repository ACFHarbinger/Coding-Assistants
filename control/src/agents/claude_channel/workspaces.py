"""Claude Channel workspace registry (``bridge/channels/claude/workspaces.rs``).

Every workspace set up for the Channel bridge has a canonical MCP config at
``<hub data dir>/servers/<dir name>-<sha256 prefix>.mcp.json`` carrying ``_workspace`` and
``_display_name``. ``global.mcp.json`` beside them is a base layer merged into each effective
config. The workspace's own ``.mcp.json`` is never edited here except by ``setup``
(``crates/claude`` ``--setup``).
"""

from __future__ import annotations

import hashlib
import os
from contextlib import contextmanager

from src.agents.harness.capture import files
from src.agents.harness.capture.seams import require
from src.agents.providers import values as v
from src.agents.store.errors import StoreError, invalid, not_found
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_fixture_text
from src.agents.store.text import trim
from src.agents.claude_channel.context import Channel

SERVERS_SUBDIR = "servers"
GLOBAL_SERVERS_FILE = "global.mcp.json"
CHANNEL_SERVER_KEY = "coding-assistants-channel"
CLAUDE_AGENT_ID = "claude"


@contextmanager
def _io():
    """``std::io::Error`` -> ``HubError::Io``."""
    try:
        yield
    except OSError as err:
        raise StoreError("io", v.io_error_text(err)) from err


def servers_dir(hub: Hub) -> str:
    return os.path.join(str(hub.data_dir), SERVERS_SUBDIR)


def global_servers_path(hub: Hub) -> str:
    return os.path.join(servers_dir(hub), GLOBAL_SERVERS_FILE)


def _name_or(workspace: str, fallback: str) -> str:
    name = files.file_name(workspace)
    return files.lossy(name) if name else fallback


def workspace_server_name(workspace: str) -> str:
    """``<dir name or "workspace">-<first 4 bytes of sha256(workspace) as hex>``."""
    digest = hashlib.sha256(files.lossy(workspace).encode("utf-8")).digest()
    return f"{_name_or(workspace, 'workspace')}-{digest[:4].hex()}"


def workspace_servers_path(hub: Hub, workspace: str) -> str:
    return os.path.join(servers_dir(hub), f"{workspace_server_name(workspace)}.mcp.json")


def read_mcp_config(path: str) -> object:
    """The file's JSON, or ``{"mcpServers": {}}`` when it is missing or unreadable."""
    try:
        with open(path, "rb") as handle:
            raw = handle.read().decode("utf-8")
        return v.loads(raw)
    except (OSError, ValueError):
        return {"mcpServers": {}}


def _set(config: object, key: str, value: object) -> dict:
    """``config[key] = value`` (serde_json turns ``null`` into an object; anything else panics)."""
    if config is None:
        config = {}
    if not isinstance(config, dict):
        raise invalid(f"cannot index into a non-object MCP config to set {key}")
    config[key] = value
    return config


def merge_mcp_configs(base: object, addition: object) -> dict:
    """``base`` with every ``mcpServers`` entry of ``addition`` inserted (or replaced)."""
    merged = dict(_set(base, "mcpServers", v.get(base, "mcpServers")))
    servers = merged["mcpServers"]
    merged["mcpServers"] = dict(servers) if isinstance(servers, dict) else {}
    source = v.get(addition, "mcpServers")
    if isinstance(source, dict):
        merged["mcpServers"].update(source)
    return merged


def channel_server_entry(bridge_binary: str, workspace: str) -> dict:
    return {"mcpServers": {CHANNEL_SERVER_KEY: {
        "command": files.lossy(bridge_binary), "args": ["--workspace", files.lossy(workspace)]}}}


def default_display_name(workspace: str) -> str:
    return _name_or(workspace, files.lossy(workspace))


def setup_claude_channel(hub: Hub, ch: Channel, workspace: str, bridge_binary: str) -> dict:
    """Register the workspace as a managed Claude session, write its canonical config and
    return the effective one (global base + the Channel server)."""
    if not workspace.startswith("/"):
        raise invalid("Claude Channel setup requires an absolute workspace")
    label = f"channel:{int(ch.deps.clock())}"
    ch.seams.register_managed_harness_session(hub, CLAUDE_AGENT_ID, files.lossy(workspace), label, ch.own_pid())
    with _io():
        os.makedirs(servers_dir(hub), exist_ok=True)
        global_path = global_servers_path(hub)
        if not os.path.exists(global_path):
            _write(global_path, {"mcpServers": {}})
        canonical = channel_server_entry(bridge_binary, workspace)
        canonical["_workspace"] = files.lossy(workspace)
        canonical["_display_name"] = default_display_name(workspace)
        _write(workspace_servers_path(hub, workspace), canonical)
    return merge_mcp_configs(read_mcp_config(global_path), canonical)


def _write(path: str, value: object) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(to_fixture_text(value))


def merge_workspace_mcp_config(path: str, addition: object) -> dict:
    """``crates/claude`` ``merge_mcp_config``: keep every server the owner already had."""
    return merge_mcp_configs(read_mcp_config(path), addition)


def list_channel_workspaces(hub: Hub) -> list[dict]:
    """``[{workspace, display_name}]`` for every canonical config, by display name."""
    directory = servers_dir(hub)
    if not os.path.exists(directory):
        return []
    found = []
    with _io():
        names = [entry.name for entry in os.scandir(directory)]
    for name in names:
        if name == GLOBAL_SERVERS_FILE or v.extension(name) != "json":
            continue
        config = read_mcp_config(os.path.join(directory, name))
        workspace = v.as_str(v.get(config, "_workspace"))
        if workspace is None:
            continue
        display = v.as_str(v.get(config, "_display_name"))
        found.append({"workspace": workspace, "display_name": display if display is not None else workspace})
    found.sort(key=lambda row: row["display_name"])
    return found


def rename_channel_workspace(hub: Hub, workspace: str, display_name: str) -> None:
    display_name = trim(display_name)
    if not display_name:
        raise invalid("Channel workspace display name must not be empty")
    path = workspace_servers_path(hub, workspace)
    if not os.path.exists(path):
        raise not_found(f"no Channel configuration for {files.lossy(workspace)}")
    config = _set(read_mcp_config(path), "_display_name", display_name)
    with _io():
        _write(path, config)


def delete_channel_workspace(hub: Hub, ch: Channel, workspace: str) -> None:
    """Remove the canonical config and downgrade a registration back to ``observed``."""
    key = files.lossy(workspace)
    registration = ch.seams.get_harness_session(hub, CLAUDE_AGENT_ID, key)
    if registration is not None:  # Not in Rust: refuse before deleting what we could not downgrade.
        require(ch.seams, "register_harness_session")
    path = workspace_servers_path(hub, workspace)
    with _io():
        if os.path.exists(path):
            os.remove(path)
    if registration is not None:
        ch.seams.register_harness_session(hub, CLAUDE_AGENT_ID, key, registration["disk_session_id"],
                                          registration.get("leader_socket"))
