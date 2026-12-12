"""Hermes Agent local usage (``commands/quota/hermes.rs``).

Sums the ``--usage-file`` reports under ``<data root>/hermes-usage/*.json``, newest first (at
most 500). ``input_tokens`` is prompt, ``output_tokens`` + ``reasoning_tokens`` completion,
both cache fields cached. ``since`` is the oldest report's mtime. No network.
"""

from __future__ import annotations

import os
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.agents.providers.model import LocalUsage, quota, unavailable_quota

AGENT_ID = "hermes"
PROVIDER = "nous"
HARNESS_TITLE = "Hermes Agent"
MAX_FILES_SCANNED = 500
LOCAL_ONLY_DETAIL = ("Locally recorded Hermes Agent call usage. Plan/budget windows live in the "
                     "Nous Portal, not in a CLI-readable API.")
NO_SESSIONS_DETAIL = "No Hermes Agent calls recorded yet; run a managed `hermes` task once"


def _counter(report: object, key: str) -> int:
    number = v.as_i64(v.get(report, key))
    return number if number is not None and number >= 0 else 0


def accumulate(total: LocalUsage, report: object) -> None:
    total.sessions += 1
    total.prompt_tokens = v.sat_add(total.prompt_tokens, _counter(report, "input_tokens"))
    total.completion_tokens = v.sat_add(v.sat_add(total.completion_tokens, _counter(report, "output_tokens")),
                                        _counter(report, "reasoning_tokens"))
    total.cached_tokens = v.sat_add(v.sat_add(total.cached_tokens, _counter(report, "cache_read_tokens")),
                                    _counter(report, "cache_write_tokens"))


def local_usage_from(directory: Path) -> LocalUsage | None:
    try:
        entries = list(os.scandir(directory))
    except OSError:
        return None
    files: list[tuple[int, Path]] = []
    for entry in entries:
        path = Path(entry.path)
        if v.extension(path) != "json" or not path.is_file():
            continue
        try:
            modified = path.stat().st_mtime_ns
        except OSError:
            modified = 0
        files.append((modified, path))
    files.sort(key=lambda item: item[0], reverse=True)
    total = LocalUsage()
    for _, path in files[:MAX_FILES_SCANNED]:
        try:
            report = v.loads_bytes(path.read_bytes())
        except (OSError, ValueError, UnicodeDecodeError):
            continue
        accumulate(total, report)
        try:
            total.earliest(int(path.stat().st_mtime))
        except OSError:
            pass
    return total if total.sessions > 0 else None


def hermes_usage_dir(deps: Deps) -> Path:
    """``hub::hermes_usage_dir``: ``<data root>/hermes-usage``."""
    return deps.data_root() / "hermes-usage"


def hermes_quota_from_local(local: LocalUsage | None, now: int) -> dict:
    if local is None:
        return unavailable_quota(AGENT_ID, PROVIDER, HARNESS_TITLE, NO_SESSIONS_DETAIL, now)
    return quota(AGENT_ID, PROVIDER, HARNESS_TITLE, "ok", LOCAL_ONLY_DETAIL, [], now, local_usage=local)


def hermes_quota(deps: Deps) -> dict:
    return hermes_quota_from_local(local_usage_from(hermes_usage_dir(deps)), deps.now())
