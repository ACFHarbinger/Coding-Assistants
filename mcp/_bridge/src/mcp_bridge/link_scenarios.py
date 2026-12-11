"""Standard fixture scenarios for a TCP-plugin bridge (ableton, unity, unreal).

Every scenario talks to a fake plugin on 127.0.0.1 port 0 or to a released
port, never to a default app port. Memory tools are driven only through
their argument checks: past those, Rust opens ``hub.db`` and loads the
embedding model, which would download it.
"""

from __future__ import annotations

import json
from typing import Any

from .testing import INITIALIZE, Scenario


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


# Replies serde_json refuses or reads in a particular way.
STRICT_REPLIES: list[str | None] = [
    '{"ok":true,"result":"\\ud800"}\n',
    '{"ok":true,"result":"x\\udc00"}\n',
    '{"ok":true,"result":{"\\ud800":1}}\n',
    '{"ok":true,"result":"\\ud83d\\ude00"}\n',
    '{"ok":true,"result":-0}\n',
    '{"ok":true,"result":[-0,1,-0.0,-1]}\n',
    '{"ok":true,"result":1e400}\n',
    '{"ok":true,"result":-1e400}\n',
    '{"ok":true,"result":1' + "0" * 400 + "}\n",
    '{"ok":true,"result":1e-400}\n',
    '{"ok":true,"result":' + "[" * 126 + "]" * 126 + "}\n",
    '{"ok":true,"result":' + "[" * 127 + "]" * 127 + "}\n",
    '{"ok":true,"result":' + "[" * 2000 + "]" * 2000 + "}\n",
    '{"ok":true,"result":{"a":1,"a":2}}\n',
    '{"ok":false,"ok":true,"result":"last ok wins"}\n',
    '{"ok":true,"result":"after"}\n',
]


# serde_json reading, byte for byte: every prefix of one rich reply, then
# targeted refusals. Each line is one plugin reply.
RICH_REPLY = (
    r'{"ok":true,"result":{"a":[1,-2.5e+3,0.1E-2,true,false,null,-0,18446744073709551616],'
    '"s":"x\\"\\\\\\/\\b\\f\\n\\r\\t\\u00e9\\ud83d\\ude00é","o":{"k":{}},"n":-12}}'
)
PREFIX_REPLIES: list[str | None] = [RICH_REPLY[:n] + "\n" for n in range(1, len(RICH_REPLY) + 1)]
_MALFORMED_VALUES = [
    "[1,]", "[1 2]", "[1]]", "[,1]", "[", "[1,", '{"a":1,}', '{"a" 1}', '{"a":1 "b":2}',
    "{1:2}", '{"a":1,2}', '{"a":', '{"a"', "{", "{,}", "01", "-", "-a", "1.", "1.e5", "1e",
    "1e+", "1ea", ".5", "+1", "tru", "trux", "nul", "nulx", "f", '"\x01"', '"\\q"',
    '"\\u12"', '"\\u12G4"', '"\\uDC00"', '"\\uD800\\u0041"', '"\\uD800x"', '"\\uD800\\n"',
    '"\\uD800\\', '"\\uD800', '"\\', '"abc', '"é\\x"', '{"é":1,}', "1e309", "1e-400",
    "0e999999999999", "1e999999999999", "-1e999999999999", "1e-999999999999",
    "123456789012345678901234567890", "1.7976931348623157e308", "1.7976931348623159e308",
    "4.9e-324", "2.4703282292062328e-324", "56177372662379443e-3", "82030920993190390e24",
    "4408480350015892e-29", "93609460865670842e4", "18446744073709551615.5",
    "1844674407370955161.0", "18446744073709551616.25e-3", "0." + "1" * 40,
    "1" + "0" * 30 + ".5e-10", "-9223372036854775808", "-9223372036854775809",
    "-18446744073709551616", "1E400", "-0.0e5", "0.000001e-310", "1e-2147483648",
    "1e2147483647", "1e2147483648", "0e2147483648", "1e-2147483649", "-0e+0",
]
MALFORMED_REPLIES: list[str | None] = [
    *['{"ok":true,"result":' + value + "}\n" for value in _MALFORMED_VALUES],
    *[value + "\n" for value in _MALFORMED_VALUES[:30]],
    '{"ok":true} x\n',
    '{"ok":true}}\n',
    '{"ok":true},\n',
    "{} {}\n",
]
# Arguments with floats serde rounds its own way; the plugin sees them re-serialised.
FLOAT_ARGUMENTS = [
    '{"f":56177372662379443e-3,"g":82030920993190390e24,"h":4408480350015892e-29}',
    '{"big":184467440737095516161,"dec":1844674407370955161.5e1,"tiny":2.4703282292062328e-324}',
    '{"neg":-93609460865670842e4,"z":-0.0e5,"e":0e999999999999}',
]
RESERVED_ID = '"ca-bridge-initialize"'


