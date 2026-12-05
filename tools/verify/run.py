#!/usr/bin/env python3
"""Local verification suite. Exit 0 only when every check passes.

When tools/verify/units.sh is present (the pure unit tests), it runs too.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import ipc
import links
import schema

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    checks: list[tuple[str, bool, str]] = []
    for name, errors in (
        ("ipc commands", ipc.check(ROOT)),
        ("tauri schema", schema.check(ROOT)),
        ("doc links", links.check(ROOT)),
    ):
        if errors:
            checks.append((name, False, f"{len(errors)} problem(s); first: {errors[0]}"))
            for error in errors:
                print(f"{name}: {error}", file=sys.stderr)
        else:
            checks.append((name, True, "ok"))

    # Frontend unit tests. CI's lint-test-frontend job builds but does not
    # run them. A missing npm or a failing suite is a failure, not a skip.
    npm = subprocess.run(["npm", "test"], cwd=ROOT, text=True, capture_output=True)
    npm_tail = (npm.stdout or npm.stderr).strip().splitlines()
    npm_summary = npm_tail[-1] if npm_tail else f"exit {npm.returncode}"
    checks.append(("npm test", npm.returncode == 0, npm_summary))
    if npm.returncode != 0:
        print(npm.stdout, file=sys.stderr)
        print(npm.stderr, file=sys.stderr)

    units = ROOT / "tools/verify/units.sh"
    if units.is_file():
        run = subprocess.run(["bash", str(units)], cwd=ROOT, text=True, capture_output=True)
        tail = (run.stdout or run.stderr).strip().splitlines()
        summary = tail[-1] if tail else f"exit {run.returncode}"
        checks.append(("unit script", run.returncode == 0, summary))
        if run.returncode != 0:
            print(run.stdout, file=sys.stderr)
            print(run.stderr, file=sys.stderr)

    width = max(len(name) for name, _, _ in checks)
    failed = 0
    for name, ok, summary in checks:
        mark = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"{mark}  {name.ljust(width)}  {summary}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
