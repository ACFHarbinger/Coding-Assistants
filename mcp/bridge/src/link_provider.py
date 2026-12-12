"""A provider that forwards every call to its app plugin, with one gated tool.

Ableton, Unity and Unreal share this shape in Rust: a fixed tool list, one
arbitrary-code tool listed only when its ``--allow-...`` flag is given, and
``call`` that sends ``{op, args}`` to the plugin and returns its result.

A server may also carry ``local_tools`` (godot does): tools that run inside the
server process and are never sent to the plugin. They are listed after the link
tools and the gated tool, so the tool list a server had without them stays a prefix.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence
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


@dataclass(frozen=True)
class LocalTool:
    """An in-process tool: its schema and ``call(arguments) -> JSON-able value``.

    ``call`` receives the arguments as they came on the wire (``None`` when absent)
    and signals failure by raising; the reply text is then the exception's message.
    """

    schema: dict[str, Any]
    call: Callable[[Any], Any]


class LinkProvider:
    def __init__(
        self,
        server_name: str,
        version: str,
        tools: list[dict[str, Any]],
        gate: Gate,
        link: AppLink,
        allow_gated: bool,
        local_tools: Sequence[LocalTool] = (),
    ) -> None:
        self.server_name = server_name
        self.version = version
        self._tools = tools
        self.gate = gate
        self.link = link
        self.allow_gated = allow_gated
        self._local = {tool.schema["name"]: tool for tool in local_tools}
        taken = {tool["name"] for tool in tools} | {gate.schema["name"]}
        clash = sorted(taken & self._local.keys())
        if clash or len(self._local) != len(local_tools):
            raise ValueError(f"local tool names clash: {', '.join(clash) or 'duplicate'}")

    def tools(self) -> list[dict[str, Any]]:
        tools = list(self._tools)
        if self.allow_gated:
            tools.append(self.gate.schema)
        tools.extend(tool.schema for tool in self._local.values())
        return tools

    def call(self, name: str, arguments: Any) -> tuple[str, bool]:
        if name == self.gate.schema["name"] and not self.allow_gated:
            return self.gate.disabled, True
        local = self._local.get(name)
        if local is not None:
            try:
                return result_to_text(local.call(arguments)), False
            except Exception as exc:
                return str(exc) or type(exc).__name__, True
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
    local_tools: Sequence[LocalTool] = (),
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
        server_name, version, tools, gate, TcpAppLink(port, app_label), allow_gated,
        local_tools,
    )
    return BridgeServer(WithMemory(provider, MemoryTools(tool, workspace)))
