"""``remember`` and ``recall`` through the hub store, against transcripts recorded from Rust."""

from __future__ import annotations

from pathlib import Path

import pytest

from mcp_bridge import memory_scenarios

SERVER_DIR = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "scenario", memory_scenarios.SCENARIOS["clipstudio"], ids=lambda scenario: scenario.name
)
def test_memory_transcript_matches_rust(scenario: memory_scenarios.Scenario) -> None:
    memory_scenarios.replay(SERVER_DIR, scenario)
