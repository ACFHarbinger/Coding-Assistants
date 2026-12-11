"""Constants for the unity MCP bridge (Rust ``crates/mcp/unity``)."""

from __future__ import annotations

SERVER_NAME = "coding-assistants-mcp-unity"
SERVER_VERSION = "0.1.0"
MEMORY_TOOL = "unity"
DEFAULT_PORT = 9769
APP_LABEL = "Unity Editor"
GATE_FLAG = "--allow-menu-exec"

TOOL_NAMES = [
    "get_editor_summary",
    "list_gameobjects",
    "create_gameobject",
    "delete_gameobject",
    "set_transform",
    "add_component",
    "list_assets",
    "save_scene",
]
GATED_TOOL = "execute_menu_item"
MEMORY_TOOLS = ["remember", "recall"]
