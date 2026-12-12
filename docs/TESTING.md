# Testing Guide

What each suite covers and how to run it. Since lane R2 there is no Vitest,
Tauri WebDriver or Rust hub suite; their behaviour is covered by the Python and
C++ suites below, many of which replay golden fixtures recorded from the Rust
code before it was deleted (`fixtures/golden/`).

| Suite | Command | Notes |
| --- | --- | --- |
| Control (Python) | `cd control && PYTHONPATH=. python3 -m unittest discover -s test -v` | Must pass on Python 3.12 and 3.14. Worker tests run under `CA_WORKER_PYTHON`, else the repo `.venv` (`uv sync`); without one they skip |
| Claude Channel bridge | `cd mcp/claude && python3 -m unittest discover -s test -v` | Acts as the MCP client over stdio |
| MCP servers | `uv run --offline --directory mcp/<name> pytest` | `bridge`, `ableton`, `aseprite`, `blender`, `clipstudio`, `godot`, `krita`, `opentoonz`, `unity`, `unreal`; replays the Rust transcripts in `test/fixtures/rust/`; each test run keeps `CA_HOME` in a temp dir |
| Dashboard (C++) | `cd dashboard && cmake --preset debug && cmake --build --preset debug && QT_QPA_PLATFORM=offscreen ctest --preset debug` | Includes `upstream_drift` (`tools/check_upstream_drift.py`) |
| TUI (Rust) | `cargo test -p tui` | Against a fake control; `live_control_test` is ignored unless `CA_TUI_LIVE_URL` is set. Not built or checked in CI (the TUI is being replaced by C++) |
| Android | `cd android && ./gradlew ktlintCheck test` | |
| Doc links | `just verify` | Offline relative-link check |

`just test-all` runs the first five.

## Rules

- Tests never touch `~/.coding-assistants` or a real data root: they create a
  temp dir and point `CA_HOME` (and `HOME` where config is written) at it.
- Servers in tests bind `127.0.0.1` port 0, never 8877, 8878 or 5555.
- No network, no real coding-agent CLI, keyring or provider API: use fake
  executables on a temp `PATH`, scripted transports and fake HTTP servers.
- Where a golden fixture exists, replay it byte for byte
  (`control/test/golden_support.py`, `control/test/golden_rec.py`). Otherwise
  the ported Rust tests are the oracle, and each Python test names the Rust test
  it ports.
- Dashboard logic lives in Qt-free `*_core` files so ctest covers it; widget
  tests run with `QT_QPA_PLATFORM=offscreen`.
