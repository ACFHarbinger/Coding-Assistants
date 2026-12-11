"""Standard fixture scenarios for a TCP-plugin bridge (ableton, unity, unreal).

Every scenario talks to a fake plugin on 127.0.0.1 port 0 or to a released
port, never to a default app port. Memory tools are driven only through
their argument checks: past those, Rust opens ``hub.db`` and loads the
embedding model, which would download it.
"""

from __future__ import annotations

import json
from typing import Any

from .testing import Scenario


def call(name: str | None, arguments: Any = ..., **params: Any) -> dict[str, Any]:
    """A ``tools/call`` step; ``arguments=...`` omits the key."""
    body: dict[str, Any] = dict(params)
    if name is not None:
        body["name"] = name
    if arguments is not ...:
        body["arguments"] = arguments
    return {"method": "tools/call", "params": body}


TOOLS_LIST = {"method": "tools/list"}
PORT_ARGS = ["--port", "$PORT"]

# Replies exercising parse_response and result_to_text.
PLUGIN_REPLIES: list[str | None] = [
    '{"ok":true,"result":{"z":1,"a":[1.5,0.1,1e21,1e-7,120.0,-0.0,0.00001,123456789012345678],"m":{},"e":[],"s":"Gr\\u00fc\\u00dfe \\"q\\" \\n tab\\t","n":null,"b":false}}\n',
    '{"ok":true,"result":[1e15,1e16,123456.789,0.000123,1.2345e-9,5e300,2.5e-320,1e22,4.0,0.5,-1.25e-6,9007199254740993,-9223372036854775808,18446744073709551615,18446744073709551616,1E2,1e0]}\n',
    '{"ok":true,"result":"plain text result"}\n',
    '{"ok":true}\n',
    '{"ok":true,"result":[]}\n',
    '{"ok":true,"result":99999999999999999999999}\n',
    '{"ok":false,"error":"track_index 9 out of range"}\n',
    '{"ok":false}\n',
    '{"ok":false,"error":{"code":3}}\n',
    '{"result":1}\n',
    '{"ok":"yes"}\n',
    "[1,2]\n",
    "not json\n",
    "   \n",
    None,
    '  {"ok":true,"result":"padded"}  \r\n',
    '{"ok":true,"result":"first"}\n{"ok":true,"result":"second"}\n',
]


def link_scenarios(
    tool_calls: list[tuple[str, Any]],
    gate_name: str,
    gate_flag: str,
    gate_arguments: dict[str, Any],
) -> list[Scenario]:
    """``tool_calls`` is one ``(name, arguments)`` per advertised tool."""
    first_tool, first_args = tool_calls[0]
    ok_replies = [
        json.dumps({"ok": True, "result": {"op": name, "echo": args}}) + "\n"
        for name, args in tool_calls
    ]
    return [
        Scenario("tools_list", [TOOLS_LIST], args=PORT_ARGS),
        Scenario(
            "tools_list_gated",
            [TOOLS_LIST, call(gate_name, gate_arguments)],
            args=[*PORT_ARGS, gate_flag],
            plugin=['{"ok":true,"result":"ran"}\n'],
        ),
        Scenario(
            "calls_ok",
            [call(name, args) for name, args in tool_calls],
            args=PORT_ARGS,
            plugin=ok_replies,
        ),
        Scenario(
            "plugin_replies",
            [call(first_tool, first_args) for _ in PLUGIN_REPLIES],
            args=PORT_ARGS,
            plugin=PLUGIN_REPLIES,
        ),
        Scenario(
            "arguments_shapes",
            [
                call(first_tool),
                call(first_tool, None),
                call(first_tool, {}),
                call(first_tool, {"nested": {"b": [1, {"y": 2, "x": 1}], "a": "é"}, "f": 2.5}),
            ],
            args=PORT_ARGS,
            plugin=['{"ok":true,"result":null}\n'] * 4,
        ),
        Scenario(
            "connection_refused",
            [call(name, args) for name, args in tool_calls[:2]],
            args=PORT_ARGS,
        ),
        Scenario(
            "protocol_errors",
            [
                call("no_such_tool", {}),
                call(gate_name, gate_arguments),
                call("", {}),
                call(None, {}),
            ],
            args=PORT_ARGS,
        ),
        Scenario(
            "memory_validation",
            [
                call("remember", {}),
                call("remember"),
                call("remember", {"body": 5}),
                call("remember", {"body": "x", "tags": "drums"}),
                call("remember", {"body": "x", "tags": ["ok", 3]}),
                call("remember", {"body": "x", "tags": None}),
                call("recall", {}),
                call("recall", {"query": 1}),
                call("recall", {"query": "x", "limit": 0}),
                call("recall", {"query": "x", "limit": 21}),
            ],
            args=PORT_ARGS,
        ),
        Scenario(
            "argv_warnings",
            [TOOLS_LIST],
            args=["--port", "notaport", "--bogus", "--workspace", "relative/dir"],
        ),
        Scenario(
            "argv_plus_port_and_env_workspace",
            [TOOLS_LIST, call(first_tool, first_args)],
            args=["--port", "+$PORT", "extra"],
            env={"CA_MCP_WORKSPACE": "not/absolute"},
            plugin=['{"ok":true,"result":"plus"}\n'],
        ),
        Scenario(
            "argv_missing_port_value",
            [TOOLS_LIST],
            args=["--workspace", "", "--port"],
        ),
    ]
