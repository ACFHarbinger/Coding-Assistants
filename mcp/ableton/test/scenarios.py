"""Fixture scenarios for the ableton bridge (recorded from Rust, replayed on Python)."""

from __future__ import annotations

import sys
from pathlib import Path

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "_bridge" / "src"
if str(_BRIDGE_SRC) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_SRC))

from mcp_bridge.link_scenarios import link_scenarios

TOOL = "ableton"
SCENARIOS = link_scenarios(
    [
        ("get_song_summary", {}),
        ("list_tracks", {}),
        ("list_scenes", {}),
        ("fire_clip", {"track_index": 1, "scene_index": 2}),
        ("fire_scene", {"scene_index": 0}),
        ("set_tempo", {"bpm": 128.5}),
        ("create_midi_track", {"name": "Drums"}),
        ("set_track_name", {"track_index": 0, "name": "Bass"}),
    ],
    gate_name="run_lom",
    gate_flag="--allow-run-lom",
    gate_arguments={"code": "result = song.tempo"},
)
