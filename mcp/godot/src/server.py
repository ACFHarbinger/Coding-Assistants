#!/usr/bin/env python3
"""MCP bridge to a running Godot 4 editor.

Godot is reached through the editor plugin in ``plugins/godot/`` (an
``EditorPlugin`` that opens a localhost line-JSON TCP server, default port
9767); this server is its client, one connection per ``tools/call``. There is
no headless-CLI path, as in the Rust crate. Not run against a live Godot
editor.

    uv run --directory mcp/godot python src/server.py [--port N] [--allow-run-script] [--workspace DIR]
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent
_BRIDGE_SRC = _SRC_DIR.parents[1] / "_bridge" / "src"
for _p in (_SRC_DIR, _BRIDGE_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mcp_bridge.link_provider import Gate, build_link_server
from mcp_bridge.server import BridgeServer

from constants import (
    APP_LABEL,
    DEFAULT_PORT,
    GATE_FLAG,
    MEMORY_TOOL,
    SERVER_NAME,
    SERVER_VERSION,
)
from tools import RUN_GDSCRIPT, RUN_GDSCRIPT_DISABLED, TOOLS

GATE = Gate(schema=RUN_GDSCRIPT, flag=GATE_FLAG, disabled=RUN_GDSCRIPT_DISABLED)


def build(argv: list[str]) -> BridgeServer:
    """The server for these command-line arguments."""
    return build_link_server(
        argv,
        tool=MEMORY_TOOL,
        server_name=SERVER_NAME,
        version=SERVER_VERSION,
        tools=TOOLS,
        gate=GATE,
        default_port=DEFAULT_PORT,
        app_label=APP_LABEL,
    )


if __name__ == "__main__":
    build(sys.argv[1:]).run(transport="stdio")
