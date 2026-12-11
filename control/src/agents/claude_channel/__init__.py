"""Claude Channel workspaces and Grok leader connect (plan lane P8 part 2).

| Module | Rust |
| --- | --- |
| ``workspaces`` | ``hub/src/bridge/channels/claude/workspaces.rs`` and ``crates/claude`` ``merge_mcp_config`` |
| ``terminal`` | ``hub/src/bridge/channels/claude/terminal.rs`` (setup runs in-process, not via ``--setup``) |
| ``sessions`` | ``hub/src/bridge/claude.rs`` discovery (``claude agents --json``) |
| ``grok`` | ``hub/src/bridge/grok.rs`` discovery and ``bridge/channels/grok/leader.rs`` |
| ``context`` | ``Channel``: deps, seams, process spawn, clock and sleep, all injectable |

The MCP stdio bridge itself (``coding-assistants-claude-channel``) is the Python port in
``mcp/claude-channel``; the Rust ``crates/claude`` was deleted in lane R2.
"""
