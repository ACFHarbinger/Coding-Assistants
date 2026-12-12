"""Rogue Play's headless tools inside the blender server: listing, routing, schemas, errors.

No real Blender is started: a fake ``blender`` script on BLENDER_BIN answers ``--version`` and
the ``-b ... --python`` runs, and records its argv.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import threading
from pathlib import Path

import pytest

import project_server
import runner
import serde_text
from constants import GATED_TOOL, MEMORY_TOOLS, TOOL_NAMES
from server import build
from test_server import LOCAL_TOOLS, SERVER_PY
from testing import INITIALIZE, INITIALIZED, python_command

FAKE_BLENDER = """#!/bin/sh
printf '%s\\n' "$*" >> "${0%/*}/argv.log"
case "$1" in
  --version)
    echo "Blender 4.9.9 (hash fake)"
    echo "	build date: 2099-01-01"
    ;;
  *)
    echo 'JSON_OUTPUT:{"hello": "world"}'
    ;;
esac
"""


def fake_blender(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    tool = bin_dir / "blender"
    tool.write_text(FAKE_BLENDER, encoding="utf-8")
    tool.chmod(0o755)
    monkeypatch.setenv("BLENDER_BIN", str(tool))
    monkeypatch.setenv("PATH", str(bin_dir))
    return bin_dir / "argv.log"


def provider(port: int = 1, *flags: str):
    return build(["--port", str(port), *flags]).provider.provider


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


def test_the_server_lists_the_link_tools_then_rp_tools_then_memory_tools() -> None:
    names = [t["name"] for t in build(["--port", "1"]).provider.tools()]
    assert names == [*TOOL_NAMES, *LOCAL_TOOLS, *MEMORY_TOOLS]
    assert len(set(names)) == len(names)
    gated = [t["name"] for t in build(["--port", "1", "--allow-run-python"]).provider.tools()]
    assert gated == [*TOOL_NAMES, GATED_TOOL, *LOCAL_TOOLS, *MEMORY_TOOLS]


def test_local_tools_are_the_rp_tools_in_rp_order() -> None:
    assert LOCAL_TOOLS == list(runner.TOOL_NAMES)
    assert [t["name"] for t in provider().tools() if t["name"] in LOCAL_TOOLS] == LOCAL_TOOLS


def test_local_schemas_are_what_rp_fastmcp_advertises() -> None:
    listed = {t["name"]: t for t in provider().tools()}
    for name in LOCAL_TOOLS:
        assert set(listed[name]) == {"name", "description", "inputSchema"}
        assert listed[name]["description"]
        assert listed[name]["inputSchema"]["type"] == "object"
    assert listed["health"]["inputSchema"]["properties"]["probe_engines"]["default"] is False
    assert listed["blender_info"]["inputSchema"]["properties"]["probe_engines"]["default"] is True
    run = listed["run_blender_script"]["inputSchema"]
    assert "required" not in run
    assert list(run["properties"]) == [
        "script", "script_path", "blend_path", "args", "factory_startup", "timeout",
    ]
    assert run["properties"]["timeout"]["default"] == 120
    render = listed["render_preview"]["inputSchema"]
    assert render["required"] == ["input_path", "output_dir"]
    assert render["properties"]["cycles_device"]["default"] == "CPU"
    scene = listed["create_primitive_scene"]["inputSchema"]
    assert scene["required"] == ["output_path"]
    assert listed["inspect_blend"]["inputSchema"]["required"] == ["blend_path"]
    assert listed["export_glb"]["inputSchema"]["required"] == ["input_path", "output_path"]


def test_a_local_call_runs_in_process_and_never_reaches_the_addon(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    argv_log = fake_blender(tmp_path, monkeypatch)
    plugin = listening_socket()
    with plugin:
        local = provider(plugin.getsockname()[1])
        text, is_error = local.call("run_blender_script", {"script": "print(1)"})
        assert not is_error
        result = json.loads(text)
        assert result["ok"] is True and result["json_output"] == {"hello": "world"}
        assert connections(plugin) == 0
    argv = argv_log.read_text(encoding="utf-8").split()
    assert argv[:3] == ["-b", "--factory-startup", "--python"]


def test_health_reports_the_fake_binary_and_runs_nothing_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    argv_log = fake_blender(tmp_path, monkeypatch)
    for argv in ([], ["--allow-run-python"]):
        text, is_error = build(["--port", "1", *argv]).provider.provider.call("health", {})
        assert not is_error
        value = json.loads(text)
        assert value["ok"] is True and value["version"] == "4.9.9"
        assert value["tools"] == LOCAL_TOOLS
    assert argv_log.read_text(encoding="utf-8").split("\n")[:-1] == ["--version", "--version"]


def test_a_link_call_is_still_sent_to_the_addon() -> None:
    plugin = socket.socket()
    plugin.bind(("127.0.0.1", 0))
    plugin.listen(1)
    received: list[bytes] = []

    def serve() -> None:
        conn, _ = plugin.accept()
        with conn:
            received.append(conn.recv(65536))
            conn.sendall(b'{"ok":true,"result":"from the add-on"}\n')

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    with plugin:
        text, is_error = provider(plugin.getsockname()[1]).call("list_objects", {})
        thread.join(5)
    assert (text, is_error) == ("from the add-on", False)
    assert received == [b'{"args":{},"op":"list_objects"}\n']


def test_local_reply_text_is_serde_style_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BLENDER_BIN", str(tmp_path / "missing"))
    text, is_error = provider().call("inspect_blend", {"blend_path": str(tmp_path / "x.blend")})
    assert not is_error  # RP tools report failure inside the result, as in RP
    assert json.loads(text)["ok"] is False
    assert text == serde_text.dumps_pretty(serde_text.loads(text))


def test_a_missing_binary_is_reported_in_the_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("BLENDER_BIN", str(tmp_path / "missing"))
    text, is_error = provider().call("health", {})
    assert not is_error
    value = json.loads(text)
    assert value["ok"] is False and "Blender binary not found" in value["error"]


def test_bad_arguments_are_a_tool_error_with_the_message_only() -> None:
    local = provider()
    for name, arguments in [
        ("inspect_blend", {}),
        ("inspect_blend", {"blend_path": 5}),
        ("render_preview", {"input_path": "a.blend"}),
        ("run_blender_script", {"timeout": "soon"}),
        ("health", [1]),
    ]:
        text, is_error = local.call(name, arguments)
        assert is_error, (name, arguments)
        assert text and "Traceback" not in text
    text, _ = local.call("inspect_blend", {})
    assert text.startswith("Error executing tool inspect_blend")


def test_exceptions_inside_a_tool_are_a_tool_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(**_: object) -> dict:
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(project_server, "inspect_blend_impl", explode)
    text, is_error = provider().call("inspect_blend", {"blend_path": "x"})
    assert is_error
    assert "disk on fire" in text and "Traceback" not in text


def test_the_bundled_scripts_and_constants_are_found_relative_to_the_module() -> None:
    src = Path(project_server.__file__).resolve().parent
    assert runner.SCRIPTS_DIR == src / "scripts"
    assert (src / "data" / "constants.json").is_file()
    for name in ("create_primitive_scene", "export_glb", "inspect_blend", "probe_info", "render_preview"):
        assert (src / "scripts" / f"{name}.py").is_file()


def test_served_over_stdio_without_touching_the_addon(tmp_path: Path) -> None:
    fake = tmp_path / "bin" / "blender"
    fake.parent.mkdir()
    fake.write_text(FAKE_BLENDER, encoding="utf-8")
    fake.chmod(0o755)
    plugin = listening_socket()
    lines = [
        {"jsonrpc": "2.0", "id": 1, **INITIALIZE},
        {"jsonrpc": "2.0", **INITIALIZED},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "run_blender_script", "arguments": {"script": "print(1)"}},
        },
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "inspect_blend", "arguments": {}}},
    ]
    with plugin, tempfile.TemporaryDirectory(prefix="ca-mcp-") as tmp:
        proc = subprocess.run(
            [*python_command(SERVER_PY), "--port", str(plugin.getsockname()[1])],
            input="".join(json.dumps(line) + "\n" for line in lines),
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
            env={
                "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                "HOME": tmp,
                "CA_HOME": f"{tmp}/ca",
                "BLENDER_BIN": str(fake),
            },
            cwd=tmp,
        )
        assert connections(plugin) == 0
    replies = {r["id"]: r for r in map(json.loads, proc.stdout.splitlines())}
    names = [t["name"] for t in replies[2]["result"]["tools"]]
    assert names == [*TOOL_NAMES, *LOCAL_TOOLS, *MEMORY_TOOLS]
    ran = replies[3]["result"]
    assert ran.get("isError", False) is False
    assert json.loads(ran["content"][0]["text"])["json_output"] == {"hello": "world"}
    assert replies[4]["result"]["isError"] is True
    assert replies[4]["result"]["content"][0]["text"].startswith("Error executing tool inspect_blend")
