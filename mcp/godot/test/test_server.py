"""The Python godot bridge against transcripts recorded from the Rust one."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import pytest

import scenarios
from constants import DEFAULT_PORT, GATED_TOOL, MEMORY_TOOLS, TOOL_NAMES
from mcp_bridge.testing import (
    INITIALIZE,
    INITIALIZED,
    Scenario,
    comparable,
    load_fixture,
    python_command,
    run_scenario,
)
from server import build

SERVER_DIR = Path(__file__).resolve().parents[1]
SERVER_PY = SERVER_DIR / "src" / "server.py"


@pytest.mark.parametrize("scenario", scenarios.SCENARIOS, ids=lambda s: s.name)
def test_transcript_matches_rust(scenario: Scenario) -> None:
    expected = comparable(load_fixture(SERVER_DIR, scenario))
    actual = comparable(run_scenario(python_command(SERVER_PY), scenario))
    assert actual == expected


def test_tool_names_match_the_rust_list() -> None:
    listed = load_fixture(SERVER_DIR, scenarios.SCENARIOS[0])["steps"][1]["response"]
    names = [tool["name"] for tool in listed["result"]["tools"]]
    assert names == [*TOOL_NAMES, *MEMORY_TOOLS]
    gated = load_fixture(SERVER_DIR, scenarios.SCENARIOS[1])["steps"][1]["response"]
    assert gated["result"]["tools"][len(TOOL_NAMES)]["name"] == GATED_TOOL


def test_gated_tool_is_refused_before_the_link() -> None:
    provider = build(["--port", "1"]).provider.provider
    text, is_error = provider.call(GATED_TOOL, {"code": "print(1)"})
    assert is_error
    assert "--allow-run-script" in text


def test_defaults_match_the_plugin() -> None:
    """Port 9767 is the plugin's PORT constant; the gate is off unless asked for."""
    provider = build([]).provider.provider
    assert DEFAULT_PORT == 9767
    assert provider.link.port == 9767
    assert not provider.allow_gated
    assert build(["--allow-run-script"]).provider.provider.allow_gated


def test_piped_requests_are_all_answered_in_order_before_eof() -> None:
    """A slow plugin call, then two quick ones, then EOF at once (Rust answers all, in order)."""
    plugin = socket.socket()
    plugin.bind(("127.0.0.1", 0))
    plugin.listen(1)

    def serve() -> None:
        conn, _ = plugin.accept()
        with conn:
            conn.recv(65536)
            time.sleep(0.5)
            conn.sendall(b'{"ok":true,"result":"slow"}\n')

    threading.Thread(target=serve, daemon=True).start()
    lines = [
        {"jsonrpc": "2.0", "id": 1, **INITIALIZE},
        {"jsonrpc": "2.0", **INITIALIZED},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "list_nodes"}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope"}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "remember", "arguments": {}}},
    ]
    with plugin, tempfile.TemporaryDirectory(prefix="ca-mcp-") as tmp:
        proc = subprocess.run(
            [*python_command(SERVER_PY), "--port", str(plugin.getsockname()[1])],
            input="".join(json.dumps(line) + "\n" for line in lines),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "CA_HOME": f"{tmp}/ca"},
            cwd=tmp,
        )
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert [reply["id"] for reply in replies] == [1, 2, 3, 4]
    assert replies[1]["result"]["content"][0]["text"] == "slow"
    assert replies[2]["error"]["code"] == -32601
    assert replies[3]["result"]["isError"] is True
