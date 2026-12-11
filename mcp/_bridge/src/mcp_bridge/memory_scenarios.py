"""Fixture scenarios for ``remember`` / ``recall`` past their argument checks.

The transcripts were recorded from the Rust ``coding-assistants-mcp`` binary with
no embedding model (``HF_HUB_OFFLINE=1``, an empty ``CA_HOME``), so recall is the
keyword leg alone, as it is for the Python servers when the memory worker cannot
embed. Memory ids are random: ``comparable_ids`` renames them ``$MEMORY1``,
``$MEMORY2``, ... in order of first appearance, so a recall line must carry the id
its ``remember`` answered with.

Recording (the oracle runs inside ``unshare -rn``, so it has no network)::

    python -m mcp_bridge.memory_scenarios /path/to/coding-assistants-mcp.rust-oracle
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from .link_scenarios import call
from .testing import (
    Scenario,
    comparable,
    load_fixture,
    python_command,
    run_scenario,
    write_fixture,
)

SERVERS = ("ableton", "aseprite", "clipstudio", "unity", "unreal")
WORKSPACE_ARGS = ["--workspace", "$ROOT/ws"]
ENV = {"HF_HUB_OFFLINE": "1"}
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


def _scenario(name: str, steps: list[dict[str, Any]], args: list[str] | None = None) -> Scenario:
    return Scenario(name, steps, args=WORKSPACE_ARGS if args is None else args, env=dict(ENV))


def remember(body: Any, **extra: Any) -> dict[str, Any]:
    return call("remember", {"body": body, **extra})


def recall(query: Any, **extra: Any) -> dict[str, Any]:
    return call("recall", {"query": query, **extra})


ROUNDTRIP = _scenario(
    "memory_roundtrip",
    [
        remember("Use Eevee for previews", tags=["render", "preview"]),
        recall("Eevee"),
        recall("preview"),
        recall("render"),
        recall("EEVEE"),
        recall("cycles"),
    ],
)
LIMIT = _scenario(
    "memory_limit",
    [
        remember("kick one"),
        remember("kick two"),
        remember("kick three"),
        recall("kick", limit=2),
        recall("kick", limit=1),
        recall("kick", limit=20),
        recall("kick"),
        recall("kick", limit=3),
        recall("kick", limit=2.0),
    ],
)
EMPTY_AND_ERRORS = _scenario(
    "memory_empty_and_errors",
    [
        recall("anything"),
        recall("   "),
        recall(""),
        remember("   "),
        remember(""),
        remember("tagless", tags=[]),
        recall("tagless"),
    ],
)
TEXT = _scenario(
    "memory_text",
    [
        remember("100% done"),
        remember("Café mix", tags=["ünï"]),
        recall("%"),
        recall("_"),
        recall("café"),
        recall("CAFÉ"),
        recall("cAf"),
        recall("ünï"),
        recall("  done  "),
        recall("100%"),
    ],
)
GLOBAL = _scenario(
    "memory_global",
    [remember("Global note", tags=["g"]), recall("Global"), recall("note", limit=1)],
    args=[],
)
RELATIVE_WORKSPACE = _scenario(
    "memory_relative_workspace",
    [remember("Relative workspace is dropped"), recall("dropped")],
    args=["--workspace", "rel"],
)



def _block_home(root: Path) -> None:
    """``CA_HOME`` names a file, so ``hub.db`` cannot be opened."""
    (root / "blocked").write_text("not a directory", encoding="utf-8")


UNOPENABLE = Scenario(
    "memory_unopenable_store",
    [remember("x"), recall("x")],
    args=WORKSPACE_ARGS,
    env={**ENV, "CA_HOME": "$ROOT/blocked"},
    setup=_block_home,
)

# Every server runs the round trip; ableton runs the rest (the code is shared).
SCENARIOS = {
    "ableton": [ROUNDTRIP, LIMIT, EMPTY_AND_ERRORS, TEXT, GLOBAL, RELATIVE_WORKSPACE, UNOPENABLE],
    "aseprite": [ROUNDTRIP],
    "clipstudio": [ROUNDTRIP],
    "unity": [ROUNDTRIP],
    "unreal": [ROUNDTRIP],
}


def comparable_ids(transcript: dict[str, Any]) -> dict[str, Any]:
    """The transcript with each memory id renamed ``$MEMORYn`` by first appearance."""
    text = json.dumps(transcript)
    names: dict[str, str] = {}
    for found in UUID.findall(text):
        names.setdefault(found, f"$MEMORY{len(names) + 1}")
    return json.loads(UUID.sub(lambda match: names[match.group(0)], text))


def replay(server_dir: Path, scenario: Scenario) -> None:
    """Run ``scenario`` on ``server_dir``'s ``server.py`` and compare it with the Rust fixture."""
    expected = comparable_ids(comparable(load_fixture(server_dir, scenario)))
    actual = run_scenario(python_command(server_dir / "src" / "server.py"), scenario)
    assert comparable_ids(comparable(actual)) == expected


def record(oracle: str, mcp_dir: Path) -> None:
    """Run every scenario against the Rust binary and write the fixtures."""
    for server, scenarios in SCENARIOS.items():
        command = ["unshare", "-rn", "sh", "-c", 'ip link set lo up; exec "$@"', "sh", oracle, server]
        for scenario in scenarios:
            transcript = run_scenario(command, scenario)
            path = write_fixture(mcp_dir / server, scenario, transcript)
            print(path)


if __name__ == "__main__":
    record(sys.argv[1], Path(__file__).resolve().parents[3])
