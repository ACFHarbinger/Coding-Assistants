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

T103c: the fold also derives advisory `reason_tags` from the note text by simple
keyword rules (`derive_reason_tags`; one-line tag set, never feeds the filter
files), and `--group` prints takes grouped by reason so a sweep summary can
cluster rejects.

GPU-free. Run from the repo root:

    python3 pipeline/src/assets/registry/verdict_export.py           # fold, write records
    python3 pipeline/src/assets/registry/verdict_export.py --check   # report only, exit 1 if stale
    python3 pipeline/src/assets/registry/verdict_export.py --group   # group takes by reason tag
"""

import argparse
import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.registry._verdict_log import (  # noqa: E402
    PREVIEW_STRIP,
    default_log,
    guide_preview_paths,
    guide_verdict,
    latest_per_ogv,
    latest_per_path,
    load_rig_verdicts,
    load_verdicts,
)

__all__ = [
    "PREVIEW_STRIP",
    "default_log",
    "guide_preview_paths",
    "guide_verdict",
    "latest_per_ogv",
    "latest_per_path",
    "load_rig_verdicts",
    "load_verdicts",
]

if str(_paths.COMFY_DATA_DIR) not in sys.path:
    sys.path.insert(0, str(_paths.COMFY_DATA_DIR))

import rig_record  # noqa: E402  (rig-clip records, T139)
import take_record  # noqa: E402  (moves in S10c)

REPO_ROOT = _paths.REPO_ROOT
CLIPS_ROOT = _paths.CLIPS_ROOT
RIGS_ROOT = _paths.RIGS_ROOT
VERDICT_SOURCE = "media/verdicts.jsonl"

# Advisory reject-reason tag set (T103c), in report order. Derived from the owner's
# note text by lowercase substring rules only; advisory, never touches filter files.
REASON_TAGS = (
    "aimless",
    "awkward",
    "floating-prop",
    "clipping",
    "identity",
    "loop-seam",
    "point-cloud",
    "texture-noise",
    "distortion",
    "too-still",
)
REASON_KEYWORDS: dict[str, tuple[str, ...]] = {
    "aimless": (
        "aimless",
        "no sense",
        "unclear what",
        "not attacking or defending",
        "lack of dynamic",
        "not dynamic",
    ),
    # T173: the rejected 20-step idle read as stiff/unnatural arm pumping
    "awkward": ("awkward", "stiff", "unnatural", "rigid"),
    "floating-prop": ("floating", "not being grab", "not grabbed", "detached"),
    "clipping": ("clips through", "clipping", "clip through", "pass through"),
    "identity": (
        "identity",
        "different character",
        "new character",
        "second character",
        "not the same",
        "face change",
    ),
    "loop-seam": ("loop", "seam", "snap back", "snaps back", "jumps back", "does not return"),
    # T133: fast-branch Fun Control texture artefacts (owner: "point cloud", "terrible quality")
    "point-cloud": ("point cloud", "point-cloud", "pointillist", "stipple"),
    "texture-noise": ("noise", "dither", "fishnet", "checkerboard", "moire", "stipple lattice"),
    # T139: full-body video-gen swing warps the body/face even on the 20-step branch
    # (owner: "her face and body are all fucked up")
    "distortion": ("fucked up", "distort", "deform", "warp", "mangle", "disfigur", "twisted"),
    # T144: idle loops that barely move (owner: "barely any movement at all")
    "too-still": (
        "barely any movement",
        "barely move",
        "too still",
        "almost still",
        "no movement",
        "very slightly",
        "static",
    ),
}


def derive_reason_tags(note: str) -> list[str]:
    """Advisory reason tags for a verdict note, in REASON_TAGS order (T103c)."""
    text = note.lower()
    return [tag for tag in REASON_TAGS if any(kw in text for kw in REASON_KEYWORDS[tag])]


def group_by_reason(clips_root: Path) -> tuple[dict[str, list[str]], list[str]]:
    """Group take stems by owner_verdict.reason_tags. Returns (groups, untagged-with-verdict)."""
    groups: dict[str, list[str]] = {tag: [] for tag in REASON_TAGS}
    untagged: list[str] = []
    for record_path in sorted(clips_root.rglob("*.take.json")):
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        verdict = record.get("owner_verdict")
        if not isinstance(verdict, dict):
            continue
        stem = record_path.name[: -len(".take.json")]
        label = f"{stem} ({verdict.get('verdict', '?')})"
        tags = [t for t in verdict.get("reason_tags", []) if t in REASON_TAGS]
        if not tags:
            untagged.append(label)
        for tag in tags:
            groups[tag].append(label)
    return groups, untagged


def fold_rigs(log: Path, rigs_root: Path, write: bool) -> list[str]:
    """Fold rig-clip verdicts (log root "rigs") into `<stem>.rig.json` records (T139).

    Mirrors fold(): the newest row for `<dir>/<stem>.ogv` becomes owner_verdict,
    re-validated against rp-rig-clip-record@1.
    """
    latest = latest_per_ogv(load_rig_verdicts(log))
    changes: list[str] = []
    for record_path in sorted(rigs_root.rglob(f"*{rig_record.RECORD_SUFFIX}")):
        rel_dir = record_path.parent.relative_to(rigs_root).as_posix()
        stem = record_path.name[: -len(rig_record.RECORD_SUFFIX)]
        rel_ogv = f"{rel_dir}/{stem}.ogv" if rel_dir != "." else f"{stem}.ogv"
        row = latest.get(rel_ogv)
        if row is None:
            continue
        record = json.loads(record_path.read_text(encoding="utf-8"))
        note = str(row.get("note", ""))
        verdict = {
            "verdict": str(row.get("verdict", "")),
            "ts": int(row.get("ts", 0)),
            "note": note,
            "source": VERDICT_SOURCE,
            "reason_tags": derive_reason_tags(note),
        }
        if record.get("owner_verdict") == verdict:
            continue
        record["owner_verdict"] = verdict
        errors = rig_record.validate_record(record)
        if errors:
            changes.append(f"{record_path}: INVALID after fold ({'; '.join(errors)})")
            continue
        changes.append(f"{record_path}: owner_verdict={verdict['verdict']} (ts {verdict['ts']})")
        if write:
            record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return changes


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
        note = str(row.get("note", ""))
        verdict = {
            "verdict": str(row.get("verdict", "")),
            "ts": int(row.get("ts", 0)),
            "note": note,
            "source": VERDICT_SOURCE,
            "reason_tags": derive_reason_tags(note),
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
    parser.add_argument("--rigs-root", type=Path, default=RIGS_ROOT)
    parser.add_argument(
        "--check", action="store_true", help="report only; exit 1 when records would change"
    )
    parser.add_argument(
        "--group", action="store_true", help="print take records grouped by reason tag and exit"
    )
    args = parser.parse_args(argv)
    if args.group:
        groups, untagged = group_by_reason(args.clips_root)
        for tag in REASON_TAGS:
            stems = groups[tag]
            print(f"{tag} ({len(stems)}):")
            for label in stems:
                print(f"  {label}")
        print(f"no reason tag ({len(untagged)}):")
        for label in untagged:
            print(f"  {label}")
        return 0
    log = args.log or default_log()
    changes = fold(log, args.clips_root, write=not args.check)
    changes += fold_rigs(log, args.rigs_root, write=not args.check)
    if not changes:
        print(f"verdict-export: ok (log {log}, nothing to fold)")
        return 0
    for change in changes:
        print(f"verdict-export: {change}")
    return 1 if args.check else 0


if __name__ == "__main__":
    raise SystemExit(main())
