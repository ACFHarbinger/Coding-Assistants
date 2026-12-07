"""Designing a new character: score a sketch against the cast, suggest sketches, and write a card stub.

Traits are a flat mapping of dotted field path to value (a list for multi-value fields).
Nothing here proposes a name, and nothing is written to disk.
"""
from __future__ import annotations

import random

import yaml

from . import compute, relations
from .parser import Record
from .schema import SchemaInfo


class BadTraits(ValueError):
    """A trait names an unknown field or a value the schema does not allow."""


def check_traits(traits: dict, schema: SchemaInfo) -> None:
    for path, value in traits.items():
        fld = schema.get(path)
        if fld is None or fld.kind == "tags":
            raise BadTraits(f"not a field that can be set: {path}")
        values = value if fld.kind == "multi" else [value]
        if not isinstance(values, list) or any(v not in fld.values for v in values):
            raise BadTraits(f"not an allowed value for {path}: {value!r}")


def _nest(traits: dict) -> dict:
    out: dict = {}
    for path, value in traits.items():
        *parents, leaf = path.split(".")
        node = out
        for key in parents:
            node = node.setdefault(key, {})
        node[leaf] = value
    return out


def _probe(traits: dict) -> Record:
    return Record("(sketch)", "(sketch)", "Sketch", "Sketch", "playable", _nest(traits), "")


class Cast:
    """The cast prepared once, so that many sketches can be scored against it."""

    def __init__(self, records: list[Record], schema: SchemaInfo, cfg: dict):
        self.records = records
        self.schema = schema
        self.cfg = cfg
        cov = cfg.get("coverage", {})
        self.ignore = set(cov.get("gap_ignore_values", []))
        self.look = cfg.get("lookalike", {})
        self.feats = self.look.get("features", [])
        self.sets = [(r, relations.feature_sets(r, self.feats)) for r in records]
        skip = set(cov.get("exclude_fields", []))
        self.counts = {f.path: compute.field_counts(records, f) for f in schema.fields if f.kind == "enum"}
        self.crowded = {(f.path, c["value"]) for f in schema.fields if f.kind == "enum" and f.path not in skip
                        for c in compute.coverage(self.counts[f.path], f, cov)["crowded"]}
        self._gain: dict = {}

    def used(self, path: str, value) -> int:
        counts = self.counts.get(path)
        if counts is None:
            return sum(1 for r in self.records if value in (r.value(path) or []))
        return next((v["count"] for v in counts["values"] if v["value"] == value), 0)

    def gain(self, path: str, value) -> tuple[float, float]:
        """(diversity before, after) adding one character with this value to a single-value field."""
        if (path, value) not in self._gain:
            rows = self.counts[path]["values"]
            k = len(self.schema.values(path))
            before = compute.entropy([v["count"] for v in rows], k) or 0.0
            after = compute.entropy([v["count"] + (v["value"] == value) for v in rows], k) or 0.0
            self._gain[(path, value)] = (abs(before), abs(after))
        return self._gain[(path, value)]

    def neighbours(self, traits: dict, top: int = 5) -> list[dict]:
        mine = relations.feature_sets(_probe(traits), self.feats)
        found = []
        for record, theirs in self.sets:
            score, cover, detail = relations.pair_score(mine, theirs, self.feats)
            if score is None or cover < self.look.get("min_compared", 0):
                continue
            found.append({"id": record.id, "label": record.label, "score": score, "compared": round(cover, 3),
                          "shared": [f"{d['name']}: {', '.join(d['shared'])}" for d in detail if d["shared"]]})
        return sorted(found, key=lambda n: (-n["score"], n["id"]))[:top]

    def effect(self, traits: dict) -> dict:
        """What adding this sketch would do: diversity per field, gaps filled, crowds joined."""
        diversity, fills, crowds = [], [], []
        for path, value in sorted(traits.items()):
            fld = self.schema.get(path)
            for item in value if fld.kind == "multi" else [value]:
                if self.used(path, item) == 0 and item not in self.ignore:
                    fills.append({"path": path, "value": item})
                if (path, item) in self.crowded:
                    crowds.append({"path": path, "value": item})
            if fld.kind == "enum":
                before, after = self.gain(path, value)
                diversity.append({"path": path, "before": before, "after": after, "delta": round(after - before, 4)})
        return {"diversity": diversity, "fills_gaps": fills, "adds_to_crowded": crowds,
                "total_gain": round(sum(d["delta"] for d in diversity), 4)}


def what_if(cast: Cast, traits: dict) -> dict:
    check_traits(traits, cast.schema)
    return {"traits": traits, "neighbours": cast.neighbours(traits), **cast.effect(traits)}


