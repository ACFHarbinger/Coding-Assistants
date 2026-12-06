"""W1-4: post-reveal Bradley-Terry leaderboard, verdict summary, next-pair selector and
LOSO metric audit. Stdlib only.

Blinding rule: ``blind.py`` stays blinded before reveal. Nothing in this module reads
``PRIVATE/mapping.csv`` unless ``reviews/reveal.json`` exists in the pack; pre-reveal
calls raise ``JobError(..., 409)``. After reveal, picks are joined with the mapping to
produce (winner, loser) outcomes between the baseline and each variant, and a
Bradley-Terry model (MLE = logistic regression, convex) is fit by IRLS in pure Python.
De-anonymisation keys under ``generation/benchmark/keys/`` are never read here.
"""

from __future__ import annotations

import json
import math
import random
from pathlib import Path

from src.artlab.jobs import JobError, data_root
from src.dashboard.review.blind import pairs as blind

BASELINE = "baseline"


# --------------------------------------------------------------------- verdicts.jsonl

def load_verdicts(path: Path | None = None) -> list[dict]:
    """All rows of ``verdicts.jsonl`` (append-only; latest line per (root, path) wins)."""
    path = path or (data_root() / "media" / "verdicts.jsonl")
    rows: list[dict] = []
    if not path.is_file():
        return rows
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get("path"), str) and row.get("verdict") in ("keep", "maybe", "reject"):
            rows.append(row)
    return rows


def verdict_summary(path: Path | None = None) -> dict:
    """Summary over the existing verdict log: counts per verdict and mean optional score.

    Latest line per (root, path) wins, matching the Review screen.
    """
    rows = load_verdicts(path)
    latest: dict[tuple[str, str], dict] = {}
    for row in rows:
        latest[(str(row.get("root") or ""), row["path"])] = row
    counts = {"keep": 0, "maybe": 0, "reject": 0}
    scores: list[int] = []
    per_root: dict[str, int] = {}
    for row in latest.values():
        counts[row["verdict"]] = counts.get(row["verdict"], 0) + 1
        per_root[str(row.get("root") or "")] = per_root.get(str(row.get("root") or ""), 0) + 1
        score = row.get("score")
        if isinstance(score, int) and not isinstance(score, bool) and 0 <= score <= 4:
            scores.append(score)
    return {
        "lines": len(rows),
        "files": len(latest),
        "verdicts": counts,
        "per_root": per_root,
        "scored": len(scores),
        "mean_score": (sum(scores) / len(scores)) if scores else None,
    }


# --------------------------------------------------------------------- Bradley-Terry

def _sigmoid(x: float) -> float:
    if x >= 0:
        return 1.0 / (1.0 + math.exp(-x))
    e = math.exp(x)
    return e / (1.0 + e)


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting; ridge handled by caller. Stdlib only."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            m[piv][col] = 1e-12
        m[col], m[piv] = m[piv], m[col]
        for r in range(col + 1, n):
            factor = m[r][col] / m[col][col]
            if factor == 0.0:
                continue
            for c in range(col, n + 1):
                m[r][c] -= factor * m[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        s = m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))
        x[r] = s / m[r][r]
    return x


def bt_fit(items: list[str], outcomes: list[tuple[str, str]], iters: int = 100) -> dict:
    """Bradley-Terry MLE via IRLS on the logistic pairwise model. Pure stdlib.

    ``outcomes`` are (winner, loser) item-name pairs. Returns ratings (log-odds scale,
    mean-centred) and the number of outcomes used. Items without outcomes get 0.0.
    """
    items = list(dict.fromkeys(items))
    idx = {item: i for i, item in enumerate(items)}
    outcomes = [(w, l) for w, l in outcomes if w in idx and l in idx and w != l]
    n = len(items)
    beta = [0.0] * n
    if outcomes:
        ridge = 1e-6
        for _ in range(iters):
            # X' W X and X' (y - p) for the pairwise logistic model
            xtwx = [[0.0] * n for _ in range(n)]
            xtb = [0.0] * n
            for w, l in outcomes:
                i, j = idx[w], idx[l]
                p = _sigmoid(beta[i] - beta[j])
                weight = max(p * (1.0 - p), 1e-9)
                xtwx[i][i] += weight
                xtwx[j][j] += weight
                xtwx[i][j] -= weight
                xtwx[j][i] -= weight
                resid = 1.0 - p
                xtb[i] += resid
                xtb[j] -= resid
            for i in range(n):
                xtwx[i][i] += ridge
            try:
                step = _solve(xtwx, xtb)
            except (ZeroDivisionError, OverflowError):
                break
            beta = [b + s for b, s in zip(beta, step)]
            if max(abs(s) for s in step) < 1e-10:
                break
    mean = sum(beta) / n if n else 0.0
    ratings = {item: beta[idx[item]] - mean for item in items}
    return {"ratings": ratings, "n_outcomes": len(outcomes)}


