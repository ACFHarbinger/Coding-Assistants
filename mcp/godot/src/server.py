#!/usr/bin/env python3
"""MCP server for Godot 4: the editor plugin's tools plus Rogue Play's godot tools.

The editor tools reach Godot through the plugin in ``plugins/godot/`` (an
``EditorPlugin`` that opens a localhost line-JSON TCP server, default port
9767); this server is its client, one connection per ``tools/call``. Not run
against a live Godot editor. Rogue Play's tools (spritesheets, GIMP conversion,
project inspection and headless checks) run inside this process and never use
the plugin.

    uv run --directory mcp/godot python src/server.py [--port N] [--allow-run-script] [--workspace DIR]
"""

from __future__ import annotations

import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent
_BRIDGE_SRC = _SRC_DIR.parents[1] / "bridge" / "src"
for _p in (_SRC_DIR, _BRIDGE_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from link_provider import Gate, build_link_server
from bridge_server import BridgeServer

from constants import (
    APP_LABEL,
    DEFAULT_PORT,
    GATE_FLAG,
    MEMORY_TOOL,
    SERVER_NAME,
    SERVER_VERSION,
)
from local_tools import project_tools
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
        local_tools=project_tools(),
    )


if __name__ == "__main__":
    build(sys.argv[1:]).run(transport="stdio")
