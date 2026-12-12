"""Relations between characters: look-alikes, palette clashes and the romance pairing graph."""
from __future__ import annotations

from itertools import combinations

from .parser import Record


def feature_weights(cfg: dict) -> dict:
    """Blocking weight per field: a feature's weight, shared by its fields."""
    return {path: feat["weight"] for feat in cfg.get("features", []) for path in feat["fields"][:1]}


def _feature_set(r: Record, feat: dict):
    """Pooled decided values of a feature, or None when its first field is TBD or unset."""
    out: set = set()
    for i, path in enumerate(feat["fields"]):
        state, value = r.state(path)
        if state != "value":
            if i == 0:
                return None
            continue
        out.update(str(v).casefold() for v in (value if isinstance(value, list) else [value]))
    return out


def _contexts(a: Record, b: Record, paired: set) -> list[str]:
    out = []
    for key in ("wing", "location", "squad"):
        va, vb = a.value(key), b.value(key)
        if va is not None and str(va).casefold() == str(vb).casefold():
            out.append(f"same {key}")
    if frozenset((a.base_id, b.base_id)) in paired:
        out.append("paired")
    return out


def feature_sets(r: Record, feats: list[dict]) -> list:
    return [_feature_set(r, f) for f in feats]


def pair_score(sets_a: list, sets_b: list, feats: list[dict]) -> tuple[float | None, float, list]:
    """(similarity, share of the total weight compared, per-feature detail). TBD features are left out."""
    total = sum(f["weight"] for f in feats) or 1.0
    got = compared = 0.0
    detail = []
    for feat, sa, sb in zip(feats, sets_a, sets_b):
        if sa is None or sb is None or not (sa | sb):
            continue
        j = len(sa & sb) / len(sa | sb)
        got += feat["weight"] * j
        compared += feat["weight"]
        detail.append({"name": feat["name"], "match": round(j, 3), "shared": sorted(sa & sb)})
    return (round(got / compared, 4) if compared else None), compared / total, detail


def lookalikes(records: list[Record], cfg: dict) -> dict:
    """Weighted pairwise similarity over the visual features. TBD features are left out of a pair's score."""
    feats = cfg.get("features", [])
    sets = {r.id: feature_sets(r, feats) for r in records}
    paired = {frozenset((r.base_id, p["with"])) for r in records for p in (r.value("romance.pairs") or [])}
    ids = [r.id for r in records]
    index = {rid: i for i, rid in enumerate(ids)}
    matrix = [[None] * len(ids) for _ in ids]
    pairs = []
    for a, b in combinations(records, 2):
        if a.base_id == b.base_id:
            continue
        score, cover, detail = pair_score(sets[a.id], sets[b.id], feats)
        usable = score is not None and cover >= cfg.get("min_compared", 0)
        if usable:
            matrix[index[a.id]][index[b.id]] = matrix[index[b.id]][index[a.id]] = score
        ctx = _contexts(a, b, paired)
        pairs.append({"a": a.id, "b": b.id, "a_label": a.label, "b_label": b.label, "score": score,
                      "compared": round(cover, 3), "usable": usable, "contexts": ctx, "features": detail,
                      "flagged": bool(usable and ctx and score >= cfg.get("flag_threshold", 1))})
    ranked = sorted((p for p in pairs if p["usable"]), key=lambda p: (-p["score"], p["a"], p["b"]))
    return {"ids": ids, "labels": [r.label for r in records], "matrix": matrix, "pairs": ranked,
            "closest": ranked[: cfg.get("top", 10)], "flagged": [p for p in ranked if p["flagged"]],
            "skipped": sum(1 for p in pairs if not p["usable"])}


def palettes(records: list[Record], cfg: dict) -> dict:
    """Named palettes per location/wing, and pairs in one place that share a colour."""
    groups: dict[str, list[Record]] = {}
    for r in records:
        for key in cfg.get("group_by", []):
            value = r.value(key)
            if value is not None:
                groups.setdefault(f"{key}: {value}", []).append(r)
    grid = [{"group": g, "members": [{"id": r.id, "label": r.label, "named": r.value("physical.palette") or [],
                                      "main": r.value("stats.palette_main"), "accent": r.value("stats.palette_accent")}
                                     for r in rs]} for g, rs in sorted(groups.items())]
    clashes: dict[frozenset, dict] = {}
    for group, members in sorted(groups.items()):
        for a, b in combinations(members, 2):
            if a.base_id == b.base_id:
                continue
            na = {str(c).casefold() for c in a.value("physical.palette") or []}
            nb = {str(c).casefold() for c in b.value("physical.palette") or []}
            same_main = a.value("stats.palette_main") is not None and a.value("stats.palette_main") == b.value("stats.palette_main")
            if not (na & nb) and not same_main:
                continue
            row = clashes.setdefault(frozenset((a.id, b.id)), {"a": a.id, "b": b.id, "a_label": a.label, "b_label": b.label,
                                                             "where": [], "shared_named": sorted(na & nb),
                                                             "same_main": a.value("stats.palette_main") if same_main else None})
            row["where"].append(group)
    return {"grid": grid, "clashes": sorted(clashes.values(), key=lambda c: (-len(c["shared_named"]), c["a"], c["b"]))}


def romance(records: list[Record]) -> dict:
    """Pairing graph from the base cards: edges, gates, nobody-pairs and one-sided listings."""
    base = [r for r in records if not r.is_form]
    known = {r.id: r for r in base}
    listed = {(r.id, p["with"]): p for r in base for p in (r.value("romance.pairs") or [])}
    edges, one_sided, missing = {}, [], []
    for (a, b), pair in sorted(listed.items()):
        if b not in known:
            missing.append({"from": a, "to": b, "gate": pair.get("gate")})
            continue
        back = listed.get((b, a))
        if back is None:
            one_sided.append({"from": a, "to": b, "gate": pair.get("gate")})
        key = frozenset((a, b))
        if key not in edges:
            lo, hi = sorted((a, b))
            edges[key] = {"a": lo, "b": hi, "a_label": known[lo].label, "b_label": known[hi].label,
                          "gate": pair.get("gate"), "status": pair.get("status"), "mirrored": back is not None,
                          "gate_match": back is None or back.get("gate") == pair.get("gate")}
    degree = {r.id: 0 for r in base}
    for e in edges.values():
        degree[e["a"]] += 1
        degree[e["b"]] += 1
    return {"nodes": [{"id": r.id, "label": r.label, "category": r.category, "degree": degree[r.id]} for r in base],
            "edges": sorted(edges.values(), key=lambda e: (e["a"], e["b"])),
            "unpaired": [r.id for r in base if degree[r.id] == 0], "one_sided": one_sided, "missing_targets": missing,
            "no_gate": [e for e in edges.values() if e["gate"] is None]}
