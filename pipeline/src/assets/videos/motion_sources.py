#!/usr/bin/env python3
"""Motion-source register: every pose guide traces to a licensed origin (T113c).

The register is `clips/motion-sources.jsonl` beside the take records' clips tree:
one JSON row per motion source — `id`, `path` (repo-relative source data, e.g. an
rp-motion@1 keyframe file or a downloaded BVH), `sha256` of that file, `license`,
`license_url`, `source_url`, `approved_by`, and `status` (`approved`/`rejected`).
Optional fields: `credit` (required credit line, kept here because the repo has no
credits doc), `kind` (thrust/strike/parry/counter/...), `window_frames` ([start, end]
in source fps), `preview` (clips-root-relative composite PNG of the guide preview).
Rejected rows stay registered so a take can never cite them silently.

`path` under `temp/` is gitignored runtime data (e.g. `temp/mocap/cmu/*.bvh`): its
sha256 is verified only when the file exists on this machine; committed repo paths
must always exist and match.

Checks (GPU-free, CI-safe — with no take records present only the register itself
is checked):

1. register rows are well-formed: required fields, sha256 pattern, unique ids,
   known status, optional fields well-typed, and path existence/sha as above;
2. every take record (`*.take.json` under the clips root) that names a
   `control_video` also names a `motion_source` whose register row exists, is
   `approved`, and has an **owner-approved preview**: the row's `preview` must
   carry a latest `keep` verdict in the dashboard verdict log (T117);
3. every guide preview manifest (`motions/*/guide.json` under the clips root)
   traces to a register row by `source_sha256` (T117 cross-check of T116 outputs);
   unregistered variant dirs (yaw/ease-in/speed variants) trace to their source
   file's row, and if a register row's preview points at the guide's directory it
   is used as that variant's row.

Owner rule (sprint 20): hand-placed joint motions are rejected; guide motion must
come from a registered source (T111 lists permissively licensed mocap origins).

Run from the repo root: `python3 pipeline/src/assets/videos/motion_sources.py [--check]`
(both modes check; `--check` is the CI spelling, kept for symmetry with the other
checkers — the tool never writes anything).
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.registry import verdict_export  # noqa: E402
from pipeline.src.assets.videos import take_record  # noqa: E402

TOOLS = _paths.COMFY_DATA_DIR
REPO_ROOT = _paths.REPO_ROOT
CLIPS_ROOT = _paths.CLIPS_ROOT
REGISTER_PATH = TOOLS / "clips" / "motion-sources.jsonl"

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_FIELDS = ("id", "path", "sha256", "license", "source_url", "approved_by", "status")
STATUSES = ("approved", "rejected")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_register(path: Path = REGISTER_PATH) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            raise ValueError(f"{path}:{lineno}: invalid JSON: {exc}") from exc
        if isinstance(row, dict):
            rows.append(row)
    return rows


def validate_register(rows: list[dict[str, Any]], repo_root: Path = REPO_ROOT) -> list[str]:
    """Register well-formedness problems (empty list = pass)."""
    problems: list[str] = []
    seen: set[str] = set()
    for i, row in enumerate(rows, 1):
        where = f"motion-sources.jsonl row {i} ({row.get('id', '?')})"
        for field in REQUIRED_FIELDS:
            if field not in row:
                problems.append(f"{where}: missing {field!r}")
        row_id = str(row.get("id", ""))
        if row_id in seen:
            problems.append(f"{where}: duplicate id")
        seen.add(row_id)
        if not SHA256_RE.fullmatch(str(row.get("sha256", ""))):
            problems.append(f"{where}: sha256 is not a 64-hex digest")
        if row.get("status") not in STATUSES:
            problems.append(f"{where}: status must be one of {STATUSES}")
        rel = str(row.get("path", ""))
        if rel and not rel.startswith("http"):
            target = repo_root / rel
            runtime = rel.startswith("temp/")  # gitignored data: verify only when present
            if not target.is_file() and not runtime:
                problems.append(f"{where}: in-repo path does not exist: {rel}")
            elif (
                target.is_file()
                and SHA256_RE.fullmatch(str(row.get("sha256", "")))
                and sha256_file(target) != row.get("sha256")
            ):
                problems.append(f"{where}: sha256 mismatch for {rel}")
        preview = row.get("preview")
        if preview is not None and (not isinstance(preview, str) or not preview.endswith(".png")):
            problems.append(f"{where}: preview must be a .png path relative to the clips root")
        window = row.get("window_frames")
        if window is not None and (
            not isinstance(window, list)
            or len(window) != 2
            or not all(isinstance(f, int) for f in window)
            or window[0] >= window[1]
        ):
            problems.append(f"{where}: window_frames must be [start, end] ints with start < end")
    return problems


def guide_status(row: dict[str, Any], log: Path) -> str:
    """approved / rejected / pending for a register row, from the verdict log (T117/T123).

    A `keep` on the guide's composite.png or strip_skeleton.png approves the guide.
    """
    preview = str(row.get("preview", ""))
    if not preview:
        return "no-preview"
    row_verdict = verdict_export.guide_verdict(preview, log)
    if row_verdict is None:
        return "pending"
    verdict = str(row_verdict.get("verdict", ""))
    if verdict == "keep":
        return "approved"
    if verdict in ("reject", "maybe"):
        return verdict
    return "pending"


def preview_approved(row: dict[str, Any], log: Path) -> bool:
    """The row's preview carries a latest `keep` verdict in the dashboard log (T117/T123)."""
    return guide_status(row, log) == "approved"


