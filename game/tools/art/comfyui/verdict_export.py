#!/usr/bin/env python3
"""Fold the dashboard's latest owner verdict per clip into its take record (T96, #111/#123).

Read-only toward the verdict log (`<data_root>/media/verdicts.jsonl`; data_root is
$ROGUE_PLAY_DATA or ~/RoguePlay-Data; log root "clips" maps to temp/renders/clips).
For each take record `<stem>.take.json` under the clips root, when the log holds a
verdict for `<dir>/<stem>.ogv`, the newest row is written into the record as
`owner_verdict` ({verdict, ts, note, source}) and the record is re-validated against
`rp-take-record@1` and rewritten. The exporter never touches the manifest, the
register, tier or lock state: a `keep` verdict does not make a take shippable —
`asset_rows_check.py` enforces that a locked clip row's source still names a tier.

GPU-free. Run from the repo root:

    python3 game/tools/art/comfyui/verdict_export.py                 # fold, write records
    python3 game/tools/art/comfyui/verdict_export.py --check         # report only, exit 1 if stale
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import take_record  # noqa: E402  (needs TOOLS on the path)

REPO_ROOT = TOOLS.parents[3]
CLIPS_ROOT = REPO_ROOT / "temp" / "renders" / "clips"
VERDICT_SOURCE = "media/verdicts.jsonl"


def default_log() -> Path:
    raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    root = Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data"
    return root / "media" / "verdicts.jsonl"


def load_verdicts(log: Path) -> list[dict[str, Any]]:
    if not log.is_file():
        return []
    rows = []
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("root") == "clips":
            rows.append(row)
    return rows


def latest_per_ogv(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """ogv path relative to the clips root -> newest verdict row (by ts, then log order)."""
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        rel = str(row.get("path", ""))
        if not rel.endswith(".ogv"):
            continue
        current = latest.get(rel)
        if current is None or int(row.get("ts", 0)) >= int(current.get("ts", 0)):
            latest[rel] = row
    return latest


def fold(log: Path, clips_root: Path, write: bool) -> list[str]:
    """Fold verdicts into take records. Returns change descriptions (empty = nothing to do)."""
    latest = latest_per_ogv(load_verdicts(log))
    changes: list[str] = []
    for record_path in sorted(clips_root.rglob("*.take.json")):
        rel_dir = record_path.parent.relative_to(clips_root).as_posix()
        stem = record_path.name[: -len(".take.json")]
        rel_ogv = f"{rel_dir}/{stem}.ogv" if rel_dir != "." else f"{stem}.ogv"
        row = latest.get(rel_ogv)
        if row is None:
            continue
        record = json.loads(record_path.read_text(encoding="utf-8"))
        verdict = {
            "verdict": str(row.get("verdict", "")),
            "ts": int(row.get("ts", 0)),
            "note": str(row.get("note", "")),
            "source": VERDICT_SOURCE,
        }
        if record.get("owner_verdict") == verdict:
            continue
        record["owner_verdict"] = verdict
        errors = take_record.validate_record(record)
        if errors:
            changes.append(f"{record_path}: INVALID after fold ({'; '.join(errors)})")
            continue
        changes.append(f"{record_path}: owner_verdict={verdict['verdict']} (ts {verdict['ts']})")
        if write:
            record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return changes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--log", type=Path, default=None, help="verdicts.jsonl (default: dashboard data root)"
    )
    parser.add_argument("--clips-root", type=Path, default=CLIPS_ROOT)
    parser.add_argument(
        "--check", action="store_true", help="report only; exit 1 when records would change"
    )
    args = parser.parse_args(argv)
    log = args.log or default_log()
    changes = fold(log, args.clips_root, write=not args.check)
    if not changes:
        print(f"verdict-export: ok (log {log}, nothing to fold)")
        return 0
    for change in changes:
        print(f"verdict-export: {change}")
    return 1 if args.check else 0


if __name__ == "__main__":
    raise SystemExit(main())
