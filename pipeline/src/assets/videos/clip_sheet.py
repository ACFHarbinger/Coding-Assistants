#!/usr/bin/env python3
"""Clip sheet load, validation, and GPU-free dry-run planning (#110, P0-2).

Stills regress is unchanged. ``regress.py --kind clip --dry-run`` plans takes.
``--kind clip --compare-only`` scores an existing ``.ogv`` at ``import_path``
with the stills metric functions in ``frame_metrics`` (flicker, smear, and the
advisory drift/recolour/desat columns). This module does not generate clips,
write takes, call a GPU, or download weights. Generation needs owner-go.

Take names are ``<sheet-id>_<beat>_seed<N>.ogv``. ``import_path`` points at the
Theora file the engine loads (see ``docs/planning/godot-video-support-check.md``).
A clip's tier is a link to its source still, not a stored field.

Metric threshold keys mirror ``docs/planning/roadmap-proposals/thresholds.md``
(Kimi T79, #113); values stay unset until the owner approves them. Clip sheets
use exactly the stills deny-file guard (AGENTS.md §1); this module does not
copy or restate that list and never opens the deny file itself — an embedded
tag list is screened through ``banned_tags.check()`` at the call site, like
the crawl chain.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.images import frame_metrics  # noqa: E402

TOOLS_DIR = _paths.COMFY_DATA_DIR
REPO_ROOT = _paths.REPO_ROOT
GAME_DIR = _paths.GAME_DIR
SHEETS_DIR = TOOLS_DIR / "clips"
SCHEMA_PATH = SHEETS_DIR / "_schema.json"
SOURCE_STILL_RE = re.compile(r"^art/concepts/.+\.(jpg|jpeg|png)$")
IMPORT_PATH_RE = re.compile(r"^res://.+\.ogv$")
SHEET_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
ROUTES = ("local_i2v", "hosted", "first_last_frame")
FORMAT = "rp-clip-sheet@1"
OUTPUT_SUFFIX = ".ogv"

from pipeline.src.filter import banned_tags  # noqa: E402

# Threshold keys reserved for #113, named exactly as in thresholds.md (T79).
# Values stay None until the owner approves them.
METRIC_FIELDS = (
    "max_flicker_median",
    "max_flicker_p95",
    "smeared",
    "max_smear_cells",
    "max_frame_drift",
    "max_recolour_cells",
    "max_desat_cells",
)
GATE_FIELDS = ("max_flicker_median", "max_flicker_p95", "smeared", "max_smear_cells")
ADVISORY_FIELDS = ("max_frame_drift", "max_recolour_cells", "max_desat_cells")
# Overnight net from thresholds.md: ffmpeg samples at 2 fps, 13 frames max.
SAMPLE_FPS = 2.0
MAX_SAMPLE_FRAMES = 13
# First/last-frame takes reuse the stills drift gate on the last sampled frame.
END_FRAME_MAX_DRIFT = 6.0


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


def screen_sheet_tags(sheet_id: str, tags: Iterable[object]) -> str | None:
    """Deny-file screen for a sheet's embedded tag list, crawl-chain parity.

    ``banned_tags.check`` matches whole tags only (case- and separator-folded).
    On a hit the match is logged — line number only, never a keyword — and a
    human-readable reason is returned; ``validate_sheet`` then rejects the
    sheet, so no takes are planned from it.
    """
    hit_line = banned_tags.check(tags)
    if hit_line is None:
        return None
    banned_tags.log_hit(source="clip-sheet", item=sheet_id, line=hit_line)
    return f"deny-file hit at line {hit_line}: sheet {sheet_id!r} tag list is screened out"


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
    tags = data.get("tags")
    if tags:
        reason = screen_sheet_tags(sheet_id, tags)
        if reason is not None:
            errors.append(f"$.tags: {reason}")
    source = data["source"]
    end_still = source.get("end_still")
    if data["route"] == "first_last_frame" and not end_still:
        errors.append("$.source.end_still: required when route is 'first_last_frame'")
    elif end_still:
        if not SOURCE_STILL_RE.fullmatch(end_still):
            errors.append(f"$.source.end_still: {end_still!r} is not a concept still path")
        elif check_source_exists and not (game_root / end_still).is_file():
            errors.append(f"$.source.end_still: missing file game/{end_still}")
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


def _take_import_path(path: str | None, seed: int, first_seed: int) -> str | None:
    """Expand a seed-suffixed filename; an unnumbered legacy take belongs to the first seed."""
    if path is None:
        return None
    seeded_path, replaced = re.subn(r"_seed-?[0-9]+\.ogv$", f"_seed{seed}.ogv", path)
    if replaced:
        return seeded_path
    return path if seed == first_seed else None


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
                    import_path=_take_import_path(beat.import_path, seed, data["seeds"][0]),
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
) -> tuple[list[ClipJob], list[str], dict[str, dict[str, Any]]]:
    """Plan takes; also return each valid sheet's metric block for reporting."""
    directory = SHEETS_DIR if sheets_dir is None else sheets_dir
    jobs: list[ClipJob] = []
    errors: list[str] = []
    metrics_by_sheet: dict[str, dict[str, Any]] = {}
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
        metrics_by_sheet[sheet_id] = data.get("metrics") or {}
        jobs.extend(plan_jobs(data, seeds=seeds))
    return jobs, errors, metrics_by_sheet


