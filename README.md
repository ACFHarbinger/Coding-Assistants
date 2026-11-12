<div align="center">

# Project Rogue Play

**An anime roguelike deckbuilder developed for desktop (Steam) first — adult content is a gameplay mechanic in the base game, including explicit content (owner, 2026-11-12), alongside a stance-weaving duelist hook, built with a Godot 4.7.2 presentation client and a deterministic C++20 rules core via GDExtension.**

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

**Rogue Play** is an anime roguelike deckbuilder targeting desktop (Steam) first. The game pairs a deterministic, data-driven combat engine with innovative dual-hook design:

1. **Adult content as a mechanic (Hook f):** Represented in the C++ rules core as an **Allure** meter (0–10) and **Composure/Abandon** states with associated threshold triggers. **Owner, 2026-11-12:** explicit adult content is allowed in the Steam/PC base game and may affect gameplay. The earlier "one rules core, two presentation tiers" split, with explicit content only in a Steam Adults-Only DLC, is superseded. It dates from when mobile was also a target. There is one game, not an optional explicit coat and not two presentations to maintain. Assets are still tagged **T0** (no adult content; a manifest tag, not a cut of the game), **T1** (suggestive), and **T2** (explicit). T1 and T2 may both appear in the base game. Adult-by-design guardrails stay: consenting adults, no minor-coded traits.
2. **The stance-weaving duelist (Hook c):** Cards feature two faces where the active combat stance dictates behavior, enabling tight tactical choices and synergy with the Allure/Composure tension.

Mobile platforms (Android/iOS) are dormant and intentionally deferred until after the desktop 1.0 release.

See [`docs/moon/ROADMAP.md`](docs/moon/ROADMAP.md) for the complete roadmap, design decisions, experiment logs, and delivery milestones.

## Project Status

The project is currently in its **month-one prototype phase** (see `docs/moon/ROADMAP.md` §4):
- **Gate G1 (Week 1):** Rules v0 on paper, `KEEP-WIPE-001` decision applied, Godot 4.7.2 pinned, C++20 `rules_core` skeleton and GDExtension bridge building with CI smoke tests passing, and i18n CSV in place.
- **Gate G2 (Week 2):** Pure `step(state, action)` simulation core, seeded subsystem PRNG streams, data-driven cards (JSON), replay logging, and the headless `rp_sim` harness targeting ≥1,000 games/min.
- **Gate G3 (Week 3):** Digital prototypes for P-A (Allure) and P-B (Stance), local JSONL telemetry, and the first balance experiment (**EXP-001**).
- **Gate G4 (Week 4):** Within-subject adult playtesting, comfort/fun evaluation, and the `HOOK-001.md` month-one hook decision.

## Architecture & Technology

- **Front-End Client (`game/`):** Built with [Godot 4.7.2](https://godotengine.org/). GDScript drives scenes, UI, animation, and input, interfacing with native logic through GDExtension.
- **Deterministic Simulation Core (`game/src/cpp/rules_core/`):** A dependency-free C++20 library implementing deterministic game logic, seeded PRNG streams (SplitMix64), and state transitions without dynamic allocation in the hot path.
- **GDExtension Bridge (`game/src/cpp/`):** Registers `RulesCore` classes using `godot-cpp` (`godot-4.5-stable` ABI compatibility).
- **Localization (i18n):** All player-facing strings are localized from day one via Godot translation CSV (`game/i18n/strings.csv`), avoiding hard-coded UI strings.
- **Simulation Harness (`rp_sim`, planned Week 2):** Headless C++ CLI for running batch automated simulations (greedy and MCTS bots) for balance evaluation and regression testing.
- **Dormant Android Client (`android/`):** Kotlin Android application module (`com.acfharbinger.rogueplay`), kept dormant until post-1.0 mobile development.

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

See [`.agent/AGENTS.md`](.agent/AGENTS.md) for agent protocols, engineering standards, commit policies, and multi-agent coordination. Human contributors can consult [`git/CONTRIBUTING.md`](git/CONTRIBUTING.md).

## License

This project is dual-licensed under an open-core model:

- **Open source (free) — GNU AGPL-3.0.** Free to use, modify, and distribute under the terms of the [AGPL-3.0](LICENSE).
- **Commercial (paid).** For proprietary, closed-source, or commercial use, contact ACFHarbinger (<afonso.fernandes100@gmail.com>).
