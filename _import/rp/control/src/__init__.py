"""Rogue Play control package. Run ``python -m src.main`` from ``control/``.

The repo root is appended to ``sys.path`` so control can import the stdlib-only
shared contracts (``pipeline.src.core.contracts``) that the pipeline writers use too
(overseer's call, 2026-12-01). It is appended, not prepended, so it never shadows the
standard library or control's own ``src`` package. Import only stdlib-only pipeline
modules from here; torch-heavy pipeline code still runs as worker subprocesses.

``common`` is imported here, from this checkout. ``python -m`` searches the working
folder first, and another checkout's ``common`` there would move
``common.paths.repo_root()``, which is the folder holding the imported file.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

# First on the path for this one import only; later imports of ``common.*`` follow the package.
sys.path.insert(0, str(REPO_ROOT))
try:
    import common  # noqa: F401
finally:
    sys.path.remove(str(REPO_ROOT))

if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))