def format_gates(metrics: dict[str, Any]) -> str:
    """One-line rendering of a sheet's metric thresholds for dry-run reports.

    Gates first (flicker median/p95, smeared, smear cells), then the advisory
    columns (drift, recolour, desat). Unset values print as ``-``; a sheet with
    nothing bound prints as ``unset``. Keys mirror thresholds.md (T79).
    """

    def fmt(key: str) -> str:
        value = metrics.get(key)
        return "-" if value is None else str(value)

    if all(metrics.get(key) is None for key in METRIC_FIELDS):
        return "gates  unset (#113 values not bound; owner approves before the #99 pilot)"
    gate = (
        f"flicker med<={fmt('max_flicker_median')} p95<={fmt('max_flicker_p95')}"
        f" smeared={'never' if metrics.get('smeared') is False else fmt('smeared')}"
        f" smear_cells<={fmt('max_smear_cells')}"
    )
    advisory = (
        f"drift<={fmt('max_frame_drift')}"
        f" recolour<={fmt('max_recolour_cells')}"
        f" desat<={fmt('max_desat_cells')}"
    )
    return f"gates  {gate}  | advisory {advisory}"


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
    jobs, errors, metrics_by_sheet = plan_all(
        sheet_ids, seeds, sheets_dir=sheets_dir, game_dir=game_dir
    )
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
        print(f"  {format_gates(metrics_by_sheet.get(sheet_id) or {})}", file=stream)
        for job in sheet_jobs:
            print(describe_job(job), file=stream)
    print(f"{len(by_sheet)} sheet(s); {len(jobs)} take(s)", file=stream)
    return 0


def _seeds_from_regress_args(
    args: argparse.Namespace, argv: Sequence[str] | None
) -> list[int] | None:
    """Use CLI seeds only when the caller passed --seed/--seeds; else use each sheet."""
    tokens = list(argv) if argv is not None else sys.argv[1:]
    passed = any(tok.partition("=")[0] in {"--seed", "--seeds"} for tok in tokens)
    if not passed:
        return None
    if getattr(args, "seed_list", None):
        return list(args.seed_list)
    raw = getattr(args, "seeds", "")
    return [int(part) for part in str(raw).split(",") if part.strip()]


def resolve_import_path(import_path: str, game_dir: Path) -> Path:
    """Map a ``res://`` engine path onto a file under ``game_dir``."""
    prefix = "res://"
    if not import_path.startswith(prefix):
        raise ValueError(f"import_path must start with res://, got {import_path!r}")
    return game_dir / import_path[len(prefix) :]


def sample_ogv(
    ogv: Path,
    dest: Path,
    *,
    fps: float = SAMPLE_FPS,
    max_frames: int = MAX_SAMPLE_FRAMES,
) -> list[Path]:
    """Extract up to ``max_frames`` PNG frames from the engine ``.ogv`` at ``fps``.

    The score runs on these frames, which are the file the player loads, not a
    generator mp4. Raises ``RuntimeError`` when ffmpeg is missing or writes nothing.
    """
    dest.mkdir(parents=True, exist_ok=True)
    pattern = dest / "frame-%03d.png"
    try:
        proc = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-i",
                str(ogv),
                "-vf",
                f"fps={fps}",
                "-frames:v",
                str(max_frames),
                str(pattern),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("ffmpeg is not on PATH") from exc
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(f"ffmpeg failed ({proc.returncode}): {detail}")
    frames = sorted(dest.glob("frame-*.png"))
    if not frames:
        raise RuntimeError(f"ffmpeg wrote no frames from {ogv}")
    return frames


def _num(value: float | None) -> str:
    return "-" if value is None else f"{value:.2f}"


def format_score(score: frame_metrics.FrameScore) -> str:
    """One measured line: flicker, smear, and the advisory drift/recolour/desat columns."""
    return (
        f"flicker med={_num(score.flicker_median)} p95={_num(score.flicker_p95)} "
        f"max={_num(score.flicker_max)}  smeared={score.smeared} "
        f"smear_cells={score.smear_cells}  drift med={_num(score.drift_median)}  "
        f"recolour med={_num(score.recolour_cells)} desat med={_num(score.desat_cells)}"
    )


