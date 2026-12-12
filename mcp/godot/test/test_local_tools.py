"""Rogue Play's tools inside the godot server: listing, routing, schemas, errors."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import threading
import tempfile
from pathlib import Path
from unittest import mock

import pytest
from PIL import Image

import serde_text
from server import build
from testing import INITIALIZE, INITIALIZED, python_command


import project_server
from test_server import LOCAL_TOOLS, SERVER_PY


def provider(port: int = 1):
    return build(["--port", str(port)]).provider.provider


def listening_socket() -> socket.socket:
    plugin = socket.socket()
    plugin.bind(("127.0.0.1", 0))
    plugin.listen(1)
    plugin.settimeout(0.3)
    return plugin


def connections(plugin: socket.socket) -> int:
    count = 0
    while True:
        try:
            conn, _ = plugin.accept()
        except OSError:  # timed out: nobody else connected
            return count
        conn.close()
        count += 1


def test_local_tools_are_the_rp_tools_in_rp_order() -> None:
    listed = {t["name"]: t for t in provider().tools()}
    assert [name for name in listed if name in LOCAL_TOOLS] == LOCAL_TOOLS
    assert LOCAL_TOOLS == list(project_server.TOOL_NAMES)
    assert len(set(listed)) == len(listed)


def test_local_schemas_are_what_rp_fastmcp_advertises() -> None:
    listed = {t["name"]: t for t in provider().tools()}
    for name in LOCAL_TOOLS:
        assert set(listed[name]) == {"name", "description", "inputSchema"}
        assert listed[name]["description"]
        assert listed[name]["inputSchema"]["type"] == "object"
    pack = listed["pack_spritesheet"]["inputSchema"]
    assert pack["required"] == ["output_image"]
    assert list(pack["properties"]) == [
        "output_image", "inputs", "input_dir", "pattern", "output_json", "layout", "columns",
        "padding", "extrude", "trim_alpha", "power_of_two", "animations", "fps",
    ]
    assert pack["properties"]["fps"]["default"] == 12.0
    assert pack["properties"]["layout"]["default"] == "grid"
    assert listed["pack_spritesheet"]["description"].startswith("Pack PNG frames into a uniform-grid")
    analyze = listed["analyze_sprite"]["inputSchema"]
    assert analyze["required"] == ["image_path"]
    assert analyze["properties"]["top_colors_limit"]["default"] == 10
    assert listed["health"]["inputSchema"]["properties"] == {}
    check = listed["godot_headless_check"]["inputSchema"]
    assert check["required"] == ["project_dir"]
    assert check["properties"]["timeout"]["default"] == 30
    assert "Run Godot --headless --check-only" in listed["godot_headless_check"]["description"]


def test_a_local_call_is_not_sent_to_the_plugin(tmp_path: Path) -> None:
    plugin = listening_socket()
    with plugin:
        local = provider(plugin.getsockname()[1])
        png = tmp_path / "s.png"
        Image.new("RGBA", (4, 4), (1, 2, 3, 255)).save(png)
        text, is_error = local.call("analyze_sprite", {"image_path": str(png)})
        assert not is_error
        assert json.loads(text)["dimensions"] == {"width": 4, "height": 4}
        assert local.call("godot_inspect_project", {"project_dir": str(tmp_path)})[1] is False
        assert connections(plugin) == 0


def test_a_link_call_is_still_sent_to_the_plugin() -> None:
    plugin = socket.socket()
    plugin.bind(("127.0.0.1", 0))
    plugin.listen(1)
    received: list[bytes] = []

    def serve() -> None:
        conn, _ = plugin.accept()
        with conn:
            received.append(conn.recv(65536))
            conn.sendall(b'{"ok":true,"result":"from the plugin"}\n')

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    with plugin:
        text, is_error = provider(plugin.getsockname()[1]).call("get_scene_summary", {})
        thread.join(5)
    assert (text, is_error) == ("from the plugin", False)
    assert received == [b'{"args":{},"op":"get_scene_summary"}\n']


def test_local_reply_text_is_serde_style_json(tmp_path: Path) -> None:
    text, is_error = provider().call("godot_inspect_project", {"project_dir": str(tmp_path)})
    assert not is_error  # RP tools report failure inside the result, as in RP
    value = json.loads(text)
    assert value["ok"] is False and "project.godot not found" in value["error"]
    assert text == serde_text.dumps_pretty(serde_text.loads(text))


def test_bad_arguments_are_a_tool_error_with_the_message_only() -> None:
    local = provider()
    for name, arguments in [
        ("analyze_sprite", {}),
        ("analyze_sprite", {"image_path": 5}),
        ("pack_spritesheet", {"output_image": "x.png", "padding": "wide"}),
        ("analyze_sprite", [1]),
    ]:
        text, is_error = local.call(name, arguments)
        assert is_error, (name, arguments)
        assert "Traceback" not in text and text
    text, _ = local.call("analyze_sprite", {})
    assert text.startswith("Error executing tool analyze_sprite")


def test_exceptions_inside_a_tool_are_a_tool_error(monkeypatch: pytest.MonkeyPatch) -> None:
    import analysis

    def explode(**_: object) -> dict:
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(project_server, "analyze_sprite_impl", explode)
    text, is_error = provider().call("analyze_sprite", {"image_path": "x"})
    assert is_error
    assert "disk on fire" in text and "Traceback" not in text


def fake_toolchain(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fake Godot, GIMP and ImageMagick, so no real binary is ever started."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, version in [("godot", "4.9.9.stable"), ("gimp", "GIMP version 3.2.2"), ("magick", "ImageMagick 7")]:
        tool = bin_dir / name
        tool.write_text(f"#!/bin/sh\necho '{version}'\n", encoding="utf-8")
        tool.chmod(0o755)
    monkeypatch.setenv("GODOT_BIN", str(bin_dir / "godot"))
    monkeypatch.setenv("GIMP_BIN", str(bin_dir / "gimp"))
    monkeypatch.setenv("PATH", str(bin_dir))


def test_local_tools_work_with_the_gate_closed_and_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_toolchain(tmp_path, monkeypatch)
    for argv in ([], ["--allow-run-script"]):
        local = build(["--port", "1", *argv]).provider.provider
        for name in ("health", "toolchain_info"):
            text, is_error = local.call(name, {})
            assert not is_error
            assert json.loads(text)["toolchain"]["godot"]["version"] == "4.9.9.stable"


def test_every_result_shape_reaches_the_reply_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """pack_spritesheet, gimp_convert and godot_headless_check through the bridge's text path."""
    import gimp
    import godot_project

    frame = tmp_path / "f_0.png"
    Image.new("RGBA", (8, 8), (255, 0, 0, 255)).save(frame)
    local = provider()
    text, is_error = local.call(
        "pack_spritesheet",
        {"output_image": str(tmp_path / "out" / "sheet.png"), "inputs": [str(frame)], "fps": 8},
    )
    assert not is_error and json.loads(text)["frame_count"] == 1

    dst = tmp_path / "out.png"

    def fake_gimp(cmd, env=None, **kwargs):
        dst.write_bytes(b"fake-png")
        return mock.Mock(returncode=0, stdout="ok", stderr="")

    with (
        mock.patch.object(gimp, "find_gimp_binary", return_value="/fake/gimp"),
        mock.patch.object(gimp, "run_version_cmd", return_value="GIMP version 3.2.2"),
        mock.patch.object(gimp.subprocess, "run", side_effect=fake_gimp),
    ):
        text, is_error = local.call(
            "gimp_convert", {"input_path": str(frame), "output_path": str(dst), "width": 4}
        )
    assert not is_error and json.loads(text)["ok"] is True

    proj = tmp_path / "proj"
    shutil.copytree(Path(__file__).parent / "fixtures" / "project" / "live_proj", proj)
    ran = mock.Mock(returncode=0, stdout="ok", stderr="")
    with (
        mock.patch.object(godot_project, "find_godot_binary", return_value="/fake/godot"),
        mock.patch.object(godot_project.subprocess, "run", return_value=ran),
    ):
        text, is_error = local.call("godot_headless_check", {"project_dir": str(proj)})
    assert not is_error and json.loads(text)["ok"] is True


