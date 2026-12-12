# Verification suite

`just verify` (`tools/verify/run.py`) is the offline check that the test
suites do not cover: every relative link in `docs/`, `README.md`,
`AGENTS.md`, `.agent/AGENTS.md` and `git/CONTRIBUTING.md` must resolve on
disk. HTTP links are left to lychee in pre-commit.

Lane R2 (2026-12-11) deleted the Tauri app and React UI, and with them the
IPC-name check (`invoke("name")` against `tauri::generate_handler!`), the
Tauri config/capability shape check, the `npm test` step and
`tools/verify/units.sh` (turn markers and the memory budget via `rustc
--test`, and `cargo test -p hub --lib`). Their behaviour now lives in the
Python ports, tested by `control/test/` (for example
`test_turn_markers_rust.py` and `test_orchestrator_units.py` for the turn markers and the memory budget). The Rust
versions are at commit `fd1d01ee`.

## What CI runs

| Workflow | What it runs |
| --- | --- |
| CI | Control suite on Python 3.12 and 3.14; Claude Channel and MCP server tests; dashboard build, offscreen ctest and the upstream drift check; the source-length check; Android `ktlintCheck test`. The Rust TUI is not built or checked in CI (it will be replaced by a C++ version). |
| Verify | `python3 tools/verify/run.py` (doc links) |
| Docs | Website `npm test` and `npm run build` when `docs/**` changes |
| Pre-commit | clippy and rustfmt for `crates/tui`, ktlint, ruff for `git/`, lychee on changed Markdown |

The open items VS-04, VS-06 and VS-07 of the earlier version of this page
were about the Tauri IPC and capability files, and went with them.
