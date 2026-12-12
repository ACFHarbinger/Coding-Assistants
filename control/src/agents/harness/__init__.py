"""Harness start, inject, relaunch and stop (``crates/hub/src/harness``, ``crates/hub/src/bridge``'s
relaunch/stop/presence). Lane P8 owns this package; the routes are ``routes/harness.py``.

| Module | Rust |
| --- | --- |
| ``ids`` | ``HarnessId::parse``/``executable`` (from ``settings.harness_ids``), ``Uuid::from_str`` |
| ``spawn`` | ``harness/spawn.rs``: Grok, Codex, Claude, Gemini, OpenCode, Muse argv |
| ``deepseek_spawn``, ``surface``, ``web_app`` | official ``dsh`` web/headless argv, harness surface, local web registry |
| ``cursor_spawn``, ``qwen_spawn``, ``vibe_spawn``, ``kimi_spawn``, ``hermes_spawn`` | the per-harness ``*_spawn.rs`` |
| ``processes`` | ``spawn_explicit``, ``bridge/relaunch/process.rs``; the child registry stopped at exit (terminal windows kept open) |
| ``start`` | ``harness/start.rs`` |
| ``inject`` | ``harness/inject.rs`` with the one-shot budget gate |
| ``managed`` | ``bridge/relaunch/managed.rs``, ``bridge/relaunch_claude.rs``, the Vibe managed start |
| ``stop`` | ``bridge/stop.rs`` |
| ``presence`` | ``bridge/presence.rs``, plus the dashboard's embedded panes (not in Rust) |
| ``relaunch`` | ``bridge/relaunch/mod.rs`` and the embedded relaunch of ``src-tauri`` |
| ``discovery`` | ``bridge/grok.rs`` ``default_leader_socket``, ``bridge/gemini.rs`` ``latest_gemini_session_id`` |
| ``bridges`` | the provider bridges: this lane's ports, adapters to P8 part 2 and P16, 501 stubs for the rest |

Capture (``harness/capture``) is P8 part 2.
"""
