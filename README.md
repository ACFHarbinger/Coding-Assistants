# Coding Assistants

[![Qt](https://img.shields.io/badge/Qt-6-41CD52?logo=qt&logoColor=white)](https://www.qt.io)
[![C++](https://img.shields.io/badge/C%2B%2B-17-00599C?logo=cplusplus&logoColor=white)](https://isocpp.org)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![Rust](https://img.shields.io/badge/Rust-TUI-DEA584?logo=rust&logoColor=black)](https://www.rust-lang.org)
[![Kotlin](https://img.shields.io/badge/Kotlin-Android-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org)
[![Jetpack Compose](https://img.shields.io/badge/Jetpack_Compose-Material3-4285F4?logo=jetpackcompose&logoColor=white)](https://developer.android.com/compose)
[![License](https://img.shields.io/badge/License-AGPL--3.0-blue)](LICENSE)

A multi-agent orchestration desktop application (a Qt dashboard over a Python control service) that coordinates multiple LLM-powered agents to collaboratively solve software engineering tasks. Configure agent roles (Planner, Developer, Reviewer, etc.), assign different LLM providers to each, and watch them work together with inter-agent communication, user interaction, and real-time streaming output.

---

## Features

- **Multi-Agent Orchestration** -- Define multiple agent roles with independent configurations and watch them execute tasks sequentially, passing context between phases.
- **Multi-Provider LLM Support** -- Connect to OpenCode Zen, Google Gemini, Anthropic Claude, OpenAI, GitHub Copilot, Ollama, and LM Studio from a single interface.
- **Real-Time Streaming** -- Agent thoughts and responses stream to the UI line-by-line as they are generated.
- **Inter-Agent Communication** -- Agents can request input from other agents via `[[ASK_AGENT:RoleName]]` markers, with user authorization.
- **User-in-the-Loop** -- Agents can pause and ask the user questions via `[[ASK_USER]]` markers, displayed as modal dialogs.
- **Write-Bridge** -- In-process roles can overwrite, append, or edit workspace files with `[[WRITE]]`, `[[APPEND]]`, and `[[EDIT]]`. The runtime applies the change and returns a file observation. It does not execute the file.
- **Workspace-Aware** -- Select a project directory and agents operate within it, reading/writing files and loading custom prompts, rules, and workflows from `.agent/`.
- **Remote Control** -- Start a TCP server on port 5555 and control the desktop app from an Android companion app over your local network.
- **MCP Integration** -- Configure Model Context Protocol servers (sequential-thinking, filesystem, memory) for enhanced agent capabilities.
- **Native dashboard** -- A Qt 6 Widgets app with an Agents screen group, plus a Ratatui terminal client.

## Screenshots

*Coming soon*

## Quick Start

### Prerequisites

- Python 3.12+ and [uv](https://docs.astral.sh/uv/) (`uv sync` installs the worker packages)
- CMake 3.22+, Ninja and Qt 6 (`sudo apt install cmake ninja-build qt6-base-dev`)
- [Rust](https://rustup.rs) (stable), only for the TUI
- At least one LLM provider:
  - [Ollama](https://ollama.com) for local models
  - API keys for cloud providers (OpenAI, Anthropic, Google, etc.)

### Install & Run

```bash
git clone https://github.com/your-username/Coding-Assistants.git
cd Coding-Assistants
uv sync

# The dashboard; its Server screen starts CA control on 127.0.0.1:8878
just start            # or: cd dashboard && cmake --preset debug && cmake --build --preset debug && build/debug/ca_dashboard

# Control alone
cd control && PYTHONPATH=. python3 -m src.main serve --port 8878

# The ca CLI, from control/
PYTHONPATH=. python3 -m src.agents.cli --help   # `just install-ca` puts a `ca` launcher on ~/.local/bin

# The terminal client
cargo run -p tui --bin ca-tui
```

### Configure API Keys

Copy the environment template and add your keys:

```bash
cp env/vars.env env/.env
# Edit env/.env with your API keys
```

## Architecture Overview

```
  Qt 6 dashboard (dashboard/)     ca-tui (crates/tui)     ca CLI     Android app
            │  HTTP + JSON, /ca/events long-poll  │           │      TCP 5555
            └──────────────────┬──────────────────┘           │          │
                       CA control (control/, Python stdlib) ◄─┘──────────┘
                 routes · store (hub.db) · harnesses · LLM clients · listeners
                               │
                 workers (.venv): memory vectors, keyring, sync
```

The Tauri desktop app, the React UI and the Rust hub, `ca` and ported MCP crates
were replaced by this stack and deleted in lane R2 (last at commit `fd1d01ee`;
`crates/mcp` keeps, unbuilt, the four servers with no Python port); see
[docs/planning/dashboard-migration.md](docs/planning/dashboard-migration.md) and
[ADR 0004](docs/adr/0004-cpp-python-port.md). See [ARCHITECTURE.md](docs/ARCHITECTURE.md) for the older breakdown.

## Supported LLM Providers

| Provider         | Type   | Models                        |
| ---------------- | ------ | ----------------------------- |
| OpenCode Zen     | Cloud  | Auto-detected via CLI         |
| Google Gemini    | Cloud  | Gemini Pro, Flash, etc.       |
| Anthropic        | Cloud  | Claude 3/3.5/4 family         |
| OpenAI           | Cloud  | GPT-4o, GPT-4, etc.          |
| GitHub Copilot   | Cloud  | Copilot models                |
| Ollama           | Local  | Any pulled model              |
| LM Studio        | Local  | Any loaded model              |

## Android Companion App

The `android/` directory contains a Kotlin/Jetpack Compose app that drives CA control's port-5555 listener over TCP/IP. See the [Android README](android/README.md) for setup instructions.

## Documentation

| Document                                    | Description                              |
| ------------------------------------------- | ---------------------------------------- |
| [AGENTS.md](AGENTS.md)                      | Governance and workflow for AI assistants |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md)     | System design and data flow              |
| [DEPENDENCIES.md](docs/DEPENDENCIES.md)     | Dependency inventory and rationale       |
| [DEVELOPMENT.md](docs/DEVELOPMENT.md)       | Developer setup and workflow guide       |
| [TESTING.md](docs/TESTING.md)               | Testing strategy and instructions        |
| [SECURITY.md](docs/SECURITY.md)             | Security policy and guidelines           |
| [CONTRIBUTING.md](git/CONTRIBUTING.md)      | Contribution workflow                    |
| [TUTORIAL.md](docs/TUTORIAL.md)             | Step-by-step usage tutorial              |
| [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Common issues and solutions            |
| [ROADMAP.md](docs/moon/ROADMAP.md)          | Canonical project roadmap (moon index)   |

## Recommended IDE Setup

- [VS Code](https://code.visualstudio.com/) + [Python](https://marketplace.visualstudio.com/items?itemName=ms-python.python) + [CMake Tools](https://marketplace.visualstudio.com/items?itemName=ms-vscode.cmake-tools) + [rust-analyzer](https://marketplace.visualstudio.com/items?itemName=rust-lang.rust-analyzer)

## License

This project is licensed under the [GNU Affero General Public License v3.0](LICENSE).
