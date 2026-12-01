"""MCP server package for game audio, SFX processing, mixing, and Godot OGV video workflows."""

from __future__ import annotations

import sys
from pathlib import Path

_COMMON_SRC = Path(__file__).resolve().parents[3] / "_common" / "src"
if str(_COMMON_SRC) not in sys.path:
    sys.path.insert(0, str(_COMMON_SRC))
