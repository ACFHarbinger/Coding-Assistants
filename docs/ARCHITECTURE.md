# Architecture

## Overview

**Project Rogue Play** is an anime roguelike deckbuilder developed for desktop (Steam) first. The architecture is built around a clean, enforced separation between presentation and simulation: a **Godot 4.7.2 front end** driving the player experience and an independent, deterministic, dependency-free **C++20 rules core (`rules_core`)** executing game state transitions.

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
                            │ Pure C++ API
┌───────────────────────────┴────────────────────────────┐
│               rp_sim Headless CLI (C++20)              │
│   • Bot policies (random, greedy, strict baselines)    │
│   • High-throughput batch runs (≥1,000 games/min)      │
│   • Replay logs, EXP-001/002/003 balance suites        │
└────────────────────────────────────────────────────────┘
```

Mobile platforms (Android/iOS) are dormant and intentionally deferred until after the desktop 1.0 release.

---

## Module Boundaries

### 1. Game Client (`game/`)

- `src/cpp/rules_core/` — Deterministic C++20 simulation library. Houses state definitions, pure transition functions (`step(state, action)`), combat and reward PRNG streams (SplitMix64), and card effect evaluators. Contains **no Godot dependencies, no UI code, no I/O, and no wall-clock time**.
- `src/cpp/` — GDExtension bridge code (`register_types.cpp`, `rules_core_extension.cpp`). Uses `godot-cpp` (pinned to the `godot-4.5-stable` tag for Godot 4.7 compatibility) to expose the C++ simulation to GDScript as `RulesCore`.
- `scenes/` — Godot scene files (`.tscn`), including the main scene (`res://scenes/main.tscn`), menu screens, and battle scenes (`res://scenes/battle/grey_box_fight.tscn`).
- `scripts/` — GDScript presentation and UI logic handling player input, animation sequencing, visual effects, and scene management. Presentation logic only; all rules decisions originate in `RulesCore`.
- `scripts/telemetry/` — Local, offline JSONL telemetry logging (`TelemetryLog`, Schema Version 1), capturing session events without personal data or network beacons.
- `tests/` — Test suites, including native CTest unit tests (`tests/native/`) and headless GDScript smoke tests (`tests/rules_core_smoke.gd`, `tests/run_smoke.gd`, etc.).
- `i18n/` — Translation files (`strings.csv`). All player-facing strings are resolved through Godot's localization system via keys (e.g. `tr("ui.title")`), strictly avoiding hardcoded text.

### 2. High-Throughput Simulation Harness (`game/src/cpp/rp_sim/`)

A standalone headless C++20 CLI executable designed for high-throughput automated simulation without launching the Godot engine:
- **Throughput**: Verified at 690,000–709,000 games/min on P-A and 400,000–447,000 games/min on P-B on a single CPU core (greatly exceeding the Gate G2 threshold of ≥1,000 games/min).
- **Determinism**: Produces byte-identical JSONL game output and matching 64-bit replay hashes (`log_fnv1a`) from a given seed across multiple runs.
- **Bot Policies**: Implements `random`, `greedy`, `greedy_blind`, `greedy_meter`, and `greedy_blind_strict` policies, alongside search extensions (`--search beam`).
- **Empirical Balancing**: Powers balance experiments (**EXP-001**, **EXP-002**, **EXP-003**) and regression testing in CI without graphical dependencies.

### 3. Content Pipeline & Presentation Tiers

The project adheres to the architectural principle of **"one rules core, two presentation tiers"**:
- The C++ `rules_core` tracks the adult content mechanic purely in neutral, mathematical terms: an **Allure** meter (0–10), **Composure/Abandon** states, and threshold events. All card numbers, probabilities, and win-rates are identical across tiers.
- **T0 (Neutral asset tag)**: assets with no adult content, suitable for store surfaces and marketing. A manifest tag only; there is no T0 cut of the game (ROADMAP D8).
- **T1 (Suggestive)**: Base game presentation (portraits, flirtation dialogue, suggestive scene cards) providing a complete M-rated experience.
- **T2 (Explicit)**: Explicit illustrations and text variants packaged exclusively into a separable Steam Adults-Only DLC depot.
- Content manifests strictly enforce tier separation; CI gates prevent T2 assets from entering the base depot.