def raw_call(name: str, arguments_json: str, reply: bool = True) -> dict[str, Any]:
    """A ``tools/call`` line written by hand (numbers JSON cannot round-trip)."""
    line = (
        '{"jsonrpc":"2.0","id":$ID,"method":"tools/call","params":{"name":"'
        + name
        + '","arguments":'
        + arguments_json
        + "}}"
    )
    return {"raw": line, "reply": reply}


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
            "plugin_replies_strict",
            [call(first_tool, first_args) for _ in STRICT_REPLIES],
            args=PORT_ARGS,
            plugin=STRICT_REPLIES,
        ),
        Scenario(
            "arguments_exotic",
            [
                call(first_tool, [1, 2]),
                call(first_tool, "s"),
                call(first_tool, 5),
                call(first_tool, True),
                call(first_tool, {"big": 18446744073709551616, "small": -9223372036854775809}),
                call(first_tool, {"edge": 18446744073709551615, "neg": -9223372036854775808}),
                raw_call(first_tool, '{"z":-0,"f":-0.0,"e":1E2}'),
                raw_call(first_tool, '{"a":1,"a":2}'),
                raw_call(first_tool, '{"v":1e400}', reply=False),
                raw_call(first_tool, '{"s":"\\ud800"}', reply=False),
                raw_call(first_tool, "[" * 200 + "]" * 200, reply=False),
                {"raw": "{not json", "reply": False},
                {"raw": "   ", "reply": False},
                {"raw": "[1,2]", "reply": False},
                {"raw": '{"jsonrpc":"2.0","method":"tools/call","params":{"name":"x"}}', "reply": False},
                {"raw": '{"jsonrpc":"2.0","id":$ID,"method":"tools/call","params":{"name":5}}'},
                {"raw": '{"jsonrpc":"2.0","id":$ID,"method":"tools/call"}'},
                {"method": "ping", "reply": False},
                {"method": "resources/list", "reply": False},
                {"method": "notifications/cancelled", "params": {"requestId": 1}},
                call(first_tool, first_args),
            ],
            args=PORT_ARGS,
            plugin=['{"ok":true,"result":null}\n'] * 9,
        ),
        Scenario(
            "plugin_replies_prefixes",
            [call(first_tool, first_args) for _ in PREFIX_REPLIES],
            args=PORT_ARGS,
            plugin=PREFIX_REPLIES,
        ),
        Scenario(
            "plugin_replies_malformed",
            [call(first_tool, first_args) for _ in MALFORMED_REPLIES],
            args=PORT_ARGS,
            plugin=MALFORMED_REPLIES,
        ),
        Scenario(
            "arguments_floats",
            [raw_call(first_tool, arguments) for arguments in FLOAT_ARGUMENTS],
            args=PORT_ARGS,
            plugin=['{"ok":true,"result":null}\n'] * len(FLOAT_ARGUMENTS),
        ),
        Scenario(
            "reserved_request_id",
            [
                {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/call","params":{"name":"nope"}}'},
                {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/list"}'},
                {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"initialize","params":{}}'},
                call("no_such_tool", {}),
            ],
            args=PORT_ARGS,
        ),
        Scenario(
            "reserved_request_id_first",
            [
                {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/call","params":{"name":"nope"}}'},
                {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/call","params":{"name":"nope2"}}'},
                INITIALIZE,
                {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/call","params":{"name":"nope3"}}'},
            ],
            args=PORT_ARGS,
            initialize_first=False,
        ),
        Scenario(
            "pipelined_then_eof",
            [
                TOOLS_LIST,
                call(first_tool, first_args),
                call("no_such_tool", {}),
                call("remember", {}),
                call(first_tool, [1]),
                {"method": "ping", "reply": False},
                call("recall", {"query": "x", "limit": 0}),
                call(first_tool, first_args),
            ],
            args=PORT_ARGS,
            plugin=['{"ok":true,"result":"one"}\n', None, '{"ok":true,"result":"three"}\n'],
            pipelined=True,
        ),
        Scenario(
            "initialize_newer_protocol",
            [TOOLS_LIST],
            args=PORT_ARGS,
            initialize={
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {"roots": {}},
                    "clientInfo": {"name": "newer-client", "version": "9"},
                },
            },
        ),
        Scenario(
            "no_initialize",
            [
                TOOLS_LIST,
                call(first_tool, first_args),
                INITIALIZE,
                call("remember", {}),
            ],
            args=PORT_ARGS,
            plugin=['{"ok":true,"result":"before init"}\n'],
            initialize_first=False,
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
            "argv_unicode_workspace",
            [TOOLS_LIST],
            args=["--workspace", "rel\u200b\u0301\u00a0\u3000\u2028\ue000\u0378x\u00e9\u4f60"],
        ),
        Scenario(
            "argv_missing_port_value",
            [TOOLS_LIST],
            args=["--workspace", "", "--port"],
        ),
    ]
