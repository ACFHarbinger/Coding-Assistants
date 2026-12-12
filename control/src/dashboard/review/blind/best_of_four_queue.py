"""Batch step that fills the Best of 4 queue from research runs the overseer has T1-checked.

A candidate is an image that ``t1_checked.json`` marks true and that has a per-image score
row. Candidates that share a shot and seed are packed four at a time into sheets through
``best_of_four.create_sheet`` (server-side shuffled slots). Nothing here writes
``t1_checked.json``: T1 checks stay a human step. Re-running is safe: images already on a
sheet are never reused, so a second run only adds sets for newly checked images.

``PYTHONPATH=control python3 -m controllers blind4-queue [--limit N] [--dry-run]``
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import secrets
import sys
import threading
from pathlib import Path

from src.dashboard.research import runs as research_runs
from src.dashboard.review.blind import best_of_four
from src.shared.errors import JobError

DEFAULT_LIMIT = 200
MAX_LIMIT = 2000
_LOCK = threading.Lock()
_SEED = re.compile(r"_s(\d+)\.png$")
_UNLABELLED = "(no change label)"


def _recipe(run: Path) -> str | None:
    text = research_runs._change(run)
    if not text:
        return None
    return " ".join(text.split())[:200] or None


def _scores(run: Path) -> dict[str, dict[str, float]]:
    """File name -> numeric per-image metrics from the run's score files."""
    found: dict[str, dict[str, float]] = {}
    for path in sorted(run.glob("score*.json")):
        if "full16" in path.name:
            continue
        data = research_runs._load_json(path)
        rows = data.get("per_image") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            continue
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("file"), str):
                continue
            numbers = {k: v for k, v in row.items()
                       if isinstance(k, str) and 0 < len(k) <= 80
                       and type(v) in (int, float) and math.isfinite(v)}
            if numbers:
                found.setdefault(Path(row["file"]).name, {}).update(numbers)
    return found


def _used_images() -> tuple[set[tuple[str, str]], set[str]]:
    images, set_ids = set(), set()
    for sheet_id in best_of_four.sheet_ids():
        try:
            sheet = best_of_four._load_sheet(sheet_id)
        except (JobError, ValueError, OSError):
            continue
        set_ids.add(sheet["set_id"])
        images.update((c["run"], c["file"]) for c in sheet["candidates"])
    return images, set_ids


def eligible_groups(used: set[tuple[str, str]] | None = None) -> dict[tuple[str, int], list[dict]]:
    """(shot, seed) -> distinct unused candidates, recipe-labelled runs first."""
    used = used or set()
    root = research_runs.runs_root()
    groups: dict[tuple[str, int], list[dict]] = {}
    if not root.is_dir():
        return groups
    for run in sorted(root.iterdir(), key=lambda p: p.name):
        if not research_runs._is_run(run):
            continue
        checked = [f for f, v in research_runs._t1_map(run).items() if v is True]
        if not checked:
            continue
        folder = research_runs._images_dir(run)
        present = set(research_runs._pngs(folder))
        scores = _scores(run)
        recipe = _recipe(run)
        for file in sorted(checked):
            match = _SEED.search(file)
            if not match or file not in present or file not in scores or (run.name, file) in used:
                continue
            digest = hashlib.sha256((folder / file).read_bytes()).hexdigest()
            groups.setdefault((research_runs._shot_of(file), int(match.group(1))), []).append({
                "run": run.name, "file": file, "recipe": recipe or _UNLABELLED,
                "labelled": recipe is not None, "seed": int(match.group(1)),
                "scores": scores[file], "sha": digest,
            })
    for key, items in groups.items():
        seen, distinct = set(), []
        for item in sorted(items, key=lambda c: (not c["labelled"], c["run"], c["file"])):
            if item["sha"] not in seen:
                seen.add(item["sha"])
                distinct.append(item)
        groups[key] = distinct
    return groups


def _set_id(candidates: list[dict]) -> str:
    key = "|".join(sorted(f"{c['run']}/{c['file']}" for c in candidates))
    return "bo4-" + hashlib.sha1(key.encode()).hexdigest()[:12]


def _plan(groups: dict[tuple[str, int], list[dict]], existing_set_ids: set[str]) -> list[list[dict]]:
    ranked = []
    for key in sorted(groups):
        items = groups[key]
        for index in range(len(items) // 4):
            chunk = items[index * 4:index * 4 + 4]
            if _set_id(chunk) in existing_set_ids:
                continue
            ranked.append((not all(c["labelled"] for c in chunk), index, key, chunk))
    ranked.sort(key=lambda row: row[:3])
    return [row[3] for row in ranked]


def build_queue(limit: int = DEFAULT_LIMIT, dry_run: bool = False) -> dict:
    """Create sheets until the queue holds ``limit`` sheets (picked ones count). Counts only."""
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise JobError(f"limit must be an integer from 1 to {MAX_LIMIT}")
    with _LOCK:
        used, set_ids = _used_images()
        existing = len(best_of_four.sheet_ids())
        sets = _plan(eligible_groups(used), set_ids)
        room = max(0, limit - existing)
        chosen = sets[:room]
        secrets.SystemRandom().shuffle(chosen)  # so the queue is not clustered by shot
        created = failed = 0
        if not dry_run:
            for candidates in chosen:
                payload = {"set_id": _set_id(candidates), "candidates": [
                    {k: c[k] for k in ("run", "file", "recipe", "seed", "scores")} for c in candidates]}
                try:
                    best_of_four.create_sheet(payload)
                    created += 1
                except JobError:
                    failed += 1
    return {
        "dry_run": dry_run,
        "limit": limit,
        "eligible_sets": len(sets),
        "would_create": len(chosen) if dry_run else None,
        "created": created,
        "failed": failed,
        **{f"queue_{k}": v for k, v in best_of_four.progress().items()},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m controllers blind4-queue",
                                     description="Create Best of 4 sheets from T1-checked, scored research-run images.")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT,
                        help=f"queue size to fill up to, picked sheets included (default {DEFAULT_LIMIT})")
    parser.add_argument("--dry-run", action="store_true", help="count the sheets that would be created, create none")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(build_queue(args.limit, args.dry_run), indent=1))
    except JobError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
