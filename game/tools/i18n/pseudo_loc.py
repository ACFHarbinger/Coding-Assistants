#!/usr/bin/env python3
"""Write a pseudo-localized copy of the English Godot CSV for overflow checks.

The English text is kept, wrapped, and padded. This is not a translation and
not a locale. Standard library only.
"""

import argparse
import csv
import re
import sys
from pathlib import Path

DEFAULT_CSV = Path(__file__).resolve().parents[2] / "i18n" / "strings.csv"

# printf-style tokens Godot's `%` operator keeps: %% and conversions such as
# %s, %d, %0.2f, %-10s, %1$s. A bare percent in "25% less" is not a token.
_PLACEHOLDER = re.compile(
    r"%(?:%|(?:\d+\$)?[-+0 #]*\d*(?:\.\d+)?[diouxXeEfFgGaAcspn])"
)
_PAD = "~"


class PseudoError(Exception):
    """The source CSV or the pseudo result cannot be trusted."""


def pad_count(length: int) -> int:
    """About 30% of `length`, half up, and at least one mark."""
    if length <= 0:
        return 1
    return max(1, (length * 3 + 5) // 10)


def placeholders(text: str) -> list[str]:
    return [match.group(0) for match in _PLACEHOLDER.finditer(text)]


def transform_value(text: str) -> str:
    """Wrap English in brackets and append reversible pad marks.

    The marks sit outside the closing bracket, so a trailing pad character in
    the English text is not part of the filler. Strip `]` plus this many marks
    and the leading `[` to recover the source.
    """
    return "[" + text + "]" + (_PAD * pad_count(len(text)))


def unwrap(pseudo: str, source: str) -> str:
    suffix = "]" + (_PAD * pad_count(len(source)))
    if not pseudo.startswith("[") or not pseudo.endswith(suffix):
        raise PseudoError("padding is not reversible")
    return pseudo[len("[") : len(pseudo) - len(suffix)]


def read_rows(path: Path) -> list[tuple[str, str]]:
    try:
        handle = path.open(newline="", encoding="utf-8")
    except OSError as exc:
        raise PseudoError(str(exc)) from exc
    with handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames or []
        if "keys" not in fields or "en" not in fields:
            raise PseudoError(f"{path}: missing keys or en column")
        rows: list[tuple[str, str]] = []
        seen: dict[str, int] = {}
        for line_no, row in enumerate(reader, start=2):
            key = row.get("keys")
            if key is None or key == "":
                raise PseudoError(f"{path}:{line_no}: missing key")
            if key in seen:
                raise PseudoError(
                    f"{path}:{line_no}: duplicate key {key} (first on line {seen[key]})"
                )
            seen[key] = line_no
            value = row.get("en")
            if value is None:
                raise PseudoError(f"{path}:{line_no}: missing English value for {key}")
            rows.append((key, value))
    if not rows:
        raise PseudoError(f"{path}: no keys")
    return rows


def check_rows(
    source_rows: list[tuple[str, str]], pseudo_rows: list[tuple[str, str]]
) -> list[str]:
    errors: list[str] = []
    source_keys = [key for key, _ in source_rows]
    pseudo_keys = [key for key, _ in pseudo_rows]
    if len(source_keys) != len(set(source_keys)):
        errors.append("duplicate key in source")
    if len(pseudo_keys) != len(set(pseudo_keys)):
        errors.append("duplicate key in pseudo CSV")
    missing = [key for key in source_keys if key not in set(pseudo_keys)]
    if missing or source_keys != pseudo_keys:
        if missing:
            errors.append("missing key: " + ", ".join(missing))
        elif source_keys != pseudo_keys:
            errors.append("key set mismatch")
    pseudo_by_key = {key: value for key, value in pseudo_rows}
    for key, source in source_rows:
        pseudo = pseudo_by_key.get(key)
        if pseudo is None:
            continue
        source_tokens = placeholders(source)
        pseudo_tokens = placeholders(pseudo)
        if source_tokens != pseudo_tokens:
            errors.append(f"{key}: placeholder dropped or reordered")
            continue
        try:
            inner = unwrap(pseudo, source)
        except PseudoError:
            errors.append(f"{key}: padding is not reversible")
            continue
        if inner != source:
            errors.append(f"{key}: padding is not reversible")
    return errors


def write_rows(path: Path, rows: list[tuple[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["keys", "en"])
        writer.writerows(rows)


def build(source_rows: list[tuple[str, str]]) -> list[tuple[str, str]]:
    return [(key, transform_value(value)) for key, value in source_rows]


def run(csv_path: Path, out_path: Path) -> int:
    if csv_path.resolve() == out_path.resolve():
        print("refusing to overwrite the source CSV", file=sys.stderr)
        return 1
    try:
        source_rows = read_rows(csv_path)
        pseudo_rows = build(source_rows)
        errors = check_rows(source_rows, pseudo_rows)
    except PseudoError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if errors:
        for message in errors:
            print(message, file=sys.stderr)
        return 1
    write_rows(out_path, pseudo_rows)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Pseudo-localize game/i18n/strings.csv for overflow checks. "
            "Not a translation and not a locale."
        )
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=DEFAULT_CSV,
        help="Godot CSV with keys and en columns (default: game/i18n/strings.csv)",
    )
    parser.add_argument("--out", type=Path, required=True, help="Pseudo CSV to write")
    args = parser.parse_args(argv)
    return run(args.csv, args.out)


if __name__ == "__main__":
    sys.exit(main())
