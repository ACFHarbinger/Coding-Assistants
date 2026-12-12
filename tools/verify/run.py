#!/usr/bin/env python3
"""Local verification suite. Exit 0 only when every check passes.

The IPC-name, Tauri-schema and npm checks went with the Tauri app in lane R2.
The test suites have their own recipes (`just test-all`).
"""

from __future__ import annotations

import sys
from pathlib import Path

import links

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    checks: list[tuple[str, bool, str]] = []
    for name, errors in (("doc links", links.check(ROOT)),):
        if errors:
            checks.append((name, False, f"{len(errors)} problem(s); first: {errors[0]}"))
            for error in errors:
                print(f"{name}: {error}", file=sys.stderr)
        else:
            checks.append((name, True, "ok"))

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
