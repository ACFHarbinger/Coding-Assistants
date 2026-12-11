"""Kimi Code wire spend (``harness/kimi_spend.rs``).

``usage.record`` lines with scope ``turn`` (or no scope): ``inputOther`` prompt, ``output``
completion, cache read + creation one cache bucket. The key is
``<session dir>[:<time>]:line:<fnv1a64 of the raw line>``.
"""

from __future__ import annotations

import math
from pathlib import Path

from src.agents.harness.kimi_spawn import kimi_disk_session_id
from src.agents.providers import values as v
from src.agents.providers.spend.turns import (
    HarnessTurnUsage, nonblank_str, read_text, tail_start, utf8_name,
)
from src.agents.store.text import trim


def _session_dir_name(path: Path) -> str | None:
    if path.name == "" or path.parent == path:
        return None
    parent = path.parent
    if parent.name == "main":
        if parent.parent == parent:
            return None
        agents = parent.parent
        session_dir = agents.parent if agents.name == "agents" else agents
        if agents.name == "agents" and agents.parent == agents:
            return None
    else:
        session_dir = parent
    return utf8_name(session_dir.name) or None


def _usage_session(path: Path, capture_session_id: str | None) -> str:
    found = _session_dir_name(path)
    if found is None and capture_session_id is not None:
        found = kimi_disk_session_id(capture_session_id)
    return found if found is not None else "unknown"


def _cache(usage: dict) -> int | None:
    total = None
    for key in ("inputCacheRead", "inputCacheCreation"):
        amount = v.u32_of(usage.get(key))
        if amount is None:
            continue
        if total is None:
            total = amount
        else:
            total += amount
            if total > v.U32_MAX:
                return None  # checked_add
    return total


def _json_number(value: object) -> str | None:
    number = v.as_u64(value)
    if number is None:
        number = v.as_i64(value)
    if number is not None:
        return str(number)
    f = v.as_f64(value)
    return v.f64_display(f) if f is not None and math.isfinite(f) else None


def _turn(line: object, raw: str, session: str) -> HarnessTurnUsage | None:
    if v.as_str(v.get(line, "type")) != "usage.record":
        return None
    if isinstance(line, dict) and "usageScope" in line and v.as_str(line["usageScope"]) != "turn":
        return None
    usage = v.get(line, "usage")
    if not isinstance(usage, dict):
        return None
    prompt = v.u32_of(usage.get("inputOther"))
    completion = v.u32_of(usage.get("output"))
    cache = _cache(usage)
    if prompt is None and completion is None and cache is None:
        return None
    line_hash = v.stable_line_id(raw)
    time = v.get(line, "time")
    stamp = _json_number(time) if time is not None else None
    key = f"{session}:{stamp}:{line_hash}" if stamp is not None else f"{session}:{line_hash}"
    return HarnessTurnUsage("kimi", "kimi", "", nonblank_str(v.get(line, "model")), prompt, completion,
                            cache, key)


def kimi_measured_turns(path: Path, tail_lines: int, capture_session_id: str | None) -> list[HarnessTurnUsage]:
    raw = read_text(path)
    if raw is None:
        return []
    lines = v.rust_lines(raw)
    session = _usage_session(path, capture_session_id)
    turns = []
    for line in lines[tail_start(len(lines), tail_lines):]:
        trimmed = trim(line)
        if not trimmed:
            continue
        try:
            value = v.loads(trimmed)
        except ValueError:
            continue
        turn = _turn(value, line, session)
        if turn is not None:
            turns.append(turn)
    return turns
