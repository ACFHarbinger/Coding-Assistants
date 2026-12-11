"""Harness spawn helpers (``crates/hub/src/harness``). Lane P8 owns this package.

Only the disk session ids the spend parsers need are ported so far:

| Module | Rust |
| --- | --- |
| ``kimi_spawn`` | ``harness/kimi_spawn.rs``: ``kimi_disk_session_id`` |
| ``hermes_spawn`` | ``harness/hermes_spawn.rs``: ``hermes_disk_session_id`` |
"""
