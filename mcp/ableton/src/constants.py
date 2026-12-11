"""Constants for the ableton MCP bridge (Rust ``crates/mcp/ableton``)."""

from __future__ import annotations

SERVER_NAME = "coding-assistants-mcp-ableton"
SERVER_VERSION = "0.1.0"
MEMORY_TOOL = "ableton"
DEFAULT_PORT = 9770
APP_LABEL = "Ableton Live"
GATE_FLAG = "--allow-run-lom"

TOOL_NAMES = [
    "get_song_summary",
    "list_tracks",
    "list_scenes",
    "fire_clip",
    "fire_scene",
    "set_tempo",
    "create_midi_track",
    "set_track_name",
]
GATED_TOOL = "run_lom"
MEMORY_TOOLS = ["remember", "recall"]