def _choices(cast: Cast, fixed: dict) -> dict:
    """Allowed values per suggested field, each with a weight that favours rarely used ones."""
    cfg = cast.cfg.get("suggest", {})
    out = {}
    for path in cfg.get("fields", []):
        fld = cast.schema.get(path)
        if fld is None or fld.kind != "enum" or path in fixed:
            continue
        values = [v for v in fld.values if v not in cast.ignore]
        floor = cfg.get("min_apparent_age")
        if path == "apparent_age" and floor in fld.values:
            values = [v for v in values if fld.values.index(v) >= fld.values.index(floor)]
        if values:
            out[path] = (values, [1.0 / (1 + cast.used(path, v)) ** 2 for v in values])
    return out


def suggest(cast: Cast, fixed: dict | None = None, count: int = 3, seed: int = 0) -> list[dict]:
    """The `count` best sketches that keep `fixed`, differ from each other, and look unlike the cast."""
    fixed = dict(fixed or {})
    check_traits(fixed, cast.schema)
    cfg = cast.cfg.get("suggest", {})
    rng = random.Random(seed)
    choices = _choices(cast, fixed)
    features = cast.schema.get("stats.features")
    pool = [v for v in features.values if v not in cast.ignore] if features else []
    pool_weights = [1.0 / (1 + cast.used("stats.features", v)) ** 2 for v in pool]
    candidates = []
    for _ in range(int(cfg.get("samples", 1500))):
        traits = {path: rng.choices(values, weights)[0] for path, (values, weights) in choices.items()}
        if pool and "stats.features" not in fixed:
            wanted = rng.randint(0, int(cfg.get("max_features", 2)))
            if wanted:
                traits["stats.features"] = sorted(set(rng.choices(pool, pool_weights, k=wanted)))
        if traits.get("stats.palette_accent") == traits.get("stats.palette_main"):
            traits.pop("stats.palette_accent", None)
        traits.update(fixed)
        closest = cast.neighbours(traits, top=1)
        gain = sum(cast.gain(p, v)[1] - cast.gain(p, v)[0] for p, v in traits.items() if cast.schema.get(p).kind == "enum")
        crowd = sum(1 for p, v in traits.items() if not isinstance(v, list) and (p, v) in cast.crowded)
        unlike = 1 - (closest[0]["score"] if closest else 0)
        score = gain - 0.05 * crowd + cfg.get("distinct_weight", 1.0) * unlike
        candidates.append((round(score, 6), len(candidates), traits))
    candidates.sort(key=lambda c: (-c[0], c[1]))
    picked: list[tuple] = []
    for score, _, traits in candidates:
        mine = relations.feature_sets(_probe(traits), cast.feats)
        if any((relations.pair_score(mine, other, cast.feats)[0] or 0) > cfg.get("max_between", 0.45)
               for _, _, other in picked):
            continue
        picked.append((score, traits, mine))
        if len(picked) >= count:
            break
    return [{"score": round(score, 4), **what_if(cast, traits)} for score, traits, _ in picked]


def stub(traits: dict, schema: SchemaInfo, category: str = "playable") -> str:
    """A card with the sketch filled in and everything else marked undecided, as Markdown with front matter."""
    check_traits(traits, schema)
    if category not in schema.values("category"):
        raise BadTraits(f"unknown category: {category}")
    nested = _nest(traits)
    stats = {key: None for key in ("height_cm", "height_class", "build", "bust", "skin_tone", "hair_colour",
                                   "hair_length", "hair_texture", "hair_style", "eye_colour", "palette_main")}
    stats.update(nested.get("stats", {}))
    card = {"version": schema.title, "id": "unnamed_character", "name": "Unnamed character", "category": category,
            "age": None, "apparent_age": nested.get("apparent_age") or "late-20s", "species": nested.get("species"),
            "role": "undecided", "status": "candidate"}
    if category == "playable":
        card.update({"squad": None, "brief": None})
    card.update({"open": ["name", "age", "role", "personality.traits"], "physical": {}, "stats": stats,
                 "abilities": nested.get("abilities", {}),
                 "personality": {"traits": ["undecided-first", "undecided-second"],
                                 "archetype": nested.get("personality", {}).get("archetype")},
                 "preferences": {"likes": [], "dislikes": [], "romance_tags": []}})
    front = yaml.safe_dump(card, sort_keys=False, allow_unicode=True, default_flow_style=False)
    return f"---\n{front}---\n\n# Unnamed character\n\nDraft from the concept suggester. Not reviewed.\n"
