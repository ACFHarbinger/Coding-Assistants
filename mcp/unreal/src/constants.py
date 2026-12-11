"""Constants for the unreal MCP bridge (Rust ``crates/mcp/unreal``)."""

from __future__ import annotations

SERVER_NAME = "coding-assistants-mcp-unreal"
SERVER_VERSION = "0.1.0"
MEMORY_TOOL = "unreal"
DEFAULT_PORT = 9768
APP_LABEL = "Unreal Editor"
GATE_FLAG = "--allow-run-python"

TOOL_NAMES = [
    "get_editor_summary",
    "list_actors",
    "spawn_actor",
    "destroy_actor",
    "set_actor_transform",
    "list_assets",
    "save_level",
]
GATED_TOOL = "run_python"
MEMORY_TOOLS = ["remember", "recall"]
