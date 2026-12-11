#!/usr/bin/env python3
"""MCP bridge to Aseprite.

Aseprite has no live session and no socket; its automation surface is
batch-mode Lua. Each ``tools/call`` runs ``plugins/aseprite/dispatch.lua``
in a fresh ``aseprite -b`` and reads the one JSON line it prints. Every tool
works on a sprite file path.

    uv run --directory mcp/aseprite python src/server.py [--aseprite BIN] [--script dispatch.lua] [--allow-apply-script] [--workspace DIR]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parent
_BRIDGE_SRC = _SRC_DIR.parents[1] / "_bridge" / "src"
for _p in (_SRC_DIR, _BRIDGE_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mcp_bridge.link_provider import Gate, LinkProvider
from mcp_bridge.memory import MemoryTools
from mcp_bridge.server import BridgeServer, WithMemory, ignore_argument

from constants import (
    DEFAULT_BIN,
    GATE_FLAG,
    MEMORY_TOOL,
    SCRIPT_RELATIVE,
    SERVER_NAME,
    SERVER_VERSION,
)
from runner import CliAsepriteLink
from tools import APPLY_SCRIPT, APPLY_SCRIPT_DISABLED, TOOLS

GATE = Gate(schema=APPLY_SCRIPT, flag=GATE_FLAG, disabled=APPLY_SCRIPT_DISABLED)


def default_script_path() -> str:
    """The repo's ``plugins/aseprite/dispatch.lua``, else that path relative to the cwd.

    Rust looks beside its own binary first; a Python server has no binary,
    so it looks in the checkout it runs from.
    """
    in_repo = _SRC_DIR.parents[2] / SCRIPT_RELATIVE
    return str(in_repo) if in_repo.is_file() else SCRIPT_RELATIVE


def build(argv: list[str]) -> BridgeServer:
    """The server for these command-line arguments (Rust ``run``)."""
    binary = DEFAULT_BIN
    script: str | None = None
    allow_apply_script = False
    workspace = os.environ.get("CA_MCP_WORKSPACE")
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--aseprite":
            i += 1
            if i < len(argv):
                binary = argv[i]
        elif arg == "--script":
            i += 1
            script = argv[i] if i < len(argv) else None
        elif arg == GATE_FLAG:
            allow_apply_script = True
        elif arg == "--workspace":
            i += 1
            workspace = argv[i] if i < len(argv) else None
        else:
            ignore_argument(arg)
        i += 1
    link = CliAsepriteLink(binary, script if script is not None else default_script_path())
    provider = LinkProvider(SERVER_NAME, SERVER_VERSION, TOOLS, GATE, link, allow_apply_script)
    return BridgeServer(WithMemory(provider, MemoryTools(MEMORY_TOOL, workspace)))


if __name__ == "__main__":
    build(sys.argv[1:]).run(transport="stdio")
