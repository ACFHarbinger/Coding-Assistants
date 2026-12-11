"""Fixture scenarios for the krita bridge (recorded from Rust, replayed on Python)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "_bridge" / "src"
if str(_BRIDGE_SRC) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_SRC))

from mcp_bridge.link_scenarios import PORT_ARGS, TOOLS_LIST, call, link_scenarios
from mcp_bridge.testing import Scenario

TOOL = "krita"
TOOL_CALLS = [
    ("get_document_summary", {}),
    ("list_layers", {}),
    (
        "create_document",
        {"width": 512, "height": 256, "name": "Sprite", "color_model": "RGBA", "resolution": 72.5},
    ),
    ("create_paint_layer", {"name": "Ink"}),
    ("set_layer_visible", {"name": "Ink", "visible": False}),
    ("set_layer_opacity", {"name": "Ink", "opacity": 42.5}),
    ("export_document", {"path": "/tmp/out.png"}),
]
GATE = ("run_python", {"code": "result = Krita.instance().version()"})

# What the plugin answers when Krita has nothing to act on, one per tool.
_PLUGIN_ERRORS = [
    '{"ok":false,"error":"no active document"}\n',
    '{"ok":false,"error":"no active document"}\n',
    '{"ok":false,"error":"width must be a positive integer"}\n',
    '{"ok":false,"error":"no active document"}\n',
    '{"ok":false,"error":"no layer named \\"Ink\\""}\n',
    '{"ok":false,"error":"no layer named \\"Ink\\""}\n',
    '{"ok":false,"error":"export failed: /tmp/out.png"}\n',
]

SCENARIOS = [
    *link_scenarios(
        TOOL_CALLS,
        gate_name=GATE[0],
        gate_flag="--allow-run-python",
        gate_arguments=GATE[1],
    ),
    # Rust test plugin_errors_become_tool_errors: each plugin error is the tool text.
    Scenario(
        "calls_plugin_error",
        [call(name, args) for name, args in TOOL_CALLS],
        args=PORT_ARGS,
        plugin=_PLUGIN_ERRORS,
    ),
    # Rust test export_forwards_the_path_and_returns_text.
    Scenario(
        "export_forwards_path",
        [
            call("export_document", {"path": "/tmp/out.png"}),
            call("export_document", {"path": "relative/out.kra"}),
            call("export_document", {}),
        ],
        args=PORT_ARGS,
        plugin=[
            '{"ok":true,"result":{"exported":"/tmp/out.png"}}\n',
            '{"ok":true,"result":{"exported":"relative/out.kra"}}\n',
            '{"ok":false,"error":"path is required"}\n',
        ],
    ),
    # The bridge checks nothing itself: wrong types, missing and unknown
    # arguments, and enum values reach the plugin as the client sent them.
    Scenario(
        "arguments_unchecked",
        [
            call("create_document", {"width": "wide", "height": 0, "color_model": "LAB"}),
            call("create_document", {"width": 1.5, "height": -3, "resolution": "dpi"}),
            call("create_paint_layer", {"name": 7, "extra": [1, {"b": 2, "a": 1}]}),
            call("set_layer_visible", {"name": "Ink"}),
            call("set_layer_opacity", {"name": "Ink", "opacity": 250}),
            call("set_layer_opacity", {"name": "Ink", "opacity": -0.0}),
            call("list_layers", {"unused": True}),
        ],
        args=PORT_ARGS,
        plugin=['{"ok":true,"result":null}\n'] * 7,
    ),
    # run_python with the flag: listed last and forwarded; replies in every shape.
    Scenario(
        "run_python_allowed",
        [
            TOOLS_LIST,
            call(GATE[0], GATE[1]),
            call(GATE[0], {}),
            call(GATE[0], {"code": "print(1)\nresult = {'a': 1}"}),
            call(GATE[0]),
        ],
        args=[*PORT_ARGS, "--allow-run-python"],
        plugin=[
            '{"ok":true,"result":"5.7.2"}\n',
            '{"ok":false,"error":"code is required"}\n',
            '{"ok":true,"result":{"stdout":"1\\n","result":"{\'a\': 1}"}}\n',
            '{"ok":false,"error":"NameError: name \\"x\\" is not defined"}\n',
        ],
    ),
    # Without the flag the tool is refused before any connection is made
    # (the fake plugin has no replies queued and nothing may be received).
    Scenario(
        "run_python_refused",
        [call(GATE[0], GATE[1]), call(GATE[0], {}), call(GATE[0]), call("get_document_summary", {})],
        args=PORT_ARGS,
        plugin=['{"ok":true,"result":"reached"}\n'],
    ),
    Scenario(
        "argv_flags",
        [TOOLS_LIST, call(GATE[0], GATE[1])],
        args=["--allow-run-python", "--allow-run-python", "--port", "$PORT", "--allow-run-lom", "--workspace", "/abs/ws"],
        plugin=['{"ok":true,"result":"ran"}\n'],
    ),
    Scenario(
        "argv_port_forms",
        [TOOLS_LIST, call("list_layers", {})],
        args=["--port", "70000", "--port", "-1", "--port", "0x10", "--port", "$PORT"],
        plugin=['{"ok":true,"result":[]}\n'],
    ),
]
