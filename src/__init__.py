"""Rogue Play control package. Run ``python -m src.main`` from ``control/``.

The repo root is appended to ``sys.path`` so control can import the stdlib-only
shared contracts (``pipeline.src.core.contracts``) that the pipeline writers use too
(overseer's call, 2026-12-01). It is appended, not prepended, so it never shadows the
standard library or control's own ``src`` package. Import only stdlib-only pipeline
modules from here; torch-heavy pipeline code still runs as worker subprocesses.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))
