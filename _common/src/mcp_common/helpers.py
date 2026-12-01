"""Convenience re-export module for Rogue Play local MCP common helpers."""

from __future__ import annotations

from .discovery import (
    APPS_DIR_DEFAULT,
    TOOL_SPECS,
    find_app_glob,
    find_system_binary,
    find_tool,
    version_sort_key,
)
from .runtime import (
    error_response,
    load_text_asset,
    ok_response,
    run_subprocess,
    safe_path,
    truncate_text,
)

__all__ = [
    "APPS_DIR_DEFAULT",
    "TOOL_SPECS",
    "error_response",
    "find_app_glob",
    "find_system_binary",
    "find_tool",
    "load_text_asset",
    "ok_response",
    "run_subprocess",
    "safe_path",
    "truncate_text",
    "version_sort_key",
]
