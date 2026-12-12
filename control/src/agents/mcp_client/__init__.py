"""Coding Assistants as a stdio MCP client (``crates/hub/src/mcp/client.rs``).

Each call spawns the server fresh: ``initialize`` (id 1), ``notifications/initialized``, then
one request (id 2); stdin is closed after the request. The server runs in its own session, and
its whole process group is killed and the child reaped once the answer is in, on a timeout, or
on any error (Rust kills only the child). Messages are written Content-Length framed with
a trailing newline (the TypeScript SDK and NDJSON readers both accept that); replies are read in
either framing.

Failures are ``JobError``: 504 for a timeout, 502 for everything else, with Rust's texts. The
child gets this process's environment plus ``extra_env``; ``extra_env`` values never appear in
an error. ``invoke`` holds the workspace-level commands.
"""

from __future__ import annotations

import os
import signal
import subprocess
import threading
import unicodedata
from collections.abc import Callable, Mapping
from typing import BinaryIO, NamedTuple, TypeVar

from src.agents import serde_json
from src.agents.mcp_config import McpServerEntry
from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim
from src.agents.sync.errors import io_text
from src.shared.errors import JobError

T = TypeVar("T")

INIT_TIMEOUT = 30.0
CALL_TIMEOUT = 45.0
CLIENT_NAME = "coding-assistants"
CLIENT_VERSION = "0.1.0"  # the hub crate's CARGO_PKG_VERSION
PROTOCOL = "2024-11-05"
MAX_MESSAGES = 200
FAILED = 502
TIMED_OUT = 504
_CHUNK = 1 << 20


class McpCallResult(NamedTuple):
    is_error: bool
    text: str

    def to_json(self) -> dict:
        return {"is_error": self.is_error, "text": self.text}


def _fail(message: str) -> JobError:
    return JobError(message, FAILED)


# ---------------------------------------------------------------------------- framing


def rust_debug(text: str) -> str:
    """``format!("{:?}", s)`` for a ``&str``."""
    out = ['"']
    for ch in text:
        if ch in '"\\':
            out.append("\\" + ch)
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\0":
            out.append("\\0")
        elif unicodedata.category(ch) in ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp", "Mn", "Me") and ch != " ":
            out.append(f"\\u{{{ord(ch):x}}}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def _parse_usize(text: str) -> int | None:
    digits = text[1:] if text.startswith("+") else text
    if not digits or not all("0" <= c <= "9" for c in digits):
        return None
    value = int(digits)
    return value if value < 2**64 else None


def write_message(out: BinaryIO, value: object) -> None:
    body = to_compact(value).encode("utf-8")
    try:
        out.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body + b"\n")
        out.flush()
    except OSError as err:
        raise _fail(f"write MCP message: {io_text(err)}") from None


def _line(reader: BinaryIO, what: str) -> str | None:
    try:
        raw = reader.readline()
    except OSError as err:
        raise _fail(f"read MCP {what}: {io_text(err)}") from None
    if not raw:
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise _fail(f"read MCP {what}: stream did not contain valid UTF-8") from None


def read_message(reader: BinaryIO) -> object:
    """One message, Content-Length framed or one JSON object per line."""
    while True:
        line = _line(reader, "stream")
        if line is None:
            raise _fail("MCP server closed stdout before answering")
        trimmed = trim(line)
        if not trimmed:
            continue
        if trimmed.startswith("Content-Length:"):
            rest = trimmed[len("Content-Length:"):]
            length = _parse_usize(trim(rest))
            if length is None:
                raise _fail(f"invalid Content-Length {rust_debug(rest)}")
            while True:
                header = _line(reader, "headers")
                if header is None or not trim(header):
                    break
            body = bytearray()
            try:
                while len(body) < length:
                    chunk = reader.read(min(_CHUNK, length - len(body)))
                    if not chunk:
                        raise _fail("read MCP body: failed to fill whole buffer")
                    body += chunk
            except OSError as err:
                raise _fail(f"read MCP body: {io_text(err)}") from None
            try:
                return serde_json.loads_bytes(bytes(body))
            except ValueError as err:
                raise _fail(f"parse MCP body: {err}") from None
        if trimmed.startswith("{"):
            try:
                return serde_json.loads(trimmed)
            except ValueError as err:
                raise _fail(f"parse MCP line: {err}") from None


def _id_is(value: object, wanted: int) -> bool:
    """serde ``Value`` equality with ``Value::from(i64)``: an integer, not a bool or a float."""
    return isinstance(value, int) and not isinstance(value, bool) and value == wanted


def wait_for_id(reader: BinaryIO, wanted: int) -> dict:
    """Skip notifications and other ids; an ``error`` member (even null) is a failure."""
    for _ in range(MAX_MESSAGES):
        value = read_message(reader)
        if isinstance(value, dict) and "id" in value and _id_is(value["id"], wanted):
            if "error" in value:
                error = value["error"]
                message = error.get("message") if isinstance(error, dict) else None
                raise _fail(message if isinstance(message, str) else "MCP request failed")
            return value
    raise _fail("MCP server sent no matching response")


# ---------------------------------------------------------------------------- results


