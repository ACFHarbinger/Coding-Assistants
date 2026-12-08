"""Command line: validate, compute, print a Markdown summary, write the JSON and the HTML explorer.

Usage: PYTHONPATH=control python3 -m src.dashboard.cast [options]   (or `just validation::character-stats`)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="character-stats", description=__doc__.splitlines()[0])
    ap.add_argument("--cards", default=str(REPO / "docs/design/characters"), help="card folder (scanned recursively)")
    ap.add_argument("--schema", default=None, help="card schema (default: _card.schema.json in the card folder)")
    ap.add_argument("--config", default=None, help="thresholds and weights (default: config.yaml in the package)")
    ap.add_argument("--category", default=None, help="summarise one category only")
    ap.add_argument("--include-forms", action="store_true", help="count personas, states, phases and skins too")
    ap.add_argument("--out", default=str(REPO / "temp/character_stats"), help="folder for the JSON and HTML")
    ap.add_argument("--no-html", action="store_true", help="skip the HTML explorer")
    ap.add_argument("--quiet", action="store_true", help="do not print the Markdown summary")
    args = ap.parse_args(argv)

    # Imported here so that --help and the controllers table need neither PyYAML nor jsonschema.
    from . import report, summary
    from .build import build, view_key
    from .parser import InvalidCards

    schema = args.schema or str(Path(args.cards) / "_card.schema.json")
    try:
        result = build(args.cards, schema, args.config)
    except InvalidCards as err:
        print(f"Refusing to compute: {len(err.problems)} problem(s) in the cards.", file=sys.stderr)
        for line in err.problems:
            print(f"- {line}", file=sys.stderr)
        return 2
    key = view_key(args.category, args.include_forms)
    if key not in result["views"]:
        print(f"No characters in category {args.category!r}. Present: {', '.join(result['meta']['categories'])}", file=sys.stderr)
        return 2
    if not args.quiet:
        print(summary.render(result, key))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "character_stats.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    written = [out / "character_stats.json"]
    if not args.no_html:
        (out / "character_stats.html").write_text(report.render(result), encoding="utf-8")
        written.append(out / "character_stats.html")
    print("Wrote " + ", ".join(str(p) for p in written), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
