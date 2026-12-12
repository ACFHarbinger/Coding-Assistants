"""Mistral Vibe local session usage and login facts (``commands/quota/vibe_usage.rs``).

Sums ``stats.session_*`` counters from ``$VIBE_HOME/logs/session/*/meta.json`` (newest 500
sessions); ``since`` is the oldest ``start_time``. ``whoami_cache.json`` says whether the CLI
is logged in and on which plan (the customer id is never read out). No network.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.agents.providers.model import LocalUsage

MAX_SESSIONS_SCANNED = 500


def vibe_home(deps: Deps) -> Path:
    return deps.dir_var("VIBE_HOME", deps.home() / ".vibe")


def vibe_sessions_root(deps: Deps) -> Path:
    return vibe_home(deps) / "logs" / "session"


@dataclass(frozen=True)
class VibeWhoamiFacts:
    authenticated: bool
    cache_present: bool
    plan_name: str | None
    plan_type: str | None

    def detail(self, installed: bool) -> str:
        name = self.plan_name if self.plan_name is not None else self.plan_type
        plan = f" ({name} plan)" if name is not None else ""
        if installed and self.authenticated:
            return f"Mistral Vibe is logged in{plan}"
        if installed and self.cache_present:
            return "vibe is installed but ~/.vibe/whoami_cache.json is unparseable; run `vibe --setup`"
        if installed:
            return ("vibe is installed but not logged in (no ~/.vibe/whoami_cache.json); "
                    "run `vibe --setup`")
        if self.authenticated:
            return f"a Mistral Vibe login exists{plan} but the `vibe` CLI is not on PATH"
        return "`vibe` was not found on PATH"


MISSING_FACTS = VibeWhoamiFacts(False, False, None, None)
UNPARSEABLE_FACTS = VibeWhoamiFacts(False, True, None, None)


def parse_whoami_cache(value: object) -> VibeWhoamiFacts:
    if not isinstance(value, dict):
        return UNPARSEABLE_FACTS
    entry = next((item for _, item in v.sorted_items(value) if isinstance(item, dict)), None)
    if entry is None:
        return UNPARSEABLE_FACTS
    payload = entry.get("payload")
    if not isinstance(payload, dict):
        return UNPARSEABLE_FACTS
    return VibeWhoamiFacts(True, True, v.trimmed_str(payload, "plan_name"), v.trimmed_str(payload, "plan_type"))


def vibe_whoami_facts_from_bytes(raw: bytes | None) -> VibeWhoamiFacts:
    if raw is None:
        return MISSING_FACTS
    try:
        return parse_whoami_cache(v.loads_bytes(raw))
    except (ValueError, UnicodeDecodeError):
        return UNPARSEABLE_FACTS


def vibe_whoami_facts(deps: Deps) -> VibeWhoamiFacts:
    try:
        raw = (vibe_home(deps) / "whoami_cache.json").read_bytes()
    except OSError:
        raw = None
    return vibe_whoami_facts_from_bytes(raw)


def _counter(stats: object, key: str) -> int:
    number = v.as_i64(v.get(stats, key))
    return number if number is not None and number >= 0 else 0


def accumulate(total: LocalUsage, meta: object) -> None:
    total.sessions += 1
    stats = v.pick(meta, "stats")
    if stats is v.MISSING:  # a JSON null still reads on, as in Rust
        return
    total.prompt_tokens = v.sat_add(total.prompt_tokens, _counter(stats, "session_prompt_tokens"))
    total.completion_tokens = v.sat_add(total.completion_tokens, _counter(stats, "session_completion_tokens"))
    total.cached_tokens = v.sat_add(total.cached_tokens, _counter(stats, "session_cached_tokens"))
    total.tool_calls_succeeded = v.sat_add(total.tool_calls_succeeded, _counter(stats, "tool_calls_succeeded"))
    total.tool_calls_failed = v.sat_add(total.tool_calls_failed, _counter(stats, "tool_calls_failed"))
    total.tool_calls_rejected = v.sat_add(total.tool_calls_rejected, _counter(stats, "tool_calls_rejected"))
    start = v.as_str(v.get(meta, "start_time"))
    started = v.rfc3339_secs(start) if start is not None else None
    if started is not None:
        total.earliest(started)


def _session_metas(root: Path) -> list[Path]:
    try:
        entries = list(os.scandir(root))
    except OSError:
        return []
    dirs = []
    for entry in entries:
        path = Path(entry.path)
        meta = path / "meta.json"
        if not path.is_dir() or not meta.is_file():
            continue
        try:
            modified = entry.stat().st_mtime_ns
        except OSError:
            modified = 0
        dirs.append((modified, meta))
    dirs.sort(key=lambda item: item[0], reverse=True)
    return [meta for _, meta in dirs[:MAX_SESSIONS_SCANNED]]


def local_usage_from(root: Path) -> LocalUsage | None:
    total = LocalUsage()
    for path in _session_metas(root):
        try:
            meta = v.loads(path.read_bytes().decode("utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            continue
        accumulate(total, meta)
    return total if total.sessions > 0 else None


def local_usage(deps: Deps) -> LocalUsage | None:
    return local_usage_from(vibe_sessions_root(deps))
