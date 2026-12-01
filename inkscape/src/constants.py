"""Constants for the Inkscape MCP server."""

from __future__ import annotations

SERVER_NAME = "inkscape-mcp"
SUPPORTED_EXPORT_FORMATS = ("png", "svg", "pdf", "eps", "ps", "emf", "wmf", "xaml")
DEFAULT_ICON_SIZES = [16, 32, 64, 128, 256, 512]
MAX_STDERR_CHARS = 2000
MAX_STDOUT_CHARS = 4000
MAX_TEXT_PREVIEW = 200

NS_SVG = "http://www.w3.org/2000/svg"
NS_INKSCAPE = "http://www.inkscape.org/namespaces/inkscape"
NS_SODIPODI = "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
NS_XLINK = "http://www.w3.org/1999/xlink"

TOOL_NAMES = [
    "health",
    "inkscape_info",
    "inspect_svg",
    "export_svg",
    "batch_export_icons",
    "query_bounds",
    "optimize_plain_svg",
]

CAPABILITIES = [
    "svg_inspect",
    "svg_export",
    "batch_icon_export",
    "query_bounds",
    "plain_svg_optimize",
]
