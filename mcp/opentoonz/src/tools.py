"""Tool schemas and refusal text, verbatim from Rust ``crates/mcp/opentoonz/src/lib.rs``."""

from __future__ import annotations

from typing import Any

TOOLS: list[dict[str, Any]] = [
    {
        "name": "scene_info",
        "description": "Parse a .tnz (Toonz scene) file: frame count, camera resolution, and the levels it references. Reads the file directly — OpenToonz has no API to inspect a running scene.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute path to a .tnz file."}
            },
            "required": ["path"],
        },
    },
    {
        "name": "render",
        "description": "Best-effort passthrough: runs the OpenToonz binary with the given argv and returns its exit status + output. Mainline OpenToonz may have NO headless render mode — treat a nonzero exit as 'this build can't do it'. Gated behind --allow-render.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "args": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Raw argv passed to the OpenToonz binary.",
                }
            },
            "required": ["args"],
        },
    },
]

RENDER_DISABLED = "render is disabled. Start the bridge with --allow-render (and note that mainline OpenToonz may have no headless render — this is a best-effort passthrough)."
SCENE_INFO_NEEDS_PATH = "scene_info needs a `path`"
