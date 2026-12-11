"""Fixture scenarios for the godot bridge (recorded from Rust, replayed on Python)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "_bridge" / "src"
if str(_BRIDGE_SRC) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_SRC))

from mcp_bridge.link_scenarios import PORT_ARGS, TOOLS_LIST, call, link_scenarios
from mcp_bridge.testing import Scenario

TOOL = "godot"
GATE_FLAG = "--allow-run-script"

TOOL_CALLS = [
    ("get_scene_summary", {}),
    ("list_nodes", {"max_depth": 3}),
    ("add_node", {"class_name": "Sprite2D", "name": "Hero", "parent": "Player"}),
    ("delete_node", {"path": "Player/Ghost"}),
    ("set_node_property", {"path": "Player", "property": "position", "value": [16, 32.5]}),
    ("save_scene", {}),
    ("open_scene", {"path": "res://levels/intro.tscn"}),
    ("list_project_scenes", {}),
]
GATE_ARGUMENTS = {"code": "var result = get_editor_interface().get_edited_scene_root().name"}

# What the plugin says when the editor cannot do the job.
ERROR_REPLIES = [
    '{"ok":false,"error":"no scene is being edited"}\n',
    '{"ok":false,"error":"max_depth must be >= 1"}\n',
    '{"ok":false,"error":"unknown class: Sprite3Dd"}\n',
    '{"ok":false,"error":"no node at path Player/Ghost"}\n',
    '{"ok":false,"error":"Node2D has no property \\"posiiton\\""}\n',
    '{"ok":false,"error":"scene has no file yet; save it from the editor first"}\n',
    '{"ok":false,"error":"res://levels/missing.tscn does not exist"}\n',
    '{"ok":false,"error":"project is still scanning"}\n',
]

# set_node_property takes any JSON as `value`; the bridge must forward it untouched.
VALUE_SHAPES = [
    [1, 2, 3],
    {"x": 1, "y": 2.5},
    None,
    True,
    "Hello é 你",
    -0.0,
    1e21,
    18446744073709551615,
    {"nested": {"b": [1, {"z": 0, "a": []}], "a": ""}},
]

SCENARIOS = [
    *link_scenarios(
        TOOL_CALLS,
        gate_name="run_gdscript",
        gate_flag=GATE_FLAG,
        gate_arguments=GATE_ARGUMENTS,
    ),
    Scenario(
        "calls_error",
        [call(name, args) for name, args in TOOL_CALLS],
        args=PORT_ARGS,
        plugin=ERROR_REPLIES,
    ),
    Scenario(
        "set_node_property_values",
        [
            call("set_node_property", {"path": "N", "property": "p", "value": value})
            for value in VALUE_SHAPES
        ],
        args=PORT_ARGS,
        plugin=['{"ok":true,"result":null}\n'] * len(VALUE_SHAPES),
    ),
    Scenario(
        "arguments_unchecked",
        [
            call("list_nodes", {"max_depth": 0}),
            call("list_nodes", {"max_depth": "deep"}),
            call("add_node", {}),
            call("add_node", {"class_name": 5, "parent": None}),
            call("delete_node", {"path": ""}),
            call("open_scene", {"path": "res://café/你.tscn", "extra": [1, {"k": "v"}]}),
            call("set_node_property", {"path": "N"}),
        ],
        args=PORT_ARGS,
        plugin=['{"ok":true,"result":null}\n'] * 7,
    ),
    Scenario(
        "results_text",
        [
            call("get_scene_summary", {}),
            call("list_nodes", {}),
            call("add_node", {"class_name": "Label"}),
            call("list_project_scenes", {}),
            call("save_scene", {}),
        ],
        args=PORT_ARGS,
        plugin=[
            json.dumps(
                {
                    "ok": True,
                    "result": {
                        "scene": "res://main.tscn",
                        "root": {"name": "Main", "type": "Node2D"},
                        "node_count": 12,
                    },
                }
            )
            + "\n",
            json.dumps(
                {
                    "ok": True,
                    "result": [
                        {"name": "Main", "type": "Node2D", "path": ""},
                        {"name": "Player", "type": "CharacterBody2D", "path": "Player"},
                    ],
                }
            )
            + "\n",
            '{"ok":true,"result":{"path":"Label"}}\n',
            '{"ok":true,"result":["res://main.tscn","res://levels/intro.tscn"]}\n',
            '{"ok":true,"result":"saved res://main.tscn"}\n',
        ],
    ),
    Scenario(
        "gated_results",
        [
            call("run_gdscript", {"code": "print(1)"}),
            call("run_gdscript", {"code": "print(1)"}),
            call("run_gdscript", {"code": "x"}),
            call("run_gdscript", {}),
            call("get_scene_summary", {}),
        ],
        args=[*PORT_ARGS, GATE_FLAG],
        plugin=[
            '{"ok":true,"result":"1\\nresult = 5"}\n',
            '{"ok":true,"result":{"stdout":"1\\n","result":"5"}}\n',
            '{"ok":false,"error":"Parse Error: Identifier \\"x\\" not declared in the current scope."}\n',
            '{"ok":false,"error":"missing code"}\n',
            '{"ok":true,"result":"still served"}\n',
        ],
    ),
    Scenario(
        "gated_refused_then_served",
        [
            call("run_gdscript", {"code": "print(1)"}),
            call("get_scene_summary", {}),
        ],
        args=[*PORT_ARGS, "--allow-run-lom"],
        plugin=['{"ok":true,"result":"served"}\n'],
    ),
    Scenario(
        "gated_connection_refused",
        [call("run_gdscript", {"code": "print(1)"})],
        args=[*PORT_ARGS, GATE_FLAG],
    ),
    Scenario(
        "argv_gate_flag_first",
        [TOOLS_LIST, call("get_scene_summary", {})],
        args=[GATE_FLAG, *PORT_ARGS, GATE_FLAG, "--workspace", "$ROOT/ws"],
        plugin=['{"ok":true,"result":"ok"}\n'],
    ),
    Scenario(
        "argv_port_range",
        [TOOLS_LIST],
        args=["--port", "70000", "--port", "-1", "--port", "65536", "--port", "", "--port", "0x10"],
    ),
    Scenario(
        "argv_port_missing_after_gate",
        [TOOLS_LIST],
        args=[GATE_FLAG, "--port"],
    ),
    Scenario(
        "argv_flag_lookalikes",
        [TOOLS_LIST],
        args=["--allow-run-script=1", "--ALLOW-RUN-SCRIPT", "--allow-run-gdscript", "-p", "9999"],
    ),
]
