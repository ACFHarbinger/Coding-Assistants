"""Studio CLI. Run ``python -m src.main <command>`` from ``control/``.

Shim: the parser lives in ``controllers/cli/arg_parser.py`` and the dispatch in
``controllers/studio_dispatch.py`` (``python -m controllers <command>`` is the same CLI).
Keep this file: the dashboard launches ``-m src.main serve``, finds the repo root by
``control/src/main.py`` and recognises the server process by ``src.main``.

``serve`` and ``routes`` are CA's commands, ``accounts`` manages the bearer-token accounts of
both products, and the rest are Rogue Play's studio commands.
"""

from __future__ import annotations

import sys

from controllers.studio_dispatch import main

__all__ = ["main"]

if __name__ == "__main__":
    sys.exit(main())
