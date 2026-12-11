"""Fixture scenarios for the opentoonz bridge (recorded from Rust, replayed on Python).

Unlike the socket bridges this one has no plugin: ``scene_info`` reads ``.tnz``
files that ``_install`` writes into the scenario's scratch directory, and
``render`` runs a fake OpenToonz (``fixtures/fake_opentoonz.py``) copied to
``$ROOT/bin``. No scenario passes ``--opentoonz`` a real binary, and the ones
that rely on the default name put only ``$ROOT/bin`` on ``PATH``.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path
from typing import Any

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "_bridge" / "src"
if str(_BRIDGE_SRC) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_SRC))

from mcp_bridge.link_scenarios import RESERVED_ID, TOOLS_LIST, call, raw_call
from mcp_bridge.testing import INITIALIZE, Scenario

TOOL = "opentoonz"
FAKE = Path(__file__).resolve().parent / "fixtures" / "fake_opentoonz.py"
FAKE_ARGS = ["--opentoonz", "$ROOT/bin/opentoonz"]
RENDER_ARGS = [*FAKE_ARGS, "--allow-render"]
SCENES = "$ROOT/scenes"
SAMPLE = f"{SCENES}/sample.tnz"

# The Rust unit test's sample scene (``SAMPLE_TNZ`` in lib.rs).
SAMPLE_TNZ = """<?xml version="1.0"?>
<tnzscene>
  <scene frameCount="48">
    <camera width="1920" height="1080"/>
    <levels>
      <level name="bg" type="raster" scenePath="+drawings/bg.tlv"/>
      <level name="char" type="vector" scenePath="+drawings/char.pli"/>
    </levels>
  </scene>
