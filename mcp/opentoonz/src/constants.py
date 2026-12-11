"""Constants for the opentoonz MCP bridge (Rust ``crates/mcp/opentoonz``)."""

from __future__ import annotations

SERVER_NAME = "coding-assistants-mcp-opentoonz"
SERVER_VERSION = "0.1.0"
MEMORY_TOOL = "opentoonz"
APP_LABEL = "OpenToonz"
DEFAULT_BIN = "opentoonz"
RENDER_FLAG = "--allow-render"
# Rust waits for OpenToonz without a limit; RP's server contract wants one.
RUN_TIMEOUT_SECS = 600

# Both tools are always listed; ``render`` is refused at call time without the flag.
TOOL_NAMES = ["scene_info", "render"]
MEMORY_TOOLS = ["remember", "recall"]
