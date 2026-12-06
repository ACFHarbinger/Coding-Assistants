"""Fail when the control package is missing a directory the dashboard relies on."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = (
    "pyproject.toml",
    "src/main.py",
    "src/artlab/server/__init__.py",
    "src/dashboard/api/__init__.py",
    "benchmark/bench_stats.py",
    "config/default.yaml",
    "test",
)


def missing() -> list[str]:
    return [item for item in REQUIRED if not (ROOT / item).exists()]


def main() -> int:
    gaps = missing()
    if gaps:
        print("control layout missing:", ", ".join(gaps), file=sys.stderr)
        return 1
    print("control layout ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
