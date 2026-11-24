#!/usr/bin/env python3
"""Check translation key literals against game/i18n/strings.csv.

A double-quoted tr("...") or translate("...") call is a key. Any other
double-quoted literal is a key when it matches ui.*, card.*, or battle.* and
does not end in a dot. A literal that ends in a dot is a concatenation prefix,
not a key. tr(variable) with no literal is ignored. Not a translation and not
a locale. Standard library only.
"""

import argparse
import csv
import re
import sys
from pathlib import Path

# game/ is three parents up from this file, same as check_glossary.py.
GAME = Path(__file__).resolve().parents[2]
DEFAULT_CSV = GAME / "i18n" / "strings.csv"
DEFAULT_ROOTS = (
    GAME / "scripts",
    GAME / "test",
)
_CALLS = ("tr", "translate")
# A trailing dot is a concatenation prefix ("card.effect."), not a key.
_HELD_KEY = re.compile(r"^(ui|card|battle)\.[A-Za-z0-9_.]*[A-Za-z0-9_]$")
# The *_icons_smoke.gd tests probe the missing-icon fallback with ids that
# intentionally do not exist. Those are icon asset ids, not translation keys,
# so they never belong in strings.csv.
_NEGATIVE_ICON_ID = re.compile(r"^ui\.icon\.[A-Za-z0-9_.]*does_not_exist$")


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
            if "keys" not in fields:
                return None, [f"{path}: missing keys column"]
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


def list_gd_files(root: Path) -> tuple[list[Path] | None, list[str]]:
    """`.gd` files under `root`, in path order."""
    if not root.is_dir():
        return None, [f"{root}: not a directory"]
    try:
        files = sorted(path for path in root.rglob("*.gd") if path.is_file())
    except OSError as exc:
        return None, [f"{root}: {exc}"]
    return files, []


def _is_ident_char(ch: str) -> bool:
    return ch == "_" or ch.isalnum()


def _skip_ws(text: str, index: int, line: int) -> tuple[int, int]:
    length = len(text)
    while index < length and text[index] in " \t\r\n":
        if text[index] == "\n":
            line += 1
        index += 1
    return index, line


def _skip_string(text: str, index: int, line: int) -> tuple[int, int]:
    """Move past one GDScript string. `index` points at the opening quote."""
    quote = text[index]
    length = len(text)
    triple = text.startswith(quote * 3, index)
    if triple:
        index += 3
        delim = quote * 3
        while index < length:
            if text[index] == "\n":
                line += 1
                index += 1
                continue
            if text[index] == "\\":
                index += 1
                if index < length and text[index] == "\n":
                    line += 1
                if index < length:
                    index += 1
                continue
            if text.startswith(delim, index):
                return index + 3, line
            index += 1
        return index, line
    index += 1
    while index < length:
        if text[index] == "\n":
            return index, line
        if text[index] == "\\":
            index += 1
            if index < length and text[index] == "\n":
                line += 1
            if index < length:
                index += 1
            continue
        if text[index] == quote:
            return index + 1, line
        index += 1
    return index, line


def _plain_literal(text: str, index: int) -> tuple[str, int] | None:
    """A double-quoted literal with no backslash. `index` is the opening quote.

    The second value is the index of the closing quote. None when the literal
    has an escape, a newline, or no close — the caller scans it as a string.
    """
    if index >= len(text) or text[index] != '"':
        return None
    cursor = index + 1
    length = len(text)
    while cursor < length:
        ch = text[cursor]
        if ch == "\n" or ch == "\\":
            return None
        if ch == '"':
            return text[index + 1 : cursor], cursor
        cursor += 1
    return None


