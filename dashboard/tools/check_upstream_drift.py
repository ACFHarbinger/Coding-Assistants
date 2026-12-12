#!/usr/bin/env python3
"""Check dashboard/ against Rogue Play's dashboard at the commit pinned in UPSTREAM.md.

UPSTREAM.md lists every file under dashboard/ with one class:

- ``verbatim``: byte-identical to ``git -C $RP_REPO show <pin>:dashboard/<path>``;
- ``adapted``: an RP file changed here (only here), so it must exist at the pin and differ from it;
- ``merged``: an RP file both trees changed and that was merged by hand, so it must exist at the
  pin and differ from it, like ``adapted``; the note says what each side contributed;
- ``ca-only``: new here, so it must not exist at the pin.

Without the RP repo or the pinned commit, the comparisons are skipped (exit 0) and only
the local checks run: every listed file exists, and every file at the top of dashboard/
or under src/, test/, cmake/ and tools/ is listed. Other top-level directories (build
trees, editor and clangd caches) are not looked at.

Usage: check_upstream_drift.py [--root DASHBOARD_DIR] [--rp-repo RP_REPO]
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_RP_REPO = "/home/pkhunter/Repositories/Repo/Project-Rogue-Play"
CLASSES = ("verbatim", "adapted", "merged", "ca-only")
CHECKED_DIRS = ("src", "test", "cmake", "tools")
SKIP_DIRS = {"__pycache__"}
PIN_RE = re.compile(r"^Pinned RP commit: `([0-9a-f]{40})`", re.MULTILINE)
ROW_RE = re.compile(r"^\|\s*`([^`]+)`\s*\|\s*(verbatim|adapted|merged|ca-only)\s*\|(.*)\|\s*$")


def parse_upstream(text: str) -> tuple[str | None, dict[str, tuple[str, str]], list[str]]:
    """Return (pin, {path: (class, note)}, errors) from UPSTREAM.md."""
    match = PIN_RE.search(text)
    rows: dict[str, tuple[str, str]] = {}
    errors: list[str] = []
    for line in text.splitlines():
        row = ROW_RE.match(line)
        if not row:
            continue
        path, cls, note = row.group(1), row.group(2), row.group(3).strip()
        if path in rows:
            errors.append(f"{path}: listed twice")
        if cls in ("adapted", "merged") and not note:
            errors.append(f"{path}: {cls} without a note saying what and why")
        rows[path] = (cls, note)
    return (match.group(1) if match else None), rows, errors


def local_files(root: Path) -> set[str]:
    """Files that must be listed: top-level files and everything under CHECKED_DIRS."""
    out = {entry.name for entry in root.iterdir() if entry.is_file()}
    for top in CHECKED_DIRS:
        for dirpath, dirnames, filenames in os.walk(root / top):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                out.add((Path(dirpath) / name).relative_to(root).as_posix())
    return out


def rp_blob(rp_repo: Path, pin: str, path: str) -> bytes | None:
    """The bytes of dashboard/<path> at the pin, or None when the pin has no such file."""
    result = subprocess.run(
        ["git", "-C", str(rp_repo), "show", f"{pin}:dashboard/{path}"],
        capture_output=True,
        check=False,
    )
    return result.stdout if result.returncode == 0 else None


def pin_available(rp_repo: Path, pin: str) -> bool:
    if not (rp_repo / ".git").exists() and not (rp_repo / "HEAD").exists():
        return False
    result = subprocess.run(
        ["git", "-C", str(rp_repo), "cat-file", "-e", f"{pin}^{{commit}}"],
        capture_output=True,
        check=False,
    )
    return result.returncode == 0


def check(root: Path, rp_repo: Path) -> int:
    upstream = root / "UPSTREAM.md"
    if not upstream.is_file():
        print(f"FAIL: {upstream} is missing")
        return 1
    pin, rows, errors = parse_upstream(upstream.read_text(encoding="utf-8"))
    if pin is None:
        errors.append("UPSTREAM.md has no 'Pinned RP commit: `<40 hex>`' line")

    present = local_files(root)
    for path in sorted(rows):
        if path not in present and not (root / path).is_file():
            errors.append(f"{path}: listed in UPSTREAM.md but missing")
    present |= {path for path in rows if (root / path).is_file()}
    for path in sorted(present - set(rows)):
        errors.append(f"{path}: not listed in UPSTREAM.md")

    counts = {cls: sum(1 for c, _ in rows.values() if c == cls) for cls in CLASSES}
    compared = 0
    skipped = ""
    if pin is not None and not pin_available(rp_repo, pin):
        skipped = f"skipped: Rogue Play repo {rp_repo} or commit {pin} not available"
    elif pin is not None:
        for path, (cls, _) in sorted(rows.items()):
            if path not in present:
                continue
            upstream_bytes = rp_blob(rp_repo, pin, path)
            compared += 1
            if cls == "verbatim":
                if upstream_bytes is None:
                    errors.append(f"{path}: verbatim but absent from RP at the pin")
                elif (root / path).read_bytes() != upstream_bytes:
                    errors.append(f"{path}: verbatim but differs from RP at the pin (drift)")
            elif cls in ("adapted", "merged"):
                if upstream_bytes is None:
                    errors.append(f"{path}: {cls} but absent from RP at the pin (ca-only?)")
                elif (root / path).read_bytes() == upstream_bytes:
                    errors.append(f"{path}: {cls} but identical to RP at the pin (verbatim?)")
            elif upstream_bytes is not None:
                errors.append(f"{path}: ca-only but RP has it at the pin (adapted or verbatim?)")

    for error in errors:
        print(f"FAIL: {error}")
    summary = (
        f"{len(rows)} files listed ({counts['verbatim']} verbatim, {counts['adapted']} adapted, "
        f"{counts['merged']} merged, {counts['ca-only']} ca-only); "
        f"{compared} compared with RP at {pin or '?'}"
    )
    print(summary)
    if skipped:
        print(skipped)
    if errors:
        print(f"upstream drift check: {len(errors)} problem(s)")
        return 1
    print("upstream drift check: ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent,
                        help="the dashboard/ directory (default: this script's parent's parent)")
    parser.add_argument("--rp-repo", type=Path,
                        default=Path(os.environ.get("RP_REPO") or DEFAULT_RP_REPO),
                        help="Rogue Play checkout (default: $RP_REPO, else %(default)s)")
    args = parser.parse_args(argv)
    return check(args.root.resolve(), args.rp_repo)


if __name__ == "__main__":
    sys.exit(main())
