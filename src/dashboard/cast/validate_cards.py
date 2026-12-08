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


def _why(err):
    """One line for a file that cannot be loaded, without the local path an OSError carries."""
    mark = getattr(err, "problem_mark", None)
    if mark is not None:
        return f"line {mark.line + 1}, column {mark.column + 1}: {err.problem}"
    return f"{type(err).__name__}: {getattr(err, 'strerror', None) or err}"


def collect(paths, problems):
    """Yield (file, card) for every mapping; a file that cannot be loaded is added to problems."""
    for p in map(Path, paths):
        files = sorted(f for f in p.rglob("*") if f.suffix in (".md", ".yaml", ".yml")) if p.is_dir() else [p]
        for f in files:
            try:
                card = load(f)
            except ModuleNotFoundError:
                raise  # PyYAML is absent: not the card's fault
            except Exception as err:  # PyYAML also raises ValueError, KeyError and others
                problems.append(f"{f.name}: cannot be loaded: {_why(err)}")
                continue
            if isinstance(card, dict):
                yield f, card


# The checks across files also run over cards the schema has rejected, so they assume no types.
def _mapping(value):
    return value if isinstance(value, dict) else {}


def _mappings(value):
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def check(schema_path, paths):
    """Return (cards, problems): cards maps id to (file, card); problems is a list of messages."""
    from jsonschema import Draft202012Validator

    validator = Draft202012Validator(json.loads(Path(schema_path).read_text(encoding="utf-8")))
    cards, problems = {}, []
    for f, card in collect(paths, problems):
        try:
            errors = sorted(validator.iter_errors(card),
                            key=lambda e: [(isinstance(x, str), x) for x in e.absolute_path])
        except (TypeError, RecursionError) as err:  # jsonschema fails on a key such as `on:` or `1:`
            problems.append(f"{f.name}: (card): cannot be checked, is every key text? ({err})")
            errors = []
        for e in errors:
            where = ".".join(str(x) for x in e.absolute_path) or "(card)"
            problems.append(f"{f.name}: {where}: {e.message}")
        cid = card.get("id")
        if not isinstance(cid, str) or not cid:
            cid = f.stem
        if cid in cards:
            problems.append(f"{f.name}: id {cid!r} is already used by {cards[cid][0].name}")
        cards[cid] = (f, card)

    for cid, (f, card) in cards.items():
        forms = [x["id"] for x in _mappings(card.get("forms")) if isinstance(x.get("id"), str)]
        for dup in {x for x in forms if forms.count(x) > 1}:
            problems.append(f"{f.name}: form id {dup!r} is used twice")
        for lock in _mappings(_mapping(card.get("art")).get("locks")):
            if lock.get("form") and lock["form"] not in forms:
                problems.append(f"{f.name}: art lock names unknown form {lock['form']!r}")
        for pair in _mappings(_mapping(card.get("romance")).get("pairs")):
            other = pair.get("with")
            if not isinstance(other, str) or other not in cards:
                problems.append(f"{f.name}: pair target {other!r} has no card")
                continue
            theirs = _mappings(_mapping(cards[other][1].get("romance")).get("pairs"))
            back = [p for p in theirs if p.get("with") == cid]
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
