#!/usr/bin/env python3
"""Run character_sheet.py across every sheet and a seed list; write a regress summary.

Calls the real CLI as a subprocess (so the entry point is exercised). Default seeds are
7, 23 and 101. For each sheet it runs all expressions, then all poses the sheet can run
(those that need a skeleton are skipped when the sheet has none), each with --report-json.

    python regress.py --dry-run
    python regress.py --kind clip --dry-run
    python regress.py --kind clip --compare-only
    python regress.py --sheet character-3
    python regress.py --seeds 7,23,101
    python regress.py --compare temp/renders/regress/2026-11-17

Summaries land under temp/renders/regress/<date>/summary.md (gitignored drafts).
`--compare OLD_DIR` prints fixed / regressed / still-failing against a prior run's
report.json files (or that run's summary.md Failures list).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.images import character_sheet  # noqa: E402

TOOLS_DIR = _paths.COMFY_DATA_DIR
REPO_ROOT = _paths.REPO_ROOT
SHEETS_DIR = TOOLS_DIR / "characters"
CHARACTER_SHEET = Path(__file__).resolve().parent / "character_sheet.py"
DEFAULT_OUT_ROOT = REPO_ROOT / "temp" / "renders" / "regress"
DEFAULT_SEEDS = (7, 23, 101)
DEFAULT_MAX_DRIFT = 6.0
RETRY_SEED_STEP = 1000
# Skin mean boxes at the shared 864x1152 work size (T42 / T47 / peach lock).
SKIN_REF_SIZE = (864, 1152)
SKIN_BOXES: tuple[tuple[str, tuple[int, int, int, int]], ...] = (
    ("thigh", (200, 900, 330, 1000)),
    ("belly", (400, 560, 520, 640)),
)

if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

VerdictKey = tuple[str, str, int]  # sheet, state, requested seed


@dataclass(frozen=True)
class Job:
    """One character_sheet.py invocation."""

    sheet: str
    kind: str  # "expressions" | "poses" | "plain"
    seeds: tuple[int, ...]
    states: tuple[str, ...]

    @property
    def label(self) -> str:
        return f"{self.sheet}/{self.kind}"


def list_sheets() -> list[str]:
    """Sheet ids under characters/, skipping shared presets and schemas."""
    return sorted(
        path.stem
        for path in SHEETS_DIR.glob("*.json")
        if not path.name.startswith("_") and path.stem
    )


def plan_jobs(
    sheet_ids: Sequence[str],
    seeds: Sequence[int],
    expressions_filter: Sequence[str] | None = None,
) -> list[Job]:
    """Build the expression, pose, or plain-lock jobs for each sheet.

    Sheets with `skip_expressions: "*"` (empty expressions after load) and no
    runnable poses get one plain job (`--expression none` → `{id}_seed{N}`).
    `expressions_filter` limits expression jobs to those names (poses unchanged).
    """
    jobs: list[Job] = []
    seed_tuple = tuple(seeds)
    wanted = set(expressions_filter) if expressions_filter is not None else None
    for sheet_id in sheet_ids:
        sheet = character_sheet.load_sheet(sheet_id)
        expressions = tuple(sorted(sheet["expressions"]))
        if wanted is not None:
            expressions = tuple(name for name in expressions if name in wanted)
        if expressions:
            jobs.append(
                Job(sheet=sheet_id, kind="expressions", seeds=seed_tuple, states=expressions)
            )
        if wanted is not None:
            # Expression-only run: do not schedule poses or plain lock jobs.
            continue
        poses = tuple(sorted(sheet["poses"]))
        if poses and "skeleton" in sheet:
            jobs.append(Job(sheet=sheet_id, kind="poses", seeds=seed_tuple, states=poses))
        elif not sheet["expressions"]:
            jobs.append(Job(sheet=sheet_id, kind="plain", seeds=seed_tuple, states=("none",)))
    return jobs


def skip_seeds_for(sheet: dict[str, Any], state: str) -> set[int]:
    """Seeds listed under `sheet["skip_seeds"][state]` (empty if none)."""
    raw = (sheet.get("skip_seeds") or {}).get(state) or []
    return {int(seed) for seed in raw}


def job_argv(job: Job, out_dir: Path, report_json: Path, max_drift: float) -> list[str]:
    """Argv for one character_sheet.py subprocess (python + script + flags)."""
    argv = [
        sys.executable,
        str(CHARACTER_SHEET),
        job.sheet,
        "--report",
        f"--max-drift={max_drift:g}",
        f"--report-json={report_json}",
        f"--out={out_dir}",
        "--contact",
    ]
    for seed in job.seeds:
        argv.extend(["--seed", str(seed)])
    if job.kind == "expressions":
        # Pass the planned state list so a filtered run (e.g. --expression eyes_closed)
        # does not pull in every expression; character_sheet still honours skip_seeds.
        argv.extend(["--expression", ",".join(job.states)])
    elif job.kind == "poses":
        argv.extend(["--pose", "all"])
    else:
        argv.extend(["--expression", "none"])
    return argv


def describe_job(job: Job) -> str:
    """One-line dry-run description of what a job would render."""
    seeds = ",".join(str(seed) for seed in job.seeds)
    states = ", ".join(job.states) if job.states else "(none)"
    return f"{job.label}  seeds=[{seeds}]  states=[{states}]"


def parse_state(sheet_id: str, stem: str) -> str | None:
    """Expression or pose name encoded in a render stem, or None if unrecognised.

    Stems from this runner are `{sheet}_{state}_seed{N}` (expressions and poses are
    never combined in one job). Plain lock renders are `{sheet}_seed{N}` and map to
    state `none`. The state is taken as the body between the sheet prefix and
    `_seed`, so prior-run poses dropped by `skip_poses` still compare.
    """
    prefix = f"{sheet_id}_"
    if not stem.startswith(prefix):
        return None
    body = stem[len(prefix) :]
    # `{sheet}_seedN` (plain) or `{sheet}_{state}_seedN` (expression/pose).
    match = re.fullmatch(r"(?:(?P<state>.+)_)?seed\d+", body)
    if match is None:
        return None
    return match.group("state") or "none"


def state_of_row(sheet_id: str, row: dict[str, Any]) -> str:
    """Best-effort state label for a report-json row."""
    stem = str(row.get("render") or Path(str(row.get("path", ""))).stem)
    parsed = parse_state(sheet_id, stem)
    if parsed is not None:
        return parsed
    return stem


def seed_of_row(row: dict[str, Any]) -> int | None:
    """Seed embedded in the render stem (`…_seedN`), including retry bumps."""
    stem = str(row.get("render") or Path(str(row.get("path", ""))).stem)
    if "_seed" not in stem:
        return None
    tail = stem.rsplit("_seed", 1)[-1]
    try:
        return int(tail)
    except ValueError:
        return None


def requested_seed_of_row(
    row: dict[str, Any], known_seeds: Sequence[int] | None = None
) -> int | None:
    """CLI seed that produced this row (undo character_sheet's +1000 retry bumps)."""
    seed = seed_of_row(row)
    if seed is None:
        return None
    retries = int(row.get("retries") or 0)
    if retries > 0:
        base = seed - RETRY_SEED_STEP * retries
        if known_seeds is None or base in known_seeds:
            return base
    if known_seeds and seed not in known_seeds:
        for base in sorted(known_seeds, reverse=True):
            delta = seed - base
            if delta > 0 and delta % RETRY_SEED_STEP == 0:
                return base
    return seed


def load_report(path: Path) -> list[dict[str, Any]]:
    """Load a --report-json file; missing/empty means the job produced no rows."""
    if not path.is_file():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{path}: report-json must be a list")
    return raw


def load_run_rows(run_dir: Path) -> dict[str, list[dict[str, Any]]]:
    """Collect every report.json under a regress run directory, keyed by sheet id."""
    rows_by_sheet: dict[str, list[dict[str, Any]]] = {}
    for report in sorted(run_dir.glob("*/*/report.json")):
        sheet_id = report.parent.parent.name
        rows_by_sheet.setdefault(sheet_id, []).extend(load_report(report))
    return rows_by_sheet


def parse_summary_failure_keys(summary_path: Path) -> dict[VerdictKey, bool]:
    """Parse backtick failure labels (`sheet/state/seedN`) from a prior summary.md."""
    if not summary_path.is_file():
        return {}
    pattern = re.compile(r"`([^/`]+)/([^/`]+)/seed(\d+)`")
    found: dict[VerdictKey, bool] = {}
    for line in summary_path.read_text(encoding="utf-8").splitlines():
        match = pattern.search(line)
        if match:
            found[(match.group(1), match.group(2), int(match.group(3)))] = False
    return found


def verdict_index(
    rows_by_sheet: dict[str, list[dict[str, Any]]],
    seeds: Sequence[int] | None = None,
) -> dict[VerdictKey, bool]:
    """Map (sheet, state, requested_seed) -> ok for every report row."""
    index: dict[VerdictKey, bool] = {}
    for sheet_id, rows in rows_by_sheet.items():
        for row in rows:
            state = state_of_row(sheet_id, row)
            seed = requested_seed_of_row(row, seeds)
            if seed is None:
                continue
            index[(sheet_id, state, seed)] = bool(row.get("ok", False))
    return index


def load_verdict_index(run_dir: Path, seeds: Sequence[int] | None = None) -> dict[VerdictKey, bool]:
    """Prefer report.json rows; fall back to summary.md Failures (fail-only)."""
    rows = load_run_rows(run_dir)
    if rows:
        return verdict_index(rows, seeds)
    return parse_summary_failure_keys(run_dir / "summary.md")


def format_key(key: VerdictKey) -> str:
    sheet, state, seed = key
    return f"{sheet}/{state}/seed{seed}"


def skip_verdict_keys(
    sheet_ids: Sequence[str], seeds: Sequence[int] | None = None
) -> set[VerdictKey]:
    """`(sheet, state, seed)` keys listed in each sheet's `skip_seeds`."""
    seed_set = set(seeds) if seeds is not None else None
    skipped: set[VerdictKey] = set()
    for sheet_id in sheet_ids:
        sheet = character_sheet.load_sheet(sheet_id)
        for state, raw in ((sheet.get("skip_seeds") or {}) or {}).items():
            for seed in raw or []:
                seed_i = int(seed)
                if seed_set is not None and seed_i not in seed_set:
                    continue
                skipped.add((sheet_id, str(state), seed_i))
    return skipped


def compare_verdicts(
    old: dict[VerdictKey, bool],
    new: dict[VerdictKey, bool],
    retargeted: Sequence[str] | None = None,
    sheets: Sequence[str] | None = None,
    skipped: set[VerdictKey] | None = None,
) -> str:
    """Markdown: fixed, regressed, still failing, new fails, gone, skipped.

    Sheets listed in `retargeted` (new lock / new look) are reported under their own
    New / Gone sections so pass→fail against the old look is not counted as a
    regression. When `sheets` is set (a `--sheet`-scoped run), only those sheet ids
    are compared so the rest of a full prior roster is not listed as Gone.
    Keys in `skipped` (current-sheet `skip_seeds`) that vanish between runs are
    listed under Skipped, not Gone (Kimi T55 / Cursor T63).
    """
    if sheets is not None:
        sheet_set = set(sheets)
        old = {key: value for key, value in old.items() if key[0] in sheet_set}
        new = {key: value for key, value in new.items() if key[0] in sheet_set}
    retargeted_set = set(retargeted or ())
    skipped_set = set(skipped or ())
    fixed: list[str] = []
    regressed: list[str] = []
    still: list[str] = []
    new_fails: list[str] = []
    gone: list[str] = []
    skipped_labels: list[str] = []
    new_retargeted_ok: list[str] = []
    new_retargeted_fail: list[str] = []
    gone_retargeted: list[str] = []
    for key in sorted(set(old) | set(new)):
        was = old.get(key)
        now = new.get(key)
        label = format_key(key)
        if key[0] in retargeted_set:
            if now is True:
                new_retargeted_ok.append(label)
            elif now is False:
                new_retargeted_fail.append(label)
            elif was is not None and now is None:
                if key in skipped_set:
                    skipped_labels.append(label)
                else:
                    gone_retargeted.append(label)
            continue
        if was is False and now is True:
            fixed.append(label)
        elif was is True and now is False:
            regressed.append(label)
        elif was is False and now is False:
            still.append(label)
        elif was is None and now is False:
            new_fails.append(label)
        elif was is not None and now is None:
            if key in skipped_set:
                skipped_labels.append(label)
            else:
                # Dropped renders (e.g. skip_expressions plain sheets) — pass or fail.
                gone.append(label)

    def block(title: str, items: list[str]) -> list[str]:
        lines = [f"### {title} ({len(items)})", ""]
        if not items:
            lines.append("(none)")
            lines.append("")
            return lines
        for item in items:
            lines.append(f"- `{item}`")
        lines.append("")
        return lines

    lines = [
        "# Regress comparison",
        "",
        f"Old keys: {len(old)}. New keys: {len(new)}.",
        "",
    ]
    if retargeted_set:
        lines.append(
            f"Retargeted sheets (listed as new, not as regressions): "
            f"{', '.join(sorted(retargeted_set))}."
        )
        lines.append("")
    lines.extend(block("Fixed (fail → pass)", fixed))
    lines.extend(block("Regressed (pass → fail)", regressed))
    lines.extend(block("Still failing", still))
    lines.extend(block("New failures (not in old run)", new_fails))
    lines.extend(block("Gone (not rendered now)", gone))
    lines.extend(block("Skipped (sheet skip_seeds)", skipped_labels))
    if retargeted_set:
        lines.extend(block("New retargeted sheet (pass)", new_retargeted_ok))
        lines.extend(block("New retargeted sheet (fail)", new_retargeted_fail))
        lines.extend(block("Gone (retargeted sheet, old look)", gone_retargeted))
    return "\n".join(lines)


def mean_rgb(path: Path, box: tuple[int, int, int, int]) -> tuple[float, float, float] | None:
    """Mean RGB of `box` (x0,y0,x1,y1) on an image, or None if unreadable/empty."""
    try:
        from PIL import Image, ImageStat
    except ImportError:
        return None
    if not path.is_file():
        return None
    with Image.open(path) as image:
        rgb = image.convert("RGB")
        x0, y0, x1, y1 = box
        x0 = max(0, min(rgb.width, x0))
        x1 = max(0, min(rgb.width, x1))
        y0 = max(0, min(rgb.height, y0))
        y1 = max(0, min(rgb.height, y1))
        if x1 <= x0 or y1 <= y0:
            return None
        crop = rgb.crop((x0, y0, x1, y1))
        means = ImageStat.Stat(crop).mean
    if len(means) < 3:
        return None
    return (float(means[0]), float(means[1]), float(means[2]))


def scale_skin_boxes(
    size: tuple[int, int],
) -> list[tuple[str, tuple[int, int, int, int]]]:
    """Map SKIN_BOXES from the 864x1152 reference onto `size`."""
    width, height = size
    ref_w, ref_h = SKIN_REF_SIZE
    sx = width / ref_w
    sy = height / ref_h
    scaled: list[tuple[str, tuple[int, int, int, int]]] = []
    for name, (x0, y0, x1, y1) in SKIN_BOXES:
        scaled.append(
            (
                name,
                (
                    round(x0 * sx),
                    round(y0 * sy),
                    round(x1 * sx),
                    round(y1 * sy),
                ),
            )
        )
    return scaled


def format_rgb(rgb: tuple[float, float, float] | None) -> str:
    """Compact `R,G,B` for a summary cell."""
    if rgb is None:
        return "—"
    return f"{rgb[0]:.0f},{rgb[1]:.0f},{rgb[2]:.0f}"


def summarise(
    sheet_ids: Sequence[str],
    seeds: Sequence[int],
    rows_by_sheet: dict[str, list[dict[str, Any]]],
    wall_s: float,
    skin_rgb: bool = False,
) -> str:
    """Markdown summary: one table per sheet (rows = states, columns = seeds).

    With `skin_rgb`, each sheet also gets a thigh/belly mean-RGB table (boxes from
    SKIN_BOXES, scaled to the render size).
    """
    lines: list[str] = [
        f"# Character sheet regress — {date.today().isoformat()}",
        "",
        f"Seeds: {', '.join(str(seed) for seed in seeds)}. "
        f"Wall time: {wall_s:.1f}s. Sheets: {len(sheet_ids)}.",
        "",
    ]
    total_renders = 0
    total_smeared = 0
    total_recoloured = 0
    total_desaturated = 0
    total_over = 0
    total_retries = 0
    failures: list[str] = []
    # seed -> [ok, fail, skip]
    per_seed: dict[int, list[int]] = {seed: [0, 0, 0] for seed in seeds}

    for sheet_id in sheet_ids:
        sheet = character_sheet.load_sheet(sheet_id)
        expressions = set(sheet["expressions"])
        poses = set(sheet["poses"])
        rows = rows_by_sheet.get(sheet_id, [])
        # state -> requested seed -> row
        grid: dict[str, dict[int, dict[str, Any]]] = {}
        state_order: list[str] = []
        for row in rows:
            state = state_of_row(sheet_id, row)
            seed = requested_seed_of_row(row, seeds)
            if seed is None:
                continue
            if state not in grid:
                grid[state] = {}
                state_order.append(state)
            grid[state][seed] = row
            total_renders += 1
            total_smeared += int(bool(row.get("smeared")))
            total_recoloured += int(bool(row.get("recoloured")))
            total_desaturated += int(bool(row.get("desaturated")))
            total_over += int(bool(row.get("over_drift")))
            total_retries += int(row.get("retries") or 0)
            if not row.get("ok", False):
                failures.append(f"{sheet_id}/{state}/seed{seed}")
            if seed in per_seed:
                per_seed[seed][0 if row.get("ok", False) else 1] += 1

        lines.append(f"## {sheet_id}")
        lines.append("")
        header = "| state | " + " | ".join(f"seed {seed}" for seed in seeds) + " |"
        sep = "| --- | " + " | ".join("---" for _ in seeds) + " |"
        lines.extend([header, sep])
        # Prefer expression order then pose order, then any leftovers.
        ordered = [name for name in sorted(expressions) if name in grid]
        ordered += [name for name in sorted(poses) if name in grid and name not in ordered]
        ordered += [name for name in state_order if name not in ordered]
        for state in sorted(expressions) + sorted(poses):
            if state not in ordered and skip_seeds_for(sheet, state):
                ordered.append(state)
        if not ordered:
            lines.append("| *(no renders)* | " + " | ".join("—" for _ in seeds) + " |")
        skip_by_state = {state: skip_seeds_for(sheet, state) for state in ordered}
        for state in ordered:
            cells: list[str] = []
            for seed in seeds:
                if seed in skip_by_state.get(state, set()):
                    cells.append("skip")
                    if seed in per_seed:
                        per_seed[seed][2] += 1
                    continue
                verdict = grid.get(state, {}).get(seed)
                if verdict is None:
                    cells.append("—")
                    continue
                flags: list[str] = []
                if verdict.get("smeared"):
                    flags.append("SMEARED")
                if verdict.get("recoloured"):
                    flags.append("RECOLOURED")
                if verdict.get("desaturated"):
                    flags.append("DESATURATED")
                if verdict.get("over_drift"):
                    flags.append("drift")
                retries = int(verdict.get("retries") or 0)
                if retries:
                    flags.append(f"r{retries}")
                if verdict.get("ok"):
                    mark = "ok" + (f" r{retries}" if retries else "")
                else:
                    mark = ",".join(flags) or "FAIL"
                cells.append(f"{verdict.get('drift', '?')} {mark}")
            lines.append(f"| {state} | " + " | ".join(cells) + " |")
        lines.append("")

        if skin_rgb and ordered:
            lock_path = character_sheet.run_batch.GAME_DIR / sheet["lock"]
            lock_means: dict[str, tuple[float, float, float] | None] = {}
            if lock_path.is_file():
                try:
                    from PIL import Image

                    with Image.open(lock_path) as lock_im:
                        lock_boxes = scale_skin_boxes(lock_im.size)
                except OSError:
                    lock_boxes = list(SKIN_BOXES)
                for name, box in lock_boxes:
                    lock_means[name] = mean_rgb(lock_path, box)
                lines.append(
                    "Skin RGB means (thigh / belly; lock "
                    f"T{format_rgb(lock_means.get('thigh'))} "
                    f"B{format_rgb(lock_means.get('belly'))}):"
                )
            else:
                lines.append("Skin RGB means (thigh / belly):")
            lines.append("")
            skin_header = "| state | " + " | ".join(f"seed {seed} T/B" for seed in seeds) + " |"
            skin_sep = "| --- | " + " | ".join("---" for _ in seeds) + " |"
            lines.extend([skin_header, skin_sep])
            size_cache: dict[tuple[int, int], list[tuple[str, tuple[int, int, int, int]]]] = {}
            for state in ordered:
                cells = []
                for seed in seeds:
                    if seed in skip_by_state.get(state, set()):
                        cells.append("skip")
                        continue
                    verdict = grid.get(state, {}).get(seed)
                    if verdict is None:
                        cells.append("—")
                        continue
                    path = Path(str(verdict.get("path") or ""))
                    try:
                        from PIL import Image

                        with Image.open(path) as probe:
                            size = probe.size
                    except (OSError, ImportError):
                        size = SKIN_REF_SIZE
                    if size not in size_cache:
                        size_cache[size] = scale_skin_boxes(size)
                    samples = {name: mean_rgb(path, box) for name, box in size_cache[size]}
                    cells.append(
                        f"{format_rgb(samples.get('thigh'))} / {format_rgb(samples.get('belly'))}"
                    )
                lines.append(f"| {state} | " + " | ".join(cells) + " |")
            lines.append("")

    lines.extend(
        [
            "## Per seed",
            "",
            "| seed | ok | fail | skip |",
            "| --- | --- | --- | --- |",
        ]
    )
    for seed in seeds:
        ok_n, fail_n, skip_n = per_seed[seed]
        lines.append(f"| {seed} | {ok_n} | {fail_n} | {skip_n} |")
    lines.append("")

    lines.extend(
        [
            "## Totals",
            "",
            f"- renders: {total_renders}",
            f"- SMEARED: {total_smeared}",
            f"- RECOLOURED: {total_recoloured}",
            f"- DESATURATED: {total_desaturated}",
            f"- drift over max: {total_over}",
            f"- retries (sum): {total_retries}",
            f"- wall time: {wall_s:.1f}s",
            "",
        ]
    )
    if failures:
        lines.append("## Failures")
        lines.append("")
        for item in failures:
            lines.append(f"- `{item}`")
        lines.append("")
    else:
        lines.append("All collected renders reported `ok`.")
        lines.append("")
    return "\n".join(lines)


def run_job(
    job: Job,
    run_dir: Path,
    max_drift: float,
    runner: Callable[..., Any] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """Run one job; return (report rows, process return code)."""
    out_dir = run_dir / job.sheet / job.kind
    out_dir.mkdir(parents=True, exist_ok=True)
    report_json = out_dir / "report.json"
    argv = job_argv(job, out_dir, report_json, max_drift)
    run = runner or subprocess.run
    result = run(argv, cwd=str(REPO_ROOT / "game"), check=False)
    return load_report(report_json), int(result.returncode)


def write_compare(
    old_dir: Path,
    new_dir: Path,
    new_index: dict[VerdictKey, bool],
    seeds: Sequence[int],
    retargeted: Sequence[str] | None = None,
    sheets: Sequence[str] | None = None,
) -> Path:
    """Write compare.md under new_dir and return its path."""
    old_index = load_verdict_index(old_dir, seeds)
    sheet_ids = (
        list(sheets)
        if sheets is not None
        else sorted({key[0] for key in set(old_index) | set(new_index)})
    )
    text = compare_verdicts(
        old_index,
        new_index,
        retargeted=retargeted,
        sheets=sheets,
        skipped=skip_verdict_keys(sheet_ids, seeds),
    )
    print(text)
    compare_path = new_dir / "compare.md"
    compare_path.write_text(text, encoding="utf-8")
    print(f"wrote {compare_path}")
    return compare_path


def main(argv: Sequence[str] | None = None) -> int:  # noqa: PLR0911
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--sheet",
        action="append",
        dest="sheets",
        help="limit to this sheet id (repeatable); default: every sheet",
    )
    parser.add_argument(
        "--seeds",
        default=",".join(str(seed) for seed in DEFAULT_SEEDS),
        help=f"comma-separated seeds (default: {','.join(str(s) for s in DEFAULT_SEEDS)})",
    )
    parser.add_argument(
        "--seed",
        type=int,
        action="append",
        dest="seed_list",
        metavar="N",
        help="seed to run (repeatable); overrides --seeds when given",
    )
    parser.add_argument(
        "--max-drift",
        type=float,
        default=DEFAULT_MAX_DRIFT,
        help=f"passed to character_sheet.py (default: {DEFAULT_MAX_DRIFT:g})",
    )
    parser.add_argument(
        "--out-root",
        type=Path,
        default=DEFAULT_OUT_ROOT,
        help=f"regress output root (default: {DEFAULT_OUT_ROOT})",
    )
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="folder name under out-root (default: today's local date)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list the jobs and planned renders; do not call ComfyUI",
    )
    parser.add_argument(
        "--kind",
        choices=("stills", "clip"),
        default="stills",
        help="stills (default) uses character sheets; clip plans or scores an existing .ogv",
    )
    parser.add_argument(
        "--compare",
        metavar="OLD_SUMMARY_DIR",
        type=Path,
        help="after the run (or with --compare-only), print fixed/regressed/still-failing "
        "against this prior regress directory",
    )
    parser.add_argument(
        "--compare-only",
        action="store_true",
        help="do not render; compare --date under --out-root to --compare",
    )
    parser.add_argument(
        "--retarget",
        action="append",
        dest="retargeted",
        metavar="SHEET",
        help="sheet id whose new lock/look should be listed as new, not as a "
        "regression against the old compare baseline (repeatable)",
    )
    parser.add_argument(
        "--skin-rgb",
        action="store_true",
        help="add thigh/belly mean-RGB columns to the summary (864x1152 boxes, scaled)",
    )
    parser.add_argument(
        "--expression",
        action="append",
        dest="expressions",
        metavar="NAME",
        help="limit expression jobs to this name (repeatable); skips pose/plain jobs",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.kind == "clip":
        import clip_sheet

        return clip_sheet.run_from_regress(args, argv)

    if args.seed_list:
        seeds = tuple(args.seed_list)
    else:
        seeds = tuple(int(part.strip()) for part in args.seeds.split(",") if part.strip())
    available = list_sheets()
    sheet_ids = list(args.sheets) if args.sheets else available
    unknown = [name for name in sheet_ids if name not in available]
    retargeted = tuple(args.retargeted or ())
    unknown_retarget = [name for name in retargeted if name not in available]
    expressions_filter = tuple(args.expressions) if args.expressions else None
    error = (
        "need at least one seed"
        if not seeds
        else f"unknown sheet(s): {', '.join(unknown)}"
        if unknown
        else f"unknown --retarget sheet(s): {', '.join(unknown_retarget)}"
        if unknown_retarget
        else "--compare-only needs --compare OLD_SUMMARY_DIR"
        if args.compare_only and not args.compare
        else None
    )
    if error:
        print(f"regress: {error}", file=sys.stderr)
        return 2

    # Resolve relative paths against the repo root (cwd is often game/ via uv).
    out_root = args.out_root if args.out_root.is_absolute() else REPO_ROOT / args.out_root
    compare_dir = None
    if args.compare is not None:
        compare_dir = args.compare if args.compare.is_absolute() else REPO_ROOT / args.compare

    jobs = plan_jobs(sheet_ids, seeds, expressions_filter=expressions_filter)
    if expressions_filter is not None and not jobs:
        print(
            f"regress: no expression jobs for {', '.join(expressions_filter)} "
            f"on {', '.join(sheet_ids)}",
            file=sys.stderr,
        )
        return 2
    run_dir = out_root / args.date
    if args.dry_run:
        planned = 0
        for job in jobs:
            print(describe_job(job))
            sheet = character_sheet.load_sheet(job.sheet)
            for state in job.states:
                skipped = skip_seeds_for(sheet, state)
                for seed in job.seeds:
                    if seed in skipped:
                        print(f"  skip         {job.sheet}_{state}_seed{seed}")
                        continue
                    planned += 1
                    if job.kind == "plain":
                        print(f"  would render  {job.sheet}_seed{seed}")
                    else:
                        print(f"  would render  {job.sheet}_{state}_seed{seed}")
        print(f"{len(jobs)} job(s); {planned} render(s)")
        return 0

    if args.compare_only:
        if not run_dir.is_dir():
            print(f"regress: missing run dir {run_dir}", file=sys.stderr)
            return 2
        assert compare_dir is not None
        write_compare(
            compare_dir,
            run_dir,
            load_verdict_index(run_dir, seeds),
            seeds,
            retargeted=retargeted,
            sheets=sheet_ids,
        )
        return 0

    run_dir.mkdir(parents=True, exist_ok=True)
    rows_by_sheet: dict[str, list[dict[str, Any]]] = {sheet_id: [] for sheet_id in sheet_ids}
    failed_jobs = 0
    wall0 = time.perf_counter()
    for job in jobs:
        print(f"==> {describe_job(job)}", flush=True)
        rows, code = run_job(job, run_dir, args.max_drift)
        rows_by_sheet.setdefault(job.sheet, []).extend(rows)
        if code not in (0, 1):
            # 1 is a report FAIL (verdicts still written); anything else is a crash.
            print(f"regress: {job.label} exited {code}", file=sys.stderr)
            failed_jobs += 1
        elif code == 1:
            print(f"regress: {job.label} report FAIL (verdicts kept)", flush=True)
    wall = time.perf_counter() - wall0
    summary = summarise(sheet_ids, seeds, rows_by_sheet, wall, skin_rgb=bool(args.skin_rgb))
    summary_path = run_dir / "summary.md"
    summary_path.write_text(summary, encoding="utf-8")
    print(summary)
    print(f"wrote {summary_path}")

    if compare_dir is not None:
        write_compare(
            compare_dir,
            run_dir,
            verdict_index(rows_by_sheet, seeds),
            seeds,
            retargeted=retargeted,
            sheets=sheet_ids,
        )

    return 1 if failed_jobs else 0


if __name__ == "__main__":
    sys.exit(main())
