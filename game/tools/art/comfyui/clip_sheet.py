#!/usr/bin/env python3
"""Clip sheet load, validation, and GPU-free dry-run planning (#110, P0-2).

Stills regress is unchanged. ``regress.py --kind clip --dry-run`` delegates here.
This module does not generate clips, write takes, call a GPU, or download weights.
The later clip-ready regress is #133.

Take names are ``<sheet-id>_<beat>_seed<N>.ogv``. ``import_path`` points at the
Theora file the engine loads (see ``docs/planning/godot-video-support-check.md``).
A clip's tier is a link to its source still, not a stored field.

Metric threshold values stay unset until #113 (Kimi T79). Clip prompts use
exactly the stills deny-file guard in ``config/banned_tags.txt`` (AGENTS.md §1);
this module does not copy or restate that list.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[3]
GAME_DIR = REPO_ROOT / "game"
SHEETS_DIR = TOOLS_DIR / "clips"
SCHEMA_PATH = SHEETS_DIR / "_schema.json"
SOURCE_STILL_RE = re.compile(r"^art/concepts/.+\.(jpg|jpeg|png)$")
IMPORT_PATH_RE = re.compile(r"^res://.+\.ogv$")
SHEET_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
ROUTES = ("local_i2v", "hosted", "first_last_frame")
FORMAT = "rp-clip-sheet@1"
OUTPUT_SUFFIX = ".ogv"

# Threshold keys reserved for #113. Values stay None until the owner approves them.
METRIC_FIELDS = (
    "max_flicker",
    "smeared",
    "max_smear_cells",
    "max_frame_drift",
    "max_recolour_cells",
    "max_desat_cells",
)


@dataclass(frozen=True)
class Beat:
    beat_id: str
    fps: float
    duration_s: float
    loop: bool | None
    frames: int | None
    import_path: str | None


@dataclass(frozen=True)
class ClipJob:
    sheet_id: str
    beat_id: str
    seed: int
    source_still: str
    route: str
    fps: float
    duration_s: float
    import_path: str | None

    @property
    def filename(self) -> str:
        return take_filename(self.sheet_id, self.beat_id, self.seed)


def take_filename(sheet_id: str, beat_id: str, seed: int) -> str:
    """Return the engine-facing take name: ``<sheet-id>_<beat>_seed<N>.ogv``."""
    return f"{sheet_id}_{beat_id}_seed{seed}{OUTPUT_SUFFIX}"


def load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def list_sheet_ids(sheets_dir: Path | None = None) -> list[str]:
    directory = SHEETS_DIR if sheets_dir is None else sheets_dir
    return [path.stem for path in sorted(directory.glob("*.json")) if not path.name.startswith("_")]


def load_sheet(sheet_id: str, sheets_dir: Path | None = None) -> dict[str, Any]:
    directory = SHEETS_DIR if sheets_dir is None else sheets_dir
    path = directory / f"{sheet_id}.json"
    if not path.is_file():
        raise FileNotFoundError(f"clip sheet not found: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: sheet must be a JSON object")
    return data


def _type_ok(value: Any, type_name: str) -> bool:
    checkers = {
        "object": lambda item: isinstance(item, dict),
        "array": lambda item: isinstance(item, list),
        "string": lambda item: isinstance(item, str),
        "integer": lambda item: isinstance(item, int) and not isinstance(item, bool),
        "number": lambda item: isinstance(item, int | float) and not isinstance(item, bool),
        "boolean": lambda item: isinstance(item, bool),
        "null": lambda item: item is None,
    }
    check = checkers.get(type_name)
    if check is None:
        raise ValueError(f"unsupported schema type {type_name!r}")
    return check(value)


def _check_type(value: Any, type_spec: Any, path: str, errors: list[str]) -> bool:
    if type_spec is None:
        return True
    names = type_spec if isinstance(type_spec, list) else [type_spec]
    if any(_type_ok(value, name) for name in names):
        return True
    errors.append(f"{path}: expected type {type_spec!r}, got {value!r}")
    return False


def validate_against_schema(
    node: Any, schema: dict[str, Any], root_schema: dict[str, Any], path: str, errors: list[str]
) -> None:
    """Validate against the JSON Schema subset used by clips/_schema.json."""
    ref = schema.get("$ref")
    if ref:
        if not isinstance(ref, str) or not ref.startswith("#/$defs/"):
            errors.append(f"{path}: unsupported $ref {ref!r}")
            return
        defs = root_schema.get("$defs", {})
        name = ref.split("/")[-1]
        target = defs.get(name)
        if not isinstance(target, dict):
            errors.append(f"{path}: missing $defs {name!r}")
            return
        validate_against_schema(node, target, root_schema, path, errors)
        return
    if "const" in schema and node != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {node!r}")
    if "enum" in schema and node not in schema["enum"]:
        errors.append(f"{path}: {node!r} not in enum {schema['enum']!r}")
    type_spec = schema.get("type")
    if not _check_type(node, type_spec, path, errors):
        return
    types = type_spec if isinstance(type_spec, list) else [type_spec]
    if "string" in types and isinstance(node, str):
        pattern = schema.get("pattern")
        if pattern and re.search(pattern, node) is None:
            errors.append(f"{path}: {node!r} does not match {pattern}")
        min_length = schema.get("minLength")
        if min_length is not None and len(node) < min_length:
            errors.append(f"{path}: shorter than minLength {min_length}")
    if (
        ("number" in types or "integer" in types)
        and isinstance(node, int | float)
        and not isinstance(node, bool)
    ):
        minimum = schema.get("minimum")
        if minimum is not None and node < minimum:
            errors.append(f"{path}: {node} is below minimum {minimum}")
        exclusive = schema.get("exclusiveMinimum")
        if exclusive is not None and node <= exclusive:
            errors.append(f"{path}: {node} is not above exclusiveMinimum {exclusive}")
    if "integer" in types and isinstance(node, bool):
        errors.append(f"{path}: expected integer, got boolean")
    if "object" in types and isinstance(node, dict):
        for key in schema.get("required", []):
            if key not in node:
                errors.append(f"{path}: missing required {key!r}")
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in node.items():
            if key in properties:
                validate_against_schema(
                    value, properties[key], root_schema, f"{path}.{key}", errors
                )
            elif additional is False:
                errors.append(f"{path}: unexpected property {key!r}")
        min_props = schema.get("minProperties")
        if min_props is not None and len(node) < min_props:
            errors.append(f"{path}: fewer than minProperties {min_props}")
    if "array" in types and isinstance(node, list):
        items = schema.get("items")
        if isinstance(items, dict):
            for index, item in enumerate(node):
                validate_against_schema(item, items, root_schema, f"{path}[{index}]", errors)
        min_items = schema.get("minItems")
        if min_items is not None and len(node) < min_items:
            errors.append(f"{path}: fewer than minItems {min_items}")
        if schema.get("uniqueItems"):
            as_keys = []
            for item in node:
                try:
                    as_keys.append(json.dumps(item, sort_keys=True))
                except TypeError:
                    as_keys.append(repr(item))
            if len(as_keys) != len(set(as_keys)):
                errors.append(f"{path}: items are not unique")


def validate_sheet(
    data: dict[str, Any],
    *,
    schema: dict[str, Any] | None = None,
    game_dir: Path | None = None,
    check_source_exists: bool = True,
) -> list[str]:
    """Return human-readable errors; an empty list means the sheet is valid."""
    schema = schema if schema is not None else load_schema()
    game_root = GAME_DIR if game_dir is None else game_dir
    errors: list[str] = []
    validate_against_schema(data, schema, schema, "$", errors)
    if errors:
        return errors
    sheet_id = data["id"]
    if not SHEET_ID_RE.fullmatch(sheet_id):
        errors.append(f"$.id: {sheet_id!r} is not a kebab id")
    still = data["source"]["still"]
    if not SOURCE_STILL_RE.fullmatch(still):
        errors.append(f"$.source.still: {still!r} is not a concept still path")
    elif check_source_exists and not (game_root / still).is_file():
        errors.append(f"$.source.still: missing file game/{still}")
    if data["route"] not in ROUTES:
        errors.append(f"$.route: {data['route']!r} is not a known route")
    return errors


def parse_beats(data: dict[str, Any]) -> list[Beat]:
    beats: list[Beat] = []
    for raw in data["beats"]:
        beats.append(
            Beat(
                beat_id=raw["id"],
                fps=float(raw["fps"]),
                duration_s=float(raw["duration_s"]),
                loop=raw.get("loop"),
                frames=raw.get("frames"),
                import_path=raw.get("import_path"),
            )
        )
    return beats


def plan_jobs(
    data: dict[str, Any],
    seeds: Sequence[int] | None = None,
) -> list[ClipJob]:
    """Plan takes for one sheet. ``seeds`` filters the sheet's seed list when given."""
    sheet_seeds = list(data["seeds"])
    if seeds is not None:
        wanted = set(seeds)
        sheet_seeds = [seed for seed in sheet_seeds if seed in wanted]
    jobs: list[ClipJob] = []
    for beat in parse_beats(data):
        if beat.import_path is not None and not IMPORT_PATH_RE.fullmatch(beat.import_path):
            raise ValueError(f"import_path must be a res:// .ogv, got {beat.import_path!r}")
        for seed in sheet_seeds:
            jobs.append(
                ClipJob(
                    sheet_id=data["id"],
                    beat_id=beat.beat_id,
                    seed=seed,
                    source_still=data["source"]["still"],
                    route=data["route"],
                    fps=beat.fps,
                    duration_s=beat.duration_s,
                    import_path=beat.import_path,
                )
            )
    return jobs


