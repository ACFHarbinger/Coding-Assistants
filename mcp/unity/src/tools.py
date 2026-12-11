"""Tool schemas, verbatim from Rust ``crates/mcp/unity/src/lib.rs``."""

from __future__ import annotations

from typing import Any

_VEC3 = {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_editor_summary",
        "description": "Unity version, active scene name/path, root GameObject count, and play-mode state.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_gameobjects",
        "description": 'The active scene hierarchy as [{ name, path, active, components }]. `path` (e.g. "Player/Weapon") is what the other tools expect.',
        "inputSchema": {
            "type": "object",
            "properties": {"limit": {"type": "integer", "minimum": 1, "description": "Default 300."}},
        },
    },
    {
        "name": "create_gameobject",
        "description": "Create a GameObject in the active scene. `primitive` (Cube/Sphere/Capsule/Cylinder/Plane/Quad) creates a primitive; otherwise an empty GameObject. Returns its path.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "primitive": {
                    "type": "string",
                    "enum": ["Cube", "Sphere", "Capsule", "Cylinder", "Plane", "Quad"],
                },
                "parent": {
                    "type": "string",
                    "description": "Path of the parent GameObject. Empty = scene root.",
                },
                "position": _VEC3,
            },
        },
    },
    {
        "name": "delete_gameobject",
        "description": "Destroy a GameObject (and its children) by path.",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}},
            "required": ["path"],
        },
    },
    {
        "name": "set_transform",
        "description": "Set a GameObject's local transform by path. Any of position / rotation (euler degrees) / scale as [x,y,z].",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "position": _VEC3,
                "rotation": _VEC3,
                "scale": _VEC3,
            },
            "required": ["path"],
        },
    },
    {
        "name": "add_component",
        "description": 'Add a component to a GameObject by type name (e.g. "Rigidbody", "BoxCollider", "Light").',
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string"}, "component": {"type": "string"}},
            "required": ["path", "component"],
        },
    },
    {
        "name": "list_assets",
        "description": 'Asset paths under a project folder (e.g. "Assets/Prefabs"), via AssetDatabase.',
        "inputSchema": {
            "type": "object",
            "properties": {
                "folder": {"type": "string", "description": 'Default "Assets".'},
                "filter": {
                    "type": "string",
                    "description": 'AssetDatabase search filter, e.g. "t:Prefab". Optional.',
                },
            },
        },
    },
    {
        "name": "save_scene",
        "description": "Save the active scene.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

EXECUTE_MENU_ITEM: dict[str, Any] = {
    "name": "execute_menu_item",
    "description": 'Run an editor menu command by its full path, e.g. "GameObject/Align With View" or "Assets/Refresh". Returns whether Unity found the item.',
    "inputSchema": {
        "type": "object",
        "properties": {"menu_path": {"type": "string"}},
        "required": ["menu_path"],
    },
}

EXECUTE_MENU_ITEM_DISABLED = "execute_menu_item is disabled. Start the bridge with --allow-menu-exec to enable running editor menu commands."
