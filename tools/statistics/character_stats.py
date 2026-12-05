"""Tabulate character cards (YAML front matter) and flag clashes.

Usage: python3 dashboard/tools/statistics/character_stats.py [folder]
Scans the folder recursively; files without front matter are skipped.
"""
import sys
from collections import defaultdict
from pathlib import Path

import yaml

FIELDS = ["age", "location", "role", "physical.eyes", "physical.hair", "physical.palette", "romance.preference"]


def load(folder):
    cards = []
    for f in sorted(Path(folder).rglob("*.md")):
        text = f.read_text()
        if text.startswith("---"):
            cards.append(yaml.safe_load(text.split("---", 2)[1]) | {"_file": f.name})
    return cards


def get(card, dotted):
    for k in dotted.split("."):
        card = (card or {}).get(k)
    return card


def show(v):
    if v is None:
        return "TBD"
    return ", ".join(v) if isinstance(v, list) else str(v)


def main(folder):
    cards = load(folder)
    label = lambda c: c["name"] + (f' "{c["alias"]}"' if c.get("alias") else "")
    print("| Name | " + " | ".join(f.split(".")[-1] for f in FIELDS) + " |")
    print("|" + "---|" * (len(FIELDS) + 1))
    for c in cards:
        print(f"| {label(c)} | " + " | ".join(show(get(c, f)) for f in FIELDS) + " |")

    print("\nClashes:")
    found = False
    for field in ("age", "physical.eyes", "physical.hair"):
        seen = defaultdict(list)
        for c in cards:
            if get(c, field) is not None:
                seen[get(c, field)].append(label(c))
        for v, who in seen.items():
            if len(who) > 1:
                found = True
                print(f"- same {field.split('.')[-1]} ({v}): {', '.join(who)}")
    by_room = defaultdict(list)
    for c in cards:
        by_room[c.get("location")].append(c)
    for room, cs in by_room.items():
        for i, a in enumerate(cs):
            for b in cs[i + 1:]:
                shared = set(get(a, "physical.palette") or []) & set(get(b, "physical.palette") or [])
                if shared:
                    found = True
                    print(f"- shared palette in {room}: {label(a)} and {label(b)} both use {', '.join(sorted(shared))}")
    if not found:
        print("- none")

    print("\nRomance pairs:")
    for c in cards:
        for p in get(c, "romance.pairs") or []:
            print(f"- {label(c)} with {p['with']}: \"{p['gate']}\"")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs/design/characters")
