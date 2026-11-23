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

    python3 game/tools/art/comfyui/verdict_export.py                 # fold, write records
    python3 game/tools/art/comfyui/verdict_export.py --check         # report only, exit 1 if stale
    python3 game/tools/art/comfyui/verdict_export.py --group         # group takes by reason tag
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import rig_record  # noqa: E402  (rig-clip records, T139)
import take_record  # noqa: E402  (needs TOOLS on the path)

REPO_ROOT = TOOLS.parents[3]
CLIPS_ROOT = REPO_ROOT / "temp" / "renders" / "clips"
RIGS_ROOT = REPO_ROOT / "temp" / "renders" / "rigs"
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


def default_log() -> Path:
    raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    root = Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data"
    return root / "media" / "verdicts.jsonl"


def load_verdicts(log: Path, root: str = "clips") -> list[dict[str, Any]]:
    if not log.is_file():
        return []
    rows = []
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("root") == root:
            rows.append(row)
    return rows


def load_rig_verdicts(log: Path) -> list[dict[str, Any]]:
    """Dashboard verdict rows for rig clips (log root "rigs", T139)."""
    return load_verdicts(log, root="rigs")


def latest_per_path(
    rows: list[dict[str, Any]], suffix: str | None = None
) -> dict[str, dict[str, Any]]:
    """clips-relative path -> newest verdict row (by ts, then log order).

    With ``suffix`` (e.g. ".ogv") only paths ending in it are indexed.
    """
    latest: dict[str, dict[str, Any]] = {}
    for row in rows:
        rel = str(row.get("path", ""))
        if suffix is not None and not rel.endswith(suffix):
            continue
        current = latest.get(rel)
        if current is None or int(row.get("ts", 0)) >= int(current.get("ts", 0)):
            latest[rel] = row
    return latest


def latest_per_ogv(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """ogv path relative to the clips root -> newest verdict row (by ts, then log order)."""
    return latest_per_path(rows, suffix=".ogv")


# T123: a guide preview is approved by a `keep` on its composite.png OR its
# strip_skeleton.png (same guide directory) — both are review surfaces of one guide.
PREVIEW_STRIP = "strip_skeleton.png"


def guide_preview_paths(preview: str) -> list[str]:
    """All clips-relative paths whose verdict speaks for one guide preview."""
    directory = preview.rsplit("/", 1)[0] if "/" in preview else "."
    return [preview, f"{directory}/{PREVIEW_STRIP}"]


def guide_verdict(preview: str, log: Path) -> dict[str, Any] | None:
    """Newest verdict row across a guide's preview surfaces (composite + strip), or None."""
    latest = latest_per_path(load_verdicts(log))
    best: dict[str, Any] | None = None
    for path in guide_preview_paths(preview):
        row = latest.get(path)
        if row is not None and (best is None or int(row.get("ts", 0)) >= int(best.get("ts", 0))):
            best = row
    return best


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
