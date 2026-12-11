"""Local monetization ledger. Numbers exist only after the overseer enters them."""

from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime, timezone

from src.shared.errors import JobError
from src.shared.paths import data_root

_LOCK = threading.Lock()
_SKUS = {"base", "ao_dlc", "steam_direct", "other"}
_KINDS = {"sale", "cost"}
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DISCLAIMER = (
    "Local ledger only. Nothing here is a Steamworks report until you enter it. "
    "The base game is the M-rated desktop build. The AO DLC is the roadmap presentation "
    "pack and is not a shipped product. The dashboard does not take payment."
)


def _path():
    folder = data_root() / "dashboard" / "economy"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "entries.json"


def _load() -> list[dict]:
    path = _path()
    if not path.is_file():
        return []
    value = json.loads(path.read_text(encoding="utf-8"))
    return value if isinstance(value, list) else []


def _save(entries: list[dict]) -> None:
    temporary = _path().with_suffix(".json.tmp")
    temporary.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")
    temporary.replace(_path())


def add_entry(*, sku: str, kind: str, date: str, units: object, price_cents: object, note: str = "") -> dict:
    if sku not in _SKUS:
        raise JobError("sku must be base, ao_dlc, steam_direct, or other")
    if kind not in _KINDS:
        raise JobError("kind must be sale or cost")
    if not isinstance(date, str) or not _DATE.fullmatch(date):
        raise JobError("date must be YYYY-MM-DD")
    if isinstance(units, bool) or not isinstance(units, int) or units < 1 or units > 1_000_000:
        raise JobError("units must be a positive integer")
    if isinstance(price_cents, bool) or not isinstance(price_cents, int) or price_cents < 0 or price_cents > 100_000_000:
        raise JobError("price_cents must be a non-negative integer")
    if not isinstance(note, str) or len(note) > 500:
        raise JobError("note is too long")
    entry = {
        "id": uuid.uuid4().hex,
        "sku": sku,
        "kind": kind,
        "date": date,
        "units": units,
        "price_cents": price_cents,
        "note": note.strip(),
        "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with _LOCK:
        entries = _load()
        entries.append(entry)
        _save(entries)
    return entry


def summary() -> dict:
    with _LOCK:
        entries = _load()
    by_sku: dict[str, dict[str, int]] = {}
    by_month: dict[str, dict[str, int]] = {}
    gross = cost = 0
    for entry in entries:
        amount = int(entry["units"]) * int(entry["price_cents"])
        sku = entry["sku"]
        month = str(entry["date"])[:7]
        sku_row = by_sku.setdefault(sku, {"sku": sku, "gross_cents": 0, "cost_cents": 0, "units": 0})
        month_row = by_month.setdefault(month, {"month": month, "gross_cents": 0, "cost_cents": 0})
        sku_row["units"] += int(entry["units"])
        if entry["kind"] == "sale":
            gross += amount
            sku_row["gross_cents"] += amount
            month_row["gross_cents"] += amount
        else:
            cost += amount
            sku_row["cost_cents"] += amount
            month_row["cost_cents"] += amount
    return {
        "disclaimer": _DISCLAIMER,
        "gross_cents": gross,
        "cost_cents": cost,
        "net_cents": gross - cost,
        "by_sku": [by_sku[key] for key in sorted(by_sku)],
        "by_month": [by_month[key] for key in sorted(by_month)],
        "entries": list(reversed(entries)),
    }
