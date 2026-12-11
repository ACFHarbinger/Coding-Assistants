#!/usr/bin/env python3
"""MCP bridge for OpenToonz.

OpenToonz has no scripting API and no plugin IPC, so this server does not talk
to a running instance. ``scene_info`` parses a ``.tnz`` scene file directly and
``render`` is a best-effort passthrough to ``<opentoonz> <args>`` (gated behind
``--allow-render``). Not run against a real OpenToonz.

    uv run --directory mcp/opentoonz python src/server.py [--opentoonz BIN] [--allow-render] [--workspace DIR]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

_SRC_DIR = Path(__file__).resolve().parent
_BRIDGE_SRC = _SRC_DIR.parents[1] / "_bridge" / "src"
for _p in (_SRC_DIR, _BRIDGE_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mcp_bridge.app_link import LinkError, result_to_text
from mcp_bridge.memory import MemoryTools
from mcp_bridge.server import BridgeServer, WithMemory, ignore_argument

from constants import (
    DEFAULT_BIN,
    MEMORY_TOOL,
    RENDER_FLAG,
    SERVER_NAME,
    SERVER_VERSION,
)
from link import OpenToonzLink
from tools import TOOLS


class OpenToonzProvider:
    """Both tools are always listed; ``render`` refuses itself without the flag."""

    server_name = SERVER_NAME
    version = SERVER_VERSION

    def __init__(self, link: OpenToonzLink) -> None:
        self.link = link

    def tools(self) -> list[dict[str, Any]]:
        return list(TOOLS)

    def call(self, name: str, arguments: Any) -> tuple[str, bool]:
        try:
            return result_to_text(self.link.request(name, arguments)), False
        except LinkError as exc:
            return str(exc), True


def build(argv: list[str]) -> BridgeServer:
    """The server for these command-line arguments (Rust ``run``)."""
    binary = DEFAULT_BIN
    allow_render = False
    workspace = os.environ.get("CA_MCP_WORKSPACE")
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--opentoonz":
            i += 1
            if i < len(argv):
                binary = argv[i]
        elif arg == RENDER_FLAG:
            allow_render = True
        elif arg == "--workspace":
            i += 1
            workspace = argv[i] if i < len(argv) else None
        else:
            ignore_argument(arg)
        i += 1
    provider = OpenToonzProvider(OpenToonzLink(binary, allow_render))
    return BridgeServer(WithMemory(provider, MemoryTools(MEMORY_TOOL, workspace)))


if __name__ == "__main__":
    build(sys.argv[1:]).run(transport="stdio")
