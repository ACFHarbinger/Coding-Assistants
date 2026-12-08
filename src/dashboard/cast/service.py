"""The suite as one JSON request and one JSON answer, for the control server and the dashboard.

    echo '{"op": "view"}' | PYTHONPATH=control python3 -m src.dashboard.cast.service [--repo DIR]

Answers are {"ok": true, "contract": 1, "op": ..., "data": ...} or {"ok": false, "error": ..., "message": ...}.
Reads the cards; the only file it can write is the HTML explorer under temp/character_stats/.
Exit code 0 for every answer but one: UNKNOWN_CHARACTER_EXIT, so that the HTTP routes can say 404
without changing the answer.

The imports here are stdlib only: the server imports this module, and an op that finds PyYAML or
jsonschema absent answers missing_dependency.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

CONTRACT = 1
UNKNOWN_CHARACTER_EXIT = 3
REPO = Path(__file__).resolve().parents[4]
CARDS_REL = "docs/design/characters"
HTML_REL = "temp/character_stats/character_stats.html"
MAX_NESTING = 16  # a real request is three levels deep


class BadRequest(ValueError):
    pass


class UnknownCharacter(BadRequest):
    pass


def failure(error: str, message: str, **extra) -> dict:
    return {"ok": False, "contract": CONTRACT, "error": error, "message": message, **extra}


def _category(request: dict, present: list) -> str | None:
    category = request.get("category") or None
    if category in (None, "all"):
        return None
    if category not in present:
        raise BadRequest(f"no characters in category {category!r}")
    return category


def _records_json(records, schema) -> list[dict]:
    paths = [f.path for f in schema.fields] + ["physical.palette", "age"]
    return [{"id": r.id, "base_id": r.base_id, "label": r.label, "category": r.category, "form": r.form_id,
             "values": {p: r.value(p) for p in paths if r.state(p)[0] != "unset"}} for r in records]


class _Context:
    def __init__(self, repo: Path):
        from .build import load_config
        from .parser import load_cast
        from .schema import load_schema

        self.repo = repo
        self.cards = repo / CARDS_REL
        self.schema_path = self.cards / "_card.schema.json"
        self.cfg = load_config()
        self.schema = load_schema(self.schema_path, self.cfg.get("ignore_fields", []))
        self.records = load_cast(self.cards, self.schema_path, include_forms=True)
        present = {r.category for r in self.records}
        ordered = self.schema.values("category") or tuple(sorted(present))
        self.categories = [c for c in ordered if c in present]

    def select(self, request: dict):
        from .parser import select

        return select(self.records, _category(request, self.categories), bool(request.get("forms")))

    def expressions(self) -> tuple:
        root = json.loads(self.schema_path.read_text(encoding="utf-8"))
        return tuple(root.get("$defs", {}).get("expression", {}).get("enum", []))


def _meta(ctx: _Context, request: dict) -> dict:
    return {"schema": ctx.schema.title, "categories": ctx.categories,
            "cards": sum(1 for r in ctx.records if not r.is_form),
            "forms": sum(1 for r in ctx.records if r.is_form),
            "fields": [{"path": f.path, "kind": f.kind, "values": list(f.values)} for f in ctx.schema.fields],
            "swatches": ctx.cfg.get("swatches", {}),
            "characters": [{"id": r.id, "label": r.label, "category": r.category}
                           for r in ctx.records if not r.is_form]}


def _view(ctx: _Context, request: dict) -> dict:
    from .build import build_view

    records = ctx.select(request)
    return {"view": build_view(records, ctx.schema, ctx.cfg), "records": _records_json(records, ctx.schema)}


def _health(ctx: _Context, request: dict) -> dict:
    from . import health

    return health.check(ctx.records, ctx.repo, ctx.cards, ctx.expressions())


def _composition(ctx: _Context, request: dict) -> dict:
    from . import composition, health

    ignore = set(ctx.cfg.get("coverage", {}).get("gap_ignore_values", []))
    return {"squads": composition.squads(ctx.records, ctx.schema, ignore),
            "wings": composition.wings(ctx.records, health.load_wings(ctx.repo))}


def _record(ctx: _Context, request: dict):
    cid = request.get("id")
    record = next((r for r in ctx.records if r.id == cid), None)
    if record is None:
        raise UnknownCharacter(f"no character with id {cid!r}")
    return record


def _art(ctx: _Context, request: dict) -> dict:
    """For GET /cast/art: the locks in the profile's order, each marked when the cards make its file T2.

    A file is T2 when any card that locks it is T2, or locks it for a T2 form.
    """
    record = _record(ctx, request)
    form_tier = {(r.base_id, r.form_id): r.form_tier for r in ctx.records if r.is_form}
    locks, t2 = {}, set()
    for r in ctx.records:
        if r.is_form:
            continue
        art = r.value("art") or {}
        locks[r.id] = []
        for lock in art.get("locks") or []:
            target = (ctx.repo / lock["path"]).resolve()
            locks[r.id].append((lock["path"], target))
            if "T2" in (art.get("tier"), form_tier.get((r.id, lock.get("form")))):
                t2.add(target)
    return {"locks": [{"path": path, "t2": target in t2} for path, target in locks[record.base_id]]}


def _profile(ctx: _Context, request: dict) -> dict:
    from . import compute, explore, health, relations

    record = _record(ctx, request)
    base = [r for r in ctx.records if not r.is_form]
    cast = base if not record.is_form else base + [record]
    look_cfg = ctx.cfg.get("lookalike", {})
    pairs = [p for p in relations.lookalikes(cast, look_cfg)["pairs"] if record.id in (p["a"], p["b"])]
    neighbours = [{"id": p["b"] if p["a"] == record.id else p["a"],
                   "label": p["b_label"] if p["a"] == record.id else p["a_label"],
                   "score": p["score"], "contexts": p["contexts"], "features": p["features"]} for p in pairs[:5]]
    counts = {f.path: compute.field_counts(cast, f) for f in ctx.schema.fields}
    rarity = next((x for x in explore.rarity(cast, counts, ctx.schema) if x["id"] == record.id), None)
    tbd = compute.tbd_report([record], ctx.schema, ctx.cfg.get("tbd", {}), relations.feature_weights(look_cfg))
    checked = health.check(ctx.records, ctx.repo, ctx.cards, ctx.expressions())
    return {"id": record.id, "label": record.label, "category": record.category, "file": record.file,
            "card": record.data,
            "forms": [{"id": r.id, "label": r.label, "kind": r.form_kind} for r in ctx.records
                      if r.is_form and r.base_id == record.base_id],
            "neighbours": neighbours, "rarity": rarity,
            "undecided": tbd["characters"][0] if tbd["characters"] else None,
            "art": next((a for a in checked["art"] if a["id"] == record.base_id), None),
            "issues": [i for i in checked["issues"] if i["id"] == record.base_id]}


def _traits(request: dict, key: str = "traits") -> dict:
    traits = request.get(key) or {}
    if not isinstance(traits, dict):
        raise BadRequest(f"{key} must be an object")
    return traits


def _what_if(ctx: _Context, request: dict) -> dict:
    from . import design

    return design.what_if(design.Cast(ctx.select(request), ctx.schema, ctx.cfg), _traits(request))


def _suggest(ctx: _Context, request: dict) -> dict:
    from . import design

    count, seed = request.get("count", 3), request.get("seed", 0)
    if not isinstance(count, int) or not isinstance(seed, int):
        raise BadRequest("count and seed must be whole numbers")
    cast = design.Cast(ctx.select(request), ctx.schema, ctx.cfg)
    return {"seed": seed, "suggestions": design.suggest(cast, _traits(request, "fixed"), max(1, min(count, 8)), seed)}


def _stub(ctx: _Context, request: dict) -> dict:
    from . import design

    return {"markdown": design.stub(_traits(request), ctx.schema, request.get("category") or "playable")}


def _html(ctx: _Context, request: dict) -> dict:
    from . import report
    from .build import build

    target = ctx.repo / HTML_REL
    target.parent.mkdir(parents=True, exist_ok=True)
    # Replaced in one step: a reader, also of a second request's run, never sees half a file.
    partial = target.with_name(f"{target.name}.{os.getpid()}.tmp")
    try:
        partial.write_text(report.render(build(ctx.cards, ctx.schema_path)), encoding="utf-8")
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
    return {"path": str(target)}


OPS = {"meta": _meta, "view": _view, "profile": _profile, "health": _health, "composition": _composition,
       "whatif": _what_if, "suggest": _suggest, "stub": _stub, "html": _html, "art": _art}


def respond(request, repo: Path = REPO) -> tuple[dict, int]:
    """The answer to one request, and the exit code that goes with it."""
    if not isinstance(request, dict) or request.get("op") not in OPS:
        return failure("bad_request", f"op must be one of: {', '.join(OPS)}"), 0
    try:
        from .design import BadTraits
        from .parser import InvalidCards

        try:
            data = OPS[request["op"]](_Context(Path(repo)), request)
        except InvalidCards as err:
            return failure("invalid_cards", f"{len(err.problems)} problem(s) in the cards", problems=err.problems), 0
        except UnknownCharacter as err:
            return failure("bad_request", str(err)), UNKNOWN_CHARACTER_EXIT
        except (BadRequest, BadTraits) as err:
            return failure("bad_request", str(err)), 0
    except ModuleNotFoundError as err:
        return failure("missing_dependency", f"{err.name} is not installed for {sys.executable}"), 0
    return {"ok": True, "contract": CONTRACT, "op": request["op"], "data": data}, 0


def handle(request, repo: Path = REPO) -> dict:
    return respond(request, repo)[0]


def _unusable(request) -> str | None:
    """Why a parsed request cannot be answered, since an answer may quote it back as UTF-8."""
    todo = [(request, 0)]
    while todo:
        value, depth = todo.pop()
        if depth > MAX_NESTING:
            return "the request is nested too deeply"
        if isinstance(value, str) and any("\ud800" <= c <= "\udfff" for c in value):
            return "the request holds text that is not valid Unicode"
        if isinstance(value, dict):
            todo += [(x, depth + 1) for pair in value.items() for x in pair]
        elif isinstance(value, list):
            todo += [(x, depth + 1) for x in value]
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="character-stats-service", description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO), help="checkout whose cards are read")
    repo = Path(ap.parse_args(argv).repo)
    code = 0
    try:
        request = json.loads(sys.stdin.read() or "{}")
    except (ValueError, RecursionError) as err:
        answer = failure("bad_request", f"not JSON: {err}")
    else:
        why = _unusable(request)
        if why:
            answer = failure("bad_request", why)
        else:
            answer, code = respond(request, repo)
    # default=str: YAML reads a bare date under an x- key as a date object.
    sys.stdout.write(json.dumps(answer, ensure_ascii=False, default=str) + "\n")
    return code


if __name__ == "__main__":
    sys.exit(main())
