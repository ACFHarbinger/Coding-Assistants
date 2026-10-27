#!/usr/bin/env python3
"""Check that card JSON has the translation keys the card browser requests.

Looks up `card.<id>`, `card.<id>.text`, face text, effect types, and targets
in the English CSV. Not a translation and not a locale. Standard library only.
"""

import argparse
import csv
import json
import sys
from pathlib import Path

# game/ is three parents up from this file, same as check_glossary.py.
GAME = Path(__file__).resolve().parents[2]
DEFAULT_CSV = GAME / "i18n" / "strings.csv"
DEFAULT_CARD_DIRS = (
    GAME / "data" / "cards" / "p_a",
    GAME / "data" / "cards" / "p_b",
)
_FACE_NAMES = ("composure", "abandon")
# Deck-shaped fixtures next to the prototype cards, not one card per file.
_FIXTURE_NAMES = ("sample", "invalid", "valid")


def read_csv_keys(path: Path) -> tuple[set[str] | None, list[str]]:
    """Return translation keys, or None when the file cannot be compared."""
    try:
        handle = path.open(newline="", encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return None, [f"{path}: {exc}"]
    keys: set[str] = set()
    errors: list[str] = []
    with handle:
        try:
            reader = csv.DictReader(handle)
            fields = reader.fieldnames or []
            if "keys" not in fields or "en" not in fields:
                return None, [f"{path}: missing keys or en column"]
            seen: dict[str, int] = {}
            for line_no, row in enumerate(reader, start=2):
                key = row.get("keys")
                if key is None or key == "":
                    errors.append(f"{path}: missing key on line {line_no}")
                    continue
                if key in seen:
                    errors.append(
                        f"{path}: duplicate key {key} (first on line {seen[key]})"
                    )
                    continue
                seen[key] = line_no
                keys.add(key)
        except csv.Error as exc:
            return None, [f"{path}: {exc}"]
    return keys, errors


def is_fixture(path: Path) -> bool:
    """True for sample, invalid, and valid fixture files and directories."""
    stem = path.stem
    parent = path.parent.name
    for name in _FIXTURE_NAMES:
        if parent == name or stem == name or stem.startswith(name + "_"):
            return True
    return False


def list_card_files(directory: Path) -> tuple[list[Path] | None, list[str]]:
    """JSON files directly in `directory`, fixtures left out."""
    try:
        entries = list(directory.iterdir())
    except OSError as exc:
        return None, [f"{directory}: {exc}"]
    files: list[Path] = []
    for path in entries:
        if path.suffix != ".json" or not path.is_file():
            continue
        if is_fixture(path):
            continue
        files.append(path)
    files.sort()
    return files, []


def load_card(path: Path) -> tuple[dict | None, str | None]:
    """One card object. The id field is required."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return None, f"{path}: {exc}"
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, f"{path}: {exc}"
    card_id = data.get("id") if isinstance(data, dict) else None
    if not isinstance(card_id, str) or card_id == "":
        return None, f"{path}: missing id"
    return data, None


def _effect_rows(node: dict) -> list[dict]:
    """Effect rows the browser walks, including both faces."""
    faces = node.get("faces")
    if isinstance(faces, dict) and faces and "effects" not in node:
        rows: list[dict] = []
        for face_name in _FACE_NAMES:
            face = faces.get(face_name)
            if isinstance(face, dict):
                rows.extend(_effect_rows(face))
        return rows
    rows = []
    effects = node.get("effects", [])
    if isinstance(effects, list):
        for effect in effects:
            if isinstance(effect, dict):
                rows.append(effect)
    return rows


def _unique(items: list[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        ordered.append(item)
    return ordered


def required_keys(card: dict) -> list[str]:
    """Keys `card_frame`, `card_face`, and `card_catalog_view` already request."""
    card_id = card["id"]
    needed = [f"card.{card_id}", f"card.{card_id}.text"]
    faces = card.get("faces")
    if isinstance(faces, dict):
        for face_name in _FACE_NAMES:
            if face_name in faces:
                needed.append(f"card.{card_id}_{face_name}.text")
    saw_target = False
    for row in _effect_rows(card):
        kind = row.get("type")
        if isinstance(kind, str) and kind != "":
            needed.append(f"card.effect.{kind}")
        if "target" not in row:
            continue
        saw_target = True
        target = row.get("target")
        if not isinstance(target, str) or target == "":
            needed.append("card.target.self")
        else:
            needed.append(f"card.target.{target}")
    if not saw_target:
        needed.append("card.target.self")
    return _unique(needed)


def missing_lines(card_path: Path, card: dict, keys: set[str]) -> list[str]:
    return [
        f"{card_path}: missing {key}"
        for key in required_keys(card)
        if key not in keys
    ]


def run(csv_path: Path, card_directories: list[Path]) -> int:
    keys, errors = read_csv_keys(csv_path)
    if keys is None:
        for message in errors:
            print(message, file=sys.stderr)
        return 1
    for directory in card_directories:
        files, dir_errors = list_card_files(directory)
        errors.extend(dir_errors)
        if files is None:
            continue
        for path in files:
            card, error = load_card(path)
            if error is not None or card is None:
                if error is not None:
                    errors.append(error)
                continue
            errors.extend(missing_lines(path, card, keys))
    if errors:
        for message in errors:
            print(message, file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check that P-A and P-B card files have the translation keys the "
            "card browser already requests. Not a translation and not a locale."
        )
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=DEFAULT_CSV,
        help="Godot CSV with keys and en columns (default: game/i18n/strings.csv)",
    )
    parser.add_argument(
        "--cards",
        type=Path,
        action="append",
        default=None,
        help=(
            "Directory of card JSON files (one object per file). "
            "Repeatable. Default: game/data/cards/p_a and p_b."
        ),
    )
    args = parser.parse_args(argv)
    directories = args.cards if args.cards else list(DEFAULT_CARD_DIRS)
    return run(args.csv, directories)


if __name__ == "__main__":
    sys.exit(main())
