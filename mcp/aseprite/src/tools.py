"""Tool schemas, verbatim from Rust ``crates/mcp/aseprite/src/lib.rs``."""

from __future__ import annotations

from typing import Any

_PATH = {"type": "string", "description": "Absolute path to a .aseprite/.ase/.png sprite file."}


def _path_only(name: str, description: str) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "inputSchema": {"type": "object", "properties": {"path": _PATH}, "required": ["path"]},
    }


TOOLS: list[dict[str, Any]] = [
    _path_only(
        "sprite_info",
        "Read a sprite file's dimensions, color mode, frame count, layer count, and palette size.",
    ),
    _path_only("list_layers", "Layer names of a sprite file, bottom to top, with visibility."),
    {
        "name": "export",
        "description": "Save a sprite to another path/format. Extension of `out` picks the format (.png, .gif, .jpg, .aseprite, ...). For animated GIF/APNG the whole timeline is written.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": _PATH,
                "out": {"type": "string", "description": "Absolute output path."},
                "scale": {"type": "number", "description": "Integer upscale factor. Default 1."},
            },
            "required": ["path", "out"],
        },
    },
    {
        "name": "resize",
        "description": "Resize a sprite to width x height (px) and save to `out` (or overwrite `path` if omitted).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": _PATH,
                "width": {"type": "integer", "minimum": 1},
                "height": {"type": "integer", "minimum": 1},
                "out": {"type": "string"},
            },
            "required": ["path", "width", "height"],
        },
    },
    {
        "name": "export_spritesheet",
        "description": "Pack every frame of a sprite into a single sheet image at `out`, plus a JSON metadata file alongside it.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": _PATH,
                "out": {"type": "string", "description": "Absolute sheet image path (.png)."},
                "columns": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Sheet columns. Default: a square-ish packing.",
                },
            },
            "required": ["path", "out"],
        },
    },
    _path_only("get_palette", "The sprite's palette as an array of #RRGGBBAA strings."),
]

APPLY_SCRIPT: dict[str, Any] = {
    "name": "apply_script",
    "description": "Run an arbitrary Aseprite Lua snippet with the sprite open as `spr` (a Sprite). Set `result` to return a string. Saves the sprite afterwards unless the snippet sets `no_save = true`.",
    "inputSchema": {
        "type": "object",
        "properties": {"path": _PATH, "code": {"type": "string"}},
        "required": ["path", "code"],
    },
}

APPLY_SCRIPT_DISABLED = "apply_script is disabled. Start the bridge with --allow-apply-script to enable arbitrary Aseprite Lua."
