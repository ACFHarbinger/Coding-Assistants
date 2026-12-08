"""Validate character cards against _card.schema.json and check the rules a schema cannot.

Usage, from the repo root (or `just validation::character-cards` for every card):
    python3 control/src/dashboard/cast/validate_cards.py SCHEMA PATH [PATH ...]
PATH is a .yaml/.yml file, a .md card with YAML front matter, or a folder (scanned recursively).
Cross-file checks: unique ids, pair targets exist, pairs are mirrored with the same gate,
form ids are unique per card, and art.locks[].form names a form of that card.
Exit code 1 when anything fails. Needs PyYAML and jsonschema.

This module imports nothing from its package, so it also runs as a plain script. PyYAML and
jsonschema are imported where they are used: importing the module needs neither.
"""
import json
import sys
from pathlib import Path


def load(path):
    import yaml

    text = path.read_text(encoding="utf-8")
    if path.suffix == ".md":
        if not text.startswith("---"):
            return None
        text = text.split("---", 2)[1]
    return yaml.safe_load(text)


def collect(paths):
    for p in map(Path, paths):
        files = sorted(f for f in p.rglob("*") if f.suffix in (".md", ".yaml", ".yml")) if p.is_dir() else [p]
        for f in files:
            card = load(f)
            if isinstance(card, dict):
                yield f, card


def check(schema_path, paths):
    """Return (cards, problems): cards maps id to (file, card); problems is a list of messages."""
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(json.loads(Path(schema_path).read_text(encoding="utf-8")))
    cards, problems = {}, []
    for f, card in collect(paths):
        for e in sorted(validator.iter_errors(card), key=lambda e: list(e.absolute_path)):
            where = ".".join(str(x) for x in e.absolute_path) or "(card)"
            problems.append(f"{f.name}: {where}: {e.message}")
        cid = card.get("id") or f.stem
        if cid in cards:
            problems.append(f"{f.name}: id {cid!r} is already used by {cards[cid][0].name}")
        cards[cid] = (f, card)

    for cid, (f, card) in cards.items():
        forms = [x.get("id") for x in card.get("forms") or []]
        for dup in {x for x in forms if forms.count(x) > 1}:
            problems.append(f"{f.name}: form id {dup!r} is used twice")
        for lock in (card.get("art") or {}).get("locks") or []:
            if lock.get("form") and lock["form"] not in forms:
                problems.append(f"{f.name}: art lock names unknown form {lock['form']!r}")
        for pair in (card.get("romance") or {}).get("pairs") or []:
            other = pair.get("with")
            if other not in cards:
                problems.append(f"{f.name}: pair target {other!r} has no card")
                continue
            back = [p for p in (cards[other][1].get("romance") or {}).get("pairs") or [] if p.get("with") == cid]
            if not back:
                problems.append(f"{f.name}: pair with {other!r} is not mirrored on {cards[other][0].name}")
            elif back[0].get("gate") != pair.get("gate"):
                problems.append(f"{f.name}: gate {pair.get('gate')!r} differs from {back[0].get('gate')!r} on {cards[other][0].name}")

    return cards, problems


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["-h"], ["--help"]):
        print(__doc__)
        return 0
    if len(args) < 2:
        print(__doc__, file=sys.stderr)
        return 1
    schema_path, paths = args[0], args[1:]
    cards, problems = check(schema_path, paths)
    print(f"{len(cards)} cards checked, {len(problems)} problems")
    for line in problems:
        print("-", line)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
