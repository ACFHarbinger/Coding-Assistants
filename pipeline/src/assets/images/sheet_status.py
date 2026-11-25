#!/usr/bin/env python3
"""Roster status: which concept locks have character sheets, and how far each got.

GPU-free. Lists every lock-candidate image under game/art/concepts
(`*-combat.jpg`, `*-draft.jpg`, `*-allure-t1*.jpg`, `*-concept.jpg`,
`*-concept-*.jpg`) and, for each, whether a sheet in `characters/` locks it,
whether that sheet has a skeleton fit, how many expressions and poses it can
run, and the regress result for the sheet: `N/M rows ok` from the latest run,
`N/M rows ok (<date>)` from an older run, `not rendered` when no run includes the
sheet, `unsheeted` when no sheet locks it. A derived lock
(`X-concept-<tone>.<ext>` next to its source `X-concept.<ext>`,
recognised by name) is listed with its sheet and a `derived from` note, and its
source is not listed as an unsheeted candidate. Prints a markdown table to
stdout, then the unsheeted locks with a suggested sheet (another sheet in the
same concept directory); `--json` prints the same rows as JSON.

Run from the repo root: `python3 pipeline/src/assets/images/sheet_status.py`
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets.images import character_sheet  # noqa: E402

run_batch = character_sheet.run_batch

GAME_DIR = run_batch.GAME_DIR
REPO_ROOT = GAME_DIR.parent
CONCEPTS_DIR = GAME_DIR / "art" / "concepts"
SHEETS_DIR = character_sheet.SHEETS_DIR
REGRESS_ROOT = REPO_ROOT / "temp" / "renders" / "regress"

LOCK_PATTERNS = (
    "*-combat.jpg",
    "*-draft.jpg",
    "*-allure-t1*.jpg",
    "*-concept.jpg",
    "*-concept-*.jpg",
)
_OK_CELL = re.compile(r"\bok\b")
_SKIP_CELL = re.compile(r"\bskip\b")
_FIGURE_HINT = re.compile(r"multi-?figure|two figures|\bduo\b", re.IGNORECASE)
_DERIVED_LOCK = re.compile(r"^(?P<base>.+-concept)-(?P<tone>[^.]+)\.(?P<ext>[a-z]+)$")


def derived_lock_source(game_root: Path, lock: str) -> str | None:
    """Game/-relative source lock when `lock` is a derived lock: a file named
    `X-concept-<tone>.<ext>` sitting next to an existing `X-concept.<ext>`.
    Recognition is by file name, not by a mention in the sheet's notes."""
    match = _DERIVED_LOCK.match(Path(lock).name)
    if match is None:
        return None
    source = f"{Path(lock).parent.as_posix()}/{match.group('base')}.{match.group('ext')}"
    return source if (game_root / source).is_file() else None


def find_candidates(concepts_root: Path, game_root: Path | None = None) -> list[str]:
    """Lock-candidate images under concepts_root, as game/-relative paths, sorted."""
    game_root = game_root or GAME_DIR
    found = set()
    for pattern in LOCK_PATTERNS:
        for path in concepts_root.glob(f"**/{pattern}"):
            if path.is_file():
                found.add(path.relative_to(game_root).as_posix())
    return sorted(found)


def _load_merged(sheets_dir: Path, name: str) -> dict[str, Any]:
    """character_sheet.load_sheet with SHEETS_DIR pointed at sheets_dir (tests use tmp dirs)."""
    old = character_sheet.SHEETS_DIR
    character_sheet.SHEETS_DIR = sheets_dir
    try:
        return character_sheet.load_sheet(name)
    finally:
        character_sheet.SHEETS_DIR = old