def bt_bootstrap(items: list[str], outcomes: list[tuple[str, str]], n_boot: int = 200, seed: int = 1234) -> dict:
    """Deterministic bootstrap CIs (2.5/97.5 percentiles) around the BT point ratings."""
    rng = random.Random(seed)
    base = bt_fit(items, outcomes)["ratings"]
    samples: dict[str, list[float]] = {item: [] for item in items}
    usable = [(w, l) for w, l in outcomes if w in base and l in base and w != l]
    for _ in range(max(n_boot, 1)):
        resampled = [usable[rng.randrange(len(usable))] for _ in usable] if usable else []
        fit = bt_fit(items, resampled)["ratings"]
        for item in items:
            samples[item].append(fit.get(item, 0.0))
    out = {}
    for item in items:
        vals = sorted(samples[item])
        k = len(vals)
        lo = vals[min(k - 1, max(0, int(0.025 * k)))]
        hi = vals[min(k - 1, max(0, int(0.975 * k) - 1))] if k > 1 else vals[0]
        out[item] = {"rating": base.get(item, 0.0), "lo": lo, "hi": hi}
    return out


# --------------------------------------------------------------------- pack leaderboard

def pack_outcomes(pack: str) -> dict:
    """(winner, loser) outcomes from a REVEALED pack. Pre-reveal: 409, mapping untouched."""
    pack_dir = blind._pack_dir(pack)
    reviews = blind._reviews_dir(pack_dir)
    if not (reviews / "reveal.json").is_file():
        raise JobError("pack is not revealed; the leaderboard is post-reveal only", 409)
    mapping = blind._mapping(pack_dir)  # allowed only after reveal.json exists
    files = [p for p in sorted(reviews.glob("*.json")) if p.name != "reveal.json"]
    loaded = [blind._load(p) or {} for p in files]
    loaded = [d for d in loaded if d.get("submitted")]
    outcomes: list[tuple[str, str]] = []
    ties = 0
    variants: set[str] = set()
    for number in sorted(mapping):
        sides = mapping[number]
        if set(sides) != {"left", "right"}:
            continue
        base_side = next((s for s, r in sides.items() if blind._is_baseline(r)), None)
        if base_side is None:
            continue
        cand_side = "right" if base_side == "left" else "left"
        variant = (sides.get(cand_side, {}).get("variant")) or Path(sides.get(cand_side, {}).get("source", "")).stem
        variants.add(variant)
        for data in loaded:
            choice = (data.get("picks", {}).get(number) or {}).get("choice")
            if choice not in ("left", "right"):
                if choice is not None:
                    ties += 1
                continue
            winner = BASELINE if choice == base_side else variant
            loser = variant if choice == base_side else BASELINE
            outcomes.append((winner, loser))
    return {
        "pack": pack,
        "reviewers": [d.get("reviewer", "?") for d in loaded],
        "variants": sorted(variants),
        "outcomes": outcomes,
        "ties": ties,
        "pairs": len(mapping),
    }


