"""MCP family: creative-tool bridges, external MCP servers and the MCP client (lane P10).

| Tauri command | Route |
| --- | --- |
| ``creative_tools_status(workspace)`` | ``GET /ca/mcp/creative?workspace=`` |
| ``creative_tools_set_enabled(workspace, key, enabled)`` | ``POST /ca/mcp/creative/set-enabled`` |
| ``creative_tools_reapply(workspace)`` | ``POST /ca/mcp/creative/reapply`` |
| ``creative_tools_codex_snippet(workspace)`` | ``GET /ca/mcp/creative/codex-snippet?workspace=`` |
| ``external_mcp_status(workspace)`` | ``GET /ca/mcp/external?workspace=`` |
| ``external_mcp_set_enabled(workspace, key, enabled)`` | ``POST /ca/mcp/external/set-enabled`` |
| ``external_mcp_reapply(workspace)`` | ``POST /ca/mcp/external/reapply`` |
| ``hub_mcp_client_servers(workspace)`` | ``GET /ca/mcp/client/servers?workspace=`` |
| ``hub_mcp_client_tools(workspace, key)`` | ``GET /ca/mcp/client/tools?workspace=&key=`` |
| ``hub_mcp_client_call(workspace, key, tool, arguments)`` | ``POST /ca/mcp/client/call`` |

All OVERSEER: they write other apps' config files or start a process. Listing tools is a read,
so it is a GET (plan section 5); it is OVERSEER because it starts the server. The codex
snippet is a JSON string, empty when nothing is enabled and found. A relative workspace, a
missing query field or a bad body is 400, an unknown or disabled key 404, an MCP failure 502
and an MCP timeout 504.

Every row needs the Claude Channel registry's ``servers_dir`` and ``workspace_server_name``
(``mcp_config.seams`` imports them from ``src.agents.claude_channel.workspaces``); while that
module is absent, every row answers 501.
"""

from __future__ import annotations

from src.agents.mcp_client import invoke
from src.agents.mcp_config import creative, external
from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.shared.errors import JobError
from src.shared.request import Request


def _query(request: Request, key: str) -> str:
    value = b.query_text(request, key)
    if value is None:
        raise JobError(f"{key} must be a string")
    return value


def _workspace_query(request: Request) -> str:
    return _query(request, "workspace")


def _enabled(data: dict) -> bool:
    value = data.get("enabled")
    if not isinstance(value, bool):
        raise JobError("enabled must be a boolean")
    return value


def creative_tools_status(request: Request) -> dict:
    return creative.status(_workspace_query(request))


def creative_tools_set_enabled(request: Request) -> dict:
    data = b.body(request)
    return creative.set_enabled(b.text(data, "workspace"), b.text(data, "key"), _enabled(data))


def creative_tools_reapply(request: Request) -> dict:
    return creative.reapply(b.text(b.body(request), "workspace"))


def creative_tools_codex_snippet(request: Request) -> str:
    return creative.codex_snippet(_workspace_query(request))


def external_mcp_status(request: Request) -> dict:
    return external.status(_workspace_query(request))


def external_mcp_set_enabled(request: Request) -> dict:
    data = b.body(request)
    return external.set_enabled(b.text(data, "workspace"), b.text(data, "key"), _enabled(data))


def external_mcp_reapply(request: Request) -> dict:
    return external.reapply(b.text(b.body(request), "workspace"))


def hub_mcp_client_servers(request: Request) -> list[dict]:
    return invoke.servers(_workspace_query(request))


def hub_mcp_client_tools(request: Request) -> list[dict]:
    return invoke.tools(_workspace_query(request), _query(request, "key"))


def hub_mcp_client_call(request: Request) -> dict:
    data = b.body_of(request)
    if "arguments" not in data:
        raise JobError("arguments is required")
    return invoke.call(b.text(data, "workspace"), b.text(data, "key"), b.text(data, "tool"), data["arguments"])


ROUTES: tuple[Route, ...] = (
    Route("GET", "/ca/mcp/creative", OVERSEER, creative_tools_status),
    Route("POST", "/ca/mcp/creative/set-enabled", OVERSEER, creative_tools_set_enabled),
    Route("POST", "/ca/mcp/creative/reapply", OVERSEER, creative_tools_reapply),
    Route("GET", "/ca/mcp/creative/codex-snippet", OVERSEER, creative_tools_codex_snippet),
    Route("GET", "/ca/mcp/external", OVERSEER, external_mcp_status),
    Route("POST", "/ca/mcp/external/set-enabled", OVERSEER, external_mcp_set_enabled),
    Route("POST", "/ca/mcp/external/reapply", OVERSEER, external_mcp_reapply),
    Route("GET", "/ca/mcp/client/servers", OVERSEER, hub_mcp_client_servers),
    Route("GET", "/ca/mcp/client/tools", OVERSEER, hub_mcp_client_tools),
    Route("POST", "/ca/mcp/client/call", OVERSEER, hub_mcp_client_call),
)