def _literal_call(
    text: str, index: int, line: int
) -> tuple[str | None, int, int, int]:
    """Return the key when this is tr/translate of one plain literal.

    `index` is just after the call name. On a match, resume after the closing
    parenthesis. Otherwise resume where a normal scan should continue.
    """
    length = len(text)
    cursor, cursor_line = _skip_ws(text, index, line)
    if cursor >= length or text[cursor] != "(":
        return None, index, line, line
    cursor, cursor_line = _skip_ws(text, cursor + 1, cursor_line)
    literal = _plain_literal(text, cursor)
    if literal is None:
        return None, cursor, cursor_line, cursor_line
    key, close = literal
    after, after_line = _skip_ws(text, close + 1, cursor_line)
    if after >= length or text[after] != ")":
        return None, cursor, cursor_line, cursor_line
    return key, after + 1, after_line, cursor_line


def _held_key(text: str, index: int, line: int) -> tuple[str | None, int, int]:
    """A plain double-quoted ui/card/battle key, or None to keep scanning.

    Triple quotes and escaped literals are not keys. The caller skips those
    with the normal string scan. `index` is the opening quote.
    """
    if text.startswith('"""', index):
        return None, index, line
    literal = _plain_literal(text, index)
    if literal is None:
        return None, index, line
    key, close = literal
    if _HELD_KEY.fullmatch(key) is None:
        return None, close + 1, line
    return key, close + 1, line


def extract_literals(text: str) -> list[tuple[int, str]]:
    """tr, translate, and variable-held keys as (line, key), in source order."""
    found: list[tuple[int, str]] = []
    length = len(text)
    index = 0
    line = 1
    while index < length:
        ch = text[index]
        if ch == "\n":
            line += 1
            index += 1
            continue
        if ch == "#":
            index += 1
            while index < length and text[index] != "\n":
                index += 1
            continue
        if ch == '"':
            key, next_index, next_line = _held_key(text, index, line)
            if next_index != index:
                if key is not None:
                    found.append((line, key))
                index = next_index
                line = next_line
                continue
            index, line = _skip_string(text, index, line)
            continue
        if ch == "'":
            index, line = _skip_string(text, index, line)
            continue
        if _is_ident_char(ch) and (index == 0 or not _is_ident_char(text[index - 1])):
            start = index
            index += 1
            while index < length and _is_ident_char(text[index]):
                index += 1
            if text[start:index] in _CALLS:
                key, index, line, key_line = _literal_call(text, index, line)
                if key is not None:
                    found.append((key_line, key))
            continue
        index += 1
    return found


def scan_file(path: Path) -> tuple[list[tuple[int, str]], list[str]]:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [], [f"{path}: {exc}"]
    return extract_literals(text), []


def run(csv_path: Path, roots: list[Path]) -> int:
    keys, errors = read_csv_keys(csv_path)
    seen: set[str] = set()
    if keys is not None:
        for root in roots:
            files, dir_errors = list_gd_files(root)
            errors.extend(dir_errors)
            if files is None:
                continue
            for path in files:
                literals, file_errors = scan_file(path)
                errors.extend(file_errors)
                for line_no, key in literals:
                    if _NEGATIVE_ICON_ID.fullmatch(key) is not None:
                        continue
                    seen.add(key)
                    if key not in keys:
                        errors.append(f"{path}:{line_no}: missing {key}")
    if errors:
        for message in errors:
            print(message, file=sys.stderr)
        return 1
    print(f"{len(seen)} static keys")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Check double-quoted tr and translate literals, and other "
            "double-quoted ui., card., and battle. keys, in GDScript against "
            "the keys column of game/i18n/strings.csv. Literals that end in a "
            "dot are concatenation prefixes and are ignored. Not a translation "
            "and not a locale."
        )
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=DEFAULT_CSV,
        help="Godot CSV with a keys column (default: game/i18n/strings.csv)",
    )
    parser.add_argument(
        "--root",
        type=Path,
        action="append",
        default=None,
        help=(
            "Directory of .gd files to scan. Repeatable. "
            "Default: game/scripts and game/test."
        ),
    )
    args = parser.parse_args(argv)
    roots = args.root if args.root else list(DEFAULT_ROOTS)
    return run(args.csv, roots)


if __name__ == "__main__":
    sys.exit(main())
