#!/usr/bin/env python3
"""Run character_sheet.py across every sheet and a seed list; write a regress summary.

Calls the real CLI as a subprocess (so the entry point is exercised). Default seeds are
7, 23 and 101. For each sheet it runs all expressions, then all poses the sheet can run
(those that need a skeleton are skipped when the sheet has none), each with --report-json.

    python regress.py --dry-run
    python regress.py --sheet character-3
    python regress.py --seeds 7,23,101

Summaries land under temp/renders/regress/<date>/summary.md (gitignored drafts).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parents[3]
SHEETS_DIR = TOOLS_DIR / "characters"
CHARACTER_SHEET = TOOLS_DIR / "character_sheet.py"
DEFAULT_OUT_ROOT = REPO_ROOT / "temp" / "renders" / "regress"
DEFAULT_SEEDS = (7, 23, 101)
DEFAULT_MAX_DRIFT = 6.0

sys.path.insert(0, str(TOOLS_DIR))
import character_sheet  # noqa: E402


@dataclass(frozen=True)
class Job:
    """One character_sheet.py invocation."""

    sheet: str
    kind: str  # "expressions" | "poses"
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


def plan_jobs(sheet_ids: Sequence[str], seeds: Sequence[int]) -> list[Job]:
    """Build the expression and pose jobs for each sheet."""
    jobs: list[Job] = []
    seed_tuple = tuple(seeds)
    for sheet_id in sheet_ids:
        sheet = character_sheet.load_sheet(sheet_id)
        expressions = tuple(sorted(sheet["expressions"]))
        if expressions:
            jobs.append(
                Job(sheet=sheet_id, kind="expressions", seeds=seed_tuple, states=expressions)
            )
        poses = tuple(sorted(sheet["poses"]))
        if poses and "skeleton" in sheet:
            jobs.append(Job(sheet=sheet_id, kind="poses", seeds=seed_tuple, states=poses))
    return jobs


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
        argv.extend(["--expression", "all"])
    else:
        argv.extend(["--pose", "all"])
    return argv


def describe_job(job: Job) -> str:
    """One-line dry-run description of what a job would render."""
    seeds = ",".join(str(seed) for seed in job.seeds)
    states = ", ".join(job.states) if job.states else "(none)"
    return f"{job.label}  seeds=[{seeds}]  states=[{states}]"


def parse_state(sheet_id: str, stem: str, expressions: set[str], poses: set[str]) -> str | None:
    """Expression or pose name encoded in a render stem, or None if unrecognised.

    Stems from this runner are `{sheet}_{state}_seed{N}` (expressions and poses are
    never combined in one job). Longer names win so `left_arm_raised` beats `raised`.
    """
    prefix = f"{sheet_id}_"
    if not stem.startswith(prefix):
        return None
    body = stem[len(prefix) :]
    if "_seed" in body:
        body = body.rsplit("_seed", 1)[0]
    for name in sorted(expressions | poses, key=len, reverse=True):
        if body == name:
            return name
    return None


def state_of_row(sheet_id: str, row: dict[str, Any], expressions: set[str], poses: set[str]) -> str:
    """Best-effort state label for a report-json row."""
    stem = str(row.get("render") or Path(str(row.get("path", ""))).stem)
    parsed = parse_state(sheet_id, stem, expressions, poses)
    if parsed is not None:
        return parsed
    return stem


def seed_of_row(row: dict[str, Any]) -> int | None:
    """Seed embedded in the render stem (`…_seedN`)."""
    stem = str(row.get("render") or Path(str(row.get("path", ""))).stem)
    if "_seed" not in stem:
        return None
    tail = stem.rsplit("_seed", 1)[-1]
    try:
        return int(tail)
    except ValueError:
        return None


def load_report(path: Path) -> list[dict]:
    """Load a --report-json file; missing/empty means the job produced no rows."""
    if not path.is_file():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError(f"{path}: report-json must be a list")
    return raw


def summarise(
    sheet_ids: Sequence[str],
    seeds: Sequence[int],
    rows_by_sheet: dict[str, list[dict[str, Any]]],
    wall_s: float,
) -> str:
    """Markdown summary: one table per sheet (rows = states, columns = seeds)."""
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
    total_over = 0
    total_retries = 0
    failures: list[str] = []

    for sheet_id in sheet_ids:
        sheet = character_sheet.load_sheet(sheet_id)
        expressions = set(sheet["expressions"])
        poses = set(sheet["poses"])
        rows = rows_by_sheet.get(sheet_id, [])
        # state -> seed -> row
        grid: dict[str, dict[int, dict]] = {}
        state_order: list[str] = []
        for row in rows:
            state = state_of_row(sheet_id, row, expressions, poses)
            seed = seed_of_row(row)
            if seed is None:
                continue
            if state not in grid:
                grid[state] = {}
                state_order.append(state)
            grid[state][seed] = row
            total_renders += 1
            total_smeared += int(bool(row.get("smeared")))
            total_recoloured += int(bool(row.get("recoloured")))
            total_over += int(bool(row.get("over_drift")))
            total_retries += int(row.get("retries") or 0)
            if not row.get("ok", False):
                failures.append(f"{sheet_id}/{state}/seed{seed}")

        lines.append(f"## {sheet_id}")
        lines.append("")
        header = "| state | " + " | ".join(f"seed {seed}" for seed in seeds) + " |"
        sep = "| --- | " + " | ".join("---" for _ in seeds) + " |"
        lines.extend([header, sep])
        # Prefer expression order then pose order, then any leftovers.
        ordered = [name for name in sorted(expressions) if name in grid]
        ordered += [name for name in sorted(poses) if name in grid and name not in ordered]
        ordered += [name for name in state_order if name not in ordered]
        if not ordered:
            lines.append("| *(no renders)* | " + " | ".join("—" for _ in seeds) + " |")
        for state in ordered:
            cells: list[str] = []
            for seed in seeds:
                verdict = grid.get(state, {}).get(seed)
                if verdict is None:
                    cells.append("—")
                    continue
                flags: list[str] = []
                if verdict.get("smeared"):
                    flags.append("SMEARED")
                if verdict.get("recoloured"):
                    flags.append("RECOLOURED")
                if verdict.get("over_drift"):
                    flags.append("drift")
                retries = int(verdict.get("retries") or 0)
                if retries:
                    flags.append(f"r{retries}")
                mark = "ok" if verdict.get("ok") else ",".join(flags) or "FAIL"
                cells.append(f"{verdict.get('drift', '?')} {mark}")
            lines.append(f"| {state} | " + " | ".join(cells) + " |")
        lines.append("")

    lines.extend(
        [
            "## Totals",
            "",
            f"- renders: {total_renders}",
            f"- SMEARED: {total_smeared}",
            f"- RECOLOURED: {total_recoloured}",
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


def main(argv: Sequence[str] | None = None) -> int:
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
        help="folder name under out-root (default: today UTC-local date)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list the jobs and planned renders; do not call ComfyUI",
    )
    args = parser.parse_args(list(argv) if argv is not None else None)

    seeds = tuple(int(part.strip()) for part in args.seeds.split(",") if part.strip())
    if not seeds:
        print("regress: need at least one seed", file=sys.stderr)
        return 2
    available = list_sheets()
    sheet_ids = list(args.sheets) if args.sheets else available
    unknown = [name for name in sheet_ids if name not in available]
    if unknown:
        print(f"regress: unknown sheet(s): {', '.join(unknown)}", file=sys.stderr)
        return 2

    jobs = plan_jobs(sheet_ids, seeds)
    if args.dry_run:
        for job in jobs:
            print(describe_job(job))
            for state in job.states:
                for seed in job.seeds:
                    print(f"  would render  {job.sheet}_{state}_seed{seed}")
        print(f"{len(jobs)} job(s); {sum(len(j.states) * len(j.seeds) for j in jobs)} render(s)")
        return 0

    run_dir = args.out_root / args.date
    run_dir.mkdir(parents=True, exist_ok=True)
    rows_by_sheet: dict[str, list[dict]] = {sheet_id: [] for sheet_id in sheet_ids}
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
    summary = summarise(sheet_ids, seeds, rows_by_sheet, wall)
    summary_path = run_dir / "summary.md"
    summary_path.write_text(summary, encoding="utf-8")
    print(summary)
    print(f"wrote {summary_path}")
    return 1 if failed_jobs else 0


if __name__ == "__main__":
    sys.exit(main())
