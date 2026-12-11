"""Shared set-up for the MCP tests: fake seams, a temp ``PATH`` and a fake stdio MCP server.

``McpEnv`` installs test versions of the seams other lanes own (``servers_dir`` under the hub
data dir and a ``workspace_server_name`` like Rust's), sets ``PATH`` to a temp ``bin`` holding
only what a test puts there, and makes a temp workspace. ``fake_server`` writes an executable
stdio MCP server (Python, run with this interpreter) whose behaviour ``FAKE_MCP_MODE`` picks.
No real MCP server, ``npx`` or ``docker`` ever runs.
"""

from __future__ import annotations

import hashlib
import os
import stat
import sys
from pathlib import Path

from src.agents.mcp_config import seams
from test_secret_support import SecretEnv

FAKE_SERVER = r'''
import hashlib, json, os, sys, time

MODE = os.environ.get("FAKE_MCP_MODE", "normal")
out = sys.stdout.buffer
inp = sys.stdin.buffer


def read_msg():
    length = None
    while True:
        line = inp.readline()
        if not line:
            return None
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1])
            continue
        if line.strip() == b"":
            if length is None:
                continue
            body = inp.read(length)
            return json.loads(body)
        if line.strip().startswith(b"{"):
            return json.loads(line)


def send(msg):
    body = json.dumps(msg).encode()
    if MODE == "ndjson":
        out.write(body + b"\n")
    else:
        out.write(b"Content-Length: %d\r\n\r\n" % len(body) + body + b"\n")
    out.flush()


while True:
    msg = read_msg()
    if msg is None:
        break
    method, ident = msg.get("method"), msg.get("id")
    if method == "initialize":
        if MODE == "hang_init":
            time.sleep(60)
        if MODE == "grandchild":
            import subprocess
            kid = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
            with open(os.environ["FAKE_MCP_PIDFILE"], "w") as handle:
                handle.write(str(kid.pid))
            time.sleep(60)
        if MODE == "exit_init":
            sys.exit(0)
        if MODE == "init_error":
            send({"jsonrpc": "2.0", "id": ident, "error": {"code": -1, "message": "init refused"}})
            continue
        if MODE == "noise":
            send({"jsonrpc": "2.0", "method": "notifications/message", "params": {}})
            send({"jsonrpc": "2.0", "id": 1.0, "result": {}})
            send({"jsonrpc": "2.0", "id": "1", "result": {}})
        send({"jsonrpc": "2.0", "id": ident, "result": {
            "protocolVersion": msg["params"]["protocolVersion"],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "fake", "version": "0"},
            "clientInfoSeen": msg["params"]["clientInfo"]}})
    elif method == "notifications/initialized":
        continue
    elif method == "tools/list":
        if MODE == "hang_call":
            time.sleep(60)
        if MODE == "no_tools":
            send({"jsonrpc": "2.0", "id": ident, "result": {}})
            continue
        send({"jsonrpc": "2.0", "id": ident, "result": {"tools": [
            {"name": "echo", "description": "Echo text",
             "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}},
            {"name": "no_schema"},
            {"description": "nameless"}]}})
    elif method == "tools/call":
        if MODE == "hang_call":
            time.sleep(60)
        params = msg.get("params") or {}
        args = params.get("arguments") or {}
        name = params.get("name")
        if name == "fail":
            send({"jsonrpc": "2.0", "id": ident, "error": {"code": -32000, "message": "tool exploded"}})
        elif name == "tool_error":
            send({"jsonrpc": "2.0", "id": ident, "result": {"isError": True,
                  "content": [{"type": "text", "text": "missing query"}]}})
        elif name == "env_check":
            value = os.environ.get(args.get("var", ""), "")
            digest = hashlib.sha256(value.encode()).hexdigest() if value else "absent"
            send({"jsonrpc": "2.0", "id": ident, "result": {"content": [{"type": "text", "text": digest}]}})
        elif name == "image_only":
            send({"jsonrpc": "2.0", "id": ident, "result": {"content": [{"type": "image", "data": "eA=="}]}})
        else:
            send({"jsonrpc": "2.0", "id": ident, "result": {"content": [
                {"type": "text", "text": args.get("text", "")}]}})
'''


def rust_workspace_server_name(workspace: str) -> str:
    """A test stand-in with the Rust rule: directory name plus 8 hex digits of SHA-256."""
    parts = [p for p in workspace.split("/") if p and p != "."]
    base = parts[-1] if parts and parts[-1] != ".." else "workspace"
    return f"{base}-{hashlib.sha256(workspace.encode()).hexdigest()[:8]}"


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


class McpEnv(SecretEnv):
    def setUp(self) -> None:
        super().setUp()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        os.environ["PATH"] = str(self.bin)
        os.environ.pop("FAKE_MCP_MODE", None)
        self.workspace = self.root / "ws"
        self.workspace.mkdir()
        self.ws = str(self.workspace)
        for setter, func in ((seams.set_servers_dir, lambda hub: hub.data_dir / "servers"),
                             (seams.set_workspace_server_name, rust_workspace_server_name),
                             (seams.set_list_process_lines, lambda: [])):
            previous = setter(func)
            self.addCleanup(setter, previous)

    def fake_server(self, name: str) -> Path:
        """An executable fake MCP server called ``name`` in the temp ``bin``."""
        path = self.bin / name
        path.write_text(f"#!{sys.executable}\n{FAKE_SERVER}", encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return path

    def placeholder(self, name: str) -> Path:
        """A file that only has to exist (``resolve_binary`` does not check the execute bit)."""
        path = self.bin / name
        path.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
        return path
