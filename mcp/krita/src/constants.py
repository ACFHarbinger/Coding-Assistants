"""Constants for the krita MCP bridge (Rust ``crates/mcp/krita``)."""

from __future__ import annotations

SERVER_NAME = "coding-assistants-mcp-krita"
SERVER_VERSION = "0.1.0"
MEMORY_TOOL = "krita"
DEFAULT_PORT = 9766
APP_LABEL = "Krita"
GATE_FLAG = "--allow-run-python"

TOOL_NAMES = [
    "get_document_summary",
    "list_layers",
    "create_document",
    "create_paint_layer",
    "set_layer_visible",
    "set_layer_opacity",
    "export_document",
]
GATED_TOOL = "run_python"
MEMORY_TOOLS = ["remember", "recall"]
