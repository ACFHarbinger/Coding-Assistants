#!/usr/bin/env python3
"""Rig-clip records: register the 2D part sets and trace every rendered rig clip (T139).

A rig clip is a CPU render of a 2D cut-out rig (`pipeline/src/assets/sprites/rig_preview.py`,
T138) under `temp/renders/rigs/<stem>/` (frames/, strip.png, <stem>.ogv). Each clip
carries a `<stem>.rig.json` record (`rp-rig-clip-record@1`, schema in
`rigs/_rig.schema.json`) so a rig clip is traceable like a Wan take: the part set
(a row in `rigs/rig-parts.jsonl` with parts.json path + sha256), the locked source
still (path + sha256, must match the register row), the keyframe file
(`rp-rig-keys@1`) + sha256, the rendering tool (name + version), resolution /
frames / fps, output hashes, and the metrics block. `verdict_export.py` folds
owner verdicts for rig clips from the dashboard log (root "rigs") into
`owner_verdict`; `clip_lessons.py` renders rig clips into its own ledger section.

Part-set register rows (`rigs/rig-parts.jsonl`): {id, parts_path, source_still,
source_still_sha256, status (pending|approved|rejected), sha256 (parts.json, required
when approved), approved_by, note}. The source still must exist in-repo and its
sha256 must match. A pending/rejected row's parts_path may not exist yet (the part
set lands on another branch first); an approved row's parts.json must exist and
match its sha256 when present. sha256 of in-repo files is always verified when the
file is present.

T144 gate: every record must carry the part set's frame-0 `rest_diff`
(parts.json contract, T141/T142) with mean_abs <= threshold — a rig clip whose
rest diff is missing or over threshold is refused, at build time and at --check.
--check also lists rig clips by rest diff and owner verdict, and rendered
directories that have no record yet.

GPU-free. Run from the repo root:

    python3 game/tools/art/comfyui/rig_record.py --check    # gate + clip listing
    python3 game/tools/art/comfyui/rig_record.py <stem>.rig.json ...   # validate records
"""

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))

import clip_sheet  # noqa: E402  (hand-rolled schema validator; bare CI has no jsonschema)

REPO_ROOT = TOOLS.parents[3]
RIGS_ROOT = REPO_ROOT / "temp" / "renders" / "rigs"
RIGS_DIR = TOOLS / "rigs"
PARTS_REGISTER_PATH = RIGS_DIR / "rig-parts.jsonl"
SCHEMA_PATH = RIGS_DIR / "_rig.schema.json"

RECORD_SUFFIX = ".rig.json"
RIG_ROUTE = "rig_2d"
# T144: frame-0 rest-diff gate (T141/T142 contract). A rig clip whose part set
# does not reproduce the lock at rest (mean_abs over threshold) is refused.
REST_THRESHOLD_DEFAULT = 1.5
ID_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")
PARTS_REQUIRED = ("id", "parts_path", "source_still", "source_still_sha256", "status")
PARTS_STATUSES = ("pending", "approved", "rejected")


def default_log() -> Path:
    raw = os.environ.get("ROGUE_PLAY_DATA", "").strip()
    root = Path(raw).expanduser() if raw else Path.home() / "RoguePlay-Data"
    return root / "media" / "verdicts.jsonl"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_record(record: dict[str, Any], schema: dict[str, Any] | None = None) -> list[str]:
    """Schema violations for one rig-clip record (empty list = valid)."""
    active = schema if schema is not None else json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors: list[str] = []
    clip_sheet.validate_against_schema(record, active, active, "$", errors)
    return errors


def load_record(path: Path) -> dict[str, Any]:
    record = json.loads(path.read_text(encoding="utf-8"))
    errors = validate_record(record)
    if errors:
        raise ValueError(f"{path}: invalid rig-clip record: {'; '.join(errors)}")
    return record


