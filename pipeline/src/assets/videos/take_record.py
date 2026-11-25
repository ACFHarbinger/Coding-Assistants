#!/usr/bin/env python3
"""Take records: the schema for one rendered clip take (`<stem>.take.json`).

A take record extends the provenance habit for clips (T90, #111/#123): sheet,
beat, seed, route/branch, workflow file + sha256, model/LoRA pins from
`models.lock.json`, prompt file + sha256, resolution/frames/fps, generator
output (mp4) sha256, converted `.ogv` sha256, the exact ffmpeg argv, and the
metrics block. `clip_run.py` writes records through `write_record`.

First/last-frame takes (route `first_last_frame`, T103) additionally carry
`end_still` + `end_still_sha256` + `end_still_provenance`; `flf_failures`
cross-checks them against the clip sheet's `source.end_still`.

Pose-guided takes (route `fun_control`, T109/T113) additionally carry
`control_video` + `control_video_sha256` + `control_generator` + `motion_source`
(a row in `clips/motion-sources.jsonl`); `guide_failures` cross-checks them
against the sheet.

Validation reuses the hand-rolled subset validator in `clip_sheet.py` (bare CI
has no jsonschema package). GPU-free.

Run from the repo root: `python3 pipeline/src/assets/videos/take_record.py <stem>.take.json ...`
validates the given records and exits 1 on any schema violation.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.videos import clip_sheet  # noqa: E402

TOOLS = _paths.COMFY_DATA_DIR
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


FLF_ROUTE = "first_last_frame"


def flf_failures(record: dict[str, Any], sheet: dict[str, Any]) -> list[str]:
    """Cross-checks between a take record and its clip sheet for the FLF route (T103a).

    A `first_last_frame` take must name the end still (path + sha256 + provenance),
    use the FLF workflow file, and its `end_still` must equal the sheet's
    `source.end_still`. An end still on a non-FLF take is an error.
    """
    errors: list[str] = []
    route = str(record.get("route", ""))
    end_still = record.get("end_still")
    sheet_source = sheet.get("source", {}) if isinstance(sheet.get("source"), dict) else {}
    sheet_end = str(sheet_source.get("end_still", ""))
    sheet_route = str(sheet.get("route", ""))
    if route == FLF_ROUTE:
        if not end_still:
            errors.append("$.end_still: required when route is 'first_last_frame'")
        if "end_still_sha256" not in record:
            errors.append("$.end_still_sha256: required when route is 'first_last_frame'")
        if "end_still_provenance" not in record:
            errors.append(
                "$.end_still_provenance: required when route is 'first_last_frame' (T103b)"
            )
        workflow = str(record.get("workflow", ""))
        if "flf" not in Path(workflow).name.lower():
            errors.append(f"$.workflow: {workflow!r} does not look like the FLF workflow file")
        if sheet_route and sheet_route != FLF_ROUTE:
            errors.append(f"sheet route {sheet_route!r} != record route 'first_last_frame'")
        if sheet_route == FLF_ROUTE and not sheet_end:
            errors.append(
                "sheet source.end_still: required when the sheet route is 'first_last_frame'"
            )
        if sheet_end and end_still and str(sheet_end) != str(end_still):
            errors.append(f"$.end_still {end_still!r} != sheet source.end_still {sheet_end!r}")
    elif end_still:
        errors.append(f"$.end_still set but route is {route!r}, not 'first_last_frame'")
    return errors


FUN_CONTROL_ROUTE = "fun_control"


def guide_failures(record: dict[str, Any], sheet: dict[str, Any]) -> list[str]:
    """Cross-checks for pose-guided (fun_control) takes (T109/T113c).

    A `fun_control` take must name the control video (path + sha256), the
    generator that produced it, and a motion_source register row; the workflow
    must be the Fun Control graph and the sheet route must agree. A control
    video on a non-fun_control take is an error.
    """
    errors: list[str] = []
    route = str(record.get("route", ""))
    control = record.get("control_video")
    sheet_route = str(sheet.get("route", ""))
    if route == FUN_CONTROL_ROUTE:
        if not control:
            errors.append("$.control_video: required when route is 'fun_control'")
        if "control_video_sha256" not in record:
            errors.append("$.control_video_sha256: required when route is 'fun_control'")
        if "control_generator" not in record:
            errors.append("$.control_generator: required when route is 'fun_control' (T109)")
        if not record.get("motion_source"):
            errors.append("$.motion_source: required when route is 'fun_control' (T113c)")
        workflow = str(record.get("workflow", ""))
        if "fun" not in Path(workflow).name.lower():
            errors.append(
                f"$.workflow: {workflow!r} does not look like the Fun Control workflow file"
            )
        if sheet_route and sheet_route != FUN_CONTROL_ROUTE:
            errors.append(f"sheet route {sheet_route!r} != record route 'fun_control'")
    elif control:
        errors.append(f"$.control_video set but route is {route!r}, not 'fun_control'")
    return errors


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
