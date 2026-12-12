"""The stdio MCP client and the human-launched invoke commands.

Ported from ``crates/hub/src/mcp/client_tests.rs`` and ``src-tauri/src/commands/mcp_invoke.rs``
``tests``. Every server here is the fake in ``test_mcp_support.FAKE_SERVER`` on a temp ``PATH``.
"""

from __future__ import annotations

import io
import json
import os
import time
import unittest
from contextlib import redirect_stderr
from unittest import mock

from src.agents import mcp_client, secret
from src.agents.mcp_client import invoke
from src.agents.mcp_config import McpServerEntry, creative, registry
from src.agents.routes import mcp as family
from src.agents.store import open_hub
from src.agents.store.audit import list_audit_events
from src.shared.errors import JobError
from src.shared.request import Request
from test_mcp_support import McpEnv, sha256_text
from test_secret_support import needs_worker

SYNTHETIC_KEY = "synthetic-perplexity-key-41c2"


def _alive(pid: int) -> bool:
    """A process that exists and is not a zombie."""
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as handle:
            return handle.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def _stream(data: bytes) -> io.BufferedReader:
    return io.BufferedReader(io.BytesIO(data))


class FramingTest(unittest.TestCase):
    def test_parse_tools_keeps_name_description_and_schema(self) -> None:
        # client_tests.rs parse_tools_keeps_name_description_and_schema
        tools = mcp_client.parse_tools({"tools": [
            {"name": "perplexity_ask", "description": "Answer a question",
             "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}},
            {"name": "no_schema"}, {"name": 5}, "junk", {"name": "null_schema", "inputSchema": None}]})
        self.assertEqual([t["name"] for t in tools], ["perplexity_ask", "no_schema", "null_schema"])
        self.assertEqual(tools[0]["description"], "Answer a question")
        self.assertEqual(tools[0]["inputSchema"]["properties"]["query"]["type"], "string")
        self.assertEqual(tools[1], {"name": "no_schema", "description": None,
                                    "inputSchema": {"type": "object", "properties": {}}})
        self.assertIsNone(tools[2]["inputSchema"])
        for bad in (None, {}, {"tools": {}}):
            with self.assertRaises(JobError) as ctx:
                mcp_client.parse_tools(bad)
            self.assertEqual(str(ctx.exception), "MCP tools/list returned no tools array")

    def test_call_result_joins_text_parts_and_flags_tool_errors(self) -> None:
        # client_tests.rs call_result_joins_text_parts_and_flags_tool_errors
        ok = mcp_client.call_result_from({"content": [{"type": "text", "text": "hello"},
                                                      {"type": "image", "data": "xxxx"},
                                                      {"type": "text", "text": "world"}]})
        self.assertEqual(ok, mcp_client.McpCallResult(False, "hello\nworld"))
        err = mcp_client.call_result_from({"isError": True, "content": [{"type": "text", "text": "missing query"}]})
        self.assertEqual(err, mcp_client.McpCallResult(True, "missing query"))
        self.assertEqual(mcp_client.call_result_from({"content": [{"text": "typeless"}]}).text, "typeless")
        self.assertEqual(mcp_client.call_result_from({"z": 1, "content": [], "isError": 1}),
                         mcp_client.McpCallResult(False, '{"content":[],"isError":1,"z":1}'))
        self.assertEqual(mcp_client.call_result_from(None).text, "null")

    def test_read_message_accepts_ndjson_and_content_length(self) -> None:
        # client_tests.rs read_message_accepts_ndjson_and_content_length
        ndjson = b'{"jsonrpc":"2.0","id":1,"result":{"ok":true}}\n'
        self.assertEqual(mcp_client.read_message(_stream(ndjson))["id"], 1)
        framed = b'Content-Length: 24\r\n\r\n{"jsonrpc":"2.0","id":2}\n'
        self.assertEqual(mcp_client.read_message(_stream(framed))["id"], 2)
        noisy = b'\n  \nstarting up\nContent-Length: 8\r\nX-Other: 1\r\n\r\n{"id":3}'
        self.assertEqual(mcp_client.read_message(_stream(noisy)), {"id": 3})

    def test_read_message_errors_match_rust(self) -> None:
        cases = {
            b"": "MCP server closed stdout before answering",
            b"log line only\n": "MCP server closed stdout before answering",
            b"Content-Length: abc\r\n\r\n": 'invalid Content-Length " abc"',
            b"Content-Length: -1\r\n\r\n": 'invalid Content-Length " -1"',
            b"Content-Length: 10\r\n\r\n{}": "read MCP body: failed to fill whole buffer",
            b"Content-Length: 2\r\n\r\nno": "parse MCP body: ",
            b"{not json}\n": "parse MCP line: ",
            b"\xff\xfe\n": "read MCP stream: stream did not contain valid UTF-8",
        }
        for data, message in cases.items():
            with self.assertRaises(JobError) as ctx:
                mcp_client.read_message(_stream(data))
            self.assertTrue(str(ctx.exception).startswith(message), (data, str(ctx.exception)))
            self.assertEqual(ctx.exception.status, 502)
        self.assertEqual(mcp_client.read_message(_stream(b"Content-Length: +2\r\n\r\n{}")), {})

    def test_wait_for_id_skips_other_messages_and_reads_errors(self) -> None:
        stream = _stream(b'{"method":"note"}\n{"id":1.0}\n{"id":"1"}\n{"id":true}\n[1]\n{"id":1,"result":{}}\n')
        self.assertEqual(mcp_client.wait_for_id(stream, 1), {"id": 1, "result": {}})
        for line, message in ((b'{"id":2,"error":{"message":"boom"}}\n', "boom"),
                              (b'{"id":2,"error":null}\n', "MCP request failed"),
                              (b'{"id":2,"error":"text"}\n', "MCP request failed")):
            with self.assertRaises(JobError) as ctx:
                mcp_client.wait_for_id(_stream(line), 2)
            self.assertEqual(str(ctx.exception), message)
        with self.assertRaises(JobError) as ctx:
            mcp_client.wait_for_id(_stream(b'{"id":9}\n' * 200 + b'{"id":2}\n'), 2)
        self.assertEqual(str(ctx.exception), "MCP server sent no matching response")

    def test_write_message_frames_compact_json_with_a_trailing_newline(self) -> None:
        out = io.BytesIO()
        mcp_client.write_message(out, {"b": 1, "a": "é"})
        self.assertEqual(out.getvalue(), b'Content-Length: 16\r\n\r\n{"a":"\xc3\xa9","b":1}\n')


class SpawnTest(McpEnv):
    def entry(self, *args: str) -> McpServerEntry:
        return McpServerEntry("fake", str(self.fake_server("fake-mcp")), args)

    def test_spawn_lists_and_calls_a_stdio_server(self) -> None:
        # client_tests.rs spawn_lists_and_calls_a_stdio_server
        entry = self.entry()
        tools = mcp_client.list_tools(entry, {})
        self.assertEqual([t["name"] for t in tools], ["echo", "no_schema"])
        self.assertEqual(tools[0]["description"], "Echo text")
        result = mcp_client.call_tool(entry, {}, "echo", {"text": "pong"})
        self.assertEqual(result, mcp_client.McpCallResult(False, "pong"))
        self.assertEqual(mcp_client.call_tool(entry, {}, "image_only", {}).text,
                         '{"content":[{"data":"eA==","type":"image"}]}')

    def test_ndjson_replies_and_noise_are_read(self) -> None:
        for mode in ("ndjson", "noise"):
            os.environ["FAKE_MCP_MODE"] = mode
            self.assertEqual(mcp_client.call_tool(self.entry(), {}, "echo", {"text": mode}).text, mode)

    def test_spawn_failure_names_the_command(self) -> None:
        # client_tests.rs spawn_failure_names_the_command
        with self.assertRaises(JobError) as ctx:
            mcp_client.list_tools(McpServerEntry("missing", "ca-definitely-not-an-mcp-binary"), {})
        self.assertEqual(str(ctx.exception), "failed to spawn `ca-definitely-not-an-mcp-binary`: "
                                             "No such file or directory (os error 2)")
        with self.assertRaises(JobError) as ctx:
            mcp_client.list_tools(McpServerEntry("blank", "  "), {})
        self.assertEqual(str(ctx.exception), "MCP server command is empty")

    def test_timeouts_kill_the_child(self) -> None:
        os.environ["FAKE_MCP_MODE"] = "hang_init"
        with self.assertRaises(JobError) as ctx:
            mcp_client.list_tools(self.entry(), {}, timeout=0.5)
        self.assertEqual((str(ctx.exception), ctx.exception.status),
                         (f"`{self.bin / 'fake-mcp'}` did not complete MCP initialize within 0s", 504))
        os.environ["FAKE_MCP_MODE"] = "hang_call"
        with self.assertRaises(JobError) as ctx:
            mcp_client.call_tool(self.entry(), {}, "echo", {}, timeout=1.0)
        self.assertEqual((str(ctx.exception), ctx.exception.status),
                         (f"`{self.bin / 'fake-mcp'}` did not answer within 1s", 504))

    def test_a_grandchild_holding_the_pipe_does_not_stall_the_timeout(self) -> None:
        pidfile = self.root / "grandchild.pid"
        os.environ["FAKE_MCP_MODE"] = "grandchild"
        os.environ["FAKE_MCP_PIDFILE"] = str(pidfile)
        started = time.monotonic()
        with self.assertRaises(JobError) as ctx:
            mcp_client.list_tools(self.entry(), {}, timeout=1.0)
        self.assertEqual(ctx.exception.status, 504)
        self.assertLess(time.monotonic() - started, 5.0)
        pid = int(pidfile.read_text())
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and _alive(pid):
            time.sleep(0.05)
        self.assertFalse(_alive(pid), "the server's process group must be killed")

    def test_server_errors(self) -> None:
        for mode, message in (("exit_init", "MCP server closed stdout before answering"),
                              ("init_error", "init refused"),
                              ("no_tools", "MCP tools/list returned no tools array")):
            os.environ["FAKE_MCP_MODE"] = mode
            with self.assertRaises(JobError) as ctx:
                mcp_client.list_tools(self.entry(), {})
            self.assertEqual((str(ctx.exception), ctx.exception.status), (message, 502))
        os.environ.pop("FAKE_MCP_MODE")
        with self.assertRaises(JobError) as ctx:
            mcp_client.call_tool(self.entry(), {}, "fail", {})
        self.assertEqual(str(ctx.exception), "tool exploded")

    def test_extra_env_reaches_the_child_only(self) -> None:
        result = mcp_client.call_tool(self.entry(), {"CA_P10_EXTRA": "synthetic-extra"}, "env_check",
                                      {"var": "CA_P10_EXTRA"})
        self.assertEqual(result.text, sha256_text("synthetic-extra"))
        self.assertNotIn("CA_P10_EXTRA", os.environ)


class InvokeTest(McpEnv):
    def enable(self, kind: str, key: str) -> None:
        with open_hub() as hub:
            current = set(registry.enabled_keys(hub, self.ws, kind, lambda _k: True))
            registry.set_enabled_keys(hub, self.ws, kind, current | {key})

    def call_row(self, path: str, body: dict) -> object:
        row = next(r for r in family.ROUTES if (r.method, r.path) == ("POST", path))
        return row.call(Request(args=(), query={}, json=body))

    def audit_rows(self) -> list[dict]:
        with open_hub() as hub:
            return [r for r in list_audit_events(hub.conn) if r["operation"] == "mcp.invoke"]

    def test_a_remote_server_is_never_listed_or_spawned_by_this_app(self) -> None:
        # Tripo Studio is for the agent CLIs (they do the OAuth sign-in); this app calls no hosted tool.
        self.enable("external", "tripo")
        self.assertNotIn("tripo", [row["key"] for row in invoke.servers(self.ws)])
        with self.assertRaises(JobError) as ctx:
            invoke.lookup_entry(self.ws, "tripo")
        self.assertEqual(ctx.exception.status, 404)
        remote = McpServerEntry("tripo", "", (), "https://msapi.tripo3d.ai/mcp")
        with mock.patch("subprocess.Popen") as popen, self.assertRaises(JobError) as refused:
            mcp_client.list_tools(remote, {})
        self.assertIn("remote MCP servers", str(refused.exception))
        popen.assert_not_called()

    def test_lookup_names_disabled_servers(self) -> None:
        # mcp_invoke.rs lookup_names_disabled_servers
        with self.assertRaises(JobError) as ctx:
            invoke.lookup_entry(self.ws, "perplexity")
        self.assertEqual((str(ctx.exception), ctx.exception.status),
                         ("MCP server `perplexity` is not enabled for this workspace (Settings → External MCP / "
                          "Creative Tools)", 404))

    def test_servers_list_external_then_found_creative(self) -> None:
        self.enable("creative", "coding-assistants-mcp-krita")
        self.enable("external", "steam")
        with mock.patch.object(creative, "LAUNCHER", self.root / "gone" / "coding-assistants-mcp"):
            rows = invoke.servers(self.ws)  # no bridge on PATH and no launcher: only the external server
        self.assertEqual([r["key"] for r in rows], ["steam"])
        bridge = self.placeholder("coding-assistants-mcp")
        rows = invoke.servers(self.ws)
        self.assertEqual(rows[1], {"key": "coding-assistants-mcp-krita", "displayName": "Krita", "kind": "creative",
                                   "command": str(bridge), "args": ["krita", "--port", "9766"]})
        self.assertEqual(rows[0]["kind"], "external")

    def test_extra_env_skips_session_login_and_unknown_keys(self) -> None:
        # mcp_invoke.rs extra_env_skips_session_login_and_unknown_keys
        self.assertEqual(invoke.extra_env_for("perplexity-web"), {})
        self.assertEqual(invoke.extra_env_for("not-a-catalog-server"), {})
        self.assertEqual(invoke.extra_env_for("perplexity"), {})
        os.environ["PERPLEXITY_API_KEY"] = "  "
        self.assertEqual(invoke.extra_env_for("perplexity"), {})
        os.environ["PERPLEXITY_API_KEY"] = SYNTHETIC_KEY
        self.assertEqual(list(invoke.extra_env_for("perplexity")), ["PERPLEXITY_API_KEY"])

    def test_invoke_payload_carries_metadata_but_not_arguments(self) -> None:
        # mcp_invoke.rs invoke_payload_carries_metadata_but_not_arguments
        value = json.loads(invoke.invoke_process_json("/tmp/ca-p14-ws", "perplexity", "search", "ok", 12))
        self.assertEqual(value, {"kind": "mcp.invoke", "server": "perplexity", "tool": "search",
                                 "workspace": "/tmp/ca-p14-ws", "actor": "human", "outcome": "ok", "duration_ms": 12})

    def test_tools_and_call_through_the_rows_with_audit(self) -> None:
        # mcp_invoke.rs record_invoke_writes_approved_metadata_rows
        self.fake_server("coding-assistants-mcp")
        self.enable("creative", "coding-assistants-mcp-blender")
        tools_row = next(r for r in family.ROUTES if (r.method, r.path) == ("GET", "/ca/mcp/client/tools"))
        tools = tools_row.call(Request(args=(), query={"workspace": [self.ws], "key": ["coding-assistants-mcp-blender"]}))
        self.assertEqual([t["name"] for t in tools], ["echo", "no_schema"])
        body = {"workspace": self.ws, "key": "coding-assistants-mcp-blender"}
        ok = self.call_row("/ca/mcp/client/call", dict(body, tool="echo", arguments={"text": "SECRET-PAYLOAD"}))
        self.assertEqual(ok, {"is_error": False, "text": "SECRET-PAYLOAD"})
        tool_error = self.call_row("/ca/mcp/client/call", dict(body, tool="tool_error", arguments=None))
        self.assertEqual(tool_error, {"is_error": True, "text": "missing query"})
        with self.assertRaises(JobError):
            self.call_row("/ca/mcp/client/call", dict(body, tool="fail", arguments={}))
        rows = self.audit_rows()
        self.assertEqual([r["status"] for r in rows], ["approved"] * 3)
        self.assertEqual([json.loads(r["process_json"])["outcome"] for r in rows], ["ok", "tool_error", "error"])
        for row in rows:
            payload = json.loads(row["process_json"])
            self.assertEqual((payload["actor"], payload["server"], payload["workspace"]),
                             ("human", "coding-assistants-mcp-blender", self.ws))
            self.assertNotIn("SECRET-PAYLOAD", row["process_json"])
            self.assertEqual((row["root_path"], row["path"]), (self.ws, self.ws))
        with self.assertRaises(JobError) as ctx:
            self.call_row("/ca/mcp/client/call", dict(body, tool="echo"))
        self.assertEqual((str(ctx.exception), ctx.exception.status), ("arguments is required", 400))

    def test_audit_failure_preserves_the_completed_tool_result(self) -> None:
        # mcp_invoke.rs audit_failure_preserves_the_completed_tool_result
        self.fake_server("coding-assistants-mcp")
        self.enable("creative", "coding-assistants-mcp-blender")
        stderr = io.StringIO()
        with mock.patch("src.agents.mcp_client.invoke.record_invoke", side_effect=RuntimeError("audit down")), \
                redirect_stderr(stderr):
            result = invoke.call(self.ws, "coding-assistants-mcp-blender", "echo", {"text": "completed"})
            with self.assertRaises(JobError) as ctx:
                invoke.call(self.ws, "coding-assistants-mcp-blender", "fail", {})
        self.assertEqual(result, {"is_error": False, "text": "completed"})
        self.assertEqual(str(ctx.exception), "tool exploded")
        self.assertEqual(stderr.getvalue().count("MCP invoke audit could not be recorded"), 2)
        self.assertNotIn("audit down", stderr.getvalue())


@needs_worker
class InvokeSecretTest(McpEnv):
    def test_the_api_key_reaches_the_child_and_nothing_else(self) -> None:
        self.fake_server("npx")
        secret.set_secret("PERPLEXITY_API_KEY", SYNTHETIC_KEY)
        with open_hub() as hub:
            registry.set_enabled_keys(hub, self.ws, "external", {"perplexity"})
        result = invoke.call(self.ws, "perplexity", "env_check", {"var": "PERPLEXITY_API_KEY"})
        self.assertEqual(result["text"], sha256_text(SYNTHETIC_KEY))
        self.assertNotIn("PERPLEXITY_API_KEY", os.environ)
        for path in self.home.rglob("*"):
            if path.is_file() and path.suffix != ".vault":
                self.assertNotIn(SYNTHETIC_KEY.encode(), path.read_bytes(), path.name)