def sheet_index(sheets_dir: Path) -> dict[str, dict[str, Any]]:
    """lock path (game/-relative) -> sheet summary: id, skeleton, runnable expressions/poses."""
    index: dict[str, dict[str, Any]] = {}
    for path in sorted(sheets_dir.glob("*.json")):
        if path.name.startswith("_"):
            continue
        try:
            merged = _load_merged(sheets_dir, path.stem)
        except SystemExit:
            index["<invalid>"] = {"id": path.stem, "error": "sheet does not load"}
            continue
        lock = str(merged.get("lock", ""))
        notes = str(merged.get("notes", ""))
        settings = merged.get("settings", {})
        raw = json.loads(path.read_text(encoding="utf-8"))
        index[lock] = {
            "id": merged.get("id", path.stem),
            "skeleton": "skeleton" in merged,
            "expressions": sorted(merged.get("expressions", {})),
            "poses": sorted(merged.get("poses", {})),
            "skip_poses": list(merged.get("skip_poses", [])),
            "skip_expressions": list(merged.get("skip_expressions", [])),
            "skip_seeds": dict(merged.get("skip_seeds", {})),
            "face_keep_box": settings.get("face_keep_box"),
            "lock_box": [
                settings[k] for k in ("lock_box", "lock_box2") if settings.get(k) is not None
            ]
            or None,
            "recolour_ignore": list(merged.get("recolour_ignore", [])),
            "seed_override": raw.get("settings", {}).get("seed"),
            "figure_hint": "multi-figure" if _FIGURE_HINT.search(notes) else "",
        }
    return index


def summary_index(regress_root: Path) -> dict[str, tuple[str, dict[str, int]]]:
    """sheet id -> (date, {rows, ok}) from the newest run that includes the sheet
    (suffix dirs of the same date merge in, later dir name wins)."""
    index: dict[str, tuple[str, dict[str, int]]] = {}
    if not regress_root.is_dir():
        return index
    dates = sorted({p.name[:10] for p in regress_root.iterdir() if (p / "summary.md").is_file()})
    for date in dates:
        for run_dir in sorted(p for p in regress_root.iterdir() if p.name.startswith(date)):
            summary = run_dir / "summary.md"
            if summary.is_file():
                for sheet_id, counts in parse_summary(summary).items():
                    index[sheet_id] = (date, counts)
    return index


def latest_summary(regress_root: Path) -> tuple[str, dict[str, dict[str, int]]] | None:
    """(newest date, per-sheet {rows, ok} of that date) — the roster header's run."""
    index = summary_index(regress_root)
    if not index:
        return None
    date = max(run_date for run_date, _ in index.values())
    return date, {sid: counts for sid, (d, counts) in index.items() if d == date}


def parse_summary(path: Path) -> dict[str, dict[str, int]]:
    """sheet id -> {rows, ok}: rows of the state table under each `## <sheet>` section
    (header `state | seed N | ...`); a row is ok when every seed cell is `ok` or `skip`
    (a skipped seed is a sheet decision, not a failure). Later tables under the same
    section (the Skin RGB means table, `seed N T/B` headers) are not counted."""
    sections: dict[str, dict[str, int]] = {}
    current: str | None = None
    in_table = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            name = line[3:].strip()
            current = name if name not in ("Totals", "Failures") else None
            in_table = False
            if current is not None:
                sections.setdefault(current, {"rows": 0, "ok": 0})
        elif current is not None and line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) < 2 or set(cells[0]) <= {"-"}:
                continue  # short row or separator; the table stays open
            if cells[0] == "state" and all(re.fullmatch(r"seed \d+", cell) for cell in cells[1:]):
                in_table = True
                continue
            if not in_table:
                continue  # not the state table (e.g. the Skin RGB means table)
            sections[current]["rows"] += 1
            if all(_OK_CELL.search(cell) or _SKIP_CELL.search(cell) for cell in cells[1:]):
                sections[current]["ok"] += 1
        else:
            in_table = False
    return sections


def suggest_sheet(lock: str, index: dict[str, dict[str, Any]]) -> str:
    """Nearest existing sheet for an unsheeted lock: the first sheet (by id) that locks
    another candidate file in the same concept directory; '' when none."""
    parent = Path(lock).parent.as_posix()
    ids = sorted(
        entry["id"]
        for other, entry in index.items()
        if "id" in entry and Path(other).parent.as_posix() == parent
    )
    return ids[0] if ids else ""


