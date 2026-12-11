"""Tool schemas, verbatim from Rust ``crates/mcp/krita/src/lib.rs``."""

from __future__ import annotations

from typing import Any

_NAME = {"type": "string"}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_document_summary",
        "description": "Active document overview: name, width, height (px), color model/depth, resolution, layer count.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "list_layers",
        "description": "Top-level layers of the active document as { name, type, visible, opacity }.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "create_document",
        "description": "Create a new document and make it active. Returns its name.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "width": {"type": "integer", "minimum": 1},
                "height": {"type": "integer", "minimum": 1},
                "name": _NAME,
                "color_model": {
                    "type": "string",
                    "enum": ["RGBA", "GRAYA", "CMYKA"],
                    "description": "Default RGBA.",
                },
                "resolution": {"type": "number", "description": "DPI. Default 300."},
            },
            "required": ["width", "height"],
        },
    },
    {
        "name": "create_paint_layer",
        "description": "Add a paint layer to the active document above the active node. Returns its name.",
        "inputSchema": {"type": "object", "properties": {"name": _NAME}},
    },
    {
        "name": "set_layer_visible",
        "description": "Show or hide a layer by name, then refresh the projection.",
        "inputSchema": {
            "type": "object",
            "properties": {"name": _NAME, "visible": {"type": "boolean"}},
            "required": ["name", "visible"],
        },
    },
    {
        "name": "set_layer_opacity",
        "description": "Set a layer's opacity (0-100) by name.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": _NAME,
                "opacity": {"type": "number", "minimum": 0, "maximum": 100},
            },
            "required": ["name", "opacity"],
        },
    },
    {
        "name": "export_document",
        "description": "Flatten-export the active document to an image file. Format is inferred from the path extension (.png/.jpg/.webp/.tiff/.kra).",
        "inputSchema": {
            "type": "object",
            "properties": {"path": {"type": "string", "description": "Absolute output path."}},
            "required": ["path"],
        },
    },
]

RUN_PYTHON: dict[str, Any] = {
    "name": "run_python",
    "description": "Execute a Python snippet inside Krita (full `krita` scripting API). Returns stdout plus the repr of a `result` variable if set.",
    "inputSchema": {
        "type": "object",
        "properties": {"code": {"type": "string"}},
        "required": ["code"],
    },
}

RUN_PYTHON_DISABLED = "run_python is disabled. Start the bridge with --allow-run-python to enable arbitrary Krita scripting."