def write_record(path: Path, record: dict[str, Any]) -> Path:
    """Validate and write `<stem>.rig.json`; refuses to overwrite an existing record."""
    errors = validate_record(record)
    if errors:
        raise ValueError(f"invalid rig-clip record: {'; '.join(errors)}")
    if path.exists():
        raise ValueError(f"refusing to overwrite {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return path


def load_parts_register(path: Path = PARTS_REGISTER_PATH) -> list[dict[str, Any]]:
    """Part-set register rows; a missing register is an empty register."""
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


def validate_parts_register(rows: list[dict[str, Any]], repo_root: Path = REPO_ROOT) -> list[str]:
    """Part-set register well-formedness + source-still provenance (empty = pass)."""
    problems: list[str] = []
    seen: set[str] = set()
    for i, row in enumerate(rows, 1):
        where = f"rig-parts.jsonl row {i} ({row.get('id', '?')})"
        for field in PARTS_REQUIRED:
            if field not in row:
                problems.append(f"{where}: missing {field!r}")
        row_id = str(row.get("id", ""))
        if not ID_PATTERN.match(row_id):
            problems.append(f"{where}: id {row_id!r} does not match {ID_PATTERN.pattern}")
        if row_id in seen:
            problems.append(f"{where}: duplicate id")
        seen.add(row_id)
        if str(row.get("status", "")) not in PARTS_STATUSES:
            problems.append(f"{where}: status must be one of {PARTS_STATUSES}")
        if row.get("status") == "approved" and not row.get("sha256"):
            problems.append(f"{where}: approved row needs sha256 of parts.json")
        still = repo_root / str(row.get("source_still", ""))
        if not still.is_file():
            problems.append(f"{where}: source_still {row.get('source_still')!r} not found")
        elif sha256_file(still) != str(row.get("source_still_sha256", "")):
            problems.append(f"{where}: source_still_sha256 does not match {still}")
        parts = repo_root / str(row.get("parts_path", ""))
        if parts.is_file():
            if row.get("sha256") and sha256_file(parts) != str(row["sha256"]):
                problems.append(f"{where}: sha256 does not match {parts}")
            rest = _parts_rest_diff(parts)
            if rest is not None and not rest_ok(rest):
                problems.append(
                    f"{where}: parts.json rest_diff mean_abs {rest.get('mean_abs')} over "
                    f"threshold {rest.get('threshold')}"
                )
        elif row.get("status") == "approved":
            problems.append(
                f"{where}: approved row's parts_path {row.get('parts_path')!r} not found"
            )
    return problems


def _parts_rest_diff(parts_file: Path) -> dict[str, Any] | None:
    """The parts.json `rest_diff` block when present (T141/T142 contract), else None."""
    try:
        data = json.loads(parts_file.read_text(encoding="utf-8"))
    except ValueError:
        return None
    rest = data.get("rest_diff") if isinstance(data, dict) else None
    return rest if isinstance(rest, dict) else None


def rest_ok(rest_diff: dict[str, Any]) -> bool:
    """True when the frame-0 rest diff is within its own threshold (T144)."""
    try:
        return float(rest_diff["mean_abs"]) <= float(rest_diff["threshold"])
    except (KeyError, TypeError, ValueError):
        return False


def _resolve(repo_root: Path, rel: "str | Path") -> Path:
    p = Path(rel)
    return p if p.is_absolute() else repo_root / p


def record_problems(
    record: dict[str, Any],
    record_path: Path,
    rigs_root: Path,
    rows: list[dict[str, Any]],
    repo_root: Path = REPO_ROOT,
) -> list[str]:
    """One rig clip's traceability problems against the part-set register (empty = pass)."""
    problems = validate_record(record)
    where = str(record_path)
    problems = [f"{where}: {e}" for e in problems]
    by_id = {str(r.get("id")): r for r in rows}
    parts = record.get("parts")
    parts_id = str(parts.get("id", "")) if isinstance(parts, dict) else ""
    row = by_id.get(parts_id)
    if isinstance(parts, dict):
        if row is None:
            problems.append(f"{where}: parts.id {parts_id!r} not in rig-parts.jsonl")
        else:
            if str(parts.get("path", "")) != str(row.get("parts_path", "")):
                problems.append(
                    f"{where}: parts.path {parts.get('path')!r} != register "
                    f"{row.get('parts_path')!r}"
                )
            if row.get("sha256") and str(parts.get("sha256", "")) != str(row["sha256"]):
                problems.append(f"{where}: parts.sha256 != register row sha256")
            parts_file = _resolve(repo_root, str(row.get("parts_path", "")))
            if parts_file.is_file() and sha256_file(parts_file) != str(parts.get("sha256", "")):
                problems.append(f"{where}: parts.sha256 does not match {parts_file}")
    still = record.get("source_still")
    if isinstance(still, dict) and row is not None:
        if str(still.get("path", "")) != str(row.get("source_still", "")):
            problems.append(f"{where}: source_still.path != register {row.get('source_still')!r}")
        if str(still.get("sha256", "")) != str(row.get("source_still_sha256", "")):
            problems.append(f"{where}: source_still.sha256 != register source_still_sha256")
        still_file = _resolve(repo_root, str(still.get("path", "")))
        if still_file.is_file() and sha256_file(still_file) != str(still.get("sha256", "")):
            problems.append(f"{where}: source_still.sha256 does not match {still_file}")
    rest = record.get("rest_diff")
    if not isinstance(rest, dict):
        problems.append(f"{where}: rest_diff missing (T144: refused without a frame-0 rest diff)")
    elif not rest_ok(rest):
        problems.append(
            f"{where}: rest_diff mean_abs {rest.get('mean_abs')} over threshold "
            f"{rest.get('threshold')} (T144: refused)"
        )
    else:
        parts_rest = (
            _parts_rest_diff(_resolve(repo_root, str(row.get("parts_path", "")))) if row else None
        )
        if parts_rest is not None and float(rest.get("mean_abs", -1)) != float(
            parts_rest.get("mean_abs", -2)
        ):
            problems.append(
                f"{where}: rest_diff mean_abs {rest.get('mean_abs')} != parts.json "
                f"{parts_rest.get('mean_abs')}"
            )
    keys_file = _resolve(repo_root, str(record.get("keys_file", "")))
    if not keys_file.is_file():
        problems.append(f"{where}: keys_file {record.get('keys_file')!r} not found")
    elif sha256_file(keys_file) != str(record.get("keys_sha256", "")):
        problems.append(f"{where}: keys_sha256 does not match {keys_file}")
    outputs = record.get("outputs")
    if isinstance(outputs, dict):
        base = record_path.parent
        for field, sha_field in (("strip", "strip_sha256"), ("ogv", "ogv_sha256")):
            rel = outputs.get(field)
            if not rel:
                continue
            out = base / str(rel)
            if not out.is_file():
                problems.append(f"{where}: outputs.{field} {rel!r} not found next to the record")
            elif sha256_file(out) != str(outputs.get(sha_field, "")):
                problems.append(f"{where}: outputs.{sha_field} does not match {out}")
        frames_dir = base / str(outputs.get("frames_dir", ""))
        if not frames_dir.is_dir():
            problems.append(f"{where}: outputs.frames_dir missing next to the record")
    _ = rigs_root
    return problems


def find_records(rigs_root: Path = RIGS_ROOT) -> list[Path]:
    if not rigs_root.is_dir():
        return []
    return sorted(rigs_root.rglob(f"*{RECORD_SUFFIX}"))


def check_rigs(
    rigs_root: Path = RIGS_ROOT,
    rows: list[dict[str, Any]] | None = None,
    register_path: Path = PARTS_REGISTER_PATH,
    repo_root: Path = REPO_ROOT,
) -> tuple[list[str], int]:
    """(problems, record count): register + every rig clip record under rigs_root."""
    if rows is None:
        rows = load_parts_register(register_path)
    problems = validate_parts_register(rows, repo_root)
    records = find_records(rigs_root)
    for record_path in records:
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            problems.append(f"{record_path}: invalid JSON: {exc}")
            continue
        problems.extend(record_problems(record, record_path, rigs_root, rows, repo_root))
    return problems, len(records)


def build_record(
    out_dir: Path,
    keys_path: Path,
    parts_row: dict[str, Any],
    tool_name: str,
    tool_version: str,
    sheet_id: str,
    beat: str,
    repo_root: Path = REPO_ROOT,
    *,
    fps: int = 24,
    metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a validated rp-rig-clip-record@1 for a rendered rig clip directory.

    Hashes everything on disk: parts.json, source still, keys file, strip.png and
    the .ogv (when present). `out_dir` is the rig clip's directory (temp/renders/rigs/<stem>);
    paths in the record are repo-relative (or temp-relative) so the record travels with the tree.
    """
    stem = out_dir.name
    parts_file = _resolve(repo_root, str(parts_row["parts_path"]))
    still_file = _resolve(repo_root, str(parts_row["source_still"]))
    keys_file = _resolve(repo_root, keys_path) if not keys_path.is_absolute() else keys_path

    def rel(p: Path) -> str:
        try:
            return p.relative_to(repo_root).as_posix()
        except ValueError:
            return p.as_posix()

    parts_data = json.loads(parts_file.read_text(encoding="utf-8"))
    rest = parts_data.get("rest_diff") if isinstance(parts_data, dict) else None
    if not isinstance(rest, dict):
        raise ValueError(f"{parts_file}: no rest_diff block (T144: refused without one)")
    if not rest_ok(rest):
        raise ValueError(
            f"{parts_file}: rest_diff mean_abs {rest.get('mean_abs')} over threshold "
            f"{rest.get('threshold')} (T144: refused)"
        )
    keys = json.loads(keys_file.read_text(encoding="utf-8"))
    frames = int(keys.get("frames", 0))
    width = int(keys.get("width", 0))
    height = int(keys.get("height", 0))
    outputs: dict[str, Any] = {
        "frames_dir": "frames",
        "strip": "strip.png",
        "strip_sha256": sha256_file(out_dir / "strip.png"),
    }
    ogv = out_dir / f"{stem}.ogv"
    if ogv.is_file():
        outputs["ogv"] = ogv.name
        outputs["ogv_sha256"] = sha256_file(ogv)
    record: dict[str, Any] = {
        "format": "rp-rig-clip-record@1",
        "sheet_id": sheet_id,
        "beat": beat,
        "stem": stem,
        "route": RIG_ROUTE,
        "parts": {
            "id": str(parts_row["id"]),
            "path": str(parts_row["parts_path"]),
            "sha256": sha256_file(parts_file),
        },
        "source_still": {
            "path": str(parts_row["source_still"]),
            "sha256": sha256_file(still_file),
        },
        "keys_file": rel(keys_file),
        "keys_sha256": sha256_file(keys_file),
        "rest_diff": {
            "mean_abs": float(rest["mean_abs"]),
            "max_abs": int(rest["max_abs"]),
            "threshold": float(rest["threshold"]),
            **({"png": str(rest["png"])} if rest.get("png") else {}),
        },
        "tool": {"name": tool_name, "version": tool_version},
        "width": width,
        "height": height,
        "frames": frames,
        "fps": fps,
        "outputs": outputs,
        "metrics": metrics if metrics is not None else {"status": "skipped"},
    }
    errors = validate_record(record)
    if errors:
        raise ValueError(f"built record invalid: {'; '.join(errors)}")
    return record


def clip_report(rigs_root: Path, log: Path | None = None) -> list[str]:
    """One line per rig clip: rest diff vs threshold + owner verdict (T144).

    Rendered directories without a record are listed as unregistered (report-only:
    the gate refuses to register them, it does not fail the run).
    """
    lines: list[str] = []
    latest: dict[str, dict[str, Any]] = {}
    if log is not None:
        repo_root = Path(__file__).resolve().parents[4]
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))
        from pipeline.src.assets.registry import _verdict_log

        latest = _verdict_log.latest_per_ogv(_verdict_log.load_rig_verdicts(log))
    registered: set[str] = set()
    for record_path in find_records(rigs_root):
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        rel_dir = record_path.parent.relative_to(rigs_root).as_posix()
        stem = record_path.name[: -len(RECORD_SUFFIX)]
        registered.add(rel_dir)
        rest = record.get("rest_diff")
        rest_txt = (
            f"rest_diff mean_abs {rest.get('mean_abs')} / threshold {rest.get('threshold')}"
            if isinstance(rest, dict)
            else "rest_diff MISSING"
        )
        verdict = record.get("owner_verdict")
        if not isinstance(verdict, dict):
            rel_ogv = f"{rel_dir}/{stem}.ogv" if rel_dir != "." else f"{stem}.ogv"
            row = latest.get(rel_ogv)
            verdict = row if isinstance(row, dict) else {}
        v = str(verdict.get("verdict", "unjudged")) if verdict else "unjudged"
        lines.append(f"  {stem}: {rest_txt}, verdict {v}")
    if rigs_root.is_dir():
        for ogv in sorted(rigs_root.rglob("*.ogv")):
            rel_dir = ogv.parent.relative_to(rigs_root).as_posix()
            if rel_dir not in registered:
                lines.append(
                    f"  {rel_dir}/{ogv.name}: rendered but UNREGISTERED (no {RECORD_SUFFIX})"
                )
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--rigs-root", type=Path, default=RIGS_ROOT)
    parser.add_argument("--register", type=Path, default=PARTS_REGISTER_PATH)
    parser.add_argument("--check", action="store_true", help="gate; exit 1 on any problem")
    parser.add_argument(
        "--log", type=Path, default=None, help="verdicts.jsonl (default: dashboard data root)"
    )
    parser.add_argument("records", nargs="*", type=Path, help="validate these records only")
    args = parser.parse_args(argv)
    if args.records:
        problems = []
        for path in args.records:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except ValueError as exc:
                problems.append(f"{path}: invalid JSON: {exc}")
                continue
            problems.extend(f"{path}: {e}" for e in validate_record(record))
        if problems:
            for problem in problems:
                print(f"rig-record: {problem}", file=sys.stderr)
            return 1
        print(f"rig-record: ok ({len(args.records)} record(s) valid)")
        return 0
    problems, count = check_rigs(args.rigs_root, register_path=args.register)
    if problems:
        for problem in problems:
            print(f"rig-record: {problem}", file=sys.stderr)
        print(f"rig-record: {len(problems)} problem(s)", file=sys.stderr)
        return 1
    rows = load_parts_register(args.register)
    print(f"rig-record: ok ({count} rig clip(s), {len(rows)} part set(s) registered)")
    report = clip_report(args.rigs_root, log=args.log or default_log())
    if report:
        print("rig-record: rig clips by rest diff and verdict:")
        for line in report:
            print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
