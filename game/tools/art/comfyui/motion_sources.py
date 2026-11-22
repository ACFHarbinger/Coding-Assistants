#!/usr/bin/env python3
"""Motion-source register: every pose guide traces to a licensed origin (T113c).

The register is `clips/motion-sources.jsonl` beside the take records' clips tree:
one JSON row per motion source — `id`, `path` (repo-relative source data, e.g. an
rp-motion@1 keyframe file or a downloaded BVH), `sha256` of that file, `license`,
`license_url`, `source_url`, `approved_by`, and `status` (`approved`/`rejected`).
Rejected rows stay registered so a take can never cite them silently.

Checks (GPU-free, CI-safe — with no take records present only the register itself
is checked):

1. register rows are well-formed: required fields, sha256 pattern, unique ids,
   known status, and an in-repo `path` that exists with a matching sha256;
2. every take record (`*.take.json` under the clips root) that names a
   `control_video` also names a `motion_source` whose register row exists and is
   `approved`, and the record still validates against `rp-take-record@1`.

Owner rule (sprint 20): hand-placed joint motions are rejected; guide motion must
come from a registered source (T111 lists permissively licensed mocap origins).

Run from the repo root: `python3 game/tools/art/comfyui/motion_sources.py [--check]`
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

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import take_record  # noqa: E402  (needs TOOLS on the path)

REPO_ROOT = TOOLS.parents[3]
CLIPS_ROOT = REPO_ROOT / "temp" / "renders" / "clips"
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
            if not target.is_file():
                problems.append(f"{where}: in-repo path does not exist: {rel}")
            elif SHA256_RE.fullmatch(str(row.get("sha256", ""))) and sha256_file(target) != row.get(
                "sha256"
            ):
                problems.append(f"{where}: sha256 mismatch for {rel}")
    return problems


def check_records(
    clips_root: Path = CLIPS_ROOT,
    rows: list[dict[str, Any]] | None = None,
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
        elif row.get("status") != "approved":
            status = row.get("status")
            problems.append(f"{where}: motion_source {source_id!r} is {status!r}, not approved")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--register", type=Path, default=REGISTER_PATH)
    parser.add_argument("--clips-root", type=Path, default=CLIPS_ROOT)
    parser.add_argument("--check", action="store_true", help="CI spelling; the tool never writes")
    args = parser.parse_args(argv)
    try:
        rows = load_register(args.register)
    except ValueError as exc:
        print(f"motion-sources: {exc}", file=sys.stderr)
        return 1
    problems = validate_register(rows) + check_records(args.clips_root, rows)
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