def parse_tools(result: object) -> list[dict]:
    """``McpTool`` rows: ``{name, description, inputSchema}``; a nameless tool is skipped."""
    tools = result.get("tools") if isinstance(result, dict) else None
    if not isinstance(tools, list):
        raise _fail("MCP tools/list returned no tools array")
    out = []
    for item in tools:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            continue
        description = item.get("description")
        out.append({
            "name": item["name"],
            "description": description if isinstance(description, str) else None,
            "inputSchema": item["inputSchema"] if "inputSchema" in item else {"type": "object", "properties": {}},
        })
    return out


def call_result_from(result: object) -> McpCallResult:
    """Text parts joined by newlines; with none, the whole result as compact JSON."""
    obj = result if isinstance(result, dict) else {}
    is_error = obj.get("isError") is True
    content = obj.get("content")
    text = ""
    if isinstance(content, list):
        parts = []
        for part in content:
            kind = part.get("type") if isinstance(part, dict) else None
            kind = kind if isinstance(kind, str) else "text"
            value = part.get("text") if isinstance(part, dict) else None
            if kind == "text" and isinstance(value, str):
                parts.append(value)
        text = "\n".join(parts)
    return McpCallResult(is_error, text or to_compact(result))


# ---------------------------------------------------------------------------- the round trip


def _spawn(entry: McpServerEntry, extra_env: Mapping[str, str]) -> subprocess.Popen:
    if entry.url is not None:
        raise _fail("remote MCP servers are used by the agent CLIs, not by this app")
    if not trim(entry.command):
        raise _fail("MCP server command is empty")
    env = dict(os.environ)
    env.update(extra_env)
    try:
        return subprocess.Popen([entry.command, *entry.args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, env=env, start_new_session=True)
    except OSError as err:
        raise _fail(f"failed to spawn `{entry.command}`: {io_text(err)}") from None
    except ValueError:  # a NUL in an argument or an environment value; the value is not echoed
        raise _fail(f"failed to spawn `{entry.command}`: nul byte found in provided data") from None


def _within(timeout: float, work: Callable[[], T]) -> tuple[threading.Thread | None, T | None]:
    """Run ``work`` on a helper thread. On a timeout the still-running thread comes back (and no
    value); the caller kills the child, which ends the read once the pipe closes."""
    box: dict[str, object] = {}

    def run() -> None:
        try:
            box["value"] = work()
        except BaseException as err:  # noqa: BLE001 — handed back to the caller's thread
            box["error"] = err

    thread = threading.Thread(target=run, name="mcp-client-read", daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        return (thread, None)
    if "error" in box:
        raise box["error"]  # type: ignore[misc]
    return (None, box.get("value"))  # type: ignore[return-value]


def roundtrip(entry: McpServerEntry, extra_env: Mapping[str, str], timeout: float, request: dict,
              expect_id: int) -> dict:
    child = _spawn(entry, extra_env)
    reader: threading.Thread | None = None
    try:
        assert child.stdin is not None and child.stdout is not None
        write_message(child.stdin, {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": PROTOCOL, "capabilities": {},
                       "clientInfo": {"name": CLIENT_NAME, "version": CLIENT_VERSION}},
        })
        reader, _ = _within(timeout, lambda: wait_for_id(child.stdout, 1))
        if reader is not None:
            raise JobError(f"`{entry.command}` did not complete MCP initialize within {int(timeout)}s", TIMED_OUT)
        write_message(child.stdin, {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
        write_message(child.stdin, request)
        try:
            child.stdin.close()
        except OSError:
            pass
        reader, response = _within(timeout, lambda: wait_for_id(child.stdout, expect_id))
        if reader is not None:
            raise JobError(f"`{entry.command}` did not answer within {int(timeout)}s", TIMED_OUT)
        return response  # type: ignore[return-value]
    finally:
        _reap(child, reader)


def _reap(child: subprocess.Popen, reader: threading.Thread | None) -> None:
    """Kill the server's process group (``npx`` and ``docker`` leave a grandchild holding the
    pipe), reap the child, and close the pipes. ``stdout`` stays open while a timed-out reader
    may still be blocked on it: closing it would wait for that reader."""
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except OSError:
        try:
            child.kill()
        except OSError:
            pass
    try:
        child.wait(timeout=10)
    except subprocess.TimeoutExpired:
        pass
    streams = [child.stdin] if reader is not None and reader.is_alive() else [child.stdin, child.stdout]
    for stream in streams:
        try:
            if stream is not None:
                stream.close()
        except OSError:
            pass


def list_tools(entry: McpServerEntry, extra_env: Mapping[str, str], timeout: float = INIT_TIMEOUT) -> list[dict]:
    response = roundtrip(entry, extra_env, timeout,
                         {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}, 2)
    return parse_tools(response.get("result"))


def call_tool(entry: McpServerEntry, extra_env: Mapping[str, str], name: str, arguments: object,
              timeout: float = CALL_TIMEOUT) -> McpCallResult:
    response = roundtrip(entry, extra_env, timeout,
                         {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                          "params": {"name": name, "arguments": arguments}}, 2)
    return call_result_from(response.get("result"))
