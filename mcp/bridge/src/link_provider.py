"""A provider that forwards every call to its app plugin, with one gated tool.

Ableton, Unity and Unreal share this shape in Rust: a fixed tool list, one
arbitrary-code tool listed only when its ``--allow-...`` flag is given, and
``call`` that sends ``{op, args}`` to the plugin and returns its result.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from app_link import AppLink, LinkError, TcpAppLink, result_to_text
from memory import MemoryTools
from bridge_server import BridgeServer, WithMemory, ignore_argument, parse_port


@dataclass(frozen=True)
class Gate:
    """The gated tool: its schema, the flag that lists it, and the refusal text."""

    schema: dict[str, Any]
    flag: str
    disabled: str


class LinkProvider:
    def __init__(
        self,
        server_name: str,
        version: str,
        tools: list[dict[str, Any]],
        gate: Gate,
        link: AppLink,
        allow_gated: bool,
    ) -> None:
        self.server_name = server_name
        self.version = version
        self._tools = tools
        self.gate = gate
        self.link = link
        self.allow_gated = allow_gated

    def tools(self) -> list[dict[str, Any]]:
        tools = list(self._tools)
        if self.allow_gated:
            tools.append(self.gate.schema)
        return tools

    def call(self, name: str, arguments: Any) -> tuple[str, bool]:
        if name == self.gate.schema["name"] and not self.allow_gated:
            return self.gate.disabled, True
        try:
            return result_to_text(self.link.request(name, arguments)), False
        except LinkError as exc:
            return str(exc), True


def build_link_server(
    argv: list[str],
    *,
    tool: str,
    server_name: str,
    version: str,
    tools: list[dict[str, Any]],
    gate: Gate,
    default_port: int,
    app_label: str,
) -> BridgeServer:
    """Parse ``--port``, the gate flag and ``--workspace`` as the Rust ``run`` does."""
    port = default_port
    allow_gated = False
    workspace = os.environ.get("CA_MCP_WORKSPACE")
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--port":
            i += 1
            port = parse_port(argv[i] if i < len(argv) else None, default_port)
        elif arg == gate.flag:
            allow_gated = True
        elif arg == "--workspace":
            i += 1
            workspace = argv[i] if i < len(argv) else None
        else:
            ignore_argument(arg)
        i += 1
    provider = LinkProvider(
        server_name, version, tools, gate, TcpAppLink(port, app_label), allow_gated
    )
    return BridgeServer(WithMemory(provider, MemoryTools(tool, workspace)))
