#!/usr/bin/env python3
"""MCP bridge to a running Ableton Live set.

Ableton automation is the Live Object Model, reached through the MIDI Remote
Script in ``plugins/ableton/``. That script opens a localhost line-JSON TCP
server (default port 9770); this server is its client. Not run against a
live Ableton instance.

    uv run --directory mcp/ableton python src/server.py [--port N] [--allow-run-lom] [--workspace DIR]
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
from tools import RUN_LOM, RUN_LOM_DISABLED, TOOLS

GATE = Gate(schema=RUN_LOM, flag=GATE_FLAG, disabled=RUN_LOM_DISABLED)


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
