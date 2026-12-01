"""Module entry point for `python -m inkscape_mcp`."""

from __future__ import annotations

import sys

from inkscape_mcp.server import main

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)
