"""Shared constants for the godot MCP server."""

from __future__ import annotations

SERVER_NAME = "godot"
MAX_TEXT_CHARS = 4000
MAX_LIST_ITEMS = 200

TOOL_NAMES = [
    "health",
    "toolchain_info",
    "pack_spritesheet",
    "slice_spritesheet",
    "analyze_sprite",
    "gimp_convert",
    "godot_inspect_project",
    "godot_headless_check",
]

CAPABILITIES = [
    "spritesheet-pack",
    "spritesheet-slice",
    "sprite-analysis",
    "gimp-headless-convert",
    "godot-project-inspect",
    "godot-headless-check",
]
