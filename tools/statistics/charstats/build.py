"""Assemble every computed number into one result: one view per category filter and forms setting."""
from __future__ import annotations

from pathlib import Path

import yaml

from . import compute, explore, relations
from .parser import Record, load_cast, select
from .schema import SchemaInfo, load_schema

HERE = Path(__file__).resolve().parent
DEFAULT_CONFIG = HERE / "config.yaml"


def load_config(path: str | Path | None = None) -> dict:
    return yaml.safe_load(Path(path or DEFAULT_CONFIG).read_text(encoding="utf-8"))


def build_view(records: list[Record], schema: SchemaInfo, cfg: dict) -> dict:
    cov_cfg, look_cfg = cfg.get("coverage", {}), cfg.get("lookalike", {})
    counts = {f.path: compute.field_counts(records, f) for f in schema.fields}
    skip = set(cov_cfg.get("exclude_fields", []))
    cover = {f.path: compute.coverage(counts[f.path], f, cov_cfg) for f in schema.fields if f.path not in skip}
    diversity = sorted((compute.diversity(counts[f.path], f, cov_cfg.get("min_decided", 0))
                        for f in schema.fields if f.path not in skip),
                       key=lambda d: (d["score"] is None, d["score"] if d["score"] is not None else 0, d["path"]))
    age = compute.ages(records, schema, cfg.get("age", {}))
    look = relations.lookalikes(records, look_cfg)
    ex_cfg = cfg.get("explore", {})
    return {
        "n": len(records),
        "by_category": dict(compute._cats(records)),
        "counts": counts,
        "coverage": cover,
        "diversity": diversity,
        "age": age,
        "lookalikes": look,
        "palettes": relations.palettes(records, cfg.get("palette", {})),
        "romance": relations.romance(records),
        "tbd": compute.tbd_report(records, schema, cfg.get("tbd", {}), relations.feature_weights(look_cfg)),
        "design_next": compute.design_next(counts, schema, cover, age, cfg.get("design_next", {}), cov_cfg),
        "map": explore.cast_map(look["matrix"], look["ids"]),
        "clusters": explore.clusters(look["matrix"], look["ids"], ex_cfg.get("cluster_cut", 0.5)),
        "associations": explore.associations(records, schema, ex_cfg.get("association_min_decided", 6),
                                             skip | set(cov_cfg.get("no_crowding_fields", []))),
        "rarity": explore.rarity(records, counts, schema),
    }


def view_key(category: str | None, forms: bool) -> str:
    return f"{category or 'all'}/{'forms' if forms else 'base'}"


def build(cards_path, schema_path, config_path=None) -> dict:
    """Validate, parse and compute everything. Raises parser.InvalidCards on a bad card."""
    cfg = load_config(config_path)
    schema = load_schema(schema_path, cfg.get("ignore_fields", []))
    records = load_cast(cards_path, schema_path, include_forms=True)
    category_field = schema.get("category")
    present = {r.category for r in records}
    categories = [c for c in (category_field.values if category_field else sorted(present)) if c in present]
    views = {}
    for category in [None] + categories:
        for forms in (False, True):
            views[view_key(category, forms)] = build_view(select(records, category, forms), schema, cfg)
    return {
        "meta": {"schema": schema.title, "cards": sum(1 for r in records if not r.is_form),
                 "forms": sum(1 for r in records if r.is_form), "categories": categories,
                 "category_order": list(category_field.values) if category_field else categories,
                 "fields": [{"path": f.path, "kind": f.kind, "values": list(f.values)} for f in schema.fields],
                 "age_range": [schema.age_min, schema.age_max], "config": cfg},
        "records": [{"id": r.id, "base_id": r.base_id, "label": r.label, "category": r.category, "form": r.form_id,
                     "form_kind": r.form_kind, "file": r.file,
                     # null is TBD; an absent key is left out
                     "values": {p: r.value(p) for p in [f.path for f in schema.fields] + ["physical.palette", "age"]
                                if r.state(p)[0] != "unset"}}
                    for r in records],
        "views": views,
    }
