"""The Python blender bridge against transcripts recorded from the Rust one."""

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
from constants import GATED_TOOL, MEMORY_TOOLS, SERVER_NAME, SERVER_VERSION, TOOL_NAMES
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
    "blender_info",
    "inspect_blend",
    "export_glb",
    "render_preview",
    "run_blender_script",
    "create_primitive_scene",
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
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "list_objects"}},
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


class FakeLink:
    """Records every request; ``reply`` returns the result or raises ``LinkError``."""

    def __init__(self, reply) -> None:
        self.reply = reply
        self.requests: list[tuple[str, object]] = []

    def request(self, op: str, args: object) -> object:
        self.requests.append((op, args))
        return self.reply(op, args)


def provider(link: FakeLink, allow: bool) -> LinkProvider:
    return LinkProvider(SERVER_NAME, SERVER_VERSION, TOOLS, GATE, link, allow)


# Rust test: base_tools_are_always_present_run_python_is_gated
def test_base_tools_are_always_present_run_python_is_gated() -> None:
    closed = [t["name"] for t in provider(FakeLink(lambda *_: None), False).tools()]
    assert "create_primitive" in closed
    assert GATED_TOOL not in closed
    opened = [t["name"] for t in provider(FakeLink(lambda *_: None), True).tools()]
    assert opened == [*TOOL_NAMES, GATED_TOOL]


# Rust test: call_forwards_op_and_stringifies_result
def test_call_forwards_op_and_stringifies_result() -> None:
    link = FakeLink(lambda op, args: {"name": "Cube.001"})
    arguments = {"kind": "cube", "location": [1, 2, 3]}
    text, is_error = provider(link, False).call("create_primitive", arguments)
    assert not is_error
    assert "Cube.001" in text
    assert link.requests == [("create_primitive", arguments)]


# Rust test: call_surfaces_addon_errors_as_tool_errors
def test_call_surfaces_addon_errors_as_tool_errors() -> None:
    def refuse(op: str, args: object) -> object:
        raise LinkError("object 'Ghost' not found")

    text, is_error = provider(FakeLink(refuse), False).call("delete_object", {"name": "Ghost"})
    assert is_error
    assert text == "object 'Ghost' not found"


# Rust test: run_python_is_refused_when_gated_without_hitting_the_link
def test_run_python_is_refused_when_gated_without_hitting_the_link() -> None:
    link = FakeLink(lambda *_: pytest.fail("link must not be called when run_python is gated"))
    text, is_error = provider(link, False).call("run_python", {"code": "print(1)"})
    assert is_error
    assert "--allow-run-python" in text
    assert link.requests == []


# Rust test: run_python_reaches_the_link_when_allowed
def test_run_python_reaches_the_link_when_allowed() -> None:
    link = FakeLink(lambda op, args: "1\n")
    text, is_error = provider(link, True).call("run_python", {"code": "print(1)"})
    assert not is_error
    assert text == "1\n"
    assert link.requests == [("run_python", {"code": "print(1)"})]


# Rust test: memory_tools_remember_and_recall_only_blender_memories, over a temp hub.
def test_memory_tools_are_listed_and_scoped_to_blender() -> None:
    server = build(["--workspace", "/project"])
    names = [tool["name"] for tool in server.provider.tools()]
    assert names == [*TOOL_NAMES, *LOCAL_TOOLS, *MEMORY_TOOLS]
    assert server.provider.memory.tool == "blender"
    assert server.provider.memory.workspace == "/project"
    text, is_error = server.provider.call("remember", {"body": "Use collections for scene groups"})
    assert not is_error and text.endswith("(workspace)")
