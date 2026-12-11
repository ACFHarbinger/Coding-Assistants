"""Schemas for the 33-name CLIP STUDIO PAINT catalog (Rust ``src/tools.rs``)."""

from __future__ import annotations

from typing import Any


def _tool(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "inputSchema": {"type": "object", "properties": properties, "required": required},
    }


def _none(name: str, description: str) -> dict[str, Any]:
    return _tool(name, description, {}, [])


def _input(name: str, description: str, properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    """An atomic input tool: adds the ``captureId`` and ``confirmToken`` it requires."""
    properties = {
        **properties,
        "captureId": {"type": "string"},
        "confirmToken": {"type": "string"},
    }
    return _tool(name, description, properties, ["captureId", "confirmToken", *required])


def _num() -> dict[str, Any]:
    return {"type": "number"}


def _str() -> dict[str, Any]:
    return {"type": "string"}


_XY = {
    "x": {"type": "number", "minimum": 0, "maximum": 1},
    "y": {"type": "number", "minimum": 0, "maximum": 1},
}
_CLOSED = "Closed without an attested session."
_PREFLIGHT = "Requires a preflight token, then refuses without a session."

TOOLS: list[dict[str, Any]] = [
    _none("csp_health", "Server profile, and whether a CSP session is attested. No window input."),
    _none("csp_capabilities", "Each tool's availability and the reason it is closed."),
    _none("csp_get_activity", "User activity. Closed without an attested CSP session."),
    _none("csp_list_windows", "CSP main windows. Closed without an attested session."),
    _none("csp_get_state", f"Foreground, window, and dialog identity. {_CLOSED}"),
    _none("csp_capture", f"Screenshot of the CSP window. {_CLOSED}"),
    _tool(
        "csp_compare_captures",
        f"Pixel delta of two captures. {_CLOSED}",
        {"before": _str(), "after": _str()},
        ["before", "after"],
    ),
    _tool(
        "csp_sample_pixel",
        f"RGBA at a normalized capture point. {_CLOSED}",
        {"captureId": _str(), "x": _num(), "y": _num()},
        ["captureId", "x", "y"],
    ),
    _none("csp_inspect_ui", f"Native dialog inspection. {_CLOSED}"),
    _none("csp_list_commands", "Command ids from the local config. Empty when unset."),
    _none("csp_list_auto_actions", "Auto Action ids from the local config. Empty when unset."),
    _none("csp_launch", "Does not start an unattested CLIPStudioPaint.exe."),
    _none("csp_focus", "Does not focus a window without an attested session."),
    _tool(
        "csp_window_action",
        f"Restore, maximize, or minimize. {_CLOSED}",
        {"action": {"type": "string", "enum": ["restore", "maximize", "minimize"]}},
        ["action"],
    ),
    _tool(
        "csp_wait_visual_change",
        f"Wait for a screenshot delta. {_CLOSED}",
        {"threshold": _num()},
        [],
    ),
    _none("csp_cancel", "Would send one Escape to the attested CSP window. Closed here."),
    _input(
        "csp_move_pointer",
        "Normalized pointer move. Requires a fresh preflight token, then refuses without a session.",
        _XY,
        ["x", "y"],
    ),
    _input(
        "csp_click",
        f"Click or double-click. {_PREFLIGHT}",
        {
            "x": _num(),
            "y": _num(),
            "button": {"type": "string", "enum": ["left", "right", "middle"]},
            "clicks": {"type": "integer", "enum": [1, 2]},
        },
        ["x", "y", "button"],
    ),
    _input(
        "csp_drag",
        f"Drag between two normalized points. {_PREFLIGHT}",
        {"x1": _num(), "y1": _num(), "x2": _num(), "y2": _num()},
        ["x1", "y1", "x2", "y2"],
    ),
    _input(
        "csp_scroll",
        f"Bounded scroll. {_PREFLIGHT}",
        {"steps": {"type": "integer", "minimum": -5, "maximum": 5}},
        ["steps"],
    ),
    _input(
        "csp_type_text",
        f"Unicode text without the clipboard. {_PREFLIGHT}",
        {"text": _str()},
        ["text"],
    ),
    _input(
        "csp_navigation_key",
        f"One navigation key. {_PREFLIGHT}",
        {
            "key": {
                "type": "string",
                "enum": ["Up", "Down", "Left", "Right", "Home", "End", "PageUp", "PageDown", "Tab"],
            }
        },
        ["key"],
    ),
    _input(
        "csp_run_command",
        f"Registered shortcut command. {_PREFLIGHT}",
        {"commandId": _str()},
        ["commandId"],
    ),
    _input(
        "csp_run_auto_action",
        f"Registered Auto Action. {_PREFLIGHT}",
        {"actionId": _str()},
        ["actionId"],
    ),
    _input(
        "csp_run_command_sequence",
        f"Registered non-destructive command ids. {_PREFLIGHT}",
        {"commandIds": {"type": "array", "items": _str()}},
        ["commandIds"],
    ),
    _tool(
        "csp_preflight",
        "Issue a 45-second single-use token for one atomic input tool and its exact parameters. Does not focus CSP.",
        {"operation": _str(), "identifier": _str(), "parameters_json": _str()},
        ["operation", "identifier", "parameters_json"],
    ),
    _tool(
        "csp_validate_path",
        "Check one absolute path against the three asset roots.",
        {"path": _str(), "intent": {"type": "string", "enum": ["read", "write", "overwrite"]}},
        ["path", "intent"],
    ),
    _tool(
        "csp_list_assets",
        "List files under one configured root. Symlinks are skipped.",
        {"root": {"type": "string", "enum": ["input", "working", "exports"]}},
        ["root"],
    ),
    _tool(
        "csp_file_info",
        "Size, mtime, and SHA-256 for a file inside a root.",
        {"path": _str()},
        ["path"],
    ),
    _tool(
        "csp_scan_exports",
        "Files in the exports root modified at or after since_unix.",
        {"since_unix": {"type": "integer", "minimum": 0}},
        [],
    ),
    _tool(
        "csp_wait_for_file",
        "Wait until a working or exports file is non-empty and unchanged. timeout_ms is capped at 15000.",
        {"path": _str(), "timeout_ms": {"type": "integer", "minimum": 0, "maximum": 15000}},
        ["path"],
    ),
    _tool(
        "csp_open_document",
        "Validate an input-root file. Does not launch CSP.",
        {"path": _str()},
        ["path"],
    ),
    _input(
        "csp_native_file_dialog",
        f"Fill a verified native file dialog. {_PREFLIGHT}",
        {
            "path": _str(),
            "intent": _str(),
            "submit": {"type": "boolean"},
            "dialogHwnd": _str(),
        },
        ["path", "intent", "submit", "dialogHwnd"],
    ),
]