### 4. Art Desk & Control Service (`control/`, `dashboard/`)

The art desk provides a local, loopback environment for reviewing, editing, and curating game art assets:
- **`control/`**: Loopback control service running Python standard library (`python3 -m src.main`). Binds strictly to `127.0.0.1:8877` with no external network egress. Manages art review jobs, PNG edits/rotations, T0 screens, curation stats, economy/ledger tracking, ComfyUI integration, and local llama.cpp preset listings. Working state, generated bytes, and review logs remain under `$ROGUE_PLAY_DATA`.
- **`dashboard/`**: Tauri desktop shell wrapping a React 19 + TypeScript UI. Communicates exclusively with `http://127.0.0.1:8877`. Started via `just dashboard` (launches control API and desktop window) or `just dashboard-browser` (launches control API and Vite dev server at `http://127.0.0.1:5177`).
- **T0-Only Review Rule & Human Gate**: All prototype and base game assets are strictly **T0** (SFW, non-explicit, universal). The desk enforces a mandatory human keep/reject review before any asset can be promoted into the game client; the human review step cannot be bypassed by automated API calls, and refused LoRA models remain blocked.

### 5. Anime Slide Deck Tooling (`docs/deck/`)

A dedicated slide deck generation environment under [`docs/deck/`](deck/README.md) built with `python-pptx`, `Pillow`, and `lxml` (managed via `uv sync --project docs/deck`):
- **Drawing Primitives**: Uses a native Python drawing kit (`scripts/lib.py`, `scripts/kit.py`) to render cards, typed nodes, and charts in the Rogue Play palette.
- **Slide Courses**: Generates `Anime_Art_Production.pptx` (56 slides on models, pipelines, and LoRA training) and `Anime_Game_Asset_Delivery.pptx` (37 slides on manifests, scales, and integration).
- **Picture Provenance**: Validated via `scripts/validate.py`. All slide illustrations must match SHA-256 hashes in `docs/deck/assets/manifest.json` or originate from `game/`.

### 6. Dormant Android Client (`android/`)

A dormant Kotlin Android client exists under `android/` (`com.acfharbinger.rogueplay`, Kotlin 2.0.20, AGP 9.3.1). It is retained for future mobile development following the desktop 1.0 release, but is not part of the active month-one desktop loop. The root `justfile` includes no recipes for it; run `./gradlew` directly if working on it.

### 7. Optional Backend (`infra/`)

The repository contains optional deployment scaffolding under `infra/` (Docker, Kubernetes, Terraform). Rogue Play is designed as a standalone offline single-player game; backend infrastructure is reserved for optional post-launch features (such as opt-in cloud saves or telemetry sync).

---

## Architectural Invariants (Enforced in CI)

1. **Sim/Presentation Boundary**: If `rules_core` depends on Godot headers, links Godot libraries, or GDScript implements gameplay rules, CI rejects the build.
2. **Determinism**: No wall-clock time, unseeded entropy, or iteration order dependence in simulation code. Two runs with the same seed must produce identical replay logs.
3. **No Allocation in Simulation Hot Paths**: Heap allocations during `step(state, action)` are prohibited.
4. **Data-Driven Cards**: Card effect schemas are strictly validated; unknown effect types fail CI.
5. **No Hardcoded Strings**: Every player-facing string must pass through `game/i18n/strings.csv`.

---

## Architecture Decision Records

Significant, hard-to-reverse architectural decisions are documented under [`docs/adr/`](adr/0001-record-architecture-decisions.md) using the Michael Nygard ADR format.
