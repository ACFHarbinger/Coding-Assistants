"""Kimi Code local session usage (``commands/quota/kimi_usage.rs``).

Sums ``usage.record`` lines (scope ``turn``, or no scope) in
``$KIMI_CODE_HOME/sessions/*/*/agents/main/wire.jsonl``, newest 500 sessions. ``since`` is
the oldest ``state.json`` ``createdAt`` (ms). No network.
"""

from __future__ import annotations

import heapq
import math
import os
from pathlib import Path

from src.agents.providers import values as v
from src.agents.providers.deps import Deps
from src.agents.providers.model import LocalUsage
from src.agents.store.text import trim

MAX_SESSIONS_SCANNED = 500


def kimi_home(deps: Deps) -> Path:
    return deps.dir_var("KIMI_CODE_HOME", deps.home() / ".kimi-code")


def _counter(usage: object, key: str) -> int:
    value = v.get(usage, key)
    amount = v.as_f64(value)
    if amount is None:
        amount = 0.0
    if math.isfinite(amount) and amount >= 0.0:
        return v.to_u64(v.rust_round(amount))
    return 0


def accumulate_line(total: LocalUsage, line: object) -> None:
    if v.as_str(v.get(line, "type")) != "usage.record":
        return
    scope = v.as_str(v.get(line, "usageScope"))
    if scope is not None and scope != "turn":
        return
    usage = v.get(line, "usage")
    if usage is None:
        return
    total.prompt_tokens = v.sat_add(total.prompt_tokens, _counter(usage, "inputOther"))
    total.completion_tokens = v.sat_add(total.completion_tokens, _counter(usage, "output"))
    total.cached_tokens = v.sat_add(v.sat_add(total.cached_tokens, _counter(usage, "inputCacheRead")),
                                    _counter(usage, "inputCacheCreation"))


def _created_secs(wire: Path) -> int | None:
    try:
        state = v.loads((wire.parent.parent.parent / "state.json").read_bytes().decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return None
    millis = v.as_i64(v.get(state, "createdAt"))
    if millis is None or millis <= 0:
        return None
    return millis // 1000


def _accumulate_file(total: LocalUsage, wire: Path) -> None:
    try:
        raw = wire.read_bytes()
    except OSError:
        return
    total.sessions += 1
    # BufRead::lines stops at the first line that is not UTF-8.
    for chunk in raw.split(b"\n"):
        try:
            line = chunk.decode("utf-8")
        except UnicodeDecodeError:
            break
        line = trim(line.removesuffix("\r"))
        if not line:
            continue
        try:
            value = v.loads(line)
        except ValueError:
            continue
        accumulate_line(total, value)
    created = _created_secs(wire)
    if created is not None:
        total.earliest(created)


def _session_wires(root: Path) -> list[Path]:
    found: list[tuple[int, str]] = []
    try:
        workspaces = list(os.scandir(root))
    except OSError:
        return []
    for workspace in workspaces:
        try:
            sessions = list(os.scandir(workspace.path))
        except OSError:
            continue
        for session in sessions:
            wire = Path(session.path) / "agents" / "main" / "wire.jsonl"
            try:
                st = wire.stat()
            except OSError:
                continue
            if wire.is_file():
                found.append((st.st_mtime_ns, str(wire)))
    newest = heapq.nlargest(MAX_SESSIONS_SCANNED, found)
    return [Path(path) for _, path in newest]


def local_usage_from(root: Path) -> LocalUsage | None:
    total = LocalUsage()
    for wire in _session_wires(root):
        _accumulate_file(total, wire)
    return total if total.sessions > 0 else None


def local_usage(deps: Deps) -> LocalUsage | None:
    return local_usage_from(kimi_home(deps) / "sessions")
