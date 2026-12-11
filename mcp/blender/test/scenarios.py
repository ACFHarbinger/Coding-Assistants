"""Fixture scenarios for the blender bridge (recorded from Rust, replayed on Python)."""

from __future__ import annotations

import sys
from pathlib import Path

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "_bridge" / "src"
if str(_BRIDGE_SRC) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_SRC))

from mcp_bridge.link_scenarios import PORT_ARGS, TOOLS_LIST, call, link_scenarios
from mcp_bridge.testing import Scenario

TOOL = "blender"
TOOL_CALLS = [
    ("get_scene_summary", {}),
    ("list_objects", {}),
    ("create_primitive", {"kind": "cube", "location": [1, 2, 3], "size": 2.5, "name": "Crate"}),
    ("delete_object", {"name": "Ghost"}),
    ("export_scene", {"path": "/tmp/out.glb", "selection_only": True}),
    ("render_still", {"path": "/tmp/frame.png"}),
]

GATE_ARGUMENTS = {"code": "result = 1 + 1"}

# Blender-specific: the add-on's own error texts reach the client as tool
# errors, nothing is checked against the schema before the call is forwarded,
# and the gated tool's replies (text, error, no result) are read like any other.
ADDON_ERRORS = [
    '{"ok":false,"error":"no active scene"}\n',
    '{"ok":false,"error":"no active scene"}\n',
    '{"ok":false,"error":"unknown primitive kind \'teapot\'"}\n',
    '{"ok":false,"error":"object \'Ghost\' not found"}\n',
    '{"ok":false,"error":"cannot write /nope/out.glb: [Errno 2] No such file or directory"}\n',
    '{"ok":false,"error":"render failed: no camera"}\n',
]
UNCHECKED_CALLS = [
    ("create_primitive", {}),
    ("create_primitive", {"kind": "teapot", "location": [1, 2], "size": "big", "name": 7}),
    ("create_primitive", {"kind": "cube", "location": [1, 2, 3, 4], "extra": True}),
    ("delete_object", {"name": None}),
    ("export_scene", {"path": 5, "selection_only": "yes"}),
    ("render_still", {}),
]

SCENARIOS = [
    *link_scenarios(TOOL_CALLS, "run_python", "--allow-run-python", GATE_ARGUMENTS),
    Scenario(
        "calls_error",
        [call(name, args) for name, args in TOOL_CALLS],
        args=PORT_ARGS,
        plugin=ADDON_ERRORS,
    ),
    Scenario(
        "calls_unchecked_arguments",
        [call(name, args) for name, args in UNCHECKED_CALLS],
        args=PORT_ARGS,
        plugin=['{"ok":true,"result":"forwarded"}\n'] * len(UNCHECKED_CALLS),
    ),
    Scenario(
        "run_python_allowed",
        [
            call("run_python", GATE_ARGUMENTS),
            call("run_python", {"code": "print(1)\nresult = [1, 2]"}),
            call("run_python", {"code": "raise ValueError('x')"}),
            call("run_python", {}),
            call("run_python"),
        ],
        args=[*PORT_ARGS, "--allow-run-python"],
        plugin=[
            '{"ok":true,"result":"2"}\n',
            '{"ok":true,"result":{"stdout":"1\\n","result":"[1, 2]"}}\n',
            '{"ok":false,"error":"ValueError: x"}\n',
            '{"ok":false,"error":"missing code"}\n',
            '{"ok":true}\n',
        ],
    ),
    Scenario(
        "gate_flag_before_port",
        [TOOLS_LIST, call("run_python", GATE_ARGUMENTS)],
        args=["--allow-run-python", *PORT_ARGS, "--allow-run-python", "--allow-run-lom"],
        plugin=['{"ok":true,"result":"ran"}\n'],
    ),
]
