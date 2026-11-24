#!/usr/bin/env python3
"""Render a prompt template and a slot table into one exact prompt per row.

Usage:
    python3 render_rows.py TEMPLATE.txt SLOTS.csv OUT_DIR [--jsonl OUT_DIR/rows.jsonl]

TEMPLATE.txt  Plain text with slots written as [UPPER_SNAKE_CASE], e.g. [VAEL_OUTFIT].
SLOTS.csv     A header row naming the slots, plus a "#" column with the row number.
              Each further row fills every slot for one generation.
OUT_DIR       Receives row-01.txt, row-02.txt, ... (the exact prompt text per row).

For each row the script prints, and appends to --jsonl if given, one JSON object:
{"row", "prompt_file", "prompt_sha256", "slots"}. Paste nothing by hand: the files
are the prompts that get sent, and the hashes go into the round log.

The script stops with exit code 1, before writing anything, if:
  - a template slot has no CSV column, or a row leaves a slot empty;
  - a CSV column (other than "#") is not used by the template;
  - row numbers are missing, not integers, or repeated.
Standard library only. It does not call any model or service.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

SLOT_RE = re.compile(r"\[([A-Z][A-Z0-9_]*)\]")


def load_rows(csv_path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        columns = [c.strip() for c in (reader.fieldnames or [])]
        rows = [{(k or "").strip(): (v or "").strip() for k, v in r.items()} for r in reader]
    return columns, rows


def validate(template: str, columns: list[str], rows: list[dict[str, str]]) -> list[str]:
    problems: list[str] = []
    slots = sorted(set(SLOT_RE.findall(template)))
    if "#" not in columns:
        problems.append('the CSV needs a "#" column with row numbers')
    slot_columns = [c for c in columns if c != "#"]
    for slot in slots:
        if slot not in slot_columns:
            problems.append(f"template slot [{slot}] has no CSV column")
    for column in slot_columns:
        if column not in slots:
            problems.append(f"CSV column {column!r} is not used by the template")
    seen: set[int] = set()
    for index, row in enumerate(rows, start=2):  # line 1 is the header
        raw = row.get("#", "")
        try:
            number = int(raw)
        except ValueError:
            problems.append(f"CSV line {index}: row number {raw!r} is not an integer")
            continue
        if number in seen:
            problems.append(f"row {number} appears more than once")
        seen.add(number)
        for slot in slots:
            if not row.get(slot):
                problems.append(f"row {number}: slot [{slot}] is empty")
    if not rows:
        problems.append("the CSV has no rows")
    return problems


def render(template: str, row: dict[str, str]) -> str:
    return SLOT_RE.sub(lambda m: row[m.group(1)], template)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("template", type=Path)
    parser.add_argument("slots", type=Path)
    parser.add_argument("out_dir", type=Path)
    parser.add_argument("--jsonl", type=Path, help="append one JSON line per row here")
    args = parser.parse_args(argv)

    template = args.template.read_text(encoding="utf-8")
    columns, rows = load_rows(args.slots)
    problems = validate(template, columns, rows)
    if problems:
        for problem in problems:
            print(f"render_rows: {problem}", file=sys.stderr)
        return 1

    args.out_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for row in sorted(rows, key=lambda r: int(r["#"])):
        number = int(row["#"])
        text = render(template, row)
        path = args.out_dir / f"row-{number:02d}.txt"
        path.write_text(text, encoding="utf-8")
        records.append({
            "row": number,
            "prompt_file": str(path),
            "prompt_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "slots": {k: v for k, v in row.items() if k != "#"},
        })
    if args.jsonl:
        args.jsonl.parent.mkdir(parents=True, exist_ok=True)
        with args.jsonl.open("a", encoding="utf-8") as handle:
            for record in records:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    for record in records:
        print(json.dumps(record, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
