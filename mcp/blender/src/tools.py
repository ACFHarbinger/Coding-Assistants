"""Tool schemas, verbatim from Rust ``crates/mcp/blender/src/lib.rs``."""

from __future__ import annotations

from typing import Any

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_scene_summary",
        "description": "Active scene overview: object count, active object, frame range, render engine, unit system.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_objects",
        "description": "Every object in the active scene as { name, type, location }.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "create_primitive",
        "description": "Add a mesh primitive to the active scene and return its object name.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "kind": {
                    "type": "string",
                    "enum": ["cube", "uv_sphere", "cylinder", "cone", "plane", "torus", "ico_sphere"],
                },
                "location": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 3,
                    "maxItems": 3,
                    "description": "World XYZ. Defaults to origin.",
                },
                "size": {"type": "number", "description": "Primitive size / radius. Defaults to 2.0."},
                "name": {"type": "string", "description": "Optional name for the new object."},
            },
            "required": ["kind"],
        },
    },
    {
        "name": "delete_object",
        "description": "Delete an object from the active scene by name.",
        "inputSchema": {
            "type": "object",
            "properties": {"name": {"type": "string"}},
            "required": ["name"],
        },
    },
    {
        "name": "export_scene",
        "description": "Export the active scene to a file. Format is inferred from the path extension (.glb/.gltf/.obj/.fbx/.stl).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute output path."},
                "selection_only": {"type": "boolean", "description": "Export only selected objects. Default false."},
            },
            "required": ["path"],
        },
    },
    {
        "name": "render_still",
        "description": "Render the current frame to an image file at the given absolute path.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
]

RUN_PYTHON: dict[str, Any] = {
    "name": "run_python",
    "description": "Execute a Python snippet inside Blender (full `bpy` access). Returns stdout plus the repr of a `result` variable if the snippet sets one.",
    "inputSchema": {
        "type": "object",
        "properties": {"code": {"type": "string"}},
        "required": ["code"],
    },
}

RUN_PYTHON_DISABLED = "run_python is disabled. Start the bridge with --allow-run-python to enable arbitrary Blender scripting."
