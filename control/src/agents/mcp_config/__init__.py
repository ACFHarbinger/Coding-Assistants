"""App-managed MCP server entries in other CLIs' config files (``crates/hub/src/mcp/mod.rs``).

| Client | File | Shape |
| --- | --- | --- |
| Claude | ``<workspace>/.mcp.json`` | ``mcpServers.<key> = {command, args}`` |
| Gemini | ``<workspace>/.gemini/settings.json`` | the same ``mcpServers`` shape |
| Codex | ``~/.codex/config.toml`` | ``[mcp_servers.<key>]``; only ever a snippet, never written |
| opencode | ``<workspace>/opencode.json`` | ``mcp.<key> = {type: "local", command: [cmd, *args], enabled}`` |

The JSON renders parse the existing file as ``serde_json`` does (anything it refuses is
replaced by an empty config, as in Rust) and write serde's pretty form: keys sorted, two-space
indent, trailing newline. Keys the caller owns and did not pass are removed; every other key
survives. ``creative`` and ``external`` are the two registries; ``seams`` holds the functions
other lanes own.
"""

from __future__ import annotations

from typing import NamedTuple

from src.agents import serde_json
from src.agents.mcp_config import codex_merge, codex_toml
from src.agents.store.jsontext import to_fixture_text

CLAUDE = "claude"
GEMINI = "gemini"
CODEX = "codex"
OPENCODE = "opencode"

WORKSPACE_CONFIG = {CLAUDE: ".mcp.json", GEMINI: ".gemini/settings.json", OPENCODE: "opencode.json"}
HOME_CONFIG = {CODEX: ".codex/config.toml"}
# Codex is left out on purpose: its config is user-global, so a per-workspace toggle never writes it.
WORKSPACE_CLIENTS = (CLAUDE, GEMINI, OPENCODE)


class McpServerEntry(NamedTuple):
    """One app-managed server in neutral form; ``key`` is the map key in every client."""

    key: str
    command: str
    args: tuple[str, ...] = ()
    url: str | None = None  # a remote (streamable HTTP) server: no command, the client signs in itself

    def to_json(self) -> dict:
        row = {"key": self.key, "command": self.command, "args": list(self.args)}
        if self.url is not None:
            row["url"] = self.url
        return row


def workspace_relative_config_path(client: str) -> str | None:
    return WORKSPACE_CONFIG.get(client)


def home_relative_config_path(client: str) -> str | None:
    return HOME_CONFIG.get(client)


def _mcp_servers_shape(entries: list[McpServerEntry], client: str = CLAUDE) -> dict:
    """``mcpServers`` rows. A remote entry is Claude's ``{"type": "http", "url"}`` or Gemini's ``{"httpUrl"}``;
    neither carries a token (each client keeps its own OAuth sign-in)."""

    def row(e: McpServerEntry) -> dict:
        if e.url is None:
            return {"command": e.command, "args": list(e.args)}
        return {"httpUrl": e.url} if client == GEMINI else {"type": "http", "url": e.url}

    return {"mcpServers": {e.key: row(e) for e in entries}}


def _opencode_shape(entries: list[McpServerEntry]) -> dict:
    def row(e: McpServerEntry) -> dict:
        if e.url is not None:
            return {"type": "remote", "url": e.url, "enabled": True}
        return {"type": "local", "command": [e.command, *e.args], "enabled": True}

    return {"mcp": {e.key: row(e) for e in entries}}


def _parse_or(existing: str, fallback: dict) -> object:
    try:
        return serde_json.loads(existing)
    except ValueError:
        return fallback


def _prune(base: object, object_key: str, keys: list[str]) -> None:
    if keys and isinstance(base, dict) and isinstance(base.get(object_key), dict):
        for key in keys:
            base[object_key].pop(key, None)


def _merge(base: object, addition: dict, object_key: str) -> dict:
    """``merge_json_map``: ``addition``'s entries over ``base``'s, keeping every other key."""
    merged = dict(base) if isinstance(base, dict) else {}
    if not isinstance(merged.get(object_key), dict):
        merged[object_key] = {}
    target = dict(merged[object_key])
    target.update(addition.get(object_key, {}))
    merged[object_key] = target
    return merged


def render_merged(client: str, entries: list[McpServerEntry], existing_config: str) -> str:
    """Add or overwrite ``entries`` on top of ``existing_config``; never removes."""
    return render_replacing(client, [], entries, existing_config)


def render_replacing(client: str, owned_keys: list[str], entries: list[McpServerEntry],
                     existing_config: str) -> str:
    """Drop each owned key not in ``entries``, then merge ``entries``. Idempotent."""
    entry_keys = {e.key for e in entries}
    to_remove = [key for key in owned_keys if key not in entry_keys]
    if client in (CLAUDE, GEMINI):
        base = _parse_or(existing_config, {"mcpServers": {}})
        _prune(base, "mcpServers", to_remove)
        return to_fixture_text(_merge(base, _mcp_servers_shape(entries, client), "mcpServers"))
    if client == OPENCODE:
        base = _parse_or(existing_config, {"mcp": {}})
        _prune(base, "mcp", to_remove)
        return to_fixture_text(_merge(base, _opencode_shape(entries), "mcp"))
    if client == CODEX:
        return codex_merge.render(entries, codex_merge.prune(existing_config, to_remove))
    raise ValueError(f"unknown MCP client {client!r}")
