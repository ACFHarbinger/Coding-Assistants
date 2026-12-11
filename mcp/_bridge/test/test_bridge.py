"""Unit tests for the shared bridge helpers (no server process, no app)."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import anyio
import pytest

from mcp_bridge import app_link, serde_de, serde_text
from mcp_bridge.app_link import LinkError, TcpAppLink, parse_response, result_to_text
from mcp_bridge.hub_memory import HubMemoryBackend
from mcp_bridge.memory import Memory, MemoryTools, clean_workspace
from mcp_bridge.server import parse_port
from mcp_bridge.transport import Lockstep


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (1.5, "1.5"),
        (120.0, "120.0"),
        (-0.0, "-0.0"),
        (0.00001, "0.00001"),
        (1e-7, "1e-7"),
        (1e15, "1000000000000000.0"),
        (1e16, "1e+16"),
        (1e21, "1e+21"),
        (1.2345e-9, "1.2345e-9"),
        (123456.789, "123456.789"),
    ],
)
def test_floats_print_like_serde_json(value: float, text: str) -> None:
    assert serde_text.format_float(value) == text


def test_json_text_sorts_keys_and_keeps_unicode() -> None:
    value = {"b": [1, 2.0, None], "a": {"é": True}, "e": {}, "l": []}
    assert serde_text.dumps(value) == '{"a":{"é":true},"b":[1,2.0,null],"e":{},"l":[]}'
    assert serde_text.dumps_pretty({"a": [], "b": [1]}) == '{\n  "a": [],\n  "b": [\n    1\n  ]\n}'


def test_loads_matches_serde_number_rules() -> None:
    assert serde_text.loads("99999999999999999999999") == 1e23
    assert serde_text.loads("18446744073709551615") == 2**64 - 1
    with pytest.raises(ValueError):
        serde_text.loads("NaN")


def test_loads_refuses_what_serde_refuses() -> None:
    assert serde_text.loads("-0") == 0.0 and str(serde_text.loads("[-0]")[0]) == "-0.0"
    assert serde_text.loads('"\\ud83d\\ude00"') == "\U0001f600"
    assert serde_text.loads("1e-400") == 0.0
    assert serde_text.loads("[" * 127 + "]" * 127) is not None
    for text in ("1e400", "-1e400", "1" + "0" * 400, '"\\ud800"', '{"\\udc00":1}',
                 "[" * 128 + "]" * 128, "[" * 5000 + "]" * 5000, "Infinity"):
        with pytest.raises(ValueError):
            serde_text.loads(text)
    assert serde_text.loads('{"a":1,"a":2}') == {"a": 2}


def test_loads_rounds_floats_like_serde_default_build() -> None:
    """serde_json without float_roundtrip multiplies by a power of ten."""
    assert serde_text.loads("56177372662379443e-3") == 56177372662379.44
    assert serde_text.loads("82030920993190390e24") == 8.2030920993190385e40
    assert serde_text.loads("184467440737095516161") == 1.844674407370955e20


def test_struct_skips_unknown_fields_unread() -> None:
    fields = [("a", serde_de.STRING), ("l", serde_de.STRING_LIST)]
    deep = "[" * 5000 + "]" * 5000
    text = '{"x":1e400,"y":"\\ud800","z":' + deep + ',"a":"v"}'
    assert serde_de.from_str_struct(text, "S", fields) == {"a": "v", "l": []}
    with pytest.raises(serde_de.SerdeError, match="missing field `a` at line 1 column 2"):
        serde_de.from_str_struct("{}", "S", fields)


def test_lossy_matches_path_display() -> None:
    assert serde_text.lossy("plain é") == "plain é"
    assert serde_text.lossy("bad\udcff.png") == "bad\ufffd.png"
    assert serde_text.lossy("x\ud800") == "x\ufffd"
    assert serde_text.io_error(ValueError("embedded null byte")) == serde_text.NUL_PATH


def test_debug_str_escapes_unprintable_like_rust() -> None:
    assert serde_text.debug_str("a\u200bb") == '"a\\u{200b}b"'
    assert serde_text.debug_str("e\u0301 x") == '"e\\u{301} x"'
    assert serde_text.debug_str("\x7f\x01") == '"\\u{7f}\\u{1}"'


def test_lockstep_forwards_only_what_rust_answers() -> None:
    lockstep = Lockstep()
    assert lockstep.forward("{bad") is None
    assert lockstep.forward("[1]") is None
    assert lockstep.forward('{"jsonrpc":"2.0","id":1,"method":"ping"}') is None
    assert lockstep.forward('{"jsonrpc":"2.0","method":"tools/call","params":{}}') is None
    assert lockstep.forward('{"jsonrpc":"2.0","id":null,"method":"tools/list"}') is None
    assert lockstep.forward('{"jsonrpc":"2.0","id":true,"method":"tools/list"}') is None
    message, request_id = lockstep.forward(
        '{"jsonrpc":"2.0","id":"a","method":"initialize","params":{"protocolVersion":"2099-01-01"}}'
    )
    assert request_id == "a" and message["params"]["protocolVersion"] == "2024-11-05"
    message, request_id = lockstep.forward(
        '{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"t","arguments":[18446744073709551616,-0]}}'
    )
    assert message["params"] == {"name": "t"}
    assert lockstep.arguments[7] == [1.8446744073709552e19, -0.0]
    message, _ = lockstep.forward('{"jsonrpc":"2.0","id":8,"method":"tools/call","params":{"name":5}}')
    assert message["params"] == {"name": ""}


class _Stdin:
    def __init__(self, lines: list[bytes]) -> None:
        self.lines = list(lines)

    async def readline(self) -> bytes:
        return self.lines.pop(0) if self.lines else b""


class _Stdout:
    def __init__(self) -> None:
        self.text = ""

    async def write(self, text: str) -> None:
        self.text += text

    async def flush(self) -> None:
        pass


def test_lockstep_waits_for_each_reply_and_stops_at_invalid_utf8() -> None:
    lockstep = Lockstep()
    sink = _Stdout()
    stdout = lockstep.watch(sink)
    stdin = _Stdin([
        b'{"jsonrpc":"2.0","id":1,"method":"initialize"}\n',
        b"\n",
        b'{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n',
        b'{"jsonrpc":"2.0","id":3,"method":"tools/list"}\xff\n',
        b'{"jsonrpc":"2.0","id":4,"method":"tools/list"}\n',
    ])
    seen: list[int] = []

    async def main() -> None:
        async with anyio.create_task_group() as tg:
            async for line in lockstep.lines(stdin):
                request_id = json.loads(line)["id"]
                seen.append(request_id)
                # The previous request was answered before this line was read.
                assert sink.text.count('"result"') == len(seen) - 1

                async def reply(request_id: int = request_id) -> None:
                    await anyio.sleep(0.05)
                    await stdout.write(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": {}}))
                    await stdout.flush()

                tg.start_soon(reply)

    anyio.run(main)
    assert seen == [1, 2]


def test_canonical_tells_ints_floats_and_bools_apart() -> None:
    assert serde_text.canonical({"a": 1}) != serde_text.canonical({"a": 1.0})
    assert serde_text.canonical(1) != serde_text.canonical(True)
    assert serde_text.canonical(0.0) == serde_text.canonical(-0.0)
    assert serde_text.canonical({"b": 1, "a": 2}) == serde_text.canonical({"a": 2, "b": 1})


def test_rust_trim_and_lines() -> None:
    assert serde_text.trim("　 x \t") == "x"
    assert serde_text.trim("\x1cx") == "\x1cx"
    assert serde_text.rust_lines("a\r\nb\n\nc") == ["a", "b", "", "c"]
    assert serde_text.rust_lines("a\n") == ["a"]
    assert serde_text.as_u64(True) is None and serde_text.as_u64(-1) is None
    assert serde_text.debug_str('a"b\n') == '"a\\"b\\n"'


def test_parse_response_and_result_text() -> None:
    assert parse_response('{"ok":true,"result":{"n":3}}') == {"n": 3}
    assert parse_response('{"ok":true}') is None
    for line, error in [
        ('{"ok":false,"error":"no active document"}', "no active document"),
        ('{"ok":false,"error":1}', "unspecified plugin error"),
        ('{"result":1}', "plugin response missing the `ok` field"),
        ("  ", "empty response from the plugin"),
    ]:
        with pytest.raises(LinkError, match=error):
            parse_response(line)
    assert result_to_text("hi") == "hi"
    assert result_to_text({"a": 1}) == '{\n  "a": 1\n}'


def _silent_plugin(reply: bytes | None) -> tuple[socket.socket, int]:
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(1)

    def serve() -> None:
        conn, _ = server.accept()
        with conn:
            conn.recv(65536)
            if reply is not None:
                conn.sendall(reply)
            else:
                conn.recv(65536)  # hold until the client gives up

    threading.Thread(target=serve, daemon=True).start()
    return server, server.getsockname()[1]


def test_tcp_link_read_timeout_reads_as_rust(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app_link, "IO_TIMEOUT", 0.2)
    server, port = _silent_plugin(None)
    with server, pytest.raises(LinkError) as caught:
        TcpAppLink(port, "Krita").request("ping", {})
    assert str(caught.value) == (
        "read from plugin failed: Resource temporarily unavailable (os error 11)"
    )


def test_tcp_link_rejects_invalid_utf8() -> None:
    server, port = _silent_plugin(b'{"ok":true,"result":"\xff"}\n')
    with server, pytest.raises(LinkError, match="did not contain valid UTF-8"):
        TcpAppLink(port, "Krita").request("ping", {})


class FakeStore:
    def __init__(self) -> None:
        self.saved: list[tuple] = []

    def remember(self, tool, scope, workspace, body, tags):  # noqa: ANN001, ANN201
        self.saved.append((tool, scope, workspace, body, tags))
        return "m-1"

    def recall(self, tool, workspace, query, limit):  # noqa: ANN001, ANN201
        if query == "none":
            return []
        return [Memory("m-1", None, "Keep drums on track 1", 0.0327869), Memory("m-2", "Mix", "b", 1.0)]


def test_memory_tools_format_like_rust() -> None:
    store = FakeStore()
    tools = MemoryTools("ableton", "/project", store)
    assert tools.call("remember", {"body": "Keep drums", "tags": ["mix"]}) == (
        "Remembered m-1 (workspace)",
        False,
    )
    assert store.saved == [("ableton", "workspace", "/project", "Keep drums", ["mix"])]
    assert tools.call("recall", {"query": "none"}) == ("No matching memories.", False)
    text, is_error = tools.call("recall", {"query": "drums", "limit": 2.5})
    assert not is_error
    assert text == "m-1 | (untitled) | 0.033\nKeep drums on track 1\n\nm-2 | Mix | 1.000\nb"
    assert MemoryTools("ableton", None, store).call("remember", {"body": "x"})[0].endswith("(global)")
    assert tools.call("other", {}) is None


def test_default_memory_store_is_the_hub(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CA_HOME", str(tmp_path / "ca"))
    tools = MemoryTools("unity", None)
    assert isinstance(tools.backend, HubMemoryBackend)
    text, is_error = tools.call("remember", {"body": "x"})
    assert not is_error and text.endswith("(global)")


def test_workspace_must_be_absolute(capsys: pytest.CaptureFixture[str]) -> None:
    assert clean_workspace("/abs") == "/abs"
    assert clean_workspace("   ") is None
    assert clean_workspace("rel") is None
    assert 'ignoring non-absolute MCP workspace path "rel"' in capsys.readouterr().err


def test_parse_port_matches_rust_u16_parsing(capsys: pytest.CaptureFixture[str]) -> None:
    assert parse_port("+80", 1) == 80
    assert parse_port("65535", 1) == 65535
    for bad in ("65536", " 80", "-1", "1_0", "", None, "١"):
        assert parse_port(bad, 9) == 9
    assert "--port needs a u16; using 9" in capsys.readouterr().err


def test_lockstep_hides_an_initialize_before_the_first_request() -> None:
    lockstep = Lockstep()
    sink = _Stdout()
    stdout = lockstep.watch(sink)
    stdin = _Stdin([b'{"jsonrpc":"2.0","id":5,"method":"tools/list"}\n'])
    sent: list[dict] = []

    async def main() -> None:
        async with anyio.create_task_group() as tg:
            async for line in lockstep.lines(stdin):
                message = json.loads(line)
                sent.append(message)

                async def reply(request_id=message["id"]) -> None:  # noqa: ANN001
                    await stdout.write(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": {}}))
                    await stdout.flush()

                tg.start_soon(reply)

    anyio.run(main)
    assert [m["method"] for m in sent] == ["initialize", "tools/list"]
    assert [json.loads(line)["id"] for line in sink.text.replace("}{", "}\n{").splitlines()] == [5]


_RAISING_SERVER = """
import sys
sys.path.insert(0, sys.argv[1])
from mcp_bridge.server import BridgeServer

