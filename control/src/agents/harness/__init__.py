"""Harness start, inject, relaunch and stop (``crates/hub/src/harness``, ``crates/hub/src/bridge``'s
relaunch/stop/presence). Lane P8 owns this package; the routes are ``routes/harness.py``.

| Module | Rust |
| --- | --- |
| ``ids`` | ``HarnessId::parse``/``executable`` (from ``settings.harness_ids``), ``Uuid::from_str`` |
| ``spawn`` | ``harness/spawn.rs``: Grok, Codex, Claude, Gemini, OpenCode, Muse argv |
| ``cursor_spawn``, ``qwen_spawn``, ``vibe_spawn``, ``kimi_spawn``, ``hermes_spawn`` | the per-harness ``*_spawn.rs`` |
| ``processes`` | ``spawn_explicit``, ``bridge/relaunch/process.rs``; the child registry stopped at exit |
| ``start`` | ``harness/start.rs`` |
| ``inject`` | ``harness/inject.rs`` with the one-shot budget gate |
| ``managed`` | ``bridge/relaunch/managed.rs``, ``bridge/relaunch_claude.rs``, the Vibe managed start |
| ``stop`` | ``bridge/stop.rs`` |
| ``presence`` | ``bridge/presence.rs`` |
| ``relaunch`` | ``bridge/relaunch/mod.rs`` and the embedded relaunch of ``src-tauri`` |
| ``bridges`` | seam to the provider bridges other lanes port (501 until wired) |

Capture (``harness/capture``) is P8 part 2.
"""
