"""Markdown summary of one view: the short version a person reads in a terminal or a PR."""
from __future__ import annotations


def _pct(x: float) -> str:
    return f"{round(x * 100)}%"


def _join(values, limit: int = 8) -> str:
    values = [str(v) for v in values]
    return ", ".join(values[:limit]) + (f" (+{len(values) - limit} more)" if len(values) > limit else "")


def age_ranges(labels: list[str]) -> list[str]:
    """Merge neighbouring empty bands: ['40–44', '45–49'] -> ['40–49']."""
    out: list[list[int]] = []
    for label in labels:
        lo, hi = (int(x) for x in label.split("–"))
        if out and out[-1][1] + 1 == lo:
            out[-1][1] = hi
        else:
            out.append([lo, hi])
    return [f"{lo}–{hi}" for lo, hi in out]


def render(result: dict, key: str, top: int = 8) -> str:
    view = result["views"][key]
    meta = result["meta"]
    lines = [f"# Character statistics ({key})", "",
             f"{view['n']} characters from {meta['cards']} cards ({_join(f'{n} {c}' for c, n in view['by_category'].items())}). "
             f"Schema `{meta['schema']}`."]

    age = view["age"]
    if age["overall"].get("n"):
        o = age["overall"]
        note = f"; {len(age['estimated_ids'])} estimated from apparent age" if age["estimated_ids"] else ""
        lines += ["", "## Age", "",
                  f"Mean {o['mean']}, median {o['median']}, range {o['min']}–{o['max']} (n={o['n']}{note}). "
                  f"Empty bands: {_join(age_ranges(age['empty_bands'])) or 'none'}.", "",
                  "| Category | n | Mean | Median | Range |", "|---|---|---|---|---|"]
        lines += [f"| {c} | {s['n']} | {s['mean']} | {s['median']} | {s['min']}–{s['max']} |" for c, s in age["by_category"].items()]

    gaps = sorted(((p, c["gaps"]) for p, c in view["coverage"].items() if c["gaps"]), key=lambda x: (-len(x[1]), x[0]))
    lines += ["", "## Top gaps (allowed values nobody has)", ""]
    lines += [f"- `{p}`: {_join(g)}" for p, g in gaps[:top]] or ["- none"]

    crowd = sorted(((c["share"], p, c) for p, cov in view["coverage"].items() for c in cov["crowded"]), key=lambda x: (-x[0], x[1]))
    lines += ["", "## Top crowding", ""]
    lines += [f"- `{p}` = {c['value']}: {c['count']} characters, {_pct(c['share'])} of those decided" for _, p, c in crowd[:top]] or ["- none"]

    samey = [d for d in view["diversity"] if d["score"] is not None][:top]
    lines += ["", "## Least diverse fields (normalised entropy, 0 = all the same)", ""]
    lines += [f"- `{d['path']}`: {d['score']:.2f} ({d['used']} of {d['possible']} values used, {d['decided']} decided)" for d in samey] or ["- none"]

    look = view["lookalikes"]
    lines += ["", "## Closest look-alikes", ""]
    for p in look["closest"][:top]:
        ctx = f" — **{', '.join(p['contexts'])}**" if p["contexts"] else ""
        lines.append(f"- {p['a_label']} / {p['b_label']}: {p['score']:.2f}{ctx}")
    if not look["closest"]:
        lines.append("- none")
    if look["flagged"]:
        lines.append(f"\n{len(look['flagged'])} pair(s) share a place, squad or scene and score above the flag threshold.")
    if look["skipped"]:
        lines.append(f"\n{look['skipped']} pair(s) not scored: too many visual fields are still TBD.")

    clashes = view["palettes"]["clashes"]
    lines += ["", "## Palette clashes by place", ""]
    for c in clashes[:top]:
        what = _join(c["shared_named"]) or f"main colour {c['same_main']}"
        lines.append(f"- {c['a_label']} / {c['b_label']} ({'; '.join(c['where'])}): {what}")
    if not clashes:
        lines.append("- none")

    rom = view["romance"]
    names = {n["id"]: n["label"] for n in rom["nodes"]}
    lines += ["", "## Romance pairs", "",
              f"{len(rom['edges'])} pairs. No pairs: {_join(names[i] for i in rom['unpaired']) or 'nobody'}. "
              f"Listed on one card only: {len(rom['one_sided'])}. Without a gate: {len(rom['no_gate'])}."]

    tbd = view["tbd"]
    lines += ["", "## TBD", "", f"{tbd['total']} undecided values across {sum(1 for c in tbd['characters'] if c['count'])} characters.", "",
              "Most blocking fields: " + (_join((f"`{f['path']}` ({f['count']})" for f in tbd["fields"]), 6) or "none") + ".", "",
              "Most blocked characters: " + (_join((f"{c['label']} ({c['count']})" for c in tbd["characters"] if c["count"]), 6) or "none") + "."]

    nxt = view["design_next"]
    lines += ["", "## What to design next", ""]
    empty = age_ranges(nxt["empty_age_bands"])
    if empty:
        lines.append(f"- No characters aged {_join(empty)}.")
    for t in nxt["take"]:
        kind = "no" if t["unused"] else "few"
        lines.append(f"- `{t['path']}`: {kind} {_join(t['values'], 6)} (diversity +{t['gain']:.2f})")
    if nxt["avoid"]:
        lines += ["", "Already crowded, best avoided: " + _join((f"`{a['path']}` = {a['value']}" for a in nxt["avoid"]), 6) + "."]
    return "\n".join(lines) + "\n"
