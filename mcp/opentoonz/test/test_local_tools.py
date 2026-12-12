"""Rogue Play's tools inside the opentoonz server: listing, routing, schemas, errors."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

import pytest

import project_server
import serde_text
from link_provider import LocalTool
from server import OpenToonzProvider, build
from testing import INITIALIZE, INITIALIZED, python_command

from test_server import LOCAL_TOOLS, SERVER_PY

SAMPLE_TNZ = Path(__file__).parent / "fixtures" / "project" / "sample.tnz"


def provider(*argv: str) -> OpenToonzProvider:
    return build(list(argv)).provider.provider


def fake_executable(path: Path, body: str) -> Path:
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def test_local_tools_are_the_rp_tools_in_rp_order() -> None:
    listed = {t["name"]: t for t in provider().tools()}
    assert [name for name in listed if name in LOCAL_TOOLS] == LOCAL_TOOLS
    assert LOCAL_TOOLS == list(project_server.TOOLS)
    assert len(set(listed)) == len(listed)


def test_tool_list_order_is_link_tools_then_rp_tools_then_memory() -> None:
    for argv in ([], ["--allow-render"]):
        names = [t["name"] for t in build(argv).provider.tools()]
        assert names == ["scene_info", "render", *LOCAL_TOOLS, "remember", "recall"]


def test_no_local_name_equals_a_link_tool_name() -> None:
    """RP's names (render_scene, inspect_tnz) are different from scene_info and render."""
    assert not {"scene_info", "render", "remember", "recall"} & set(LOCAL_TOOLS)


def test_local_schemas_are_what_rp_fastmcp_advertises() -> None:
    listed = {t["name"]: t for t in provider().tools()}
    for name in LOCAL_TOOLS:
        assert set(listed[name]) == {"name", "description", "inputSchema"}
        assert listed[name]["description"]
        assert listed[name]["inputSchema"]["type"] == "object"
    render = listed["render_scene"]["inputSchema"]
    assert render["required"] == ["scene_path"]
    assert list(render["properties"]) == [
        "scene_path", "output_path", "start_frame", "end_frame", "step", "shrink",
        "nthreads", "toonz_root", "timeout_seconds", "dry_run",
    ]
    assert render["properties"]["timeout_seconds"]["default"] == 300
    assert render["properties"]["dry_run"]["default"] is False
    assert listed["inspect_tnz"]["inputSchema"]["required"] == ["tnz_path"]
    assert listed["inspect_palette"]["inputSchema"]["required"] == ["tpl_path"]
    assert listed["create_level_from_frames"]["inputSchema"]["required"] == ["output_dir"]
    assert listed["list_scenes_and_levels"]["inputSchema"]["properties"]["recursive"]["default"] is True
    assert listed["health"]["inputSchema"]["properties"] == {}
    assert listed["opentoonz_info"]["inputSchema"]["properties"] == {}


def test_live_link_schemas_are_unchanged() -> None:
    from tools import TOOLS

    assert provider().tools()[: len(TOOLS)] == TOOLS


def test_a_clashing_local_name_is_refused() -> None:
    from link import OpenToonzLink

    clash = LocalTool({"name": "render", "description": "x", "inputSchema": {"type": "object"}}, lambda a: 1)
    with pytest.raises(ValueError, match="clash: render"):
        OpenToonzProvider(OpenToonzLink("opentoonz", False), [clash])
    twice = LocalTool({"name": "mine", "description": "x", "inputSchema": {"type": "object"}}, lambda a: 1)
    with pytest.raises(ValueError, match="duplicate"):
        OpenToonzProvider(OpenToonzLink("opentoonz", False), [twice, twice])


