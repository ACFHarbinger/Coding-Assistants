"""Who covers what: combat roles, weapons and elements per squad, and who staffs each wing."""
from __future__ import annotations

from .parser import Record
from .schema import SchemaInfo

KIT_FIELDS = ("abilities.combat_role", "abilities.element", "abilities.weapon")


def squads(records: list[Record], schema: SchemaInfo, ignore_values: set) -> list[dict]:
    """One row per squad. `missing` lists the allowed values nobody in the squad has."""
    groups: dict = {}
    for r in records:
        if not r.is_form and r.value("squad") is not None:
            groups.setdefault(r.value("squad"), []).append(r)
    out = []
    for squad, members in sorted(groups.items()):
        fields = []
        for path in KIT_FIELDS:
            fld = schema.get(path)
            if fld is None:
                continue
            held: dict = {}
            undecided = []
            for r in members:
                value = r.value(path)
                if value is None:
                    undecided.append(r.id)
                else:
                    held.setdefault(value, []).append(r.id)
            fields.append({"path": path, "held": held, "undecided": undecided,
                           "missing": [v for v in fld.values if v not in held and v not in ignore_values]})
        out.append({"squad": squad, "members": [{"id": r.id, "label": r.label} for r in members], "fields": fields})
    return out


def wings(records: list[Record], game_wings: list[dict]) -> list[dict]:
    """Each wing in the game with the cards placed there and the game's residents that have no card yet."""
    base = [r for r in records if not r.is_form]
    known = {r.id for r in base}
    return [{"id": w["id"], "name": w["name"],
             "cards": [{"id": r.id, "label": r.label} for r in base if r.value("wing") == w["id"]],
             "residents": w["residents"],
             "residents_without_card": [x for x in w["residents"] if x not in known]}
            for w in game_wings]