def gate_failures(score: frame_metrics.FrameScore, metrics: dict[str, Any]) -> list[str]:
    """Bound gate columns the take misses. Unset columns are not failures.

    Advisory drift, recolour, and desat are reported by ``format_score`` and do
    not fail a take. A set ``smeared`` value means a smeared frame fails.
    """
    failures: list[str] = []
    median_cap = metrics.get("max_flicker_median")
    if (
        median_cap is not None
        and score.flicker_median is not None
        and score.flicker_median > median_cap
    ):
        failures.append("flicker_median")
    p95_cap = metrics.get("max_flicker_p95")
    if p95_cap is not None and score.flicker_p95 is not None and score.flicker_p95 > p95_cap:
        failures.append("flicker_p95")
    if metrics.get("smeared") is not None and score.smeared:
        failures.append("smeared")
    cell_cap = metrics.get("max_smear_cells")
    if cell_cap is not None and score.smear_cells > cell_cap:
        failures.append("smear_cells")
    return failures


def end_frame_failures(end_still: Path, frame: Path) -> list[str]:
    """Stills gates on the last sampled frame against the approved end still."""
    failures: list[str] = []
    if frame_metrics.smeared(frame_metrics.soft_cells(end_still, frame)):
        failures.append("end_smeared")
    if frame_metrics.colour_patches(end_still, frame):
        failures.append("end_recoloured")
    if frame_metrics.chroma_patches(end_still, frame):
        failures.append("end_desaturated")
    if frame_metrics.colour_drift(end_still, frame) > END_FRAME_MAX_DRIFT:
        failures.append("end_drift")
    return failures


def _gates_label(metrics: dict[str, Any], failures: list[str]) -> str:
    if failures:
        return "gates FAIL " + ",".join(failures)
    if not any(metrics.get(key) is not None for key in GATE_FIELDS):
        return "gates unset"
    return "gates pass"


def compare_run(
    sheet_ids: Sequence[str],
    seeds: Sequence[int] | None,
    *,
    sheets_dir: Path | None = None,
    game_dir: Path | None = None,
    out=None,
) -> int:
    """Score each planned take's ``import_path`` ``.ogv``. Does not generate.

    A missing file is reported and is not a gate failure. A take whose bound
    gates fail returns exit 1. ffmpeg or sheet errors return exit 2.
    """
    stream = sys.stdout if out is None else out
    game = GAME_DIR if game_dir is None else game_dir
    directory = SHEETS_DIR if sheets_dir is None else sheets_dir
    jobs, errors, metrics_by_sheet = plan_all(sheet_ids, seeds, sheets_dir=directory, game_dir=game)
    if errors:
        for item in errors:
            print(f"regress: {item}", file=sys.stderr)
        return 2
    end_stills: dict[str, Path | None] = {}
    routes: dict[str, str] = {}
    for sheet_id in {job.sheet_id for job in jobs}:
        data = load_sheet(sheet_id, sheets_dir=directory)
        routes[sheet_id] = data["route"]
        end_rel = (data.get("source") or {}).get("end_still")
        end_stills[sheet_id] = game / end_rel if end_rel else None
    missing = 0
    failed = 0
    for job in jobs:
        if not job.import_path:
            print(f"  unset      {job.filename}  import_path unset", file=stream)
            missing += 1
            continue
        ogv = resolve_import_path(job.import_path, game)
        if not ogv.is_file():
            print(f"  missing    {job.filename}  {job.import_path}", file=stream)
            missing += 1
            continue
        still = game / job.source_still
        try:
            with tempfile.TemporaryDirectory() as raw:
                frames = sample_ogv(ogv, Path(raw))
                score = frame_metrics.score_frames(still, frames)
                failures = gate_failures(score, metrics_by_sheet.get(job.sheet_id) or {})
                end = end_stills.get(job.sheet_id)
                if routes.get(job.sheet_id) == "first_last_frame" and end is not None:
                    failures = [*failures, *end_frame_failures(end, frames[-1])]
        except (OSError, RuntimeError, ValueError) as exc:
            print(f"regress: {job.filename}: {exc}", file=sys.stderr)
            return 2
        label = _gates_label(metrics_by_sheet.get(job.sheet_id) or {}, failures)
        if failures:
            failed += 1
        print(
            f"  scored     {job.filename}  frames={score.frames}  {format_score(score)}  {label}",
            file=stream,
        )
    print(
        f"{len({job.sheet_id for job in jobs})} sheet(s); {len(jobs)} take(s); "
        f"{missing} missing; {failed} gate fail(s)",
        file=stream,
    )
    return 1 if failed else 0


def run_from_regress(args: argparse.Namespace, argv: Sequence[str] | None = None) -> int:
    """Entry used by ``regress.py --kind clip``. Plans, or scores an existing ``.ogv``.

    Generation stays refused: a clip is produced only with owner-go, outside this tool.
    """
    if args.dry_run and args.compare_only:
        print(
            "regress: --kind clip takes either --dry-run or --compare-only",
            file=sys.stderr,
        )
        return 2
    if not args.dry_run and not args.compare_only:
        print(
            "regress: --kind clip does not generate; "
            "use --dry-run to plan or --compare-only to score an existing .ogv "
            "(generation needs owner-go)",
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
    if args.compare_only:
        return compare_run(ids, seeds)
    return dry_run(ids, seeds)