def guide_report(rows: list[dict[str, Any]], log: Path) -> list[str]:
    """Guides by state (approved/maybe/rejected/pending) with one line each (T133)."""
    entries = []
    for row in rows:
        preview = row.get("preview")
        if not preview:
            continue
        entries.append((guide_status(row, log), row))
    order = {"approved": 0, "keep": 0, "maybe": 1, "rejected": 2, "reject": 2, "pending": 3}
    entries.sort(key=lambda e: (order.get(e[0], 4), str(e[1].get("id", "?"))))
    counts: dict[str, int] = {}
    for status, _row in entries:
        counts[status] = counts.get(status, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: order.get(kv[0], 4))
    summary = ", ".join(f"{k} {v}" for k, v in ordered)
    lines = [f"  states: {summary or 'none'}"]
    for status, row in entries:
        row_id = row.get("id", "?")
        kind = row.get("kind", "-")
        lines.append(f"  guide {row_id} ({kind}) preview {row.get('preview')}: {status}")
    return lines


def take_summary(clips_root: Path, log: Path) -> list[str]:
    """Takes by route/branch with verdict counts (T133); empty without records."""
    if not clips_root.is_dir():
        return []
    latest = verdict_export.latest_per_ogv(verdict_export.load_verdicts(log))
    buckets: dict[tuple[str, str], dict[str, int]] = {}
    for record_path in sorted(clips_root.rglob("*.take.json")):
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        key = (str(record.get("route", "?")), str(record.get("branch", "?")))
        verdict = record.get("owner_verdict")
        if not isinstance(verdict, dict):
            rel_dir = record_path.parent.relative_to(clips_root).as_posix()
            stem = record_path.name[: -len(".take.json")]
            rel_ogv = f"{rel_dir}/{stem}.ogv" if rel_dir != "." else f"{stem}.ogv"
            row = latest.get(rel_ogv)
            verdict = row if isinstance(row, dict) else {}
        v = str(verdict.get("verdict", "unjudged"))
        buckets.setdefault(key, {})
        buckets[key][v] = buckets[key].get(v, 0) + 1
    lines = []
    for (route, branch), counts in sorted(buckets.items()):
        summary = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
        lines.append(f"  takes {route}/{branch}: {summary}")
    return lines


