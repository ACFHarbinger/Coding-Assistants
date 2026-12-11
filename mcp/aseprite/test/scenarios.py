"""Fixture scenarios for the aseprite bridge (recorded from Rust, replayed on Python).

A fake ``aseprite`` (``fixtures/fake_aseprite.py``) is copied into the
scenario's scratch directory; its ``mode`` parameter picks what it prints.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

_BRIDGE_SRC = Path(__file__).resolve().parents[2] / "_bridge" / "src"
if str(_BRIDGE_SRC) not in sys.path:
    sys.path.insert(0, str(_BRIDGE_SRC))

from mcp_bridge.link_scenarios import TOOLS_LIST, call, raw_call
from mcp_bridge.testing import Scenario

TOOL = "aseprite"
FAKE = Path(__file__).resolve().parent / "fixtures" / "fake_aseprite.py"
FAKE_ARGS = ["--aseprite", "$ROOT/bin/aseprite", "--script", "$ROOT/dispatch.lua"]
SPRITE = "$ROOT/art/hero.aseprite"
MODES = [
    "echo",
    "noise",
    "bad_json",
    "error",
    "nojson",
    "nojson_quiet",
    "string",
    "crlf",
    "latin1",
    "indented",
    "exit_code",
    "no_newline",
]


def _install_fake(root: Path) -> None:
    bin_dir = root / "bin"
    bin_dir.mkdir()
    shutil.copy(FAKE, bin_dir / "aseprite")
    (bin_dir / "aseprite").chmod(0o755)
    (bin_dir / "notexec").write_text("#!/bin/sh\n", encoding="utf-8")
    (bin_dir / "notexec").chmod(0o644)


def _scenario(name: str, steps: list, args: list[str] | None = None, **kw) -> Scenario:
    return Scenario(name, steps, args=FAKE_ARGS if args is None else args, setup=_install_fake, **kw)


SCENARIOS = [
    _scenario("tools_list", [TOOLS_LIST]),
    _scenario(
        "tools_list_gated",
        [TOOLS_LIST, call("apply_script", {"path": SPRITE, "code": "result = spr.width"})],
        args=[*FAKE_ARGS, "--allow-apply-script"],
    ),
    _scenario(
        "calls_ok",
        [
            call("sprite_info", {"path": SPRITE}),
            call("list_layers", {"path": SPRITE}),
            call("export", {"path": SPRITE, "out": "$ROOT/out/hero.gif", "scale": 2}),
            call("resize", {"path": SPRITE, "width": 64, "height": 32, "out": "$ROOT/out/s.png"}),
            call("export_spritesheet", {"path": SPRITE, "out": "$ROOT/out/sheet.png", "columns": 4}),
            call("get_palette", {"path": SPRITE}),
        ],
    ),
    _scenario("outputs", [call("sprite_info", {"path": SPRITE, "mode": m}) for m in MODES]),
    _scenario(
        "param_flattening",
        [
            call(
                "export",
                {
                    "path": SPRITE,
                    "out": "$ROOT/o.png",
                    "scale": 2,
                    "flag": True,
                    "off": False,
                    "none": None,
                    "ratio": 0.5,
                    "whole": 3.0,
                    "big": 1e21,
                    "tiny": 1e-7,
                    "list": [1, "a", None],
                    "obj": {"b": 1, "a": "x"},
                    "eq": "a=b c",
                    "unicode": "été",
                    "empty": "",
                },
            ),
            call("sprite_info"),
            call("sprite_info", None),
        ],
    ),
    _scenario(
        "missing_binary",
        [call("sprite_info", {"path": SPRITE})],
        args=["--aseprite", "$ROOT/bin/missing", "--script", "$ROOT/dispatch.lua"],
    ),
    _scenario(
        "binary_not_executable",
        [call("sprite_info", {"path": SPRITE})],
        args=["--aseprite", "$ROOT/bin/notexec", "--script", "$ROOT/dispatch.lua"],
    ),
    _scenario(
        "binary_not_on_path",
        [call("sprite_info", {"path": SPRITE})],
        args=["--aseprite", "definitely-not-a-real-binary-xyz", "--script", "$ROOT/dispatch.lua"],
    ),
    _scenario(
        "odd_arguments",
        [
            call("sprite_info", {"path": "$ROOT/a\u0000b.png"}),
            call("sprite_info", {"path": SPRITE, "mode": "echo\u0000"}),
            call("sprite_info", [1, 2]),
            call("sprite_info", "s"),
            call("export", {"path": SPRITE, "scale": 18446744073709551616, "n": -9223372036854775809}),
            raw_call("export", '{"path":"$ROOT/art/hero.aseprite","z":-0,"dup":1,"dup":2}'),
            call("sprite_info", {"path": SPRITE}),
        ],
    ),
    _scenario(
        "protocol_errors",
        [
            call("no_such_tool", {}),
            call("apply_script", {"path": SPRITE, "code": "1"}),
            call("", {}),
            call(None, {}),
        ],
    ),
    _scenario(
        "memory_validation",
        [
            call("remember", {}),
            call("remember", {"body": "x", "tags": [1]}),
            call("recall", {}),
            call("recall", {"query": "x", "limit": 99}),
        ],
    ),
    _scenario(
        "argv_warnings",
        [TOOLS_LIST, call("get_palette", {"path": SPRITE})],
        args=[*FAKE_ARGS, "--bogus", "--workspace", "rel", "--aseprite"],
    ),
]
