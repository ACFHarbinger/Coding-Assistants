"""Bench Lab web panel: static files under ``/benchlab/`` from ``dashboard/web/benchlab/``.

Served without a bearer like the studio page (the files hold no data; every data
request they make goes to ``/research/bench/*``, which needs the overseer's token —
the dashboard's embedded view adds it). Names are checked against a strict pattern,
must resolve inside the folder, and symlinks are refused.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.artlab.jobs import repo_root

_FILE = re.compile(r"^/benchlab/((?:[A-Za-z0-9_-]+/)*[A-Za-z0-9][A-Za-z0-9_.-]*\.(html|js|css|json|txt|svg))$")
TYPES = {"html": "text/html; charset=utf-8", "js": "text/javascript; charset=utf-8",
         "css": "text/css; charset=utf-8", "json": "application/json; charset=utf-8",
         "txt": "text/plain; charset=utf-8", "svg": "image/svg+xml"}


def web_root() -> Path:
    return (repo_root() / "dashboard" / "web" / "benchlab").resolve()


def static(path: str) -> tuple[bytes, str] | None:
    if path in ("/benchlab", "/benchlab/"):
        path = "/benchlab/index.html"
    m = _FILE.fullmatch(path)
    if not m or ".." in path:
        return None
    root = web_root()
    cur = root
    for part in m.group(1).split("/"):
        cur = cur / part
        if cur.is_symlink():
            return None
    try:
        cur.resolve().relative_to(root)
    except (OSError, ValueError):
        return None
    if not cur.is_file():
        return None
    return cur.read_bytes(), TYPES[m.group(2)]
