"""Tool schemas, verbatim from Rust ``crates/mcp/unreal/src/lib.rs``."""

from __future__ import annotations

from typing import Any

_VEC3 = {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_editor_summary",
        "description": "Project name, engine version, current level path, and actor count.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_actors",
        "description": "Actors in the current level as [{ label, class, location }].",
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "minimum": 1, "description": "Default 200."}},
        },
    },
    {
        "name": "spawn_actor",
        "description": 'Spawn an actor from a class (a built-in name like "StaticMeshActor" / "PointLight", or a /Game/... blueprint class path) at a world location. Returns its label.',
        "inputSchema": {
            "type": "object",
            "properties": {
                "class_path": {"type": "string"},
                "location": {**_VEC3, "description": "World XYZ (cm). Default origin."},
                "label": {"type": "string"},
            },
            "required": ["class_path"],
        },
    },
    {
        "name": "destroy_actor",
        "description": "Destroy an actor in the current level by label.",
        "inputSchema": {
            "type": "object",
            "properties": {"label": {"type": "string"}},
            "required": ["label"],
        },
    },
    {
        "name": "set_actor_transform",
        "description": "Set an actor's transform by label. Any of location / rotation (pitch,yaw,roll degrees) / scale as [x,y,z].",
        "inputSchema": {
            "type": "object",
            "properties": {
                "label": {"type": "string"},
                "location": _VEC3,
                "rotation": _VEC3,
                "scale": _VEC3,
            },
            "required": ["label"],
        },
    },
    {
        "name": "list_assets",
        "description": 'Asset paths directly under a content directory (e.g. "/Game/Maps").',
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": 'Default "/Game".'},
                "recursive": {"type": "boolean", "description": "Default false."},
            },
        },
    },
    {
        "name": "save_level",
        "description": "Save the current level.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

RUN_PYTHON: dict[str, Any] = {
    "name": "run_python",
    "description": "Execute a Python snippet in the editor (full `unreal` module). Returns stdout plus repr of a `result` variable if set.",
    "inputSchema": {
        "type": "object",
        "properties": {"code": {"type": "string"}},
        "required": ["code"],
    },
}

RUN_PYTHON_DISABLED = "run_python is disabled. Start the bridge with --allow-run-python to enable arbitrary Unreal Python."
