"""Card health: what the schema cannot check because it is about other files.

Locked art that is gone or no longer matches its recorded hash, briefs and concept folders
that moved, and wings that disagree with the game's hub data. Read-only.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .parser import Record

WINGS_REL = "game/data/hub/annex_wings.json"
ART_REL = "game/art/concepts"


def load_wings(repo: Path) -> list[dict]:
    """Wings from the game's hub data, with the residents each one adds at any level."""
    path = repo / WINGS_REL
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [{"id": w["id"], "name": w.get("name") or w["id"],
             "levels": [level.get("level") for level in w.get("levels", [])],
             "residents": [r for level in w.get("levels", []) for r in level.get("residents_added", [])]}
            for w in data.get("wings", [])]


def lock_state(repo: Path, lock: dict) -> str:
    """'ok', 'changed', 'unhashed', 'missing' or 'outside' (a path that leaves the concept folder)."""
    root = (repo / ART_REL).resolve()
    target = (repo / lock["path"]).resolve()
    if not target.is_relative_to(root):
        return "outside"
    if not target.is_file():
        return "missing"
    if not lock.get("sha256"):
        return "unhashed"
    return "ok" if hashlib.sha256(target.read_bytes()).hexdigest() == lock["sha256"] else "changed"


_LOCK_PROBLEMS = {"missing": ("error", "locked art is missing"),
                  "changed": ("error", "locked art no longer matches its recorded hash"),
                  "outside": ("error", "lock path leaves the concept folder"),
                  "unhashed": ("warning", "locked art has no recorded hash")}


def check(records: list[Record], repo: Path, cards_dir: Path, expressions: tuple = ()) -> dict:
    """Issues (errors first) and an art row per base character."""
    wings = {w["id"]: w for w in load_wings(repo)}
    home = {resident: w["id"] for w in wings.values() for resident in w["residents"]}
    briefs = {p.name for p in cards_dir.rglob("*_brief.md")}
    issues: list[dict] = []
    art_rows: list[dict] = []
    for r in records:
        if r.is_form:
            continue

        def issue(severity, code, message, rec=r):
            issues.append({"severity": severity, "code": code, "id": rec.id, "label": rec.label, "message": message})

        art = r.value("art") or {}
        locks = []
        for lock in art.get("locks") or []:
            state = lock_state(repo, lock)
            locks.append({"path": lock["path"], "form": lock.get("form"), "expression": lock.get("expression"),
                          "take": lock.get("take"), "state": state})
            if state in _LOCK_PROBLEMS:
                severity, text = _LOCK_PROBLEMS[state]
                issue(severity, f"lock_{state}", f"{text}: {lock['path']}")
        concept = art.get("concept_dir")
        if concept and not (repo / concept).is_dir():
            issue("warning", "concept_dir_missing", f"concept folder does not exist: {concept}")
        brief = r.value("brief")
        if brief and brief not in briefs:
            issue("warning", "brief_missing", f"design brief is not in the card folder: {brief}")
        wing, level = r.value("wing"), r.value("wing_level")
        if wings and wing and wing not in wings:
            issue("error", "wing_unknown", f"wing {wing!r} is not in {WINGS_REL}")
        elif wing in wings and level is not None and level not in wings[wing]["levels"]:
            issue("warning", "wing_level_unknown", f"wing {wing!r} has no level {level}")
        if r.id in home and home[r.id] != wing:
            issue("warning", "wing_disagrees", f"the game places them in {home[r.id]!r}, the card says {wing!r}")
        listed = list(art.get("expressions") or [])
        art_rows.append({"id": r.id, "label": r.label, "category": r.category, "status": art.get("status"),
                         "tier": art.get("tier"), "locks": locks, "expressions": listed,
                         "expressions_missing": [e for e in expressions if e not in listed]})
    issues.sort(key=lambda i: (i["severity"] != "error", i["id"], i["code"]))
    return {"issues": issues, "errors": sum(1 for i in issues if i["severity"] == "error"),
            "warnings": sum(1 for i in issues if i["severity"] == "warning"),
            "art": art_rows, "expressions": list(expressions),
            "locks": sum(len(a["locks"]) for a in art_rows),
            "locks_ok": sum(1 for a in art_rows for lock in a["locks"] if lock["state"] == "ok")}
