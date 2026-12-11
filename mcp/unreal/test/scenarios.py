"""Fixture scenarios for the unreal bridge (recorded from Rust, replayed on Python)."""

from __future__ import annotations

import sys
from pathlib import Path

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "_bridge" / "src"
if str(_BRIDGE_SRC) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_SRC))

from mcp_bridge.link_scenarios import link_scenarios

TOOL = "unreal"
SCENARIOS = link_scenarios(
    [
        ("get_editor_summary", {}),
        ("list_actors", {"limit": 3}),
        ("spawn_actor", {"class_path": "PointLight", "location": [0, 0, 300], "label": "Key"}),
        ("destroy_actor", {"label": "Ghost"}),
        ("set_actor_transform", {"label": "Key", "location": [1, 2, 3], "rotation": [0, 45, 0], "scale": [2, 2, 2]}),
        ("list_assets", {"path": "/Game/Maps", "recursive": True}),
        ("save_level", {}),
    ],
    gate_name="run_python",
    gate_flag="--allow-run-python",
    gate_arguments={"code": "result = 1"},
)