def test_served_over_stdio_without_touching_the_plugin(tmp_path: Path) -> None:
    sheet = tmp_path / "sheet.png"
    Image.new("RGBA", (32, 16), (9, 9, 9, 255)).save(sheet)
    out = tmp_path / "tiles"
    plugin = listening_socket()
    lines = [
        {"jsonrpc": "2.0", "id": 1, **INITIALIZE},
        {"jsonrpc": "2.0", **INITIALIZED},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "slice_spritesheet",
                "arguments": {
                    "sheet_path": str(sheet), "output_dir": str(out), "columns": 2, "rows": 1,
                },
            },
        },
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "analyze_sprite", "arguments": {}}},
    ]
    with plugin, tempfile.TemporaryDirectory(prefix="ca-mcp-") as tmp:
        proc = subprocess.run(
            [*python_command(SERVER_PY), "--port", str(plugin.getsockname()[1])],
            input="".join(json.dumps(line) + "\n" for line in lines),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "CA_HOME": f"{tmp}/ca"},
            cwd=tmp,
        )
        assert connections(plugin) == 0
    replies = {r["id"]: r for r in map(json.loads, proc.stdout.splitlines())}
    names = [t["name"] for t in replies[2]["result"]["tools"]]
    assert names[-len(LOCAL_TOOLS) - 2 :] == [*LOCAL_TOOLS, "remember", "recall"]
    sliced = replies[3]["result"]
    assert sliced.get("isError", False) is False
    assert json.loads(sliced["content"][0]["text"])["frame_count"] == 2
    assert len(list(out.glob("*.png"))) == 2
    assert replies[4]["result"]["isError"] is True
    assert replies[4]["result"]["content"][0]["text"].startswith("Error executing tool analyze_sprite")
