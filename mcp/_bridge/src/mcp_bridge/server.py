"""FastMCP shell that serves a provider's Rust-shaped tools verbatim.

``@mcp.tool()`` derives schemas from Python signatures and wraps every error
in its own text, so these bridges do not use it. ``BridgeServer`` keeps
FastMCP's stdio transport and session handling, lists the provider's schema
dicts as they are, and answers ``tools/call`` itself:

- an empty name is JSON-RPC error -32602 and an unknown name -32601
  (protocol faults, as in Rust ``mcp_core``);
- a provider result becomes one text block, with ``isError`` set on failure;
  an exception the provider did not turn into a result is a tool error too,
  and text is made UTF-8 safe as Rust's lossy path display would.

Stdio goes through ``transport.Lockstep`` so requests are answered one at a
time, in order, before EOF ends the server.
"""

from __future__ import annotations

import sys
from io import TextIOWrapper
from typing import Any, Protocol

import anyio
from mcp import types
from mcp.server.fastmcp import FastMCP
from mcp.server.stdio import stdio_server
from mcp.shared.exceptions import McpError

from . import serde_text
from .memory import MemoryTools
from .transport import Lockstep


class Provider(Protocol):
    server_name: str
    version: str

    def tools(self) -> list[dict[str, Any]]:
        """Schema dicts ``{name, description, inputSchema}`` in list order."""

    def call(self, name: str, arguments: Any) -> tuple[str, bool]:
        """Run one tool: ``(text, is_error)``. ``arguments`` may be ``None``."""


class WithMemory:
    """A provider plus ``remember``/``recall`` (Rust ``MemoryProvider``)."""

    def __init__(self, provider: Provider, memory: MemoryTools) -> None:
        self.provider = provider
        self.memory = memory
        self.server_name = provider.server_name
        self.version = provider.version

    def tools(self) -> list[dict[str, Any]]:
        return [*self.provider.tools(), *self.memory.tools()]

    def call(self, name: str, arguments: Any) -> tuple[str, bool]:
        handled = self.memory.call(name, arguments)
        return handled if handled is not None else self.provider.call(name, arguments)


class BridgeServer(FastMCP):
    """FastMCP over stdio with hand-written schemas and Rust error codes."""

    def __init__(self, provider: Provider) -> None:
        self.provider = provider
        self.lockstep = Lockstep()
        super().__init__(provider.server_name, log_level="WARNING")
        self._mcp_server.version = provider.version

    async def run_stdio_async(self) -> None:
        stdin = anyio.wrap_file(sys.stdin.buffer)
        stdout = anyio.wrap_file(TextIOWrapper(sys.stdout.buffer, encoding="utf-8"))
        async with stdio_server(
            stdin=self.lockstep.lines(stdin),  # type: ignore[arg-type]
            stdout=self.lockstep.watch(stdout),  # type: ignore[arg-type]
        ) as (read_stream, write_stream):
            await self._mcp_server.run(
                read_stream, write_stream, self._mcp_server.create_initialization_options()
            )

    def _setup_handlers(self) -> None:
        lowlevel = self._mcp_server
        lowlevel.list_tools()(self.list_tools)
        lowlevel.request_handlers[types.CallToolRequest] = self._handle_call

    async def list_tools(self) -> list[types.Tool]:
        return [
            types.Tool(
                name=tool["name"],
                description=tool.get("description"),
                inputSchema=tool["inputSchema"],
            )
            for tool in self.provider.tools()
        ]

    async def _handle_call(self, request: types.CallToolRequest) -> types.ServerResult:
        request_id = self._mcp_server.request_context.request_id
        arguments = self.lockstep.arguments.pop(request_id, request.params.arguments)
        name = request.params.name
        if not name:
            raise McpError(
                types.ErrorData(code=-32602, message="tools/call requires a params.name")
            )
        if not any(tool["name"] == name for tool in self.provider.tools()):
            raise McpError(types.ErrorData(code=-32601, message=f"unknown tool {name}"))
        try:
            text, is_error = await anyio.to_thread.run_sync(self.provider.call, name, arguments)
        except Exception as exc:  # Rust would have panicked; keep serving instead
            text, is_error = f"internal error: {exc}", True
        return types.ServerResult(
            types.CallToolResult(
                content=[types.TextContent(type="text", text=serde_text.lossy(text))],
                isError=is_error,
            )
        )


def parse_port(raw: str | None, default: int) -> int:
    """``str::parse::<u16>``; warn and fall back to ``default`` when it fails."""
    text = raw or ""
    digits = text[1:] if text.startswith("+") else text
    if digits and digits.isascii() and digits.isdigit() and int(digits) <= 0xFFFF:
        return int(digits)
    print(f"--port needs a u16; using {default}", file=sys.stderr)
    return default


def ignore_argument(arg: str) -> None:
    print(f"ignoring unknown argument {arg}", file=sys.stderr)