class Provider:
    server_name = "probe"
    version = "0"

    def tools(self):
        schema = {"type": "object"}
        return [{"name": n, "description": n, "inputSchema": schema} for n in ("boom", "odd", "echo")]

    def call(self, name, arguments):
        if name == "boom":
            raise ValueError("embedded null byte")
        if name == "odd":
            return "bad\\udcff.png \\ud800", False
        return repr(arguments), False

BridgeServer(Provider()).run(transport="stdio")
"""


def test_server_survives_provider_exceptions_and_unencodable_text() -> None:
    src = str(Path(__file__).resolve().parents[1] / "src")
    lines = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "boom", "arguments": {}}},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "odd"}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "echo", "arguments": [1, -0]}},
    ]
    payload = "".join(json.dumps(line) + "\n" for line in lines)
    with tempfile.TemporaryDirectory(prefix="ca-mcp-") as tmp:
        proc = subprocess.run(
            [sys.executable, "-c", _RAISING_SERVER, src],
            input=payload.replace("[1, 0]", "[1, -0]"),
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "CA_HOME": f"{tmp}/ca"},
            cwd=tmp,
        )
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert [reply["id"] for reply in replies] == [1, 2, 3, 4]
    texts = [reply["result"]["content"][0]["text"] for reply in replies[1:]]
    assert texts == ["internal error: embedded null byte", "bad�.png �", "[1, -0.0]"]
    assert replies[1]["result"]["isError"] is True