def describe_job(job: ClipJob) -> str:
    import_note = job.import_path if job.import_path else "import_path unset"
    return f"  would plan    {job.filename}  {import_note}"


def plan_all(
    sheet_ids: Iterable[str],
    seeds: Sequence[int] | None,
    sheets_dir: Path | None = None,
    game_dir: Path | None = None,
) -> tuple[list[ClipJob], list[str]]:
    directory = SHEETS_DIR if sheets_dir is None else sheets_dir
    jobs: list[ClipJob] = []
    errors: list[str] = []
    schema = load_schema()
    for sheet_id in sheet_ids:
        try:
            data = load_sheet(sheet_id, sheets_dir=directory)
        except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
            errors.append(str(exc))
            continue
        if data.get("id") != sheet_id:
            errors.append(f"{sheet_id}: $.id {data.get('id')!r} does not match file stem")
            continue
        sheet_errors = validate_sheet(data, schema=schema, game_dir=game_dir)
        if sheet_errors:
            errors.extend(f"{sheet_id}: {item}" for item in sheet_errors)
            continue
        jobs.extend(plan_jobs(data, seeds=seeds))
    return jobs, errors


def dry_run(
    sheet_ids: Sequence[str],
    seeds: Sequence[int] | None,
    *,
    sheets_dir: Path | None = None,
    game_dir: Path | None = None,
    out=None,
) -> int:
    """Print the planned takes. Writes no files and starts no GPU work."""
    stream = sys.stdout if out is None else out
    jobs, errors = plan_all(sheet_ids, seeds, sheets_dir=sheets_dir, game_dir=game_dir)
    if errors:
        for item in errors:
            print(f"regress: {item}", file=sys.stderr)
        return 2
    by_sheet: dict[str, list[ClipJob]] = {}
    for job in jobs:
        by_sheet.setdefault(job.sheet_id, []).append(job)
    for sheet_id, sheet_jobs in by_sheet.items():
        first = sheet_jobs[0]
        print(
            f"clip {sheet_id}  route={first.route}  source={first.source_still}",
            file=stream,
        )
        for job in sheet_jobs:
            print(describe_job(job), file=stream)
    print(f"{len(by_sheet)} sheet(s); {len(jobs)} take(s)", file=stream)
    return 0


