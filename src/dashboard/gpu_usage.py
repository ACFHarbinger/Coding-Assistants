"""Read-only ``GET /research/gpu-usage``: live GPU slot state and utilisation.

The lane-24 telemetry screen already reads ``/research/gpu-lock`` (who holds a slot) but not how
busy the card is. This module reports both, by loading the style-lab helper
``harness/src/style_lab/gpu_slot.py`` by path (standard library only; the same technique
``pipeline/src/hpo/slotpool.py`` uses) and calling its ``status()``. Nothing is locked, written or
started: ``status()`` probes each slot's ``flock`` for a moment and reads ``nvidia-smi``.

Answers are cached briefly because ``status()`` shells out to ``nvidia-smi`` once per local slot;
a dashboard that refreshes every couple of seconds must not spawn a process per paint. Remote
slots report ``gpu_use: null`` (the helper does not probe them).
"""

from __future__ import annotations

import importlib.util
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from src.artlab.jobs import JobError

JSON = "application/json; charset=utf-8"
REPO_ROOT = Path(__file__).resolve().parents[3]
_HELPER = REPO_ROOT / "harness" / "src" / "style_lab" / "gpu_slot.py"
_MODULE = "rp_dashboard_gpu_slot"
_CACHE_SECONDS = 2.0
_cache: dict = {"at": 0.0, "payload": None}


def _module():
    module = sys.modules.get(_MODULE)
    if module is not None:
        return module
    if not _HELPER.is_file():
        raise JobError("GPU slot helper is not available", 500)
    spec = importlib.util.spec_from_file_location(_MODULE, _HELPER)
    if spec is None or spec.loader is None:
        raise JobError("GPU slot helper could not be loaded", 500)
    module = importlib.util.module_from_spec(spec)
    sys.modules[_MODULE] = module
    spec.loader.exec_module(module)
    return module


def _slot_row(raw: dict) -> dict:
    """One stable, JSON-safe slot row; unknown values stay ``null``."""
    holder = raw.get("holder") if isinstance(raw.get("holder"), dict) else None
    return {
        "slot": raw.get("slot"),
        "name": raw.get("name"),
        "url": raw.get("url"),
        "cuda": raw.get("cuda"),
        "remote": bool(raw.get("remote")),
        "host": raw.get("host"),
        "gpu_use": raw.get("gpu_use") if isinstance(raw.get("gpu_use"), (int, float)) else None,
        "lock": "held" if raw.get("lock") == "held" else "free",
        "holder": (
            {
                "holder": holder.get("holder"),
                "pid": holder.get("pid"),
                "started": holder.get("started"),
                "purpose": holder.get("purpose"),
            }
            if holder
            else None
        ),
    }


def report(module=None, now: datetime | None = None) -> dict:
    """Slot rows for the dashboard. ``module`` is injectable for tests; it is never cached."""
    now = now or datetime.now(UTC)
    if module is None:
        stamp = time.monotonic()
        cached = _cache.get("payload")
        if cached is not None and stamp - float(_cache.get("at") or 0.0) < _CACHE_SECONDS:
            return cached
    try:
        rows = (module or _module()).status()
    except JobError:
        raise
    except Exception as exc:  # helper present but the machine says no
        raise JobError(f"GPU slot status failed: {exc}", 500) from exc
    if not isinstance(rows, list):
        raise JobError("GPU slot status returned no list", 500)
    payload = {
        "generated_at": now.isoformat(timespec="seconds"),
        "slots": [_slot_row(row) for row in rows if isinstance(row, dict)],
    }
    if module is None:
        _cache.update(at=time.monotonic(), payload=payload)
    return payload


def claims(method: str, path: str) -> bool:
    return method == "GET" and path == "/research/gpu-usage"


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None) -> tuple[int, dict, str]:
    if not claims(method, path):
        raise JobError("not found", 404)
    return 200, report(), JSON