def build_rows(
    concepts_root: Path,
    sheets_dir: Path,
    regress_root: Path,
    game_root: Path | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """One row per lock candidate, plus the latest regress date (None when there is no run)."""
    game_root = game_root or GAME_DIR
    index = sheet_index(sheets_dir)
    all_summaries = summary_index(regress_root)
    latest = latest_summary(regress_root)
    regress_date = latest[0] if latest else None
    candidates = find_candidates(concepts_root, game_root)
    derived = {lock: src for lock in candidates if (src := derived_lock_source(game_root, lock))}
    # a derived lock's source is not an unsheeted candidate, unless a sheet locks the source itself
    hidden_sources = {src for src in derived.values() if src not in index}
    rows: list[dict[str, Any]] = []
    for lock in candidates:
        if lock in hidden_sources:
            continue
        sheet = index.get(lock)
        notes_parts: list[str] = []
        if lock in derived:
            notes_parts.append(f"derived from {Path(derived[lock]).name}")
        if sheet and "skip_poses" in sheet:
            if sheet["skip_poses"]:
                notes_parts.append(f"skip_poses: {','.join(sheet['skip_poses'])}")
            if sheet["skip_expressions"]:
                notes_parts.append(f"skip_expressions: {','.join(sheet['skip_expressions'])}")
            if sheet.get("skip_seeds"):
                skips = ",".join(
                    f"{name}={','.join(str(seed) for seed in seeds)}"
                    for name, seeds in sorted(sheet["skip_seeds"].items())
                )
                notes_parts.append(f"skip_seeds: {skips}")
            if sheet.get("face_keep_box") is not None:
                notes_parts.append(f"face_keep_box: {sheet['face_keep_box']}")
            if sheet.get("lock_box"):
                notes_parts.append(f"lock_box: {sheet['lock_box']}")
            if sheet.get("recolour_ignore"):
                notes_parts.append(f"recolour_ignore: {sheet['recolour_ignore']}")
            if sheet.get("seed_override") is not None:
                notes_parts.append(f"seed: {sheet['seed_override']}")
            if sheet.get("figure_hint"):
                notes_parts.append(sheet["figure_hint"])
            lock_file = game_root / lock
            if re.search(r"-draft\.[a-z]+$", lock_file.name) and any(
                lock_file.parent.glob("*-concept.*")
            ):
                notes_parts.append("superseded")
        row: dict[str, Any] = {
            "concept": Path(lock).parent.name,
            "lock": lock,
            "sheet": sheet["id"] if sheet else "",
            "suggest": "" if sheet else suggest_sheet(lock, index),
            "skeleton": bool(sheet and sheet.get("skeleton")),
            "expressions": len(sheet["expressions"]) if sheet and "expressions" in sheet else 0,
            "poses": len(sheet["poses"]) if sheet and "poses" in sheet else 0,
            "pose_names": sheet["poses"] if sheet and "poses" in sheet else [],
            "notes": "; ".join(notes_parts),
            "regress": "unsheeted",
        }
        if sheet and "error" in sheet:
            row["regress"] = "invalid sheet"
        elif sheet:
            hit = all_summaries.get(str(sheet["id"]))
            if hit is None:
                row["regress"] = "not rendered"
            else:
                run_date, counts = hit
                cell = f"{counts['ok']}/{counts['rows']} rows ok"
                row["regress"] = cell if run_date == regress_date else f"{cell} ({run_date})"
        rows.append(row)
    return rows, regress_date


def render_markdown(rows: list[dict[str, Any]], regress_date: str | None) -> str:
    lines = ["# Roster status", ""]
    lines.append(f"Latest regress run: `{regress_date}`" if regress_date else "No regress run yet.")
    with_sheet = sum(1 for row in rows if row["sheet"])
    lines.append(
        f"{len(rows)} lock candidates, {with_sheet} with a sheet, "
        f"{sum(1 for row in rows if row['skeleton'])} with a skeleton fit."
    )
    lines += [
        "",
        "| concept | lock | sheet | skeleton | expressions | poses | notes | regress |",
        "| --- | --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row['concept']} | `{row['lock']}` | {row['sheet'] or '—'} "
            f"| {'yes' if row['skeleton'] else 'no'} | {row['expressions']} | {row['poses']} "
            f"| {row['notes']} | {row['regress']} |"
        )
    unsheeted = [row for row in rows if not row["sheet"]]
    if unsheeted:
        lines += [
            "",
            f"## Unsheeted locks ({len(unsheeted)})",
            "",
            "| lock | suggest sheet (same concept dir) |",
            "| --- | --- |",
        ]
        for row in unsheeted:
            lines.append(f"| `{row['lock']}` | {row['suggest'] or '—'} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--json", action="store_true", help="print the rows as JSON")
    args = parser.parse_args(argv)
    rows, regress_date = build_rows(CONCEPTS_DIR, SHEETS_DIR, REGRESS_ROOT)
    if args.json:
        print(json.dumps({"regress_latest": regress_date, "rows": rows}, indent=2))
    else:
        print(render_markdown(rows, regress_date), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
