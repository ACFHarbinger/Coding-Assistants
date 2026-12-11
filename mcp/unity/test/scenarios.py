"""Fixture scenarios for the unity bridge (recorded from Rust, replayed on Python)."""

from __future__ import annotations

import sys
from pathlib import Path

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "_bridge" / "src"
if str(_BRIDGE_SRC) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_SRC))

from mcp_bridge.link_scenarios import link_scenarios

TOOL = "unity"
SCENARIOS = link_scenarios(
    [
        ("get_editor_summary", {}),
        ("list_gameobjects", {"limit": 5}),
        ("create_gameobject", {"name": "Crate", "primitive": "Cube", "parent": "Level", "position": [0, 1.5, -2]}),
        ("delete_gameobject", {"path": "Level/Ghost"}),
        ("set_transform", {"path": "Player", "position": [1, 2, 3], "rotation": [0, 90, 0], "scale": [1, 1, 1]}),
        ("add_component", {"path": "Player", "component": "Rigidbody"}),
        ("list_assets", {"folder": "Assets/Prefabs", "filter": "t:Prefab"}),
        ("save_scene", {}),
    ],
    gate_name="execute_menu_item",
    gate_flag="--allow-menu-exec",
    gate_arguments={"menu_path": "Assets/Refresh"},
)