def check_records(
    clips_root: Path = CLIPS_ROOT,
    rows: list[dict[str, Any]] | None = None,
    log: Path | None = None,
) -> list[str]:
    """Take-record problems against the register (empty list = pass)."""
    if rows is None:
        rows = load_register()
    by_id = {str(r.get("id")): r for r in rows}
    problems: list[str] = []
    if not clips_root.is_dir():
        return problems
    for record_path in sorted(clips_root.rglob("*.take.json")):
        where = str(record_path)
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            problems.append(f"{where}: invalid JSON: {exc}")
            continue
        errors = take_record.validate_record(record)
        if errors:
            problems.append(f"{where}: INVALID take record ({'; '.join(errors)})")
            continue
        if not record.get("control_video"):
            continue
        source_id = str(record.get("motion_source", ""))
        if not source_id:
            problems.append(f"{where}: control_video set but no motion_source (T113c)")
            continue
        row = by_id.get(source_id)
        if row is None:
            problems.append(f"{where}: motion_source {source_id!r} is not in motion-sources.jsonl")
            continue
        if row.get("status") != "approved":
            status = row.get("status")
            problems.append(f"{where}: motion_source {source_id!r} is {status!r}, not approved")
            continue
        if not row.get("preview"):
            problems.append(f"{where}: motion_source {source_id!r} has no registered preview")
        elif log is not None and not preview_approved(row, log):
            if record.get("owner_waives_keep"):
                # T128: owner waived the preview-keep gate; waiver + date on the record
                continue
            problems.append(
                f"{where}: motion_source {source_id!r} preview {row.get('preview')!r} "
                "is not owner-approved (latest verdict is not keep) and the record has no "
                "owner_waives_keep — no take may use it (T117/T128)"
            )
    return problems


def check_previews(
    clips_root: Path = CLIPS_ROOT,
    rows: list[dict[str, Any]] | None = None,
) -> list[str]:
    """T116 guide manifests must trace to a register row (empty list = pass)."""
    if rows is None:
        rows = load_register()
    problems: list[str] = []
    if not clips_root.is_dir():
        return problems
    for guide_path in sorted(clips_root.rglob("motions/*/guide.json")):
        where = str(guide_path)
        try:
            guide = json.loads(guide_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            problems.append(f"{where}: invalid JSON: {exc}")
            continue
        sha = str(guide.get("source_sha256", ""))
        # several register rows may share one source file (variants); prefer the
        # row whose preview points at this guide's directory
        rel_dir = guide_path.parent.relative_to(clips_root).as_posix()
        candidates = [r for r in rows if str(r.get("sha256")) == sha]
        row = next(
            (r for r in candidates if r.get("preview") == f"{rel_dir}/composite.png"),
            candidates[0] if candidates else None,
        )
        if row is None:
            problems.append(f"{where}: source_sha256 matches no motion-sources.jsonl row")
            continue
        bvh = str(guide.get("source_bvh", ""))
        if bvh and Path(bvh).name != Path(str(row.get("path", ""))).name:
            problems.append(f"{where}: source_bvh {bvh!r} != register path {row.get('path')!r}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--register", type=Path, default=REGISTER_PATH)
    parser.add_argument("--clips-root", type=Path, default=CLIPS_ROOT)
    parser.add_argument(
        "--log", type=Path, default=None, help="verdicts.jsonl (default: dashboard data root)"
    )
    parser.add_argument("--check", action="store_true", help="CI spelling; the tool never writes")
    args = parser.parse_args(argv)
    try:
        rows = load_register(args.register)
    except ValueError as exc:
        print(f"motion-sources: {exc}", file=sys.stderr)
        return 1
    log = args.log or verdict_export.default_log()
    problems = (
        validate_register(rows)
        + check_records(args.clips_root, rows, log)
        + check_previews(args.clips_root, rows)
    )
    report = guide_report(rows, log)
    if report:
        print(
            "motion-sources: guide previews (keep on composite.png or strip_skeleton.png approves):"
        )
        for line in report:
            print(line)
    takes = take_summary(args.clips_root, log)
    if takes:
        print("motion-sources: takes by route/branch (verdict counts):")
        for line in takes:
            print(line)
    if problems:
        for problem in problems:
            print(f"motion-sources: {problem}", file=sys.stderr)
        print(f"motion-sources: {len(problems)} problem(s)", file=sys.stderr)
        return 1
    print(
        f"motion-sources: ok ({len(rows)} register rows; "
        "take records with guides all trace to approved sources)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
