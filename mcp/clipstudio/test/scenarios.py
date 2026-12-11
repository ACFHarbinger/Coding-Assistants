"""Fixture scenarios for the clipstudio bridge (recorded from Rust, replayed on Python).

Each scenario builds three asset roots under its scratch directory with fixed
file contents and mtimes, plus a symlink, a directory symlink and a hard
link, so path policy, hashing and token handling all show up in transcripts.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "_bridge" / "src"
if str(_BRIDGE_SRC) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_SRC))

from mcp_bridge.link_scenarios import TOOLS_LIST, call
from mcp_bridge.testing import Scenario

TOOL = "clipstudio"
MTIME_NS = 1_700_000_000_250_000_000
R = "$ROOT/roots"
CONFIG_ARGS = ["--config", "$ROOT/config.json"]
SESSION_TOOLS = [
    "csp_get_activity",
    "csp_list_windows",
    "csp_get_state",
    "csp_capture",
    "csp_compare_captures",
    "csp_sample_pixel",
    "csp_inspect_ui",
    "csp_launch",
    "csp_focus",
    "csp_window_action",
    "csp_wait_visual_change",
    "csp_cancel",
]


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    os.utime(path, ns=(MTIME_NS, MTIME_NS))


def _config(root: Path, name: str, **fields: object) -> None:
    (root / name).write_text(json.dumps(fields), encoding="utf-8")


def build_roots(root: Path) -> None:
    roots = root / "roots"
    for name in ("input", "working", "exports"):
        (roots / name).mkdir(parents=True)
    _write(roots / "input" / "page.png", b"png-bytes")
    _write(roots / "input" / "nested" / "deep.png", b"deep")
    _write(roots / "working" / "draft.clip", b"draft")
    _write(roots / "working" / "empty.png", b"")
    _write(roots / "exports" / "out.png", b"exported")
    _write(root / "outside" / "secret.png", b"secret")
    os.symlink(roots / "input" / "page.png", roots / "input" / "link.png")
    os.symlink(roots / "input" / "nested", roots / "input" / "linkdir")
    os.link(root / "outside" / "secret.png", roots / "working" / "hard.png")
    (roots / "notadir").write_text("x", encoding="utf-8")
    _config(
        root,
        "config.json",
        input=str(roots / "input"),
        working=str(roots / "working"),
        exports=str(roots / "exports"),
        commands=["document.save_as_dialog"],
        auto_actions=["tone.flatten"],
    )
    _config(root, "overlap.json", input=str(roots), working=str(roots / "working"), exports=str(roots / "exports"))
    _config(root, "relative.json", input="roots/input", working=str(roots / "working"), exports=str(roots / "exports"))
    _config(root, "parent.json", input=str(roots / "working" / ".." / "input"), working=str(roots / "working"), exports=str(roots / "exports"))
    _config(root, "missing.json", input=str(roots / "nope"), working=str(roots / "working"), exports=str(roots / "exports"))
    _config(root, "symlink.json", input=str(roots / "input" / "linkdir"), working=str(roots / "working"), exports=str(roots / "exports"))
    _config(root, "file.json", input=str(roots / "notadir"), working=str(roots / "working"), exports=str(roots / "exports"))
    _config(root, "unc.json", input="//server/share", working=str(roots / "working"), exports=str(roots / "exports"))
    # serde refuses these before any path check; fixed values keep the column
    # independent of the scratch directory's length.
    _config(root, "noexports.json", input="/in", working="/work")
    (root / "broken.json").write_text("{", encoding="utf-8")


def build_odd_roots(root: Path) -> None:
    """The standard roots plus non-UTF-8 file names and configs serde refuses."""
    build_roots(root)
    roots = root / "roots"
    for parent in (roots / "input", roots / "exports"):
        fd = os.open(os.fsencode(parent) + b"/bad\xff.png", os.O_WRONLY | os.O_CREAT, 0o644)
        os.write(fd, b"odd")
        os.close(fd)
        os.utime(os.fsencode(parent) + b"/bad\xff.png", ns=(MTIME_NS, MTIME_NS))
    fields = {
        "input": str(roots / "input"),
        "working": str(roots / "working"),
        "exports": str(roots / "exports"),
    }
    body = ",".join(f"{json.dumps(k)}:{json.dumps(v)}" for k, v in fields.items())
    (root / "dup_field.json").write_text(
        '{"input":"/a","input":"/b","working":"/c","exports":"/d"}', encoding="utf-8"
    )
    (root / "dup_unknown.json").write_text(
        '{"extra":1,"extra":2,' + body + "}", encoding="utf-8"
    )
    (root / "dup_commands.json").write_text(
        '{"commands":["a"],"commands":["b"],' + body + "}", encoding="utf-8"
    )
    (root / "big_number.json").write_text('{"extra":1e400,' + body + "}", encoding="utf-8")
    (root / "surrogate.json").write_text('{"extra":"\\ud800",' + body + "}", encoding="utf-8")
    (root / "deep_unknown.json").write_text(
        '{"extra":' + "[" * 200 + "]" * 200 + "," + body + "}", encoding="utf-8"
    )
    (root / "surrogate_known.json").write_text(
        '{"commands":["\\ud800"],' + body + "}", encoding="utf-8"
    )
    _config(root, "nul_root.json", **{**fields, "input": str(roots / "in\u0000put")})


# Config files serde_json refuses (or reads) in particular ways; each is one
# scenario, since the config is read at start-up.
_DEEP = "[" * 5000 + "]" * 5000
SERDE_CONFIGS = {
    "empty": "",
    "blank": "  \n ",
    "scalar_int": "5",
    "scalar_null": "null",
    "scalar_string": '"x\\ty \\"q\\" \\u00e9 \\n"',
    "scalar_bool": "true",
    "scalar_float": "-1.5e3",
    "array_empty": "[]",
    "array_short": '["/a"]',
    "array_three": '["/a","/b","/c"]',
    "array_long": '["/a","/b","/c",[],[],1]',
    "array_trailing_comma": '["/a","/b","/c",[],[],]',
    "array_bad_commands": '["/a","/b","/c",5]',
    "object_empty": "{}",
    "input_int": '{"input":5}',
    "input_null": '{"input":null}',
    "input_true": '{"input":true}',
    "input_float": '{"input":1.5e3}',
    "input_neg_zero": '{"input":-0}',
    "input_object": '{"input":{}}',
    "input_array": '{"input":[]}',
    "input_bad_number": '{"input":01}',
    "commands_string": '{"input":"/a","working":"/b","exports":"/c","commands":"x"}',
    "commands_int_item": '{"commands":[1]}',
    "commands_nested": '{"commands":[[]]}',
    "commands_string_item": '{"commands":"tab\\there \\"q\\" \\u00e9 \\u200b \\r"}',
    "commands_trailing_comma": '{"commands":["a",]}',
    "commands_eof": '{"commands":["a"',
    "commands_open": '{"commands":[',
    "dup_spaced": '{"input" :"/a" , "input" : "/b"}',
    "dup_multiline": '{\n  "input": "/a",\n  "w\u00e9": 1,\n  "input": "/b"\n}',
    "unknown_bad_ident": '{"extra":[1,2,{"a":tru}]}',
    "unknown_control": '{"extra":"\u0001"}',
    "known_control": '{"input":"\u0001"}',
    "unknown_bad_number": '{"extra":01}',
    "unknown_bad_decimal": '{"extra":1.}',
    "unknown_minus": '{"extra":-}',
    "unknown_bad_exponent": '{"extra":1e}',
    "unknown_list_no_comma": '{"extra":[1 2]}',
    "unknown_object_no_colon": '{"extra":{"a" 1}}',
    "unknown_object_int_key": '{"extra":{1:2}}',
    "unknown_bad_escape": '{"extra":"\\q"}',
    "unknown_short_hex": '{"extra":"\\u12"}',
    "unknown_trailing_comma": '{"extra":[1,]}',
    "unknown_eof": '{"extra":[1,{"a":',
    "unknown_deep": '{"extra":' + _DEEP + ',"input":"/a","working":"/b","exports":"/c"}',
    "trailing_characters": '{"input":"/a","working":"/b","exports":"/c"} x',
    "trailing_comma": '{"input":"/a",}',
    "object_eof": '{"input":"/a"',
    "non_ascii_column": '{"input":"\u00e9\u00e9","x":1,}',
}


def build_serde_config(name: str):  # noqa: ANN201
    def setup(root: Path) -> None:
        (root / "serde.json").write_text(SERDE_CONFIGS[name], encoding="utf-8")

    return setup


# parameters_json texts serde refuses, over several lines and after non-ASCII.
PREFLIGHT_JSON = [
    "",
    "   ",
    '{\n"a":1,\n}',
    '{"\u00e9":\n\n  x}',
    '"\u00e9\n\u00fc',
    "[1,\n2\n3]",
    '\n\n  {"a":1} x',
    '{"\u00fc":"\\uD800"}',
    '{"a":[1,2,{"b":nul}]}',
    "{\"a\":1}\n\n\n",
]


def _scenario(name: str, steps: list, args: list[str] | None = None, **kw: object) -> Scenario:
    return Scenario(name, steps, args=CONFIG_ARGS if args is None else args, setup=build_roots, **kw)


def validate(path: str, intent: str | None = "read") -> dict:
    args = {"path": path}
    if intent is not None:
        args["intent"] = intent
    return call("csp_validate_path", args)


def preflight(identifier: str, params: str, operation: str = "input") -> dict:
    return call(
        "csp_preflight",
        {"operation": operation, "identifier": identifier, "parameters_json": params},
    )


SCENARIOS = [
    _scenario("tools_list", [TOOLS_LIST]),
    _scenario(
        "status_tools",
        [
            call("csp_health", {}),
            call("csp_capabilities", {}),
            call("csp_list_commands", {}),
            call("csp_list_auto_actions"),
            *[call(name, {}) for name in SESSION_TOOLS],
        ],
    ),
    _scenario(
        "validate_path",
        [
            validate(f"{R}/input/page.png"),
            validate(f"  {R}/input/page.png  "),
            validate(f"{R}/input/missing.png"),
            validate(f"{R}/working/new.png", "write"),
            validate(f"{R}/working/draft.clip", "write"),
            validate(f"{R}/working/draft.clip", "overwrite"),
            validate(f"{R}/exports", "overwrite"),
            validate(f"{R}/input/new.png", "write"),
            validate(f"{R}/input/nested", "read"),
            validate("$ROOT/outside/secret.png"),
            validate("roots/input/page.png"),
            validate(f"{R}/input/../working/draft.clip"),
            validate("//server/share/x.png"),
            validate("\\\\server\\share"),
            validate(f"{R}/input/*.png"),
            validate(f"{R}/input/page.png?"),
            validate(f"{R}/input/page.png:stream"),
            validate("   "),
            validate(f"{R}/input/page.png", None),
            validate(f"{R}/input/page.png", "delete"),
            validate(f"{R}/input/link.png"),
            validate(f"{R}/input/linkdir/deep.png"),
            validate(f"{R}/working/hard.png"),
            validate(f"{R}/working/nope/x.png", "write"),
            validate("/"),
            validate(f"{R}/input/./page.png"),
            call("csp_validate_path", {"path": 7, "intent": "read"}),
        ],
    ),
    _scenario(
        "list_and_info",
        [
            call("csp_list_assets", {"root": "input"}),
            call("csp_list_assets", {"root": "working"}),
            call("csp_list_assets", {"root": "exports"}),
            call("csp_list_assets", {"root": "other"}),
            call("csp_list_assets", {}),
            call("csp_file_info", {"path": f"{R}/input/page.png"}),
            call("csp_file_info", {"path": f"{R}/working/empty.png"}),
            call("csp_file_info", {"path": f"{R}/input/missing.png"}),
            call("csp_file_info", {"path": f"{R}/input/link.png"}),
            call("csp_file_info", {"path": f"{R}/input/linkdir/deep.png"}),
            call("csp_file_info", {"path": f"{R}/input/nested"}),
            call("csp_file_info", {"path": f"{R}/working/hard.png"}),
            call("csp_file_info", {}),
            call("csp_open_document", {"path": f"{R}/input/page.png"}),
            call("csp_open_document", {"path": f"{R}/working/draft.clip"}),
            call("csp_open_document", {"path": f"{R}/input/missing.png"}),
            call("csp_open_document", {"path": f"{R}/input/nested"}),
        ],
    ),
    _scenario(
        "scan_and_wait",
        [
            call("csp_scan_exports", {}),
            call("csp_scan_exports", {"since_unix": 1_700_000_001}),
            call("csp_scan_exports", {"since_unix": -1}),
            call("csp_scan_exports", {"since_unix": "soon"}),
            call("csp_wait_for_file", {"path": f"{R}/exports/out.png", "timeout_ms": 0}),
            call("csp_wait_for_file", {"path": f"{R}/exports/out.png"}),
            call("csp_wait_for_file", {"path": f"{R}/exports/out.png", "timeout_ms": 999_999}),
            call("csp_wait_for_file", {"path": f"{R}/exports/later.png", "timeout_ms": 50}),
            call("csp_wait_for_file", {"path": f"{R}/working/empty.png", "timeout_ms": 60}),
            call("csp_wait_for_file", {"path": f"{R}/input/page.png"}),
            call("csp_wait_for_file", {"path": f"{R}/working/hard.png"}),
            call("csp_wait_for_file", {}),
        ],
    ),
    _scenario(
        "preflight_tokens",
        [
            preflight("csp_click", '{"x":0.5,"y":0.25,"button":"left"}'),
            call("csp_click", {"captureId": "cap-1", "confirmToken": "$TOKEN", "x": 0.5, "y": 0.25, "button": "left"}),
            call("csp_click", {"captureId": "cap-1", "confirmToken": "$TOKEN", "x": 0.5, "y": 0.25, "button": "left"}),
            preflight("csp_scroll", ' {"steps":1} '),
            call("csp_scroll", {"captureId": "c", "confirmToken": "$TOKEN", "steps": 2}),
            call("csp_scroll", {"captureId": "c", "confirmToken": "$TOKEN", "steps": 1}),
            preflight("csp_scroll", '{"steps":1}'),
            call("csp_scroll", {"confirmToken": "  $TOKEN ", "steps": 1.0}),
            preflight("csp_type_text", '{"text":"你好"}'),
            call("csp_drag", {"confirmToken": "$TOKEN", "text": "你好"}),
            preflight("csp_type_text", '{"text":"你好"}'),
            call("csp_type_text", {"confirmToken": "$TOKEN", "text": "你好", "captureId": 5}),
            call("csp_navigation_key", {"key": "Up"}),
            call("csp_navigation_key", {"confirmToken": "   ", "key": "Up"}),
            call("csp_native_file_dialog", {"confirmToken": "nope"}),
            preflight("csp_click", "{}", operation="output"),
            preflight("csp_capture", "{}"),
            preflight("csp_click", "{not json"),
            preflight("csp_click", "[1, 2]  "),
            call("csp_preflight", {"operation": "input", "identifier": "csp_click"}),
            call("csp_preflight", {}),
            call("csp_run_command"),
        ],
    ),
    Scenario(
        "no_config",
        [
            call("csp_health", {}),
            call("csp_capabilities", {}),
            call("csp_list_commands", {}),
            call("csp_validate_path", {"path": "/x", "intent": "read"}),
            call("csp_list_assets", {"root": "input"}),
            call("csp_file_info", {"path": "/x"}),
            call("csp_scan_exports", {}),
            call("csp_wait_for_file", {"path": "/x"}),
            call("csp_open_document", {"path": "/x"}),
            call("csp_capture", {}),
            call("remember", {}),
            call("recall", {"query": "x", "limit": 0}),
            call("no_such_tool", {}),
            call("", {}),
            call(None, {}),
        ],
    ),
    Scenario(
        "non_utf8_names",
        [
            call("csp_list_assets", {"root": "input"}),
            call("csp_list_assets", {"root": "exports"}),
            call("csp_scan_exports", {}),
            call("csp_health", {}),
        ],
        args=CONFIG_ARGS,
        setup=build_odd_roots,
    ),
    _scenario(
        "nul_paths",
        [
            validate(f"{R}/working/a\u0000b.png", "write"),
            validate(f"{R}/working/a\u0000b.png", "read"),
            validate(f"{R}/working/a\u0000b.png", "overwrite"),
            validate(f"{R}/working/a\u0000b/c.png", "write"),
            validate(f"{R}/input/page.png\u0000", "read"),
            call("csp_file_info", {"path": f"{R}/working/a\u0000b.png"}),
            call("csp_file_info", {"path": f"{R}/working/a\u0000b/c.png"}),
            call("csp_wait_for_file", {"path": f"{R}/working/a\u0000b.png", "timeout_ms": 0}),
            call("csp_open_document", {"path": f"{R}/input/page\u0000.png"}),
            call("csp_health", {}),
        ],
    ),
    _scenario(
        "preflight_numbers",
        [
            preflight("csp_scroll", '{"steps":18446744073709551616}'),
            call("csp_scroll", {"captureId": "c", "confirmToken": "$TOKEN", "steps": 18446744073709551616}),
            preflight("csp_scroll", '{"steps":-0}'),
            {"raw": '{"jsonrpc":"2.0","id":$ID,"method":"tools/call","params":{"name":"csp_scroll","arguments":{"confirmToken":"$TOKEN","steps":-0}}}'},
            preflight("csp_scroll", '{"steps":0}'),
            {"raw": '{"jsonrpc":"2.0","id":$ID,"method":"tools/call","params":{"name":"csp_scroll","arguments":{"confirmToken":"$TOKEN","steps":-0}}}'},
            preflight("csp_scroll", '{"steps":1e400}'),
            preflight("csp_scroll", '{"s":"\\ud800"}'),
            preflight("csp_scroll", "[" * 200 + "]" * 200),
            preflight("csp_scroll", '{"a":1,"a":2}'),
            call("csp_scroll", {"confirmToken": "$TOKEN", "a": 2}),
            call("csp_health", {}),
        ],
    ),
    _scenario(
        "preflight_serde_errors",
        [preflight("csp_scroll", text) for text in PREFLIGHT_JSON],
    ),
    _scenario(
        "preflight_float_rounding",
        [
            preflight("csp_scroll", '{"steps":56177372662379443e-3}'),
            {"raw": '{"jsonrpc":"2.0","id":$ID,"method":"tools/call","params":{"name":"csp_scroll","arguments":{"confirmToken":"$TOKEN","steps":56177372662379.44}}}'},
            preflight("csp_scroll", '{"steps":56177372662379443e-3}'),
            {"raw": '{"jsonrpc":"2.0","id":$ID,"method":"tools/call","params":{"name":"csp_scroll","arguments":{"confirmToken":"$TOKEN","steps":56177372662379.445}}}'},
        ],
    ),
    _scenario(
        "non_object_arguments",
        [
            call("csp_health", [1, 2]),
            call("csp_list_commands", "s"),
            call("csp_validate_path", "s"),
            call("csp_click", 5),
            call("csp_preflight", [1]),
            call("csp_scan_exports", True),
            call("remember", [1]),
            call("recall", "x"),
            call("csp_health", {}),
        ],
    ),
    *[
        Scenario(
            f"config_{name}",
            [call("csp_health", {}), call("csp_list_commands", {})],
            args=["--config", f"$ROOT/{name}.json"],
            setup=build_odd_roots,
        )
        for name in (
            "dup_field",
            "dup_unknown",
            "dup_commands",
            "big_number",
            "surrogate",
            "deep_unknown",
            "surrogate_known",
            "nul_root",
        )
    ],
    *[
        _scenario(f"config_{name}", [call("csp_health", {})], args=["--config", f"$ROOT/{name}.json"])
        for name in (
            "overlap",
            "relative",
            "parent",
            "missing",
            "symlink",
            "file",
            "unc",
            "noexports",
            "broken",
            "absent",
        )
    ],
    *[
        Scenario(
            f"config_serde_{name}",
            [call("csp_health", {})],
            args=["--config", "$ROOT/serde.json"],
            setup=build_serde_config(name),
        )
        for name in SERDE_CONFIGS
    ],
    _scenario(
        "config_from_env",
        [call("csp_health", {}), call("csp_list_commands", {})],
        args=[],
        env={"CSP_MCP_CONFIG": "$ROOT/config.json"},
    ),
    _scenario(
        "config_flag_without_value",
        [call("csp_health", {})],
        args=["--bogus", "--workspace", "rel/dir", "--config"],
        env={"CSP_MCP_CONFIG": "$ROOT/config.json"},
    ),
]
