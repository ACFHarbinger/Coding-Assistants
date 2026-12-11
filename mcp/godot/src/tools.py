"""Tool schemas, verbatim from Rust ``crates/mcp/godot/src/lib.rs``."""

from __future__ import annotations

from typing import Any

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_scene_summary",
        "description": "Currently edited scene: its res:// path, root node name/type, and total node count.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_nodes",
        "description": "The edited scene tree as [{ name, type, path }], depth-first. `path` is relative to the scene root and is what add_node/delete_node/set_node_property expect.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "max_depth": {"type": "integer", "minimum": 1, "description": "Default 6."}
            },
        },
    },
    {
        "name": "add_node",
        "description": "Instance a built-in node class and add it under `parent` (a node path, or empty for the scene root). The new node's owner is set so it saves with the scene. Returns its path.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "class_name": {
                    "type": "string",
                    "description": 'e.g. "Node2D", "Sprite2D", "Label", "CollisionShape2D".',
                },
                "name": {"type": "string"},
                "parent": {
                    "type": "string",
                    "description": "Node path relative to the scene root. Empty = root.",
                },
            },
            "required": ["class_name"],
        },
    },
    {
        "name": "delete_node",
        "description": "Remove a node (and its children) from the edited scene by path.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "set_node_property",
        "description": "Set one property on a node by path. `value` is JSON; Vector2/Vector3/Color accept a [number,...] array.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "property": {
                    "type": "string",
                    "description": 'e.g. "position", "text", "visible".',
                },
                "value": {},
            },
            "required": ["path", "property", "value"],
        },
    },
    {
        "name": "save_scene",
        "description": "Save the currently edited scene to its file.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "open_scene",
        "description": "Open a scene file in the editor and make it the edited scene.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "res:// path to a .tscn/.scn."}
            },
            "required": ["path"],
        },
    },
    {
        "name": "list_project_scenes",
        "description": "Every .tscn / .scn file in the project, as res:// paths.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

RUN_GDSCRIPT: dict[str, Any] = {
    "name": "run_gdscript",
    "description": "Run a GDScript snippet in the editor. The plugin wraps it in a temporary `@tool` script's `_run()` — set a `result` local to return a repr. Returns stdout + result.",
    "inputSchema": {
        "type": "object",
        "properties": {"code": {"type": "string"}},
        "required": ["code"],
    },
}

RUN_GDSCRIPT_DISABLED = "run_gdscript is disabled. Start the bridge with --allow-run-script to enable arbitrary GDScript execution."
