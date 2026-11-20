#!/usr/bin/env python3
"""Roster status: which concept locks have character sheets, and how far each got.

GPU-free. Lists every lock-candidate image under game/art/concepts
(`*-combat.jpg`, `*-draft.jpg`, `*-allure-t1*.jpg`, `*-concept.jpg`,
`*-concept-*.jpg`) and, for each, whether a sheet in `characters/` locks it,
whether that sheet has a skeleton fit, how many expressions and poses it can
run, and the latest `temp/renders/regress/*/summary.md` result for the sheet.
A derived lock (`X-concept-<tone>.<ext>` next to its source `X-concept.<ext>`,
recognised by name) is listed with its sheet and a `derived from` note, and its
source is not listed as an unsheeted candidate. Prints a markdown table to
stdout; `--json` prints the same rows as JSON.

Run from the repo root: `python3 game/tools/art/comfyui/sheet_status.py`
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import character_sheet  # noqa: E402  (needs TOOLS on the path)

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
        index[lock] = {
            "id": merged.get("id", path.stem),
            "skeleton": "skeleton" in merged,
            "expressions": sorted(merged.get("expressions", {})),
            "poses": sorted(merged.get("poses", {})),
            "skip_poses": list(merged.get("skip_poses", [])),
            "skip_expressions": list(merged.get("skip_expressions", [])),
            "face_keep_box": merged.get("settings", {}).get("face_keep_box"),
            "figure_hint": "multi-figure" if _FIGURE_HINT.search(notes) else "",
        }
    return index


def latest_summary(regress_root: Path) -> tuple[str, dict[str, dict[str, int]]] | None:
    """(date, per-sheet {rows, ok}) from the newest date's summaries (suffix dirs merge in)."""
    if not regress_root.is_dir():
        return None
    dates = sorted({p.name[:10] for p in regress_root.iterdir() if (p / "summary.md").is_file()})
    if not dates:
        return None
    date = dates[-1]
    sections: dict[str, dict[str, int]] = {}
    for run_dir in sorted(p for p in regress_root.iterdir() if p.name.startswith(date)):
        summary = run_dir / "summary.md"
        if summary.is_file():
            for sheet_id, counts in parse_summary(summary).items():
                sections[sheet_id] = counts
    return date, sections


def parse_summary(path: Path) -> dict[str, dict[str, int]]:
    """sheet id -> {rows, ok}: table rows under each `## <sheet>` section; a row is ok when
    every seed cell contains the verdict `ok`."""
    sections: dict[str, dict[str, int]] = {}
    current: str | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            name = line[3:].strip()
            current = name if name not in ("Totals", "Failures") else None
            if current is not None:
                sections.setdefault(current, {"rows": 0, "ok": 0})
        elif current is not None and line.startswith("|"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) < 2 or cells[0] == "state" or set(cells[0]) <= {"-"}:
                continue
            sections[current]["rows"] += 1
            if all(_OK_CELL.search(cell) for cell in cells[1:]):
                sections[current]["ok"] += 1
    return sections


def build_rows(
    concepts_root: Path,
    sheets_dir: Path,
    regress_root: Path,
    game_root: Path | None = None,
) -> tuple[list[dict[str, Any]], str | None]:
    """One row per lock candidate, plus the latest regress date (None when there is no run)."""
    game_root = game_root or GAME_DIR
    index = sheet_index(sheets_dir)
    latest = latest_summary(regress_root)
    regress_date = latest[0] if latest else None
    sections = latest[1] if latest else {}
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
            if sheet.get("face_keep_box") is not None:
                notes_parts.append(f"face_keep_box: {sheet['face_keep_box']}")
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
            "skeleton": bool(sheet and sheet.get("skeleton")),
            "expressions": len(sheet["expressions"]) if sheet and "expressions" in sheet else 0,
            "poses": len(sheet["poses"]) if sheet and "poses" in sheet else 0,
            "pose_names": sheet["poses"] if sheet and "poses" in sheet else [],
            "notes": "; ".join(notes_parts),
            "regress": "no run",
        }
        if sheet and "error" in sheet:
            row["regress"] = "invalid sheet"
        elif sheet and sheet["id"] in sections:
            counts = sections[sheet["id"]]
            row["regress"] = f"{counts['ok']}/{counts['rows']} rows ok"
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
