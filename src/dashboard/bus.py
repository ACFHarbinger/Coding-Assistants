"""Read-only ``GET /bus/claims``: open claims, GPU slots and stale claims from the agent bus.

The parsing lives in ``tools/agent/bus_parse.py`` (also used by the ``bus.py`` CLI); it is loaded by
path so ``control`` does not need ``tools/`` on ``sys.path``. The bus file is only ever read, never
written. Path: env ``ROGUE_PLAY_BUS``, else the main checkout's ``.agent/cache/AGENT_BUS.md`` (found
through ``git rev-parse --git-common-dir``, so it works from any worktree). The response carries the
file name only, never the absolute path.
"""

from __future__ import annotations

import importlib.util
import sys
from datetime import datetime
from pathlib import Path

from src.artlab.jobs import JobError

JSON = "application/json; charset=utf-8"
REPO_ROOT = Path(__file__).resolve().parents[3]
_PARSER_PATH = REPO_ROOT / "tools" / "agent" / "bus_parse.py"
_MODULE = "rp_bus_parse"


def _parser():
    module = sys.modules.get(_MODULE)
    if module is not None:
        return module
    spec = importlib.util.spec_from_file_location(_MODULE, _PARSER_PATH)
    if spec is None or spec.loader is None:
        raise JobError("bus parser is not available", 500)
    module = importlib.util.module_from_spec(spec)
    sys.modules[_MODULE] = module  # dataclasses look the module up by name
    spec.loader.exec_module(module)
    return module


def claims_report(now: datetime | None = None) -> dict:
    parser = _parser()
    try:
        path = parser.resolve_bus_path(start=REPO_ROOT)
    except Exception as exc:
        raise JobError("agent bus path could not be resolved", 500) from exc
    try:
        result = parser.analyze_file(path, now)
    except FileNotFoundError as exc:
        raise JobError("agent bus file not found", 404) from exc
    return {
        "open_claims": result["open_claims"],
        "gpu_slots": result["gpu_slots"],
        "stale": result["stale"],
        "bus_path_name": result["bus_path_name"],
        "posts": result["posts"],
        "now": result["now"],
        "stale_after_minutes": result["stale_after_minutes"],
    }


def claims(method: str, path: str) -> bool:
    return method == "GET" and path == "/bus/claims"


def handle(method: str, path: str) -> tuple[int, dict, str]:
    if not claims(method, path):
        raise JobError("not found", 404)
    return 200, claims_report(), JSON
