#!/usr/bin/env python3
"""Summarise the asset manifest: rows by kind and status, drafts awaiting the owner (T214).

CPU only, read-only. ``--drafts`` lists every draft row id. Run from the repo root:
``python3 pipeline/src/assets/registry/assets_status.py`` (or ``just assets-status``).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402

MANIFEST = _paths.MANIFEST_PATH


def summarise(assets: list[dict[str, object]]) -> dict[str, Counter[str]]:
    table: dict[str, Counter[str]] = defaultdict(Counter)
    for row in assets:
        table[str(row.get("kind", "?"))][str(row.get("status", "?"))] += 1
    return table


def render(assets: list[dict[str, object]], *, drafts: bool = False) -> str:
    table = summarise(assets)
    states = sorted({s for c in table.values() for s in c})
    lines = ["kind".ljust(18) + "".join(s.rjust(13) for s in states) + "total".rjust(8)]
    totals: Counter[str] = Counter()
    for kind in sorted(table):
        c = table[kind]
        totals.update(c)
        lines.append(
            kind.ljust(18)
            + "".join(str(c.get(s, 0)).rjust(13) for s in states)
            + str(sum(c.values())).rjust(8)
        )
    lines.append(
        "all".ljust(18)
        + "".join(str(totals.get(s, 0)).rjust(13) for s in states)
        + str(sum(totals.values())).rjust(8)
    )
    waiting = [r for r in assets if r.get("status") == "draft"]
    lines.append("")
    lines.append(f"{len(waiting)} draft row(s) await an owner keep before they can be locked.")
    if drafts:
        by_kind: dict[str, list[str]] = defaultdict(list)
        for r in waiting:
            by_kind[str(r.get("kind", "?"))].append(str(r["id"]))
        for kind in sorted(by_kind):
            lines.append(f"  {kind}: " + ", ".join(by_kind[kind]))
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, default=MANIFEST)
    ap.add_argument("--drafts", action="store_true", help="list draft row ids per kind")
    args = ap.parse_args()
    data = json.loads(args.manifest.read_text(encoding="utf-8"))
    print(render(list(data["assets"]), drafts=args.drafts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
