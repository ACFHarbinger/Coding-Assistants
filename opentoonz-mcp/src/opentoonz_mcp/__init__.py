"""OpenToonz MCP server package."""

from __future__ import annotations

import sys
from pathlib import Path

_COMMON_SRC = Path(__file__).resolve().parents[3] / "_common" / "src"
if str(_COMMON_SRC) not in sys.path:
    sys.path.insert(0, str(_COMMON_SRC))

from .constants import SERVER_NAME, TOOLS
from .server import main, mcp

__all__ = ["SERVER_NAME", "TOOLS", "main", "mcp"]