def pack_leaderboard(pack: str) -> dict:
    """Post-reveal BT leaderboard for a pack: ratings + bootstrap CIs + pick counts."""
    data = pack_outcomes(pack)
    items = [BASELINE] + data["variants"]
    fit = bt_fit(items, data["outcomes"])
    boot = bt_bootstrap(items, data["outcomes"])
    counts: dict[str, dict[str, int]] = {}
    for w, l in data["outcomes"]:
        counts.setdefault(w, {})["wins"] = counts.setdefault(w, {}).get("wins", 0) + 1
        counts.setdefault(l, {})["losses"] = counts.setdefault(l, {}).get("losses", 0) + 1
    return {
        "pack": pack,
        "revealed": True,
        "reviewers": data["reviewers"],
        "pairs": data["pairs"],
        "ties": data["ties"],
        "n_outcomes": fit["n_outcomes"],
        "leaderboard": [
            {"item": item, "rating": boot[item]["rating"], "ci95": [boot[item]["lo"], boot[item]["hi"]],
             "wins": counts.get(item, {}).get("wins", 0), "losses": counts.get(item, {}).get("losses", 0)}
            for item in sorted(items, key=lambda i: (-boot[i]["rating"], i))
        ],
    }


# --------------------------------------------------------------------- next-pair selector

def next_pair(stats: dict) -> dict:
    """Uncertainty-guided next-pair selector (ASAP/EIG-style heuristic).

    ``stats`` = ``{"items": {name: {"rating": float, "var": float, "votes": int}}}``.
    For each candidate pair the expected information gain is approximated by
    ``p*(1-p) * (var_i + var_j)`` with ``p = sigmoid(r_i - r_j)``, plus a small
    exploration bonus for items with few votes. Deterministic; ties break by name.
    """
    items = stats.get("items")
    if not isinstance(items, dict) or len(items) < 2:
        raise JobError("next-pair needs at least two items with stats")
    names = sorted(items)
    best = None
    for a_pos in range(len(names)):
        for b_pos in range(a_pos + 1, len(names)):
            a, b = names[a_pos], names[b_pos]
            ra, rb = items[a], items[b]
            try:
                r_a = float(ra.get("rating", 0.0)); r_b = float(rb.get("rating", 0.0))
                va = max(float(ra.get("var", 0.0)), 0.0); vb = max(float(rb.get("var", 0.0)), 0.0)
                votes_a = int(ra.get("votes", 0)); votes_b = int(rb.get("votes", 0))
            except (TypeError, ValueError):
                raise JobError("item stats need numeric rating/var/votes")
            p = _sigmoid(r_a - r_b)
            gain = p * (1.0 - p) * (va + vb)
            gain += 0.01 / (1.0 + min(votes_a, votes_b))  # explore under-voted items
            if best is None or gain > best[0] + 1e-12 or (abs(gain - best[0]) <= 1e-12 and (a, b) < (best[1], best[2])):
                best = (gain, a, b)
    gain, a, b = best
    return {"left": a, "right": b, "gain": round(gain, 6),
            "reason": "max p(1-p)*(var_left+var_right) plus few-votes exploration"}


# --------------------------------------------------------------------- rank correlation / LOSO

def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def spearman(xs: list[float], ys: list[float]) -> float | None:
    """Spearman rank correlation with average ties; None when undefined (n<2 or flat)."""
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    rx, ry = _ranks(list(xs)), _ranks(list(ys))
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den_x = math.sqrt(sum((a - mx) ** 2 for a in rx))
    den_y = math.sqrt(sum((b - my) ** 2 for b in ry))
    if den_x == 0.0 or den_y == 0.0:
        return None
    return num / (den_x * den_y)


def loso_spearman(rows: list[dict], metric_key: str, rating_key: str, group_key: str) -> dict:
    """Leave-one-group-out Spearman of an automated metric against BT ratings.

    ``rows``: ``[{"group": shot, "metric": float, "rating": float}]``. BT ratings are
    global; each group is evaluated on its own (left out of the aggregate), which
    exposes per-shot sign flips, plus the overall coefficient over all rows.
    """
    groups: dict[str, list[dict]] = {}
    for row in rows:
        g = str(row.get(group_key, ""))
        groups.setdefault(g, []).append(row)
    per_group: dict[str, float | None] = {}
    for g, grp in sorted(groups.items()):
        per_group[g] = spearman([float(r[metric_key]) for r in grp], [float(r[rating_key]) for r in grp])
    overall = spearman([float(r[metric_key]) for r in rows], [float(r[rating_key]) for r in rows])
    return {"overall": overall, "per_group": per_group, "n_groups": len(groups), "n_rows": len(rows)}
