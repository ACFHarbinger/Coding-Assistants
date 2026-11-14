<div align="center">

# Project Rogue Play

**An NSFW anime roguelike deckbuilder for Steam: a Godot 4.7.2 client over a deterministic C++20 rules core.**

<a href="https://github.com/ACFHarbinger/Project-Rogue-Play/actions/workflows/godot-game.yml"><img alt="Godot CI" src="https://github.com/ACFHarbinger/Project-Rogue-Play/actions/workflows/godot-game.yml/badge.svg"></a>
<a href="https://github.com/ACFHarbinger/Project-Rogue-Play/actions/workflows/ci.yml"><img alt="Android CI" src="https://github.com/ACFHarbinger/Project-Rogue-Play/actions/workflows/ci.yml/badge.svg"></a>
<a href="https://github.com/ACFHarbinger/Project-Rogue-Play/actions/workflows/docs.yml"><img alt="Docs" src="https://github.com/ACFHarbinger/Project-Rogue-Play/actions/workflows/docs.yml/badge.svg"></a>
<img alt="PRs Welcome" src="https://img.shields.io/badge/PRs-welcome-brightgreen.svg">

</br>

<a href="https://github.com/ACFHarbinger/Project-Rogue-Play/releases"><img alt="Release" src="https://img.shields.io/github/v/release/ACFHarbinger/Project-Rogue-Play?include_prereleases&logo=github&color=blue"></a>
<a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/License-AGPL--3.0%20%2F%20Commercial-blue.svg"></a>
<a href="https://github.com/ACFHarbinger/Project-Rogue-Play/issues"><img alt="Open Issues" src="https://img.shields.io/github/issues/ACFHarbinger/Project-Rogue-Play?color=yellow"></a>

</br>

<a href="https://godotengine.org/"><img alt="Godot" src="https://img.shields.io/badge/Godot-4.7.2-478CBF?logo=godotengine&logoColor=white"></a>
<a href="https://en.cppreference.com/w/cpp/20"><img alt="C++" src="https://img.shields.io/badge/C%2B%2B-20-00599C?logo=c%2B%2B&logoColor=white"></a>
<a href="https://cmake.org/"><img alt="CMake" src="https://img.shields.io/badge/CMake-3.22%2B-064F8C?logo=cmake&logoColor=white"></a>
<a href="https://github.com/casey/just"><img alt="Just" src="https://img.shields.io/badge/Just-Task_Runner-black"></a>
<a href="https://developer.android.com/"><img alt="Android" src="https://img.shields.io/badge/Android-Dormant-grey?logo=android&logoColor=white"></a>

</div>

## About

Two hooks on a deterministic, data-driven combat engine:

1. **Adult content as a mechanic (hook f):** an **Allure** meter (0–10) and **Composure/Abandon** states with threshold triggers. Explicit content ships in the base game and may affect play.
2. **Stance-weaving duelist (hook c):** each card has two faces; the active stance picks which one resolves.

Design: [`docs/design/game_design_document.md`](docs/design/game_design_document.md). Scope, gates and status: [`docs/moon/ROADMAP.md`](docs/moon/ROADMAP.md).

## Architecture & Technology

- **Client (`game/`):** [Godot 4.7.2](https://godotengine.org/); GDScript for scenes, UI, animation and input only.
- **Rules core (`game/src/cpp/rules_core/`):** dependency-free C++20: seeded SplitMix64 streams, pure state transitions, no hot-path allocation.
- **GDExtension bridge (`game/src/cpp/`):** registers `RulesCore` via `godot-cpp` (`godot-4.5-stable`).
- **i18n:** every player-facing string is a key in `game/i18n/strings.csv`.
- **`rp_sim`:** headless C++ CLI running bot games for balance and regression testing.
- **`android/`:** dormant Kotlin client until after 1.0.

## Repository Layout

```
Project-Rogue-Play/
├── game/                    # Primary Godot 4.7.2 + C++20 game project
│   ├── src/cpp/rules_core/  # Deterministic C++20 rules core
│   ├── scenes/              # Godot scene files (.tscn)
│   ├── scripts/             # GDScript client scripts (.gd)
│   ├── tests/               # Native ctests and GDScript smoke tests
│   ├── i18n/                # Godot translation CSV files
│   ├── CMakeLists.txt       # CMake build for GDExtension & native tests
│   └── BUILD_CPP.md         # Instructions for compiling rules_core
├── docs/                    # Technical architecture, design docs, specifications
│   ├── design/              # Game design documents, art bible, QA plans
│   ├── moon/                # Authoritative ROADMAP.md, CHANGELOG.md, research/
│   └── website/             # Documentation portal & interactive design hub
├── android/                 # Dormant Kotlin Android client (deferred until after 1.0)
│   └── app/                 # com.acfharbinger.rogueplay Android module
├── .agent/                  # Multi-agent coordination protocols, rules, and prompts
├── .github/                 # Workflows (godot-game CI, Android CI, docs), PR & issue templates
└── tools/                   # justfile task runner modules
```

## Quick Start & Building

For complete C++ and Godot build instructions, see [`game/BUILD_CPP.md`](game/BUILD_CPP.md).

### Building `rules_core` and Running Native Tests

```bash
# Configure and build the C++ rules core & native tests
cmake -S game -B game/build -DCMAKE_BUILD_TYPE=Release
cmake --build game/build --target rogue_play_core rules_core_tests

# Run native CTest suite
ctest --test-dir game/build --output-on-failure

# Install the GDExtension binary for local Godot runs
mkdir -p game/bin
cp -f game/build/librogue_play_core.so game/bin/librogue_play_core.so
cp -f game/build/librogue_play_core.so game/bin/librogue_play_core.linux.x86_64.so
```

### Running Godot Client & Smoke Tests

```bash
# Headless GDScript smoke test
godot --path game --headless --script res://tests/rules_core_smoke.gd

# Launch Godot project in editor or standalone
godot --path game
```

### Documentation Site

The repository includes a web documentation portal under `docs/website/`:

```bash
npm install                     # Install workspace dependencies
npm run site:dev                # Local development server (http://localhost:5173)
npm run site:build              # Production build to docs/website/dist/
```

Alternatively, browse documentation locally via MkDocs:

```bash
pip install .
mkdocs serve --config-file docs/mkdocs.yml
```

## Contributing

Humans: [`git/CONTRIBUTING.md`](git/CONTRIBUTING.md). Coding agents: [`AGENTS.md`](AGENTS.md).

## License

This project is dual-licensed under an open-core model:

- **Open source (free) — GNU AGPL-3.0.** Free to use, modify, and distribute under the terms of the [AGPL-3.0](LICENSE).
- **Commercial (paid).** For proprietary, closed-source, or commercial use, contact ACFHarbinger (<afonso.fernandes100@gmail.com>).
