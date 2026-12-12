"""Rogue Play's tools inside the krita server: listing, order, routing, schemas, errors."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import zipfile
from pathlib import Path

import pytest
from PIL import Image

import serde_text
import project_server
from server import build
from test_server import LOCAL_TOOLS, SERVER_PY
from testing import INITIALIZE, INITIALIZED, python_command
from constants import GATED_TOOL, MEMORY_TOOLS, TOOL_NAMES


def provider(*argv: str):
    return build(["--port", "1", *argv]).provider.provider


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


def test_tool_list_is_live_link_then_rp_then_memory() -> None:
    names = [t["name"] for t in build(["--port", "1"]).provider.tools()]
    assert names == [*TOOL_NAMES, *LOCAL_TOOLS, *MEMORY_TOOLS]
    gated = [t["name"] for t in build(["--port", "1", "--allow-run-python"]).provider.tools()]
    assert gated == [*TOOL_NAMES, GATED_TOOL, *LOCAL_TOOLS, *MEMORY_TOOLS]
    assert len(set(gated)) == len(gated)
    assert LOCAL_TOOLS == list(project_server.TOOL_NAMES)


def test_local_schemas_are_what_rp_fastmcp_advertises() -> None:
    listed = {t["name"]: t for t in provider().tools()}
    for name in LOCAL_TOOLS:
        assert set(listed[name]) == {"name", "description", "inputSchema"}
        assert listed[name]["description"]
        assert listed[name]["inputSchema"]["type"] == "object"
    assert listed["health"]["inputSchema"]["properties"] == {}
    inspect = listed["inspect_kra"]["inputSchema"]
    assert inspect["required"] == ["kra_path"]
    export = listed["export_image"]["inputSchema"]
    assert export["required"] == ["input_path", "output_path"]
    assert export["properties"]["timeout_seconds"]["default"] == 120
    assert export["properties"]["allow_overwrite_locked"]["default"] is False
    create = listed["create_kra_from_layers"]["inputSchema"]
    assert create["required"] == ["output_path", "layers"]
    assert create["properties"]["dpi"]["default"] == 72
    assert listed["batch_export"]["inputSchema"]["properties"]["glob_pattern"]["default"] == "*.kra"
    assert listed["list_krita_presets"]["inputSchema"]["properties"]["limit"]["default"] == 100
    assert listed["inspect_kra"]["description"].startswith("Inspect a .kra archive purely in Python")


def test_a_local_tool_runs_through_the_server_tool_call_path(tmp_path: Path) -> None:
    """create_kra_from_layers then inspect_kra, with no plugin listening at all."""
    plugin = listening_socket()
    with plugin:
        local = provider()
        png = tmp_path / "base.png"
        Image.new("RGBA", (8, 6), (10, 20, 30, 255)).save(png)
        kra = tmp_path / "doc.kra"
        text, is_error = local.call(
            "create_kra_from_layers",
            {"output_path": str(kra), "layers": [{"path": str(png), "name": "Base"}]},
        )
        assert not is_error
        made = json.loads(text)
        assert made["ok"] is True and made["layer_count"] == 1
        with zipfile.ZipFile(kra) as zf:
            assert zf.read("mimetype") == b"application/x-krita"
        text, is_error = local.call("inspect_kra", {"kra_path": str(kra)})
        assert not is_error
        assert json.loads(text)["ok"] is True
        assert connections(plugin) == 0


def test_a_link_call_is_still_sent_to_the_plugin() -> None:
    plugin = socket.socket()
    plugin.bind(("127.0.0.1", 0))
    plugin.listen(1)
    received: list[bytes] = []

    import threading

    def serve() -> None:
        conn, _ = plugin.accept()
        with conn:
            received.append(conn.recv(65536))
            conn.sendall(b'{"ok":true,"result":"from the plugin"}\n')

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    with plugin:
        text, is_error = build(["--port", str(plugin.getsockname()[1])]).provider.provider.call(
            "list_layers", {}
        )
        thread.join(5)
    assert (text, is_error) == ("from the plugin", False)
    assert received == [b'{"args":{},"op":"list_layers"}\n']


def test_local_reply_text_is_serde_style_json(tmp_path: Path) -> None:
    text, is_error = provider().call("inspect_kra", {"kra_path": str(tmp_path / "missing.kra")})
    assert not is_error  # RP tools report failure inside the result, as in RP
    value = json.loads(text)
    assert value["ok"] is False
    assert text == serde_text.dumps_pretty(serde_text.loads(text))


def test_bad_arguments_are_a_tool_error_with_the_message_only() -> None:
    local = provider()
    for name, arguments in [
        ("inspect_kra", {}),
        ("inspect_kra", {"kra_path": 5}),
        ("export_image", {"input_path": "a.kra"}),
        ("inspect_kra", [1]),
    ]:
        text, is_error = local.call(name, arguments)
        assert is_error, (name, arguments)
        assert "Traceback" not in text and text
    text, _ = local.call("inspect_kra", {})
    assert text.startswith("Error executing tool inspect_kra")


def test_exceptions_inside_a_tool_are_a_tool_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def explode(_: str) -> dict:
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(project_server, "inspect_kra_impl", explode)
    text, is_error = provider().call("inspect_kra", {"kra_path": "x"})
    assert is_error
    assert "disk on fire" in text and "Traceback" not in text


def test_health_works_with_the_gate_closed_and_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A fake krita on a temp PATH answers --version; no real binary is started."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "krita"
    fake.write_text("#!/bin/sh\necho 'krita 9.9.9 (fake)'\n", encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.delenv("KRITA_BIN", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PATH", str(bin_dir))
    for argv in ([], ["--allow-run-python"]):
        for name in ("health", "krita_info"):
            text, is_error = provider(*argv).call(name, {})
            assert not is_error
            value = json.loads(text)
            assert value["ok"] is True and value["version"] == "krita 9.9.9 (fake)"
            assert value["binary"] == str(fake)


def test_export_runs_a_fake_krita_from_a_temp_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The process-running tool stays on and goes through the subprocess helper."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "krita"
    fake.write_text(
        "#!/bin/sh\n"
        'while [ $# -gt 0 ]; do case "$1" in --export-filename) out="$2"; shift;; esac; shift; done\n'
        'printf x > "$out"\n',
        encoding="utf-8",
    )
    fake.chmod(0o755)
    monkeypatch.setenv("KRITA_BIN", str(fake))
    src = tmp_path / "in.kra"
    src.write_bytes(b"not really a kra")
    out = tmp_path / "out.png"
    text, is_error = provider().call(
        "export_image", {"input_path": str(src), "output_path": str(out)}
    )
    assert not is_error
    assert out.read_bytes() == b"x"
    assert json.loads(text)["ok"] is True


def test_served_over_stdio_without_touching_the_plugin(tmp_path: Path) -> None:
    png = tmp_path / "l.png"
    Image.new("RGBA", (4, 4), (9, 9, 9, 255)).save(png)
    kra = tmp_path / "s.kra"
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
                "name": "create_kra_from_layers",
                "arguments": {"output_path": str(kra), "layers": [{"path": str(png)}]},
            },
        },
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "inspect_kra", "arguments": {}}},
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
    made = replies[3]["result"]
    assert made.get("isError", False) is False
    assert json.loads(made["content"][0]["text"])["layer_count"] == 1
    assert kra.is_file()
    assert replies[4]["result"]["isError"] is True
    assert replies[4]["result"]["content"][0]["text"].startswith("Error executing tool inspect_kra")
