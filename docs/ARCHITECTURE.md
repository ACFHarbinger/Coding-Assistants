# Architecture

## Overview

**Project Rogue Play** is an anime roguelike deckbuilder developed for desktop (Steam) first. The architecture is built around a clean separation between presentation and simulation: a **Godot 4.7.2 front end** driving the player experience and a deterministic, dependency-free **C++20 rules core (`rules_core`)** executing game state transitions.

```
┌────────────────────────────────────────────────────────┐
│                   Godot 4.7.2 Client                   │
│   (GDScript: scenes, UI, animation, audio, input)      │
└───────────────────────────┬────────────────────────────┘
                            │ GDExtension FFI (godot-cpp)
┌───────────────────────────▼────────────────────────────┐
│                  RulesCore GDExtension                 │
│              (Type registration & bridge)              │
└───────────────────────────┬────────────────────────────┘
                            │ Pure C++ API
┌───────────────────────────▼────────────────────────────┐
│                  rules_core (C++20)                    │
│   • Pure step(state, action) state transitions         │
│   • Seeded PRNG streams (SplitMix64)                   │
│   • Zero allocation in simulation hot path             │
│   • Data-driven card effect grammar                    │
└───────────────────────────▲────────────────────────────┘
                            │
┌───────────────────────────┴────────────────────────────┐
│               rp_sim Headless CLI (Planned)            │
│   • Bot policies (greedy, MCTS-lite)                   │
│   • High-throughput batch runs (≥1,000 games/min)      │
│   • Replay logs, EXP-001/002/003 balance suites        │
└────────────────────────────────────────────────────────┘
```

Mobile platforms (Android/iOS) are dormant and intentionally deferred until after the desktop 1.0 release.

## Module Boundaries

### Game Client (`game/`)

- `src/cpp/rules_core/` — Deterministic C++20 simulation library. Houses state definitions, pure transition functions (`step(state, action)`), combat and reward PRNG streams (SplitMix64), and card effect evaluators. Contains no Godot dependencies, no UI code, and no platform-specific calls.
- `src/cpp/` — GDExtension bridge code (`register_types.cpp`, `rules_core_extension.cpp`). Uses `godot-cpp` (pinned to `godot-4.5-stable` for Godot 4.7 compatibility) to expose the C++ simulation to GDScript.
- `scenes/` — Godot scene files (`.tscn`), including the main title scene (`res://scenes/main.tscn`) and battle/encounters scenes.
- `scripts/` — GDScript client logic handling player input, animation sequencing, visual effects, and scene management.
- `tests/` — Test suites, including native CTest unit tests (`tests/native/`) and headless GDScript smoke tests (`tests/rules_core_smoke.gd`).
- `i18n/` — Translation files (`strings.csv`). All player-facing strings are resolved through Godot's localization system via keys (e.g. `tr("ui.title")`), strictly avoiding hardcoded text.

### Simulation Harness (`game/src/cpp/rp_sim/`, Planned Week 2)

A standalone headless C++ CLI executable designed for high-throughput headless simulation:
- Runs automated bot policies (random, greedy, and MCTS-lite).
- Designed to achieve ≥1,000 complete games per minute on a single CPU core (stretch target: 1,000 games/second).
- Produces deterministic, byte-identical replay logs across machines from a given seed.
- Powers balance experiments (**EXP-001**, **EXP-002**, **EXP-003**) and regression testing in CI without launching the Godot engine.

### Content Pipeline & Presentation Tiers

The project adheres to the architectural principle of **"one rules core, two presentation tiers"**:
- The C++ `rules_core` tracks the adult content mechanic purely in neutral, mathematical terms: an **Allure** meter (0–10), **Composure/Abandon** states, and threshold events. All card numbers, probabilities, and win-rates are identical across tiers.
- **T0 (Clean):** Universal, non-suggestive assets.
- **T1 (Suggestive):** Base game presentation (portraits, flirtation text, suggestive scene cards) providing a complete M-rated experience.
- **T2 (Explicit):** Explicit illustrations and text variants packaged exclusively into a separable Steam Adults-Only DLC depot.
- Content manifests strictly enforce tier separation; CI gates prevent T2 assets from entering the base depot.

### Dormant Android Client (`android/`)

A dormant Kotlin Android client exists under `android/app/` (`com.acfharbinger.rogueplay`). It is retained for future mobile development following the desktop 1.0 release, but is not part of the active month-one desktop loop.

### Optional Backend (`infra/`)

The repository contains optional deployment scaffolding under `infra/` (Docker, Kubernetes, Terraform). Rogue Play is designed as a standalone offline single-player game; backend infrastructure is reserved for optional post-launch features (such as opt-in cloud saves or telemetry sync).

## Architecture Decision Records

Significant, hard-to-reverse architectural decisions are documented under [`docs/adr/`](adr/0001-record-architecture-decisions.md) using the Michael Nygard ADR format.
