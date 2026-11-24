"""Entrypoint for ``PYTHONPATH=tools/stitch_harness/src:. python3 -m pipeline.src.stitch``."""

from __future__ import annotations

import sys

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
