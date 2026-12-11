#!/usr/bin/env python3
"""CLIP STUDIO PAINT MCP bridge.

Tool names follow the unofficial 5.1.2 production catalog. File exchange is
held to three configured roots (``--config`` or ``CSP_MCP_CONFIG``). Window,
screenshot and input tools fail closed: this bridge does not attest
``CLIPStudioPaint.exe`` and sends no pointer or keyboard input.

    uv run --directory mcp/clipstudio python src/server.py [--config roots.json] [--workspace DIR]
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

_SRC_DIR = Path(__file__).resolve().parent
_BRIDGE_SRC = _SRC_DIR.parents[1] / "_bridge" / "src"
for _p in (_SRC_DIR, _BRIDGE_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from mcp_bridge import serde_text
from mcp_bridge.memory import MemoryTools
from mcp_bridge.server import BridgeServer, WithMemory, ignore_argument

import files
from constants import (
    ATOMIC_INPUT,
    CONFIG_TOOLS,
    MEMORY_TOOL,
    NO_CONFIG,
    NO_SESSION,
    PROFILE,
    SERVER_NAME,
    SERVER_VERSION,
    SESSION_TOOLS,
    TOKEN_TTL_SECS,
)
from policy import Config, PolicyError, Tokens, business_params, load_config
from tools import TOOLS


def _req_str(args: Any, key: str) -> str:
    value = serde_text.as_str(serde_text.get(args, key))
    text = serde_text.trim(value) if value is not None else ""
    if not text:
        raise PolicyError(f"{key} is required")
    return text


class ClipStudio:
    server_name = SERVER_NAME
    version = SERVER_VERSION

    def __init__(self, config: Config | None, tokens: Tokens | None = None) -> None:
        self.config = config
        self.tokens = tokens or Tokens()

    def tools(self) -> list[dict[str, Any]]:
        return TOOLS

    def call(self, name: str, arguments: Any) -> tuple[str, bool]:
        try:
            return serde_text.dumps(self.dispatch(name, arguments)), False
        except PolicyError as exc:
            return str(exc), True

    def dispatch(self, name: str, arguments: Any) -> Any:
        if name in ATOMIC_INPUT:
            self._consume(name, arguments)
            raise PolicyError(NO_SESSION)
        if name in SESSION_TOOLS:
            raise PolicyError(NO_SESSION)
        handlers = {
            "csp_validate_path": files.validate,
            "csp_list_assets": files.list_assets,
            "csp_file_info": files.file_info,
            "csp_scan_exports": files.scan_exports,
            "csp_wait_for_file": files.wait_for_file,
            "csp_open_document": files.open_document,
        }
        if name == "csp_health":
            return self.health()
        if name == "csp_capabilities":
            return self.capabilities()
        if name == "csp_list_commands":
            return {"ids": self._need_config().commands}
        if name == "csp_list_auto_actions":
            return {"ids": self._need_config().auto_actions}
        if name == "csp_preflight":
            return self._preflight(arguments)
        if name in handlers:
            return handlers[name](self._need_config(), arguments)
        raise PolicyError(f"unknown tool {name}")

    def health(self) -> dict[str, Any]:
        return {
            "profile": PROFILE,
            "session_attested": False,
            "input": "closed",
            "roots_configured": self.config is not None,
            "locale": "zh-CN",
            "dpi": 120,
            "csp_version": "5.1.2.0",
        }

    def capabilities(self) -> dict[str, Any]:
        tools = []
        for tool in self.tools():
            available, reason = self._availability(tool["name"])
            tools.append({"name": tool["name"], "available": available, "reason": reason})
        return {"profile": PROFILE, "tools": tools}

    def _availability(self, name: str) -> tuple[bool, str]:
        if name in ATOMIC_INPUT or name in SESSION_TOOLS:
            return False, NO_SESSION
        if name in CONFIG_TOOLS and self.config is None:
            return False, NO_CONFIG
        return True, "ready"

    def _need_config(self) -> Config:
        if self.config is None:
            raise PolicyError(NO_CONFIG)
        return self.config

    def _preflight(self, args: Any) -> dict[str, Any]:
        if _req_str(args, "operation") != "input":
            raise PolicyError("operation must be input")
        identifier = _req_str(args, "identifier")
        if identifier not in ATOMIC_INPUT:
            raise PolicyError("identifier is not an atomic input tool")
        try:
            params = serde_text.loads(_req_str(args, "parameters_json"))
        except ValueError as exc:
            raise PolicyError(f"parameters_json: {exc}") from None
        return {
            "confirmToken": self.tokens.issue(identifier, params),
            "expires_in_secs": TOKEN_TTL_SECS,
            "focused": False,
            "identifier": identifier,
        }

    def _consume(self, name: str, args: Any) -> None:
        token = _req_str(args, "confirmToken")
        self.tokens.take(token, name, business_params(args))


def build(argv: list[str]) -> BridgeServer:
    """The server for these command-line arguments (Rust ``run``)."""
    config_path = os.environ.get("CSP_MCP_CONFIG")
    workspace = os.environ.get("CA_MCP_WORKSPACE")
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--config":
            i += 1
            config_path = argv[i] if i < len(argv) else None
        elif arg == "--workspace":
            i += 1
            workspace = argv[i] if i < len(argv) else None
        else:
            ignore_argument(arg)
        i += 1
    config = None
    if config_path is not None:
        try:
            config = load_config(config_path)
        except PolicyError as exc:
            print(f"clipstudio config: {exc}", file=sys.stderr)
    return BridgeServer(WithMemory(ClipStudio(config), MemoryTools(MEMORY_TOOL, workspace)))


if __name__ == "__main__":
    build(sys.argv[1:]).run(transport="stdio")
