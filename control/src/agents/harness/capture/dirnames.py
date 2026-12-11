"""How each CLI names a workspace's transcript directory (golden ``parsers/workspace_dir_names.json``).

| Function | Rust | Example for ``/a/b c`` |
| --- | --- | --- |
| ``claude_dir_name`` | ``harness/claude.rs`` ``encode_workspace_dir_name`` | ``-a-b c`` |
| ``qwen_dir_name`` | ``bridge/qwen.rs`` (the same rule as Claude Code) | ``-a-b c`` |
| ``cursor_dir_name`` | ``bridge/cursor.rs`` (leading ``/`` dropped) | ``a-b c`` |
| ``grok_dir_name`` | ``harness/grok.rs`` / ``bridge/grok.rs`` (percent-encoded bytes) | ``%2Fa%2Fb%20c`` |
"""

from __future__ import annotations

from src.agents.harness.capture.files import lossy

_GROK_SAFE = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.")


def claude_dir_name(workspace: str) -> str:
    return lossy(workspace).replace("/", "-")


def qwen_dir_name(workspace: str) -> str:
    return claude_dir_name(workspace)


def cursor_dir_name(workspace: str) -> str:
    raw = lossy(workspace)
    return raw.removeprefix("/").replace("/", "-")


def grok_dir_name(workspace: str) -> str:
    return "".join(chr(b) if b in _GROK_SAFE else f"%{b:02X}" for b in lossy(workspace).encode("utf-8"))
