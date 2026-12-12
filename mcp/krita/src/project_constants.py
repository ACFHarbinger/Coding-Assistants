"""Constants and optional Pillow dependency flags for the krita MCP server."""

from __future__ import annotations

try:
    from PIL import Image

    PIL_AVAILABLE = True
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    PIL_AVAILABLE = False

SERVER_NAME = "krita"
TILE_SIZE = 64
MAX_OUTPUT_TAIL_CHARS = 4000

SUPPORTED_EXPORT_FORMATS = (
    ".kra",
    ".png",
    ".jpg",
    ".jpeg",
    ".psd",
    ".webp",
    ".tif",
    ".tiff",
    ".bmp",
    ".ora",
    ".exr",
    ".pdf",
)

SUPPORTED_COMPOSITE_OPS = {
    "normal",
    "multiply",
    "screen",
    "overlay",
    "add",
    "darken",
    "lighten",
    "color",
    "soft_light",
    "hard_light",
    "difference",
    "divide",
    "subtract",
    "erase",
    "burn",
    "dodge",
    "hue",
    "saturation",
    "luminize",
}

TOOL_NAMES = [
    "health",
    "krita_info",
    "inspect_kra",
    "extract_kra_merged",
    "export_image",
    "create_kra_from_layers",
    "list_krita_presets",
    "batch_export",
]
