"""Import Inspect 0-4 ratings from a file. No dashboard code.

Two formats are accepted.

1. The desk verdict log, ``verdicts.jsonl``. One JSON object per line, as
   ``control/src/desk/media.py`` appends it. Fields used here: ``path``,
   ``verdict`` (``keep`` / ``maybe`` / ``reject``), optional ``score`` (integer
   0-4), ``note``, ``ts``, ``root``, ``worktree``. A missing score is kept as
   an unrated row and does not decide a gate. The newest row for a path wins
   (highest ``ts``, then the later line).

2. A compact JSON document::

       {"schema": "rp-stitch-ratings@1",
        "ratings": [{"case_id": "flat_pan", "score": 3, "side": "candidate",
                     "verdict": "keep", "note": "", "item": "panorama.png"}]}

``side`` is ``candidate`` or ``baseline`` when the owner rated a pair.
``case_id`` may be omitted when ``path`` or ``item`` contains a known case id.

This module only reads a file the caller points at. It does not open the
desk, and it does not know where the owner's live verdict log lives.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .cases import HarnessError
from .generator import CASE_IDS

SCHEMA_RATINGS = "rp-stitch-ratings@1"
VERDICTS = ("keep", "maybe", "reject")
SIDES = ("candidate", "baseline")


@dataclass(frozen=True)
class Rating:
    case_id: str
    score: int | None
    side: str = "candidate"
    verdict: str | None = None
    note: str = ""
    item: str = ""
    rater: str = ""
    ts: int | None = None
    source: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "case_id": self.case_id,
            "score": self.score,
            "side": self.side,
            "verdict": self.verdict,
            "note": self.note,
            "item": self.item,
            "rater": self.rater,
            "ts": self.ts,
            "source": self.source,
        }


def _score(raw: object, where: str) -> int | None:
    if raw is None:
        return None
    if isinstance(raw, bool) or not isinstance(raw, int) or not 0 <= raw <= 4:
        raise HarnessError(f"{where}: score must be an integer from 0 to 4 or omitted")
    return raw


def _side_from_text(text: str, explicit: object) -> str:
    if explicit is not None:
        side = str(explicit)
        if side not in SIDES:
            raise HarnessError(f"side must be one of {SIDES}")
        return side
    lowered = text.lower()
    if "baseline" in lowered:
        return "baseline"
    return "candidate"


def _case_from_text(text: str, explicit: object) -> str:
    if explicit is not None and str(explicit):
        case_id = str(explicit)
        if case_id not in CASE_IDS:
            raise HarnessError(f"unknown case_id {case_id!r}")
        return case_id
    parts = text.replace("\\", "/").split("/")
    for case_id in CASE_IDS:
        for part in parts:
            stem = part.split(".", 1)[0]
            if part == case_id or stem == case_id:
                return case_id
    raise HarnessError(
        "rating needs a case_id, or a path whose segments include a synthetic case id"
    )


def _verdict(raw: object) -> str | None:
    if raw is None or raw == "":
        return None
    verdict = str(raw)
    if verdict not in VERDICTS:
        raise HarnessError(f"verdict must be one of {VERDICTS}")
    return verdict


def _rating_from_mapping(raw: dict[str, object], *, source: str, line_no: int) -> Rating:
    where = f"{source}:{line_no}"
    item = str(raw.get("path") or raw.get("item") or "")
    case_id = _case_from_text(item, raw.get("case_id"))
    side = _side_from_text(item, raw.get("side"))
    ts_raw = raw.get("ts")
    if ts_raw is None:
        ts = None
    elif isinstance(ts_raw, bool) or not isinstance(ts_raw, int):
        raise HarnessError(f"{where}: ts must be an integer")
    else:
        ts = ts_raw
    return Rating(
        case_id=case_id,
        score=_score(raw.get("score"), where),
        side=side,
        verdict=_verdict(raw.get("verdict")),
        note=str(raw.get("note") or ""),
        item=item,
        rater=str(raw.get("rater") or raw.get("worktree") or ""),
        ts=ts,
        source=source,
    )


def _parse_jsonl(text: str, source: str) -> list[Rating]:
    ratings: list[Rating] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            raw = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise HarnessError(f"{source}:{line_no}: {exc}") from exc
        if not isinstance(raw, dict):
            raise HarnessError(f"{source}:{line_no}: each line must be an object")
        ratings.append(_rating_from_mapping(raw, source=source, line_no=line_no))
    return ratings


def _parse_document(raw: object, source: str) -> list[Rating]:
    if isinstance(raw, list):
        rows = raw
    elif isinstance(raw, dict):
        schema = raw.get("schema")
        if schema is not None and schema != SCHEMA_RATINGS:
            raise HarnessError(f"{source}: schema must be {SCHEMA_RATINGS}")
        rows = raw.get("ratings", raw.get("verdicts"))
        if rows is None:
            raise HarnessError(f"{source}: expected a ratings list")
    else:
        raise HarnessError(f"{source}: ratings file must be a JSON object or array")
    if not isinstance(rows, list):
        raise HarnessError(f"{source}: ratings must be a list")
    ratings: list[Rating] = []
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise HarnessError(f"{source}: rating {index} must be an object")
        ratings.append(_rating_from_mapping(row, source=source, line_no=index))
    return ratings


def load_ratings(path: Path) -> list[Rating]:
    """Read every rating row. Does not collapse duplicates; use :func:`latest`."""
    if not path.is_file():
        raise HarnessError(f"ratings file not found: {path}")
    text = path.read_text(encoding="utf-8")
    source = str(path)
    if path.suffix == ".jsonl" or _looks_like_jsonl(text):
        return _parse_jsonl(text, source)
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise HarnessError(f"{source}: {exc}") from exc
    return _parse_document(raw, source)


def _looks_like_jsonl(text: str) -> bool:
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith("#")]
    if len(lines) < 2:
        return False
    if lines[0].startswith("{") and lines[1].startswith("{"):
        try:
            json.loads(text)
        except json.JSONDecodeError:
            return True
        return False
    return False


def latest(ratings: list[Rating]) -> dict[tuple[str, str], Rating]:
    """Newest rating per ``(case_id, side)``. Later rows break timestamp ties."""
    chosen: dict[tuple[str, str], tuple[int, int, Rating]] = {}
    for index, rating in enumerate(ratings):
        key = (rating.case_id, rating.side)
        ts = rating.ts if rating.ts is not None else -1
        current = chosen.get(key)
        if current is None or (ts, index) >= (current[0], current[1]):
            chosen[key] = (ts, index, rating)
    return {key: item[2] for key, item in chosen.items()}


def lookup(ratings: list[Rating], case_id: str, side: str = "candidate") -> Rating | None:
    return latest(ratings).get((case_id, side))


def dump_ratings(ratings: list[Rating]) -> dict[str, object]:
    return {"schema": SCHEMA_RATINGS, "ratings": [rating.to_dict() for rating in ratings]}
