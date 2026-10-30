#!/usr/bin/env python3
"""Check that the English glossary matches game/i18n/strings.csv.

Compares keys and English text only. Not a translation and not a locale.
Standard library only.
"""

import argparse
import csv
import sys
from pathlib import Path

# game/ is three parents up from this file, same as pseudo_loc.py.
GAME = Path(__file__).resolve().parents[2]
DEFAULT_CSV = GAME / "i18n" / "strings.csv"
DEFAULT_GLOSSARY = GAME / "i18n" / "GLOSSARY.md"


def read_csv(path: Path) -> tuple[list[tuple[str, str]] | None, list[str]]:
    """Return rows, or None when the file cannot be compared."""
    try:
        handle = path.open(newline="", encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return None, [f"{path}: {exc}"]
    rows: list[tuple[str, str]] = []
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
                value = row.get("en")
                if value is None:
                    errors.append(f"{path}: missing English value for {key}")
                    continue
                rows.append((key, value))
        except csv.Error as exc:
            return None, [f"{path}: {exc}"]
    return rows, errors


def _cells(line: str) -> list[str] | None:
    """Split one Markdown table row. None if the line is not a row."""
    stripped = line.strip()
    if not stripped.startswith("|"):
        return None
    if not stripped.endswith("|"):
        return []
    raw = stripped[1:-1].split("|")
    cells = [cell.strip() for cell in raw]
    if len(raw) == 3:
        # Remove one Markdown padding space, preserving spaces in the value.
        cells[1] = raw[1].removeprefix(" ").removesuffix(" ")
    return cells


def _is_separator(cells: list[str]) -> bool:
    if not cells:
        return False
    for cell in cells:
        if "-" not in cell or cell.strip(":-") != "":
            return False
    return True


def read_glossary(path: Path) -> tuple[list[tuple[str, str]] | None, list[str]]:
    """Return key/English rows. A blank note is ignored."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return None, [f"{path}: {exc}"]
    rows: list[tuple[str, str]] = []
    errors: list[str] = []
    seen: dict[str, int] = {}
    for line_no, line in enumerate(text.splitlines(), start=1):
        cells = _cells(line)
        if cells is None:
            continue
        if len(cells) != 3:
            errors.append(f"{path}: bad table row on line {line_no}")
            continue
        if _is_separator(cells):
            continue
        key, english, _note = cells
        if key == "key" and english == "English":
            continue
        if key == "":
            errors.append(f"{path}: missing key on line {line_no}")
            continue
        if key in seen:
            errors.append(
                f"{path}: duplicate key {key} (first on line {seen[key]})"
            )
            continue
        seen[key] = line_no
        rows.append((key, english))
    return rows, errors


def compare(
    glossary_path: Path,
    csv_rows: list[tuple[str, str]],
    glossary_rows: list[tuple[str, str]],
) -> list[str]:
    errors: list[str] = []
    csv_map = dict(csv_rows)
    glossary_map = dict(glossary_rows)
    for key in csv_map:
        if key not in glossary_map:
            errors.append(f"{glossary_path}: missing key {key}")
    for key in glossary_map:
        if key not in csv_map:
            errors.append(f"{glossary_path}: extra key {key}")
    for key, english in csv_rows:
        other = glossary_map.get(key)
        if other is None or other == english:
            continue
        errors.append(f"{glossary_path}: English mismatch for {key}")
    return errors


def run(csv_path: Path, glossary_path: Path) -> int:
    csv_rows, csv_errors = read_csv(csv_path)
    glossary_rows, glossary_errors = read_glossary(glossary_path)
    errors = csv_errors + glossary_errors
    if csv_rows is not None and glossary_rows is not None:
        errors.extend(compare(glossary_path, csv_rows, glossary_rows))
    if errors:
        for message in errors:
            print(message, file=sys.stderr)
        return 1
    print(f"{len(csv_rows)} keys")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check that game/i18n/GLOSSARY.md matches the keys and English "
            "text in game/i18n/strings.csv. Not a translation and not a locale."
        )
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=DEFAULT_CSV,
        help="Godot CSV with keys and en columns (default: game/i18n/strings.csv)",
    )
    parser.add_argument(
        "--glossary",
        type=Path,
        default=DEFAULT_GLOSSARY,
        help="English glossary Markdown (default: game/i18n/GLOSSARY.md)",
    )
    args = parser.parse_args(argv)
    return run(args.csv, args.glossary)


if __name__ == "__main__":
    sys.exit(main())
