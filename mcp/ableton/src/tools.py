"""Tool schemas, verbatim from Rust ``crates/mcp/ableton/src/lib.rs``."""

from __future__ import annotations

from typing import Any

_INDEX = {"type": "integer", "minimum": 0}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_song_summary",
        "description": "Live Set overview: name, tempo (BPM), time signature, playing state, track and scene counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_tracks",
        "description": "Session tracks as [{ index, name, kind, mute, solo, arm }]. `kind` is midi / audio / group / other. Use `index` with the other track tools.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_scenes",
        "description": "Scenes as [{ index, name, clip_count }]. `index` is what `fire_scene` / `fire_clip` expect.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "fire_clip",
        "description": "Launch the clip slot at (track_index, scene_index). Empty armed slots start recording.",
        "inputSchema": {
            "type": "object",
            "properties": {"track_index": _INDEX, "scene_index": _INDEX},
            "required": ["track_index", "scene_index"],
        },
    },
    {
        "name": "fire_scene",
        "description": "Launch every clip in a scene by index (Session View scene launch).",
        "inputSchema": {
            "type": "object",
            "properties": {"scene_index": _INDEX},
            "required": ["scene_index"],
        },
    },
    {
        "name": "set_tempo",
        "description": "Set the Live Set tempo in BPM (20–999).",
        "inputSchema": {
            "type": "object",
            "properties": {"bpm": {"type": "number", "minimum": 20, "maximum": 999}},
            "required": ["bpm"],
        },
    },
    {
        "name": "create_midi_track",
        "description": "Create a MIDI track at the end of the session. Optional `name`. Returns { index, name }.",
        "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}}},
    },
    {
        "name": "set_track_name",
        "description": "Rename a session track by index.",
        "inputSchema": {
            "type": "object",
            "properties": {"track_index": _INDEX, "name": {"type": "string"}},
            "required": ["track_index", "name"],
        },
    },
]

RUN_LOM: dict[str, Any] = {
    "name": "run_lom",
    "description": "Execute a Python snippet inside Live against the LOM. Bindings: `song` (current Live Set), `Live` (the Live module). Returns stdout plus the repr of a `result` variable if set.",
    "inputSchema": {
        "type": "object",
        "properties": {"code": {"type": "string"}},
        "required": ["code"],
    },
}

RUN_LOM_DISABLED = "run_lom is disabled. Start the bridge with --allow-run-lom to enable arbitrary Live Object Model scripting."
