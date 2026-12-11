"""Unit tests for the shared bridge helpers (no server process, no app)."""

from __future__ import annotations

import socket
import threading

import pytest

from mcp_bridge import app_link, serde_text
from mcp_bridge.app_link import LinkError, TcpAppLink, parse_response, result_to_text
from mcp_bridge.memory import Memory, MemoryTools, clean_workspace
from mcp_bridge.server import parse_port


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


def test_default_memory_store_reports_unavailable() -> None:
    text, is_error = MemoryTools("unity", None).call("remember", {"body": "x"})
    assert is_error and text.startswith("could not remember: memory store unavailable: ")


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
