"""Playtests telemetry: JSONL parsing, summary, and Godot user-folder lookup.

Schema version 1 as written by game/scripts/telemetry/telemetry_log.gd.
Stdlib only. Parsing never raises on content.
"""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any

ENV_DIR = "ROGUE_PLAY_TELEMETRY_DIR"
DEFAULT_APP_NAME = "Rogue Play"


# ---------------------------------------------------------------- parsing


def _to_text(source: Any) -> str:
    if isinstance(source, (bytes, bytearray)):
        return bytes(source).decode("utf-8", errors="replace")
    if isinstance(source, Path):
        return source.read_bytes().decode("utf-8", errors="replace")
    if isinstance(source, str):
        # A str is a path only if it is a single line that names a file.
        if "\n" not in source and "{" not in source and len(source) < 4096:
            try:
                p = Path(source)
                if p.is_file():
                    return p.read_bytes().decode("utf-8", errors="replace")
            except (OSError, ValueError):
                pass
        return source
    return ""


def parse_jsonl(source: Any) -> tuple[list[dict], int]:
    """Return (events, malformed_count). Blank lines are ignored; lines that
    are not a JSON object with a string 'event' count as malformed."""
    try:
        text = _to_text(source)
    except OSError:
        return [], 0
    events: list[dict] = []
    malformed = 0
    for line in text.splitlines():
        line = line.strip().lstrip("﻿")
        if not line:
            continue
        try:
            row = json.loads(line)
        except (ValueError, RecursionError):
            malformed += 1
            continue
        if not isinstance(row, dict) or not isinstance(row.get("event"), str):
            malformed += 1
            continue
        events.append(row)
    return events, malformed


def _int(v: Any, default: int = 0) -> int:
    if isinstance(v, bool):
        return default
    if isinstance(v, int):
        return v
    if isinstance(v, float) and not math.isnan(v) and abs(v) < 1e15:
        return int(v)
    return default


def _iso_seconds(a: Any, b: Any) -> float | None:
    from datetime import datetime

    try:
        t0 = datetime.fromisoformat(str(a).replace("Z", "+00:00"))  # noqa: FURB162
        t1 = datetime.fromisoformat(str(b).replace("Z", "+00:00"))  # noqa: FURB162
        return max(0.0, (t1 - t0).total_seconds())
    except (ValueError, TypeError):
        return None


def summarise(events: list[dict], malformed: int = 0) -> dict:
    """Aggregate parsed events. Unknown events are counted in 'events' only."""
    s: dict[str, Any] = {
        "schema_version": None,
        "run_id": None,
        "deck_id": None,
        "rules_build": None,
        "run_seed": None,
        "started_at": None,
        "events": len(events),
        "malformed_lines": _int(malformed),
        "fights": 0,
        "wins": 0,
        "losses": 0,
        "cards_played": 0,
        "cards_by_id": {},
        "meter_bands": {},
        "stance_changes": 0,
        "turns_total": 0,
        "run_finished": False,
        "run_won": None,
        "fights_completed": 0,
        "run_length_s": None,
    }
    cards: dict[str, int] = s["cards_by_id"]
    bands: dict[str, int] = s["meter_bands"]
    fight_ends = 0
    run_end_completed: int | None = None
    ended_at = None
    for ev in events:
        if not isinstance(ev, dict):
            continue
        kind = ev.get("event")
        if s["schema_version"] is None and "schema_version" in ev:
            s["schema_version"] = ev.get("schema_version")
        if s["run_id"] is None and isinstance(ev.get("run_id"), str):
            s["run_id"] = ev["run_id"]
        if kind == "run_start":
            for k in ("deck_id", "rules_build", "run_seed", "started_at"):
                if s[k] is None and k in ev:
                    s[k] = ev[k]
        elif kind == "fight_start":
            s["fights"] += 1
        elif kind == "card_played":
            s["cards_played"] += 1
            cid = str(ev.get("card_id", ""))
            cards[cid] = cards.get(cid, 0) + 1
        elif kind == "meter_changed":
            b = str(_int(ev.get("band"), 0))
            bands[b] = bands.get(b, 0) + 1
        elif kind == "stance_changed":
            s["stance_changes"] += 1
        elif kind == "fight_end":
            fight_ends += 1
            if ev.get("outcome") == "win":
                s["wins"] += 1
            elif ev.get("outcome") == "loss":
                s["losses"] += 1
            s["turns_total"] += max(0, _int(ev.get("turns")))
        elif kind == "run_end":
            s["run_finished"] = True
            s["run_won"] = bool(ev.get("won")) if "won" in ev else None
            run_end_completed = _int(ev.get("fights_completed"), fight_ends)
            if isinstance(ev.get("ended_at"), str):
                ended_at = ev["ended_at"]
    s["fights_completed"] = run_end_completed if run_end_completed is not None else fight_ends
    # The v1 writer only stamps started_at, so this stays null unless a row
    # carries an ISO 'ended_at' (not emitted today).
    if s["started_at"] and ended_at:
        s["run_length_s"] = _iso_seconds(s["started_at"], ended_at)
    return s


# ------------------------------------------------------- Godot user folder


def _project_godot() -> Path:
    # control/src/dashboard/ -> repo root is parents[3]
    return Path(__file__).resolve().parents[3] / "game" / "project.godot"


def _read_project_settings() -> tuple[str, bool, str]:
    """(config/name, use_custom_user_dir, custom_user_dir_name)."""
    name, use_custom, custom = DEFAULT_APP_NAME, False, ""
    try:
        text = _project_godot().read_text(encoding="utf-8", errors="replace")
    except OSError:
        return name, use_custom, custom
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"^\[(.+)\]$", line)
        if m:
            section = m.group(1)
            continue
        if section != "application":
            continue
        m = re.match(r'^config/(name|use_custom_user_dir|custom_user_dir_name)\s*=\s*(.*)$', line)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        sval = val[1:-1] if len(val) >= 2 and val[0] == '"' and val[-1] == '"' else val
        if key == "name" and sval:
            name = sval
        elif key == "use_custom_user_dir":
            use_custom = val.lower() == "true"
        elif key == "custom_user_dir_name":
            custom = sval
    return name, use_custom, custom


def telemetry_dir() -> Path:
    """Folder Godot maps user://telemetry to on Linux (may not exist)."""
    override = os.environ.get(ENV_DIR, "").strip()
    if override:
        return Path(override).expanduser()
    name, use_custom, custom = _read_project_settings()
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    data_home = Path(xdg) if xdg and os.path.isabs(xdg) else Path.home() / ".local" / "share"
    if use_custom and custom:
        base = data_home / custom
    else:
        base = data_home / "godot" / "app_userdata" / name
    return base / "telemetry"


def list_candidates() -> dict:
    folder = telemetry_dir()
    runs: list[dict] = []
    try:
        root = folder.resolve()
        entries = list(folder.iterdir())
    except OSError:
        return {"folder": str(folder), "runs": []}
    for p in entries:
        try:
            if p.suffix.lower() != ".jsonl" or p.is_symlink() or not p.is_file():
                continue
            if p.resolve().parent != root:
                continue
            st = p.stat()
        except OSError:
            continue
        runs.append(
            {"path_name": p.name, "run_id": p.stem, "bytes": st.st_size, "mtime": st.st_mtime}
        )
    runs.sort(key=lambda r: (r["mtime"], r["path_name"]), reverse=True)
    return {"folder": str(folder), "runs": runs}


def newest_candidate() -> Path | None:
    runs = list_candidates()["runs"]
    if not runs:
        return None
    return telemetry_dir() / runs[0]["path_name"]
