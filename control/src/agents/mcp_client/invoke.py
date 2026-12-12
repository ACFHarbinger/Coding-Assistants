"""Human-launched MCP tool calls (``src-tauri/src/commands/mcp_invoke.rs``).

Only servers enabled for the workspace can be reached: the external registry's, then the
creative bridges whose binary resolves. An external server with an API key gets that one
variable from ``secret.resolve`` in the child's environment; the value never reaches a reply,
an error, the audit or a log. Every ``tools/call`` that was attempted writes one approved
``mcp.invoke`` audit row with metadata only (no arguments, no results), whether the call worked
or not; a failed audit write is noted on stderr and the call's result is kept.
"""

from __future__ import annotations

import sys
import time

from src.agents import mcp_client, secret
from src.agents.mcp_config import McpServerEntry, creative, external, registry
from src.agents.routes._body import with_hub
from src.agents.store import open_hub
from src.agents.store.audit import record_audit_event, set_audit_status
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.shared.errors import JobError

NOT_ENABLED = "MCP server `{key}` is not enabled for this workspace (Settings → External MCP / Creative Tools)"


def enabled_servers(workspace: str) -> list[tuple[dict, McpServerEntry]]:
    """``(McpInvokeServer row, entry)`` for each reachable server, external first."""

    def keys(hub: Hub) -> tuple[list[str], list[str]]:
        return external.enabled_keys(hub, workspace), creative.enabled_keys(hub, workspace)

    external_keys, creative_keys = with_hub(keys)
    out: list[tuple[dict, McpServerEntry]] = []
    for key in external_keys:
        spec = external.server(key)
        if spec is None:
            continue
        entry = external.entry_for(spec)
        if entry.url is not None:
            continue  # remote servers are for the agent CLIs; this app does no OAuth and calls no hosted tool
        out.append((_row(spec.key, spec.display_name, "external", entry), entry))
    for key in creative_keys:
        tool = creative.tool(key)
        if tool is None:
            continue
        path = creative.resolve(tool)
        if path is None:
            continue
        entry = creative.entry_for(tool, str(path))
        out.append((_row(tool.key, tool.display_name, "creative", entry), entry))
    return out


def _row(key: str, display_name: str, kind: str, entry: McpServerEntry) -> dict:
    return {"key": key, "displayName": display_name, "kind": kind, "command": entry.command,
            "args": list(entry.args)}


def lookup_entry(workspace: str, key: str) -> McpServerEntry:
    for row, entry in enabled_servers(workspace):
        if row["key"] == key:
            return entry
    raise JobError(NOT_ENABLED.format(key=key), 404)


def extra_env_for(key: str) -> dict[str, str]:
    """The API key an external server reads, from the vault or the environment; else nothing."""
    spec = external.server(key)
    if spec is None or spec.auth.kind != "api_key" or spec.auth.env_var is None:
        return {}
    value = secret.resolve(spec.auth.env_var)
    if value is None or value.is_empty():
        return {}
    return {spec.auth.env_var: value.expose()}


def invoke_process_json(workspace: str, server: str, tool: str, outcome: str, duration_ms: int) -> str:
    return to_compact({"kind": "mcp.invoke", "server": server, "tool": tool, "workspace": workspace,
                       "actor": "human", "outcome": outcome, "duration_ms": duration_ms})


def record_invoke(workspace: str, server: str, tool: str, outcome: str, duration_ms: int) -> None:
    payload = invoke_process_json(workspace, server, tool, outcome, duration_ms)
    with open_hub() as hub:
        event = record_audit_event(hub, workspace, workspace, "mcp.invoke", payload, None)
        set_audit_status(hub.conn, event["id"], "approved")


# ---------------------------------------------------------------------------- the commands


def servers(workspace: str) -> list[dict]:
    """``hub_mcp_client_servers``."""
    registry.require_absolute(workspace)
    return [row for row, _ in enabled_servers(workspace)]


def tools(workspace: str, key: str, timeout: float = mcp_client.INIT_TIMEOUT) -> list[dict]:
    """``hub_mcp_client_tools``: spawn the server and list its tools."""
    registry.require_absolute(workspace)
    entry = lookup_entry(workspace, key)
    return mcp_client.list_tools(entry, extra_env_for(key), timeout)


def call(workspace: str, key: str, tool: str, arguments: object,
         timeout: float = mcp_client.CALL_TIMEOUT) -> dict:
    """``hub_mcp_client_call``: spawn, call one tool, audit the attempt, answer ``{is_error, text}``."""
    registry.require_absolute(workspace)
    entry = lookup_entry(workspace, key)
    started = time.monotonic()
    result: mcp_client.McpCallResult | None = None
    failure: JobError | None = None
    try:
        result = mcp_client.call_tool(entry, extra_env_for(key), tool, arguments, timeout)
    except JobError as err:
        failure = err
    duration_ms = int((time.monotonic() - started) * 1000)
    outcome = "error" if result is None else "tool_error" if result.is_error else "ok"
    try:
        record_invoke(workspace, key, tool, outcome, duration_ms)
    except Exception:  # noqa: BLE001 — the tool already ran; its result stands
        print("MCP invoke audit could not be recorded", file=sys.stderr)
    if failure is not None:
        raise failure
    assert result is not None
    return result.to_json()
