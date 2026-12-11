"""The Python opentoonz bridge against transcripts recorded from the Rust one."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path

import pytest

import scenarios
from constants import MEMORY_TOOLS, TOOL_NAMES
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


def _fixture(name: str) -> dict:
    return load_fixture(SERVER_DIR, next(s for s in scenarios.SCENARIOS if s.name == name))


@pytest.mark.parametrize("scenario", scenarios.SCENARIOS, ids=lambda s: s.name)
def test_transcript_matches_rust(scenario: Scenario) -> None:
    expected = comparable(load_fixture(SERVER_DIR, scenario))
    actual = comparable(run_scenario(python_command(SERVER_PY), scenario))
    assert actual == expected


def test_every_fixture_has_a_scenario() -> None:
    recorded = {path.stem for path in (SERVER_DIR / "test" / "fixtures" / "rust").glob("*.json")}
    assert recorded == {scenario.name for scenario in scenarios.SCENARIOS}


# Rust test: tools_list_is_just_the_two (plus the two memory tools the bundle adds).
def test_tool_names_match_the_rust_list() -> None:
    listed = _fixture("tools_list")["steps"][1]["response"]
    assert [tool["name"] for tool in listed["result"]["tools"]] == [*TOOL_NAMES, *MEMORY_TOOLS]


def test_render_is_listed_with_and_without_the_flag() -> None:
    plain = _fixture("tools_list")["steps"][1]["response"]
    flagged = _fixture("tools_list_gated")["steps"][1]["response"]
    assert plain["result"] == flagged["result"]
    assert build([]).provider.provider.tools() == build(["--allow-render"]).provider.provider.tools()


# Rust test: render_is_refused_unless_allowed.
def test_render_is_refused_before_anything_runs() -> None:
    provider = build(["--opentoonz", "/nonexistent/opentoonz"]).provider.provider
    text, is_error = provider.call("render", {"args": ["-render", "/x/a.tnz"]})
    assert is_error
    assert "--allow-render" in text


def test_render_without_the_flag_does_not_start_the_binary(tmp_path: Path) -> None:
    marker = tmp_path / "ran"
    script = tmp_path / "opentoonz"
    script.write_text(f"#!/bin/sh\ntouch {marker}\n", encoding="utf-8")
    script.chmod(0o755)
    provider = build(["--opentoonz", str(script)]).provider.provider
    assert provider.call("render", {"args": []})[1] is True
    assert not marker.exists()
    allowed = build(["--opentoonz", str(script), "--allow-render"]).provider.provider
    assert allowed.call("render", {"args": []})[1] is False
    assert marker.exists()


def test_no_socket_flag_is_accepted() -> None:
    """This server has no ``--port``; Rust warns about it like any unknown argument."""
    fixture = _fixture("argv_port_is_unknown")
    assert fixture["stderr"][0] == "ignoring unknown argument --port"


def test_piped_stdin_is_not_given_to_the_binary() -> None:
    """The child gets /dev/null, so it cannot read the MCP request stream."""
    with tempfile.TemporaryDirectory(prefix="ca-mcp-") as tmp:
        script = Path(tmp) / "opentoonz"
        script.write_text("#!/bin/sh\ncat | wc -c\n", encoding="utf-8")
        script.chmod(0o755)
        lines = [
            {"jsonrpc": "2.0", "id": 1, **INITIALIZE},
            {"jsonrpc": "2.0", **INITIALIZED},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "render", "arguments": {"args": []}}},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
        ]
        proc = subprocess.run(
            [*python_command(SERVER_PY), "--opentoonz", str(script), "--allow-render"],
            input="".join(json.dumps(line) + "\n" for line in lines),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "CA_HOME": f"{tmp}/ca"},
            cwd=tmp,
        )
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert [reply["id"] for reply in replies] == [1, 2, 3]
    assert json.loads(replies[1]["result"]["content"][0]["text"])["stdout"] == "0"


def test_render_stops_at_the_time_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import link

    script = tmp_path / "slow.sh"
    script.write_text("#!/bin/sh\nexec sleep 30\n", encoding="utf-8")
    script.chmod(0o755)
    monkeypatch.setattr(link, "RUN_TIMEOUT_SECS", 1)
    provider = build(["--opentoonz", str(script), "--allow-render"]).provider.provider
    text, is_error = provider.call("render", {"args": []})
    assert is_error is True
    assert text == f"OpenToonz did not finish within 1s: {script}"
