"""Constants for the clipstudio MCP bridge (Rust ``crates/mcp/clipstudio``).

The production profile this bridge mirrors is Windows, CLIP STUDIO PAINT
5.1.2.0, ``zh-CN`` and DPI 120. The bridge does not attest that executable
and does not send pointer or key input.
"""

from __future__ import annotations

SERVER_NAME = "coding-assistants-mcp-clipstudio"
SERVER_VERSION = "0.1.0"
MEMORY_TOOL = "clipstudio"

TOKEN_TTL_SECS = 45
PROFILE = "Windows + CLIP STUDIO PAINT 5.1.2.0 production + zh-CN + DPI 120"
NO_SESSION = (
    "no attested CLIP STUDIO PAINT 5.1.2.0 session; "
    "this bridge does not send pointer, key, or window input"
)
NO_CONFIG = "set CSP_MCP_CONFIG or pass --config"
HASH_LIMIT = 64 * 1024 * 1024
LIST_LIMIT = 200
WAIT_DEFAULT_MS = 200
WAIT_MAX_MS = 15_000
WAIT_POLL_SECS = 0.04

ATOMIC_INPUT = (
    "csp_move_pointer",
    "csp_click",
    "csp_drag",
    "csp_scroll",
    "csp_type_text",
    "csp_navigation_key",
    "csp_run_command",
    "csp_run_auto_action",
    "csp_run_command_sequence",
    "csp_native_file_dialog",
)

SESSION_TOOLS = (
    "csp_get_activity",
    "csp_list_windows",
    "csp_get_state",
    "csp_capture",
    "csp_compare_captures",
    "csp_sample_pixel",
    "csp_inspect_ui",
    "csp_launch",
    "csp_focus",
    "csp_window_action",
    "csp_wait_visual_change",
    "csp_cancel",
)

# Tools that need the three asset roots from the config file.
CONFIG_TOOLS = (
    "csp_validate_path",
    "csp_list_assets",
    "csp_file_info",
    "csp_scan_exports",
    "csp_wait_for_file",
    "csp_open_document",
    "csp_list_commands",
    "csp_list_auto_actions",
)

TOOL_NAMES = [
    "csp_health",
    "csp_capabilities",
    "csp_get_activity",
    "csp_list_windows",
    "csp_get_state",
    "csp_capture",
    "csp_compare_captures",
    "csp_sample_pixel",
    "csp_inspect_ui",
    "csp_list_commands",
    "csp_list_auto_actions",
    "csp_launch",
    "csp_focus",
    "csp_window_action",
    "csp_wait_visual_change",
    "csp_cancel",
    "csp_move_pointer",
    "csp_click",
    "csp_drag",
    "csp_scroll",
    "csp_type_text",
    "csp_navigation_key",
    "csp_run_command",
    "csp_run_auto_action",
    "csp_run_command_sequence",
    "csp_preflight",
    "csp_validate_path",
    "csp_list_assets",
    "csp_file_info",
    "csp_scan_exports",
    "csp_wait_for_file",
    "csp_open_document",
    "csp_native_file_dialog",
]
MEMORY_TOOLS = ["remember", "recall"]
