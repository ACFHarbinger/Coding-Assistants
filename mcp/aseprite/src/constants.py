"""Constants for the aseprite MCP bridge (Rust ``crates/mcp/aseprite``)."""

from __future__ import annotations

SERVER_NAME = "coding-assistants-mcp-aseprite"
SERVER_VERSION = "0.1.0"
MEMORY_TOOL = "aseprite"
APP_LABEL = "Aseprite"
DEFAULT_BIN = "aseprite"
SCRIPT_RELATIVE = "plugins/aseprite/dispatch.lua"
GATE_FLAG = "--allow-apply-script"
# Rust waits for Aseprite without a limit; RP's server contract wants one.
RUN_TIMEOUT_SECS = 600

TOOL_NAMES = [
    "sprite_info",
    "list_layers",
    "export",
    "resize",
    "export_spritesheet",
    "get_palette",
]
GATED_TOOL = "apply_script"
MEMORY_TOOLS = ["remember", "recall"]
