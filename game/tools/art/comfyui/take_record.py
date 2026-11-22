#!/usr/bin/env python3
"""Take records: the schema for one rendered clip take (`<stem>.take.json`).

A take record extends the provenance habit for clips (T90, #111/#123): sheet,
beat, seed, route/branch, workflow file + sha256, model/LoRA pins from
`models.lock.json`, prompt file + sha256, resolution/frames/fps, generator
output (mp4) sha256, converted `.ogv` sha256, the exact ffmpeg argv, and the
metrics block. `clip_run.py` writes records through `write_record`.

Validation reuses the hand-rolled subset validator in `clip_sheet.py` (bare CI
has no jsonschema package). GPU-free.

Run from the repo root: `python3 game/tools/art/comfyui/take_record.py <stem>.take.json ...`
validates the given records and exits 1 on any schema violation.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import clip_sheet  # noqa: E402  (needs TOOLS on the path; reuses its validator)

SCHEMA_PATH = TOOLS / "clips" / "_take.schema.json"


def validate_record(record: dict[str, Any], schema: dict[str, Any] | None = None) -> list[str]:
    """Schema violations for one take record (empty list = valid)."""
    active = schema if schema is not None else json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []
    clip_sheet.validate_against_schema(record, active, active, "$", errors)
    return errors


def load_record(path: Path) -> dict[str, Any]:
    record = json.loads(path.read_text(encoding="utf-8"))
    errors = validate_record(record)
    if errors:
        raise ValueError(f"{path}: invalid take record: {'; '.join(errors)}")
    return record


def write_record(path: Path, record: dict[str, Any]) -> Path:
    """Validate and write `<stem>.take.json`; refuses to overwrite an existing record."""
    errors = validate_record(record)
    if errors:
        raise ValueError(f"invalid take record: {'; '.join(errors)}")
    if path.exists():
        raise ValueError(f"refusing to overwrite {path}")
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("records", nargs="+", type=Path, help="take record JSON files to validate")
    args = parser.parse_args(argv)
    failed = False
    for path in args.records:
        errors = validate_record(json.loads(path.read_text(encoding="utf-8")))
        if errors:
            failed = True
            for error in errors:
                print(f"{path}: {error}", file=sys.stderr)
        else:
            print(f"{path}: ok")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
