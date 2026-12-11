"""Constants for the godot MCP bridge (Rust ``crates/mcp/godot``)."""

from __future__ import annotations

SERVER_NAME = "coding-assistants-mcp-godot"
SERVER_VERSION = "0.1.0"
MEMORY_TOOL = "godot"
DEFAULT_PORT = 9767
APP_LABEL = "Godot"
GATE_FLAG = "--allow-run-script"

TOOL_NAMES = [
    "get_scene_summary",
    "list_nodes",
    "add_node",
    "delete_node",
    "set_node_property",
    "save_scene",
    "open_scene",
    "list_project_scenes",
]
GATED_TOOL = "run_gdscript"
MEMORY_TOOLS = ["remember", "recall"]
