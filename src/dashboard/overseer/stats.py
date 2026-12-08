"""Ingest local telemetry JSONL and read recorded benchmark figures.

Figures come from files the overseer points at, or from the committed G2 record.
The dashboard does not invent players or win rates.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from common.paths import repo_root

from src.dashboard.scope import allowed_path
from src.shared.errors import JobError
from src.shared.paths import data_root

_EVENTS = {
    "run_start",
    "fight_start",
    "card_played",
    "meter_changed",
    "stance_changed",
    "fight_end",
    "run_end",
}
_BENCH_ROW = re.compile(
    r"^\|\s*(\d+)\s*\|[^|]+\|[^|]+\|[^|]+\|\s*([0-9]+(?:\.[0-9]+)?)\s*\|\s*(\d+)\s*\|\s*(pass|fail)\s*\|"
)
_MAX_BYTES = 20 * 1024 * 1024
_DISCLAIMER = (
    "Telemetry is local JSONL in schema 1. Benchmarks are the recorded G2 measurements "
    "in game/docs/ci. This is not a live player counter."
)


def _empty() -> dict:
    return {
        "events": 0,
        "runs": 0,
        "wins": 0,
        "losses": 0,
        "fights": 0,
        "win_rate": None,
        "cards": [],
        "bands": [],
        "stances": [],
        "encounters": [],
        "decks": [],
        "rejected_lines": 0,
        "source": "none",
        "benchmarks": recorded_benchmarks(),
        "disclaimer": _DISCLAIMER,
    }


def recorded_benchmarks() -> list[dict]:
    path = repo_root() / "game" / "docs" / "ci" / "G2-RP-25F.md"
    if not path.is_file():
        return []
    found = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = _BENCH_ROW.match(line.strip())
        if not match:
            continue
        found.append(
            {
                "name": f"G2 P-A greedy run {match.group(1)}",
                "games_per_min": float(match.group(2)),
                "lines": int(match.group(3)),
                "verdict": match.group(4),
                "source": "game/docs/ci/G2-RP-25F.md",
            }
        )
    return found


def analyze(text: str) -> dict:
    report = _empty()
    report["source"] = "ingested" if text.strip() else "none"
    cards: dict[str, int] = {}
    bands: dict[int, int] = {}
    stances: dict[int, int] = {}
    decks: dict[str, int] = {}
    encounters: dict[str, dict[str, int]] = {}
    open_encounter: dict[tuple[str, int], str] = {}
    runs = wins = losses = fights = events = rejected = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            rejected += 1
            continue
        if not isinstance(row, dict) or row.get("schema_version") != 1 or row.get("event") not in _EVENTS:
            rejected += 1
            continue
        events += 1
        event = row["event"]
        if event == "run_start":
            runs += 1
            deck = str(row.get("deck_id") or "unknown")
            decks[deck] = decks.get(deck, 0) + 1
        elif event == "fight_start":
            key = (str(row.get("run_id") or ""), int(row.get("fight_index") or 0))
            open_encounter[key] = str(row.get("encounter_id") or "unknown")
        elif event == "card_played":
            card = str(row.get("card_id") or "unknown")
            cards[card] = cards.get(card, 0) + 1
        elif event == "meter_changed" and isinstance(row.get("band"), int) and not isinstance(row.get("band"), bool):
            band = int(row["band"])
            bands[band] = bands.get(band, 0) + 1
        elif event == "stance_changed" and isinstance(row.get("stance_to"), int) and not isinstance(row.get("stance_to"), bool):
            stance = int(row["stance_to"])
            stances[stance] = stances.get(stance, 0) + 1
        elif event == "fight_end":
            fights += 1
            key = (str(row.get("run_id") or ""), int(row.get("fight_index") or 0))
            encounter = open_encounter.get(key, "unknown")
            bucket = encounters.setdefault(encounter, {"wins": 0, "losses": 0})
            if row.get("outcome") == "win":
                bucket["wins"] += 1
            elif row.get("outcome") == "loss":
                bucket["losses"] += 1
        elif event == "run_end":
            if row.get("won") is True:
                wins += 1
            elif row.get("won") is False:
                losses += 1
    finished = wins + losses
    report.update(
        {
            "events": events,
            "runs": runs,
            "wins": wins,
            "losses": losses,
            "fights": fights,
            "win_rate": (wins / finished) if finished else None,
            "cards": [{"id": key, "count": cards[key]} for key in sorted(cards, key=cards.get, reverse=True)],
            "bands": [{"band": key, "count": bands[key]} for key in sorted(bands)],
            "stances": [{"to": key, "count": stances[key]} for key in sorted(stances)],
            "encounters": [
                {"id": key, "wins": encounters[key]["wins"], "losses": encounters[key]["losses"]}
                for key in sorted(encounters)
            ],
            "decks": [{"id": key, "runs": decks[key]} for key in sorted(decks)],
            "rejected_lines": rejected,
        }
    )
    return report


def _store() -> Path:
    path = data_root() / "dashboard" / "stats"
    path.mkdir(parents=True, exist_ok=True)
    return path


def current_report() -> dict:
    path = _store() / "report.json"
    if not path.is_file():
        return _empty()
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["benchmarks"] = recorded_benchmarks()
    saved["disclaimer"] = _DISCLAIMER
    return saved


def ingest_text(text: str) -> dict:
    if not isinstance(text, str):
        raise JobError("telemetry text is empty")
    if len(text.encode("utf-8")) > _MAX_BYTES:
        raise JobError("telemetry file is too large")
    report = analyze(text)
    folder = _store()
    (folder / "ingested.jsonl").write_text(text, encoding="utf-8")
    (folder / "report.json").write_text(json.dumps(report) + "\n", encoding="utf-8")
    return report


def ingest_path(path_text: str) -> dict:
    path = allowed_path(path_text)
    if not path.is_file():
        raise JobError("telemetry file was not found", 404)
    if path.stat().st_size > _MAX_BYTES:
        raise JobError("telemetry file is too large")
    return ingest_text(path.read_text(encoding="utf-8"))
