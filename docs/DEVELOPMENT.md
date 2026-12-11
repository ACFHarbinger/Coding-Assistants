# Development Guide

How to set up and work on Coding Assistants: a Qt 6 dashboard (`dashboard/`)
over a Python control service (`control/`), with a Rust terminal client
(`crates/tui`) and an Android companion (`android/`). The Tauri app, the React
UI and the Rust hub crates were deleted in lane R2 (last at `fd1d01ee`); see
[ADR 0004](adr/0004-cpp-python-port.md).

---

## Prerequisites

| Tool | Version | Used by |
| --- | --- | --- |
| Python | 3.12+ | `control/`, `mcp/` (control is standard library only) |
| uv | any recent | `uv sync`: the worker `.venv` (onnxruntime, tokenizers, sqlite-vec, keyring, cryptography) |
| CMake, Ninja, Qt 6 | CMake 3.22+, `qt6-base-dev` | `dashboard/` (`libvterm-dev` and Qt WebEngine are optional) |
| Rust | stable | `crates/tui` only |
| JDK 21 / Android Studio | | `android/` (optional) |

On Ubuntu: `sudo apt install python3 cmake ninja-build qt6-base-dev libvterm-dev`.

## Initial Setup

```bash
git clone https://github.com/ACFHarbinger/Coding-Assistants.git
cd Coding-Assistants
uv sync                      # or: just setup (also installs pre-commit hooks)
cp env/vars.env env/.env     # optional: API keys
```

## Running

```bash
just start                   # build and launch the dashboard; its Server screen starts control
just control                 # control alone on 127.0.0.1:8878
just tui                     # cargo run -p tui --bin ca-tui
just install-ca              # a `ca` launcher on ~/.local/bin (python3 -m src.agents.cli)
```

Data lives in `CA_HOME`, else `$ROGUE_PLAY_DATA/ca`. Control listens on 8878
(Rogue Play's control has 8877). See [control/README.md](../control/README.md)
for hosts, accounts and the request rules, and
[dashboard/README.md](../dashboard/README.md) for the dashboard's flags.

## Where to Make Changes

| Change | Location |
| --- | --- |
| A route family (`/ca/<family>/...`) | `control/src/agents/routes/<family>.py`; the contract is `routes/__init__.py` |
| Store queries on `hub.db` | `control/src/agents/store/` |
| Harness adapters, capture parsers | `control/src/agents/harness/` |
| Orchestrator, markers, write bridge | `control/src/agents/agent/` |
| LLM provider clients | `control/src/agents/llm/` |
| Port 5555 and A2A listeners | `control/src/agents/listeners/`, `control/src/agents/a2a/` |
| The `ca` CLI | `control/src/agents/cli/` |
| Code that needs non-stdlib packages | a worker in `control/src/agents/workers/<name>/` |
| A dashboard screen | `dashboard/src/screens/ca_<name>/` (Qt-free `*_core` plus the widget) |
| MCP servers | `mcp/<name>/src/server.py`; the Claude Channel bridge is `mcp/claude-channel` |
| The terminal client | `crates/tui` |

## Tests

```bash
just test-all                # control, mcp, dashboard, tui
just test::control           # cd control && PYTHONPATH=. python3 -m unittest discover -s test -v
just test::dashboard         # cmake --preset debug, build, QT_QPA_PLATFORM=offscreen ctest
just test::tui               # cargo test -p tui
just verify                  # offline doc-link check
```

See [TESTING.md](TESTING.md).

## Code Style

- **Python** (`control/`): `from __future__ import annotations`, type hints,
  short docstrings, errors as `JobError(message, status)`. Read outside JSON
  with `src/agents/serde_json.py`.
- **C++** (`dashboard/`): Rogue Play's dashboard style, `rp::dashboard`
  namespace; keep logic in Qt-free `*_core` files so ctest covers it.
- **Rust** (`crates/tui`): `rustfmt` defaults, `cargo clippy -p tui -- -D warnings`.
