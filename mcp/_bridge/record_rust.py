#!/usr/bin/env python3
"""Record Rust MCP transcripts as fixtures for the Python bridges.

    python3 mcp/_bridge/record_rust.py [ableton aseprite clipstudio unity unreal]

Runs every scenario in ``mcp/<name>/test/scenarios.py`` against
``coding-assistants-mcp <name>`` and writes
``mcp/<name>/test/fixtures/rust/<scenario>.json``. The binary defaults to the
migration worktree's debug build; set ``CA_MCP_RUST_BIN`` to use another.
Fake plugins bind 127.0.0.1 port 0; no real app is contacted.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

MCP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MCP_DIR / "_bridge" / "src"))

from mcp_bridge.testing import run_scenario, write_fixture  # noqa: E402

SERVERS = ["ableton", "aseprite", "clipstudio", "unity", "unreal"]
DEFAULT_BIN = (
    "/home/pkhunter/Repositories/Repo/Coding-Assistants/.ca-worktrees/"
    "claude-ca-dashboard-migration/target/debug/coding-assistants-mcp"
)


def load_scenarios(server: str):  # noqa: ANN201
    path = MCP_DIR / server / "test" / "scenarios.py"
    spec = importlib.util.spec_from_file_location(f"{server}_scenarios", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.SCENARIOS


def main(argv: list[str]) -> int:
    binary = os.environ.get("CA_MCP_RUST_BIN", DEFAULT_BIN)
    if not Path(binary).is_file():
        print(f"Rust binary not found: {binary}", file=sys.stderr)
        return 2
    for server in argv or SERVERS:
        for scenario in load_scenarios(server):
            transcript = run_scenario([binary, server], scenario)
            path = write_fixture(MCP_DIR / server, scenario, transcript)
            print(path.relative_to(MCP_DIR))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
