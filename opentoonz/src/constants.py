"""Shared constants and regex patterns for the opentoonz MCP server."""

from __future__ import annotations

import re

SERVER_NAME = "opentoonz"
DEFAULT_FLATPAK_ID = "io.github.OpenToonz"
MAX_OUTPUT_CHARS = 4000
MAX_LIST_ITEMS = 200

TOOLS = [
    "health",
    "opentoonz_info",
    "inspect_tnz",
    "list_scenes_and_levels",
    "render_scene",
    "create_level_from_frames",
    "inspect_palette",
]

RASTER_EXTENSIONS = {".png", ".tif", ".tiff", ".tga", ".jpg", ".jpeg", ".bmp", ".exr"}
LEVEL_VECTOR_EXTENSIONS = {".pli"}
LEVEL_TOONZ_RASTER_EXTENSIONS = {".tlv"}

SEQ_RE = re.compile(r"^(?P<prefix>.+?)(?P<sep>[._-])(?P<frame>\d{2,6})$")
NATURAL_RE = re.compile(r"(\d+)")
