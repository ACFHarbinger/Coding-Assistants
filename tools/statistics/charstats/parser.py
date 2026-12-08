"""Load the cards, validate them, and normalise them into one record per character.

A record is the base card, or the base card with one form (persona, state, phase, skin)
laid over it. A value is in one of three states: decided, TBD (null) or unset (key absent).
"""
from __future__ import annotations

import copy
import importlib
import sys
from dataclasses import dataclass
from pathlib import Path

TBD = "TBD"
UNSET = "(unset)"
NONE = "(none)"

_HERE = Path(__file__).resolve().parent


class InvalidCards(Exception):
    """Raised when the validator reports problems; .problems lists them."""

    def __init__(self, problems: list[str]):
        super().__init__(f"{len(problems)} card problems")
        self.problems = problems


@dataclass
class Record:
    id: str
    base_id: str
    name: str
    label: str
    category: str
    data: dict
    file: str
    form_id: str | None = None
    form_kind: str | None = None

    @property
    def is_form(self) -> bool:
        return self.form_id is not None

    def state(self, path: str):
        """Return ('value', v), ('tbd', None) or ('unset', None) for a dotted path."""
        cur = self.data
        for key in path.split("."):
            if not isinstance(cur, dict) or key not in cur:
                return "unset", None
            cur = cur[key]
        return ("tbd", None) if cur is None else ("value", cur)

    def value(self, path: str):
        return self.state(path)[1]


def _validator():
    """The existing validator lives beside this package as a plain script."""
    parent = str(_HERE.parent)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    return importlib.import_module("validate_cards")


def _overlay(base: dict, over: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _overlay(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def load_cast(cards_path: str | Path, schema_path: str | Path, include_forms: bool = True) -> list[Record]:
    """Validate first; refuse to go on when a card is invalid. Forms follow their base record."""
    cards, problems = _validator().check(str(schema_path), [str(cards_path)])
    if problems:
        raise InvalidCards(problems)
    records: list[Record] = []
    for cid in sorted(cards):
        path, card = cards[cid]
        base = {k: v for k, v in card.items() if k != "forms"}
        records.append(Record(cid, cid, card["name"], card["name"], card["category"], base, path.name))
        if not include_forms:
            continue
        for form in card.get("forms") or []:
            layer = {k: form[k] for k in ("physical", "stats", "abilities") if isinstance(form.get(k), dict)}
            form_name = form.get("name") or form["id"]
            records.append(Record(f"{cid}/{form['id']}", cid, card["name"], f"{card['name']} ({form_name})",
                                  card["category"], _overlay(base, layer), path.name, form["id"], form.get("kind")))
    return records


def select(records: list[Record], category: str | None = None, forms: bool = False) -> list[Record]:
    """Base records by default; forms only when asked. category=None keeps every category."""
    return [r for r in records if (forms or not r.is_form) and (category is None or r.category == category)]
