"""The Python krita bridge against transcripts recorded from the Rust one."""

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
from constants import GATED_TOOL, MEMORY_TOOLS, SERVER_NAME, TOOL_NAMES
from app_link import LinkError
from link_provider import LinkProvider
from testing import (
    INITIALIZE,
    INITIALIZED,
    Scenario,
    comparable,
    load_fixture,
    python_command,
    run_scenario,
)
from server import GATE, build
from tools import TOOLS

LOCAL_TOOLS = [
    "health",
    "krita_info",
    "inspect_kra",
    "extract_kra_merged",
    "export_image",
    "create_kra_from_layers",
    "list_krita_presets",
    "batch_export",
]

SERVER_DIR = Path(__file__).resolve().parents[1]
SERVER_PY = SERVER_DIR / "src" / "server.py"


def without_local_tools(transcript: dict) -> dict:
    """Drop the in-process tools from every tools/list reply.

    The Rust lists no longer equal ours by design (Rogue Play's tools were merged in), so
    what is left must equal the recording: the Rust tools, unchanged and in order.
    """
    for step in transcript["steps"]:
        result = (step["response"] or {}).get("result")
        if isinstance(result, dict) and isinstance(result.get("tools"), list):
            result["tools"] = [t for t in result["tools"] if t["name"] not in LOCAL_TOOLS]
    return transcript


@pytest.mark.parametrize("scenario", scenarios.SCENARIOS, ids=lambda s: s.name)
def test_transcript_matches_rust(scenario: Scenario) -> None:
    expected = comparable(load_fixture(SERVER_DIR, scenario))
    actual = comparable(without_local_tools(run_scenario(python_command(SERVER_PY), scenario)))
    assert actual == expected


def test_tool_names_match_the_rust_list_then_the_local_tools() -> None:
    """Rust tools first, unchanged and in order; Rogue Play's tools next; then the memory tools."""
    listed = load_fixture(SERVER_DIR, scenarios.SCENARIOS[0])["steps"][1]["response"]
    rust = listed["result"]["tools"]
    assert [tool["name"] for tool in rust] == [*TOOL_NAMES, *MEMORY_TOOLS]
    gated = load_fixture(SERVER_DIR, scenarios.SCENARIOS[1])["steps"][1]["response"]
    rust_gated = gated["result"]["tools"]
    assert rust_gated[len(TOOL_NAMES)]["name"] == GATED_TOOL

    ours = build(["--port", "1"]).provider.tools()
    assert ours[: len(TOOL_NAMES)] == rust[: len(TOOL_NAMES)]
    assert [t["name"] for t in ours] == [*TOOL_NAMES, *LOCAL_TOOLS, *MEMORY_TOOLS]
    assert ours[-len(MEMORY_TOOLS) :] == rust[-len(MEMORY_TOOLS) :]

    ours_gated = build(["--port", "1", "--allow-run-python"]).provider.tools()
    assert ours_gated[: len(TOOL_NAMES) + 1] == rust_gated[: len(TOOL_NAMES) + 1]
    assert [t["name"] for t in ours_gated] == [*TOOL_NAMES, GATED_TOOL, *LOCAL_TOOLS, *MEMORY_TOOLS]
    assert ours_gated[-len(MEMORY_TOOLS) :] == rust_gated[-len(MEMORY_TOOLS) :]


class FakeLink:
    """Records requests; answers with ``reply`` (a value or a ``LinkError`` to raise)."""

    def __init__(self, reply: object = None) -> None:
        self.reply = reply
        self.requests: list[tuple[str, object]] = []

    def request(self, op: str, args: object) -> object:
        self.requests.append((op, args))
        if isinstance(self.reply, LinkError):
            raise self.reply
        return self.reply


def _provider(link: FakeLink, allow: bool) -> LinkProvider:
    return LinkProvider(SERVER_NAME, "0.1.0", TOOLS, GATE, link, allow)


def test_server_identity_and_gated_run_python() -> None:
    """Rust test server_identity_and_gated_run_python."""
    off, on = _provider(FakeLink(), False), _provider(FakeLink(), True)
    assert off.server_name == "coding-assistants-mcp-krita"
    assert GATED_TOOL not in [tool["name"] for tool in off.tools()]
    assert GATED_TOOL in [tool["name"] for tool in on.tools()]


def test_export_forwards_the_path_and_returns_text() -> None:
    """Rust test export_forwards_the_path_and_returns_text."""
    link = FakeLink({"exported": "/tmp/out.png"})
    text, is_error = _provider(link, False).call("export_document", {"path": "/tmp/out.png"})
    assert not is_error
    assert link.requests == [("export_document", {"path": "/tmp/out.png"})]
    assert "/tmp/out.png" in text


def test_plugin_errors_become_tool_errors() -> None:
    """Rust test plugin_errors_become_tool_errors."""
    text, is_error = _provider(FakeLink(LinkError("no active document")), False).call("list_layers", {})
    assert is_error
    assert text == "no active document"


def test_gated_run_python_never_reaches_the_link() -> None:
    """Rust test gated_run_python_never_reaches_the_link."""
    link = FakeLink()
    text, is_error = _provider(link, False).call("run_python", {"code": "1"})
    assert is_error
    assert "--allow-run-python" in text
    assert link.requests == []


def test_gated_tool_is_refused_before_the_link() -> None:
    provider = build(["--port", "1"]).provider.provider
    text, is_error = provider.call(GATED_TOOL, {"code": "result = 1"})
    assert is_error
    assert "--allow-run-python" in text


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
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "list_layers"}},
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
