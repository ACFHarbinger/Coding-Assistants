"""Rogue Play's krita tools, served in-process beside the editor tools.

``project_server.mcp`` is RP's FastMCP instance. The merged server never runs it: its tool list gives
the names, descriptions and input schemas RP's server advertises, and its tools
check arguments and run the functions as FastMCP would. The reply text is made by the bridge.
"""

from __future__ import annotations

import asyncio
from typing import Any

from link_provider import LocalTool
from project_server import mcp


def _runner(name: str):
    """``call(arguments)`` for one FastMCP tool: validates, runs, returns the raw result."""

    def call(arguments: Any) -> Any:
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            raise ValueError(f"{name} takes an object of arguments")
        # FastMCP raises ToolError("Error executing tool <name>: ...") for bad arguments
        # or a raised error; its text is the tool error text.
        return asyncio.run(mcp._tool_manager.get_tool(name).run(arguments))

    return call


def project_tools() -> list[LocalTool]:
    """RP's tools in RP's registration order."""
    listed = asyncio.run(mcp.list_tools())
    return [
        LocalTool(
            {
                "name": tool.name,
                "description": tool.description,
                "inputSchema": tool.inputSchema,
            },
            _runner(tool.name),
        )
        for tool in listed
    ]
