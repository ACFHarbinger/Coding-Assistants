"""Constants for the blender MCP bridge (Rust ``crates/mcp/blender``)."""

from __future__ import annotations

SERVER_NAME = "coding-assistants-mcp-blender"
SERVER_VERSION = "0.1.0"
MEMORY_TOOL = "blender"
DEFAULT_PORT = 9765
APP_LABEL = "Blender"
GATE_FLAG = "--allow-run-python"

TOOL_NAMES = [
    "get_scene_summary",
    "list_objects",
    "create_primitive",
    "delete_object",
    "export_scene",
    "render_still",
]
GATED_TOOL = "run_python"
MEMORY_TOOLS = ["remember", "recall"]