def _seeds_from_regress_args(
    args: argparse.Namespace, argv: Sequence[str] | None
) -> list[int] | None:
    """Use CLI seeds only when the caller passed --seed/--seeds; else use each sheet."""
    tokens = list(argv) if argv is not None else sys.argv[1:]
    passed = any(tok == "--seed" or tok.startswith("--seeds") for tok in tokens)
    if not passed:
        return None
    if getattr(args, "seed_list", None):
        return list(args.seed_list)
    raw = getattr(args, "seeds", "")
    return [int(part) for part in str(raw).split(",") if part.strip()]


def run_from_regress(args: argparse.Namespace, argv: Sequence[str] | None = None) -> int:
    """Entry used by ``regress.py --kind clip``. Only --dry-run is implemented."""
    if not args.dry_run:
        print(
            "regress: --kind clip only supports --dry-run in #110; "
            "generation is #133 and needs owner-go",
            file=sys.stderr,
        )
        return 2
    ids = list(args.sheets) if args.sheets else list_sheet_ids()
    if args.sheets:
        unknown = [sheet for sheet in args.sheets if not (SHEETS_DIR / f"{sheet}.json").is_file()]
        if unknown:
            print(f"regress: unknown clip sheet {', '.join(unknown)}", file=sys.stderr)
            return 2
    seeds = _seeds_from_regress_args(args, argv)
    return dry_run(ids, seeds)
