"""The Python aseprite bridge against transcripts recorded from the Rust one."""

from __future__ import annotations

from pathlib import Path

import pytest

import scenarios
from constants import GATED_TOOL, MEMORY_TOOLS, TOOL_NAMES
from mcp_bridge.testing import Scenario, comparable, load_fixture, python_command, run_scenario
from server import build

SERVER_DIR = Path(__file__).resolve().parents[1]
SERVER_PY = SERVER_DIR / "src" / "server.py"


@pytest.mark.parametrize("scenario", scenarios.SCENARIOS, ids=lambda s: s.name)
def test_transcript_matches_rust(scenario: Scenario) -> None:
    expected = comparable(load_fixture(SERVER_DIR, scenario))
    actual = comparable(run_scenario(python_command(SERVER_PY), scenario))
    assert actual == expected


def test_tool_names_match_the_rust_list() -> None:
    listed = load_fixture(SERVER_DIR, scenarios.SCENARIOS[0])["steps"][1]["response"]
    names = [tool["name"] for tool in listed["result"]["tools"]]
    assert names == [*TOOL_NAMES, *MEMORY_TOOLS]
    gated = load_fixture(SERVER_DIR, scenarios.SCENARIOS[1])["steps"][1]["response"]
    assert gated["result"]["tools"][len(TOOL_NAMES)]["name"] == GATED_TOOL


def test_gated_tool_is_refused_before_the_link() -> None:
    provider = build(["--aseprite", "/nonexistent"]).provider.provider
    text, is_error = provider.call(GATED_TOOL, {"path": "/x", "code": "1"})
    assert is_error
    assert "--allow-apply-script" in text


def test_default_script_is_the_repo_dispatch_lua() -> None:
    from server import default_script_path

    assert default_script_path().endswith("plugins/aseprite/dispatch.lua")