def test_a_local_call_does_not_start_the_opentoonz_binary(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    binary = fake_executable(tmp_path / "opentoonz", f"touch {marker}")
    local = provider("--opentoonz", str(binary), "--allow-render")
    text, is_error = local.call("inspect_tnz", {"tnz_path": str(SAMPLE_TNZ)})
    assert not is_error
    assert json.loads(text)["frame_count"] == 48
    assert not marker.exists()


def test_a_link_call_is_still_the_link_tool(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    binary = fake_executable(tmp_path / "opentoonz", f"touch {marker}")
    local = provider("--opentoonz", str(binary), "--allow-render")
    text, is_error = local.call("render", {"args": ["-x"]})
    assert not is_error and marker.exists()
    assert json.loads(text)["exit_ok"] is True
    # RP's render_scene is not the render passthrough: it runs flatpak, never this binary.
    marker.unlink()
    scene = tmp_path / "s.tnz"
    scene.write_text("<tnz/>", encoding="utf-8")
    text, is_error = local.call("render_scene", {"scene_path": str(scene), "dry_run": True})
    assert not is_error and not marker.exists()
    assert json.loads(text)["dry_run"] is True


def test_local_reply_text_is_serde_style_json(tmp_path: Path) -> None:
    text, is_error = provider().call("inspect_tnz", {"tnz_path": str(tmp_path / "missing.tnz")})
    assert not is_error  # RP tools report failure inside the result, as in RP
    value = json.loads(text)
    assert value["ok"] is False and "not found" in value["error"].lower()
    assert text == serde_text.dumps_pretty(serde_text.loads(text))


def test_bad_arguments_are_a_tool_error_with_the_message_only() -> None:
    local = provider()
    for name, arguments in [
        ("inspect_tnz", {}),
        ("inspect_tnz", {"tnz_path": 5}),
        ("render_scene", {"scene_path": "x.tnz", "step": "wide"}),
        ("inspect_palette", [1]),
    ]:
        text, is_error = local.call(name, arguments)
        assert is_error, (name, arguments)
        assert "Traceback" not in text and text
    text, _ = local.call("inspect_tnz", {})
    assert text.startswith("Error executing tool inspect_tnz")


def test_exceptions_inside_a_tool_are_a_tool_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(*_: object, **__: object) -> dict:
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(project_server, "collect_opentoonz_info", explode)
    text, is_error = provider().call("health", {})
    assert is_error
    assert "disk on fire" in text and "Traceback" not in text


def test_create_level_and_inspect_through_the_server(tmp_path: Path) -> None:
    from project_utils import resolve_path  # noqa: F401  (RP helper is importable flat)

    frames = tmp_path / "frames"
    frames.mkdir()
    png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x08\x00\x00\x00\x08\x08\x06\x00\x00\x00"
        b"\x00\x00\x00\x00\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    for i in (1, 2):
        (frames / f"f{i}.png").write_bytes(png)
    local = provider()
    text, is_error = local.call(
        "create_level_from_frames",
        {"output_dir": str(tmp_path / "out"), "source_dir": str(frames), "level_name": "A"},
    )
    assert not is_error, text
    made = json.loads(text)
    assert made["ok"] is True
    text, is_error = local.call("inspect_tnz", {"tnz_path": made["tnz_path"]})
    assert not is_error and json.loads(text)["ok"] is True


def test_render_scene_runs_flatpak_found_on_a_temp_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The one process-running RP tool: the fake flatpak stands in for tcomposer."""
    out = tmp_path / "frames" / "shot.png"
    flatpak = fake_executable(
        tmp_path / "flatpak", f'echo "$@" > {tmp_path}/argv; mkdir -p {out.parent}; touch {out}'
    )
    monkeypatch.setenv("FLATPAK_BIN", str(flatpak))
    scene = tmp_path / "s.tnz"
    scene.write_text("<tnz/>", encoding="utf-8")
    text, is_error = provider().call(
        "render_scene", {"scene_path": str(scene), "output_path": str(out), "start_frame": 1, "end_frame": 2}
    )
    assert not is_error, text
    result = json.loads(text)
    assert result["ok"] is True and result["returncode"] == 0
    assert result["created_files"] == [str(out)]
    argv = (tmp_path / "argv").read_text(encoding="utf-8")
    assert "tcomposer" in argv and str(scene) in argv


def test_stdio_round_trip_lists_and_runs_a_local_tool(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    binary = fake_executable(tmp_path / "opentoonz", f"touch {marker}")
    lines = [
        {"jsonrpc": "2.0", "id": 1, **INITIALIZE},
        {"jsonrpc": "2.0", **INITIALIZED},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "inspect_tnz", "arguments": {"tnz_path": str(SAMPLE_TNZ)}},
        },
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "inspect_tnz", "arguments": {}}},
        {
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "scene_info", "arguments": {"path": str(SAMPLE_TNZ)}},
        },
    ]
    with tempfile.TemporaryDirectory(prefix="ca-mcp-") as tmp:
        proc = subprocess.run(
            [*python_command(SERVER_PY), "--opentoonz", str(binary)],
            input="".join(json.dumps(line) + "\n" for line in lines),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "CA_HOME": f"{tmp}/ca"},
            cwd=tmp,
        )
    replies = {r["id"]: r for r in map(json.loads, proc.stdout.splitlines())}
    names = [t["name"] for t in replies[2]["result"]["tools"]]
    assert names == ["scene_info", "render", *LOCAL_TOOLS, "remember", "recall"]
    inspected = replies[3]["result"]
    assert inspected.get("isError", False) is False
    assert json.loads(inspected["content"][0]["text"])["frame_count"] == 48
    assert replies[4]["result"]["isError"] is True
    assert replies[4]["result"]["content"][0]["text"].startswith("Error executing tool inspect_tnz")
    # The live-link tool still answers beside them, and nothing started the binary.
    assert replies[5]["result"].get("isError", False) is False
    assert not marker.exists()
