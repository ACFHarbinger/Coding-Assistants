"""Exploratory analysis on top of the look-alike scores: a 2-D cast map, look groups,
associations between traits, and how unusual each character is. Pure Python, no numpy."""
from __future__ import annotations

import math
from collections import Counter
from itertools import combinations

from .parser import Record
from .schema import SchemaInfo


def _distances(matrix: list[list]) -> list[list[float]]:
    known = [1 - v for row in matrix for v in row if v is not None]
    fill = sum(known) / len(known) if known else 1.0
    n = len(matrix)
    return [[0.0 if i == j else (1 - matrix[i][j] if matrix[i][j] is not None else fill) for j in range(n)] for i in range(n)]


def _top_eigen(b: list[list[float]], count: int = 2, steps: int = 300):
    """Largest eigenpairs of a symmetric matrix by power iteration with deflation."""
    n = len(b)
    out = []
    work = [row[:] for row in b]
    for k in range(count):
        v = [math.sin(1.7 * (i + 1) * (k + 1)) + 0.01 for i in range(n)]
        lam = 0.0
        for _ in range(steps):
            w = [sum(work[i][j] * v[j] for j in range(n)) for i in range(n)]
            norm = math.sqrt(sum(x * x for x in w))
            if norm < 1e-12:
                break
            v = [x / norm for x in w]
            lam = sum(v[i] * sum(work[i][j] * v[j] for j in range(n)) for i in range(n))
        out.append((lam, v))
        for i in range(n):
            for j in range(n):
                work[i][j] -= lam * v[i] * v[j]
    return out


def cast_map(matrix: list[list], ids: list[str]) -> dict:
    """Classical multidimensional scaling: similar characters land close together."""
    n = len(ids)
    if n < 3:
        return {"points": [{"id": i, "x": 0.0, "y": 0.0} for i in ids], "explained": None}
    d2 = [[x * x for x in row] for row in _distances(matrix)]
    row_mean = [sum(r) / n for r in d2]
    grand = sum(row_mean) / n
    b = [[-0.5 * (d2[i][j] - row_mean[i] - row_mean[j] + grand) for j in range(n)] for i in range(n)]
    pairs = _top_eigen(b)
    trace = sum(b[i][i] for i in range(n))
    coords = [[math.sqrt(max(lam, 0.0)) * v[i] for lam, v in pairs] for i in range(n)]
    explained = round(sum(max(lam, 0.0) for lam, _ in pairs) / trace, 3) if trace > 1e-12 else None
    return {"points": [{"id": ids[i], "x": round(coords[i][0], 4), "y": round(coords[i][1], 4)} for i in range(n)],
            "explained": explained}


def clusters(matrix: list[list], ids: list[str], cut: float) -> dict:
    """Average-linkage clustering. Returns the merge tree, a leaf order for the heatmap, and the groups under `cut`."""
    dist = _distances(matrix)
    members = {i: [i] for i in range(len(ids))}
    order = {i: [i] for i in range(len(ids))}
    merges = []
    next_id = len(ids)
    while len(members) > 1:
        best = None
        for a, b in combinations(sorted(members), 2):
            d = sum(dist[i][j] for i in members[a] for j in members[b]) / (len(members[a]) * len(members[b]))
            if best is None or d < best[0] - 1e-12:
                best = (d, a, b)
        d, a, b = best
        merges.append({"id": next_id, "left": a, "right": b, "height": round(d, 4), "size": len(members[a]) + len(members[b])})
        members[next_id] = members.pop(a) + members.pop(b)
        order[next_id] = order.pop(a) + order.pop(b)
        next_id += 1
    groups: dict[int, list[int]] = {i: [i] for i in range(len(ids))}
    for m in merges:
        if m["height"] <= cut:
            groups[m["id"]] = groups.pop(m["left"]) + groups.pop(m["right"])
        else:
            break
    leaf_order = next(iter(order.values())) if order else []
    return {"merges": merges, "order": [ids[i] for i in leaf_order], "cut": cut,
            "groups": sorted(([ids[i] for i in g] for g in groups.values() if len(g) > 1), key=lambda g: (-len(g), g))}


def associations(records: list[Record], schema: SchemaInfo, min_decided: int, skip: set = frozenset()) -> list[dict]:
    """Bias-corrected Cramér's V between every two single-value fields. Small casts make this noisy."""
    fields = [f for f in schema.fields if f.kind == "enum" and f.path not in skip]
    out = []
    for fa, fb in combinations(fields, 2):
        rows = [(r.value(fa.path), r.value(fb.path)) for r in records]
        rows = [(a, b) for a, b in rows if a is not None and b is not None]
        n = len(rows)
        ra, rb = Counter(a for a, _ in rows), Counter(b for _, b in rows)
        if n < min_decided or len(ra) < 2 or len(rb) < 2:
            continue
        joint = Counter(rows)
        chi2 = sum((joint.get((a, b), 0) - ra[a] * rb[b] / n) ** 2 / (ra[a] * rb[b] / n) for a in ra for b in rb)
        r, k = len(ra), len(rb)
        phi2 = max(0.0, chi2 / n - (k - 1) * (r - 1) / (n - 1))
        rc, kc = r - (r - 1) ** 2 / (n - 1), k - (k - 1) ** 2 / (n - 1)
        denom = min(kc - 1, rc - 1)
        v = math.sqrt(phi2 / denom) if denom > 1e-9 else 0.0
        top = max(joint.items(), key=lambda kv: (kv[1], str(kv[0])))
        out.append({"a": fa.path, "b": fb.path, "v": round(min(v, 1.0), 3), "n": n,
                    "most_common": {"a": top[0][0], "b": top[0][1], "count": top[1]}})
    return sorted(out, key=lambda x: (-x["v"], x["a"], x["b"]))


def rarity(records: list[Record], counts: dict, schema: SchemaInfo) -> list[dict]:
    """Mean surprisal (bits) of a character's decided values: high means unusual for this cast."""
    out = []
    for r in records:
        bits, rarest = [], None
        for f in schema.fields:
            if f.kind != "enum":
                continue
            state, value = r.state(f.path)
            c = counts[f.path]
            if state != "value" or not c["decided"]:
                continue
            share = next((v["count"] for v in c["values"] if v["value"] == value), 0) / c["decided"]
            if share <= 0:
                continue
            s = -math.log2(share)
            bits.append(s)
            if rarest is None or s > rarest[0]:
                rarest = (s, f.path, value)
        if bits:
            out.append({"id": r.id, "label": r.label, "category": r.category, "bits": round(sum(bits) / len(bits), 3),
                        "fields": len(bits), "rarest": {"path": rarest[1], "value": rarest[2]}})
    return sorted(out, key=lambda x: (-x["bits"], x["id"]))