</tnzscene>"""

FRAME_COUNTS = [
    "48", "+7", "-3", "007", "0", "-0", "9223372036854775807", "9223372036854775808",
    "-9223372036854775808", "-9223372036854775809", " 5", "5 ", "1_000", "0x10", "1e3",
    "4.0", "+", "-", "", "٣", "５", "\n5",
]

# name -> file bytes (str is written as UTF-8).
SCENE_FILES: dict[str, str | bytes] = {
    "sample.tnz": SAMPLE_TNZ,
    "empty.tnz": "",
    "bare.tnz": "<tnzscene/>",
    "frame_fallback.tnz": '<tnzscene><frameCount value="12"/></tnzscene>',
    "frame_both.tnz": '<tnzscene><scene frameCount="3"/><frameCount value="12"/></tnzscene>',
    "frame_bad_first.tnz": '<tnzscene><scene frameCount="abc"/><frameCount value="12"/></tnzscene>',
    "frame_empty_first.tnz": '<tnzscene><scene frameCount=""/><frameCount value="12"/></tnzscene>',
    "frame_bad_fallback.tnz": '<tnzscene><frameCount value="x"/></tnzscene>',
    "scene_prefix.tnz": '<sceneProperties frameCount="9"/><scene frameCount="3"/>',
    "scenes_prefix.tnz": '<scenes frameCount="9"/>',
    "camera_res.tnz": '<tnzscene><res x="640" y="360"/></tnzscene>',
    "camera_partial.tnz": '<tnzscene><camera width="800"/><res x="640" y="360"/></tnzscene>',
    "camera_empty_attr.tnz": '<camera width="" height=""/><res x="1" y="2"/>',
    "camera_gt_in_value.tnz": '<camera note="a>b" width="3" height="4"/><res x="1" y="2"/>',
    "camera_unclosed_quote.tnz": '<camera width="12',
    "camera_unclosed_tag.tnz": '<scene frameCount="4"',
    "camera_prefix.tnz": '<cameras width="5" height="6"/><camera width="7" height="8"/>',
    "camera_suffix_name.tnz": '<camera xwidth="5" xheight="6" width="7" height="8"/>',
    "camera_single_quotes.tnz": "<camera width='5' height='6'/>",
    "camera_spaced_equals.tnz": '<camera width = "5" height= "6"/>',
    "levels_edge.tnz": (
        '<levels>\n'
        '<level name="a" type="vector"></level>\n'
        '<level name="b" type="raster" path="plain/b.tlv"/>\n'
        '<levelSet name="not-a-level"/>\n'
        '<level\nname="newline-after-tag"/>\n'
        '<level xname="suffix" type="t"/>\n'
        '<level name="both" scenePath="+s/c.pli" path="+p/c.pli"/>\n'
        '<level/>\n'
        '<level  name="two-spaces"/>\n'
        '<level name="open-ended" type="t"'
    ),
    "levels_no_close.tnz": '<level name="only" type="vector" scenePath="+a.pli"',
    "levels_gt_inside.tnz": '<level name="a>b" type="x>y" scenePath="p>q"/>',
    "levels_entities.tnz": '<level name="a&amp;b &quot;q&quot;" type="r" scenePath="\\u00e9/é.tlv"/>',
    "levels_unicode.tnz": '<level name="場景 \U0001f600" type="é" scenePath="+图/é.pli"/>\n<scene frameCount="3"/>',
    "crlf.tnz": SAMPLE_TNZ.replace("\n", "\r\n"),
    "bom.tnz": "﻿" + SAMPLE_TNZ,
    "nul_inside.tnz": '<scene frameCount="5"/>\x00<level name="a\x00b" type="t"/>',
    "invalid_utf8.tnz": b'<scene frameCount="5"/>\xff\xfe<level name="x"/>',
    "truncated_utf8.tnz": b'<scene frameCount="5"/>\xe2\x82',
    "latin1.tnz": b'<level name="caf\xe9" type="t"/>',
    "unicode_é_场景.tnz": SAMPLE_TNZ,
    "many_levels.tnz": "<levels>"
    + "".join(f'<level name="L{i}" type="raster" scenePath="+drawings/L{i}.tlv"/>' for i in range(120))
    + "</levels>",
}


def _install(root: Path) -> None:
    """The fake OpenToonz in ``bin/`` and the scene files in ``scenes/``."""
    bin_dir = root / "bin"
    bin_dir.mkdir()
    for name in ("opentoonz", "marker"):
        shutil.copy(FAKE, bin_dir / name)
        (bin_dir / name).chmod(0o755)
    (bin_dir / "notexec").write_text("#!/usr/bin/python3\nprint('x')\n", encoding="utf-8")
    (bin_dir / "notexec").chmod(0o644)
    (bin_dir / "badinterp").write_text("#!/nonexistent/interpreter\n", encoding="utf-8")
    (bin_dir / "badinterp").chmod(0o755)
    (bin_dir / "noshebang").write_text("echo not a binary\n", encoding="utf-8")
    (bin_dir / "noshebang").chmod(0o755)
    (bin_dir / "adir").mkdir()
    (root / "bin2").mkdir()
    shutil.copy(FAKE, root / "bin2" / "notexec")
    (root / "bin2" / "notexec").chmod(0o755)
    scenes = root / "scenes"
    scenes.mkdir()
    (scenes / "adir.tnz").mkdir()
    for name, content in SCENE_FILES.items():
        data = content.encode("utf-8") if isinstance(content, str) else content
        (scenes / name).write_bytes(data)
    for number, text in enumerate(FRAME_COUNTS):
        (scenes / f"fc{number}.tnz").write_text(f'<scene frameCount="{text}"/>', encoding="utf-8")


def _scenario(name: str, steps: list[dict[str, Any]], args: list[str] | None = None, **kw: Any) -> Scenario:
    return Scenario(name, steps, args=FAKE_ARGS if args is None else args, setup=_install, **kw)


def _info(path: str) -> dict[str, Any]:
    return call("scene_info", {"path": path})


def _render(*argv: Any) -> dict[str, Any]:
    return call("render", {"args": list(argv)})


# A tools/call line with arguments the Rust ``Value`` accepts but a plain dict cannot hold.
_PIPE_INFO = '{"path":"' + SAMPLE + '"}'

SCENARIOS: list[Scenario] = [
    _scenario("tools_list", [TOOLS_LIST]),
    # render is listed with or without the flag: the refusal is a call-time tool error.
    _scenario("tools_list_gated", [TOOLS_LIST, _render("-render", f"{SCENES}/sample.tnz")], args=RENDER_ARGS),
    _scenario(
        "scene_info_ok",
        [_info(SAMPLE), _info("scenes/sample.tnz"), _info(f"{SCENES}/many_levels.tnz")],
    ),
    _scenario(
        "scene_info_parsing",
        [
            _info(f"{SCENES}/{name}")
            for name in (
                "empty.tnz", "bare.tnz", "frame_fallback.tnz", "frame_both.tnz",
                "frame_bad_first.tnz", "frame_empty_first.tnz", "frame_bad_fallback.tnz",
                "scene_prefix.tnz", "scenes_prefix.tnz", "camera_res.tnz", "camera_partial.tnz",
                "camera_empty_attr.tnz", "camera_gt_in_value.tnz", "camera_unclosed_quote.tnz",
                "camera_unclosed_tag.tnz", "camera_prefix.tnz", "camera_suffix_name.tnz",
                "camera_single_quotes.tnz", "camera_spaced_equals.tnz",
            )
        ],
    ),
    _scenario(
        "scene_info_levels",
        [
            _info(f"{SCENES}/{name}")
            for name in (
                "levels_edge.tnz", "levels_no_close.tnz", "levels_gt_inside.tnz",
                "levels_entities.tnz", "levels_unicode.tnz", "crlf.tnz", "bom.tnz",
                "nul_inside.tnz", "unicode_é_场景.tnz",
            )
        ],
    ),
    _scenario("scene_info_frame_counts", [_info(f"{SCENES}/fc{n}.tnz") for n in range(len(FRAME_COUNTS))]),
    _scenario(
        "scene_info_read_errors",
        [
            _info(f"{SCENES}/invalid_utf8.tnz"),
            _info(f"{SCENES}/truncated_utf8.tnz"),
            _info(f"{SCENES}/latin1.tnz"),
            _info(f"{SCENES}/adir.tnz"),
            _info(SCENES),
            _info(f"{SCENES}/missing.tnz"),
            _info(f"{SCENES}/missing/deeper.tnz"),
            _info(f"{SAMPLE}/child"),
            _info(""),
            _info("missing.tnz"),
            _info("/dev/null"),
            _info(f"{SCENES}/a\u0000b.tnz"),
            _info("\u0000"),
            _info(f"{SCENES}/café \U0001f600.tnz"),
            _info("scenes/../scenes/sample.tnz"),
        ],
    ),
    _scenario(
        "scene_info_arguments",
        [
            call("scene_info"),
            call("scene_info", None),
            call("scene_info", {}),
            call("scene_info", {"path": 5}),
            call("scene_info", {"path": None}),
            call("scene_info", {"path": ["x"]}),
            call("scene_info", {"path": True}),
            call("scene_info", {"Path": SAMPLE}),
            call("scene_info", [1, 2]),
            call("scene_info", [SAMPLE]),
            call("scene_info", "s"),
            call("scene_info", 5),
            call("scene_info", True),
            call("scene_info", {"path": SAMPLE, "extra": {"b": 1, "a": [1.5, None]}}),
            raw_call("scene_info", '{"path":"' + SAMPLE + '","path":"' + SCENES + '/bare.tnz"}'),
            raw_call("scene_info", '{"path":"' + SCENES + '/bare.tnz","z":-0,"f":1e2,"big":18446744073709551616}'),
            raw_call("scene_info", '{"path":"' + SAMPLE + '","v":1e400}', reply=False),
            raw_call("scene_info", '{"path":"\\ud800"}', reply=False),
            raw_call("scene_info", '{"path":"' + SCENES + '/bare.tnz\\u0000x"}'),
            raw_call("scene_info", '{"pa\\u0074h":"' + SCENES + '/bare.tnz"}'),
            _info(SAMPLE),
        ],
    ),
    _scenario(
        "render_refused",
        [
            _render("marker"),
            call("render"),
            call("render", None),
            call("render", {}),
            call("render", {"args": 5}),
            call("render", [1]),
            call("scene_info", {"path": "$ROOT/ran.marker"}),
        ],
        args=["--opentoonz", "$ROOT/bin/marker"],
    ),
    _scenario(
        "render_refused_missing_binary",
        [_render("-render", "x.tnz"), call("render", {})],
        args=["--opentoonz", "$ROOT/bin/missing"],
    ),
    _scenario(
        "render_ok",
        [
            _render("echo", "-render", f"{SCENES}/sample.tnz", "-output", "$ROOT/out.png"),
            _render(),
            call("render", {"args": []}),
            call("render", {}),
            call("render", None),
            call("render"),
            call("render", {"args": "echo"}),
            call("render", {"args": {"0": "echo"}}),
            call("render", {"args": None}),
            call("render", {"args": ["echo", 1, "a", None, True, ["x"], {"k": "v"}, 2.5, "b"]}),
            call("render", {"args": ["echo", "", " ", "a b", "--flag=x y", "-", "--", "é場\U0001f600", "'q'", '"d"', "$HOME", "*"]}),
            call("render", {"args": ["echo"], "extra": 1, "path": "ignored"}),
            call("render", [1, 2]),
            call("render", "echo"),
            raw_call("render", '{"args":["echo"],"args":["both"]}'),
            raw_call("render", '{"args":["echo","\\ud83d\\ude00"]}'),
        ],
        args=RENDER_ARGS,
    ),
    _scenario(
        "render_outputs",
        [
            _render(mode, *rest)
            for mode, *rest in (
                ["exit", "3"], ["exit", "0"], ["exit", "255"], ["exit", "1"], ["both"], ["signal"],
                ["latin1"], ["badutf8"], ["whitespace"], ["empty"], ["big"], ["stdin"], ["nope"],
            )
        ],
        args=RENDER_ARGS,
    ),
    _scenario(
        "render_marker",
        [_render("marker"), call("scene_info", {"path": "$ROOT/ran.marker"})],
        args=["--opentoonz", "$ROOT/bin/marker", "--allow-render"],
    ),
    _scenario(
        "render_spawn_errors",
        [_render("echo"), call("scene_info", {"path": SAMPLE})],
        args=["--opentoonz", "$ROOT/bin/missing", "--allow-render"],
    ),
    _scenario(
        "render_not_executable",
        [_render("echo")],
        args=["--opentoonz", "$ROOT/bin/notexec", "--allow-render"],
    ),
    _scenario(
        "render_bad_interpreter",
        [_render("echo")],
        args=["--opentoonz", "$ROOT/bin/badinterp", "--allow-render"],
    ),
    _scenario(
        "render_no_shebang",
        [_render("echo")],
        args=["--opentoonz", "$ROOT/bin/noshebang", "--allow-render"],
    ),
    _scenario(
        "render_binary_is_directory",
        [_render("echo")],
        args=["--opentoonz", "$ROOT/bin/adir", "--allow-render"],
    ),
    _scenario(
        "render_binary_empty_name",
        [_render("echo")],
        args=["--opentoonz", "", "--allow-render"],
    ),
    _scenario(
        "render_nul_argument",
        [_render("echo", "a\u0000b"), _render("echo"), _render("a\u0000"), _render("\u0000")],
        args=RENDER_ARGS,
    ),
    _scenario(
        "render_nul_argument_missing_binary",
        [_render("echo", "a\u0000b"), _render("echo")],
        args=["--opentoonz", "$ROOT/bin/missing", "--allow-render"],
    ),
    _scenario(
        "render_default_binary_on_path",
        [_render("echo", "x")],
        args=["--allow-render"],
        env={"PATH": "$ROOT/bin"},
    ),
    _scenario(
        "render_default_binary_missing",
        [_render("echo", "x")],
        args=["--allow-render"],
        env={"PATH": "$ROOT/scenes"},
    ),
    _scenario(
        "render_binary_name_on_path",
        [_render("echo", "x"), _render("echo", "y")],
        args=["--opentoonz", "marker", "--allow-render"],
        env={"PATH": "$ROOT/bin"},
    ),
    _scenario(
        "render_not_executable_on_path",
        [_render("echo")],
        args=["--opentoonz", "notexec", "--allow-render"],
        env={"PATH": "$ROOT/bin"},
    ),
    _scenario(
        "render_not_executable_then_exec_on_path",
        [_render("echo")],
        args=["--opentoonz", "notexec", "--allow-render"],
        env={"PATH": "$ROOT/bin:$ROOT/bin2"},
    ),
    _scenario(
        "render_relative_binary",
        [_render("echo")],
        args=["--opentoonz", "bin/opentoonz", "--allow-render"],
    ),
    _scenario(
        "render_inherits_environment",
        [_render("echo")],
        args=RENDER_ARGS,
        env={"CA_MCP_WORKSPACE": "$ROOT/ws"},
    ),
    _scenario(
        "protocol_errors",
        [
            call("no_such_tool", {}),
            call("scene_info_extra", {}),
            call("render ", {}),
            call("", {}),
            call(None, {}),
            call("Render", {}),
        ],
    ),
    _scenario(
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
    ),
    _scenario(
        "argv_warnings",
        [TOOLS_LIST, _info(SAMPLE)],
        args=[*FAKE_ARGS, "--bogus", "--workspace", "relative/dir", "--opentoonz"],
    ),
    _scenario(
        "argv_port_is_unknown",
        [TOOLS_LIST],
        args=["--port", "9770", "--port=1", "-h", "--allow-render=1", "--ALLOW-RENDER", "positional"],
    ),
    _scenario(
        "argv_last_binary_wins",
        [_render("echo")],
        args=["--opentoonz", "$ROOT/bin/missing", "--allow-render", "--opentoonz", "$ROOT/bin/opentoonz", "--allow-render"],
    ),
    _scenario(
        "argv_missing_binary_value",
        [_render("echo", "x")],
        args=["--allow-render", "--opentoonz"],
        env={"PATH": "$ROOT/bin"},
    ),
    _scenario(
        "argv_binary_value_is_a_flag",
        [_render("echo"), TOOLS_LIST],
        args=["--opentoonz", "--allow-render"],
    ),
    _scenario(
        "argv_missing_workspace_value",
        [TOOLS_LIST],
        args=["--workspace"],
        env={"CA_MCP_WORKSPACE": "not/absolute"},
    ),
    _scenario(
        "argv_env_workspace",
        [TOOLS_LIST],
        args=[],
        env={"CA_MCP_WORKSPACE": "not/absolute"},
    ),
    _scenario(
        "argv_unicode_workspace",
        [TOOLS_LIST],
        args=["--workspace", "rel​́ 　 ͸xé你"],
    ),
    _scenario(
        "argv_empty_workspace",
        [TOOLS_LIST],
        args=["--workspace", "", "--workspace", "/abs/ok"],
    ),
    _scenario(
        "initialize_newer_protocol",
        [TOOLS_LIST],
        initialize={
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {"roots": {}},
                "clientInfo": {"name": "newer-client", "version": "9"},
            },
        },
    ),
    _scenario(
        "no_initialize",
        [TOOLS_LIST, _info(SAMPLE), INITIALIZE, call("remember", {})],
        initialize_first=False,
    ),
    _scenario(
        "reserved_request_id",
        [
            {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/call","params":{"name":"nope"}}'},
            {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/list"}'},
            {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"initialize","params":{}}'},
            call("no_such_tool", {}),
        ],
    ),
    _scenario(
        "reserved_request_id_first",
        [
            {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/call","params":{"name":"nope"}}'},
            {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/call","params":{"name":"nope2"}}'},
            INITIALIZE,
            {"raw": '{"jsonrpc":"2.0","id":' + RESERVED_ID + ',"method":"tools/call","params":{"name":"nope3"}}'},
        ],
        initialize_first=False,
    ),
    _scenario(
        "pipelined_then_eof",
        [
            TOOLS_LIST,
            _info(SAMPLE),
            call("no_such_tool", {}),
            call("remember", {}),
            _render("echo"),
            {"method": "ping", "reply": False},
            call("recall", {"query": "x", "limit": 0}),
            _render("exit", "2"),
            _info(f"{SCENES}/missing.tnz"),
        ],
        args=RENDER_ARGS,
        pipelined=True,
    ),
    _scenario(
        "stdio_framing",
        [
            raw_call("scene_info", _PIPE_INFO),
            {"raw": "{not json", "reply": False},
            {"raw": "   ", "reply": False},
            {"raw": "[1,2]", "reply": False},
            {"raw": '{"jsonrpc":"2.0","method":"tools/call","params":{"name":"scene_info"}}', "reply": False},
            {"raw": '{"jsonrpc":"2.0","id":$ID,"method":"tools/call","params":{"name":5}}'},
            {"raw": '{"jsonrpc":"2.0","id":$ID,"method":"tools/call"}'},
            raw_call("scene_info", "[" * 200 + "]" * 200, reply=False),
            {"method": "ping", "reply": False},
            {"method": "resources/list", "reply": False},
            {"method": "notifications/cancelled", "params": {"requestId": 1}},
            raw_call("render", '{"args":["echo"]}'),
            _info(SAMPLE),
        ],
        args=RENDER_ARGS,
    ),
]
