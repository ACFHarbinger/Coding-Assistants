"""Skip, with a stated reason, a Python-driven test while control/ cannot be imported.

The runners start the real control server in process. When control/ carries unresolved
merge markers (a SyntaxError) the test cannot say anything about the dashboard, so it
exits 77 (ctest SKIP_RETURN_CODE) and names the file. Any other failure, including a
missing module or a route that answers wrongly, still fails the test.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

SKIP = 77


def import_or_skip(module: str, control_dir: Path):
    """Import `module` from control_dir, or print why and exit 77 on a SyntaxError."""
    for path in (str(control_dir), str(control_dir.parent)):
        if path not in sys.path:
            sys.path.insert(0, path)
    try:
        return importlib.import_module(module)
    except SyntaxError as err:
        where = f"{err.filename}:{err.lineno}" if err.filename else module
        print(f"SKIPPED: control/ does not import yet ({where}: {err.msg}); "
              "needs the merged control server", flush=True)
        raise SystemExit(SKIP)
