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

---

## Module Boundaries

### 1. Game Client (`game/`)

- `src/cpp/rules_core/` — Deterministic C++20 simulation library. Houses state definitions, pure transition functions (`step(state, action)`), combat and reward PRNG streams (SplitMix64), and card effect evaluators. Contains **no Godot dependencies, no UI code, no I/O, and no wall-clock time**.
- `src/cpp/bridge/` — GDExtension bridge (`rules_core_bridge.cpp`, `register_types.cpp`). This is the only tree that includes godot-cpp. `godot-cpp` is pinned to commit `507ed9d840c01a3c5b2a39af8bb4000bfac30bf5` (`10.0.0-stable`, `GODOTCPP_API_VERSION=4.7`) and exposes the C++ simulation to GDScript as `RulesCore`.
- `scenes/` — Godot scene files (`.tscn`), including the main scene (`res://scenes/main.tscn`), menu screens, and battle scenes (`res://scenes/battle/grey_box_fight.tscn`).
- `scripts/` — GDScript presentation and UI logic handling player input, animation sequencing, visual effects, and scene management. Presentation logic only; all rules decisions originate in `RulesCore`.
- `scripts/telemetry/` — Local, offline JSONL telemetry logging (`TelemetryLog`, Schema Version 1), capturing session events without personal data or network beacons.
- `test/` — Test suites, including native CTest unit tests (`test/native/`), headless GDScript smoke tests (`test/rules_core_smoke.gd`, `test/run_smoke.gd`, etc.), and Python tool tests (`test/tools/`).
- `i18n/` — Translation files (`strings.csv`). All player-facing strings are resolved through Godot's localization system via keys (e.g. `tr("ui.title")`), strictly avoiding hardcoded text.

### 2. High-Throughput Simulation Harness (`game/src/cpp/rp_sim/`)

A standalone headless C++20 CLI executable designed for high-throughput automated simulation without launching the Godot engine:
- **Throughput**: Verified at 690,000–709,000 games/min on P-A and 400,000–447,000 games/min on P-B on a single CPU core (greatly exceeding the Gate G2 threshold of ≥1,000 games/min).
- **Determinism**: Produces byte-identical JSONL game output and matching 64-bit replay hashes (`log_fnv1a`) from a given seed across multiple runs.
- **Bot Policies**: Implements `random`, `greedy`, `greedy_blind`, `greedy_meter`, and `greedy_blind_strict` policies, alongside search extensions (`--search beam`).
- **Empirical Balancing**: Powers balance experiments (**EXP-001**, **EXP-002**, **EXP-003**) and regression testing in CI without graphical dependencies.

### 3. Content pipeline

**Owner, 2026-11-12.** Explicit adult content is allowed in the Steam/PC base game and may affect gameplay. The earlier "one rules core, two presentation tiers" split is superseded. `rules_core` remains the only rules implementation: an **Allure** meter (0–10), **Composure/Abandon** states, and threshold events. This note does not change any number.

Tiers are defined in [GDD §4](design/game_design_document.md):

- **T0 (Safe for work)**: no adult content. The UI, menus, icons, environments, store surfaces and other innocuous assets stay T0 even though characters and cards start at T1. There is no T0 cut of the game (ROADMAP D8).
- **T1 (Highly suggestive)**: suggestive portraits, flirtation dialogue, and suggestive scene cards in the base game. No nudity.
- **T2 (Fully explicit)**: explicit illustrations and text in the base game.

### 4. Asset & ML Pipeline (`pipeline/`, `harness/`)

- **`pipeline/`** ([`pipeline/README.md`](../pipeline/README.md)): Consolidates offline asset tooling, media processing, LoRA training, and advisory evaluation outside `game/`:
  - `pipeline/src/assets/`: Character sheets, batch/clip runners, Ogg Theora encoding, pose/animation/FX/rig helpers, SVG icon checks, procedural SFX, and manifest/verdict registry tools (shared repo paths in `_paths.py`; scoped lint/type configs in `pipeline/ruff.assets.toml`, `pipeline/mypy.ini`, `pipeline/pyrightconfig.json`).
  - `pipeline/src/{extract,stitch,judge,train}/`: Frame extractor v0, clean-room Stitcher v0, advisory learned judge (owner eyes remain authoritative), and LoRA training/evaluation helpers.
  - `pipeline/src/filter/`: Protected tag-screening module (`AGENTS.md` §1).
  - `pipeline/data/{comfyui,generation}/` & `pipeline/configs/`: ComfyUI workflows/sheets/prompts/locks, local llama.cpp presets, and pipeline YAML configs.
- **`harness/`** ([`harness/README.md`](../harness/README.md)): Standalone, Python-stdlib-only synthetic benchmark harness (`stitch_harness`) providing GPU-free stitch and extractor verification cases (`just stitch-harness`, `just stitch-v0`).

### 5. Art Desk & Control Service (`control/`, `desk/`)

The art desk provides a local, loopback environment for reviewing, editing, and curating game art assets:
- **`control/`**: Loopback control service running Python standard library (`python3 -m src.main`). Binds strictly to `127.0.0.1:8877` with no external network egress. Manages art review jobs, PNG edits/rotations, curation stats, economy/ledger tracking, ComfyUI integration, and local llama.cpp preset listings. Supervises `pipeline/` over subprocesses without importing it directly. Working state, generated bytes, and review logs remain under `$ROGUE_PLAY_DATA`.
- **`desk/`**: Native C++17/Qt 6 + libmpv desktop app (the only desk since #236 retired the Tauri/React web `dashboard/`). Communicates exclusively with `http://127.0.0.1:8877`. Started via `just dashboard` (builds and launches the app, which starts the control API itself when the port is free). See `docs/planning/native-desk-plan.md`.
- **Human Gate**: Every generated asset, whatever its tier (T0, T1 or T2), goes through a human keep/reject step that cannot be bypassed. Models that are not pinned in `pipeline/data/comfyui/models.lock.json` are refused by the batch runner. **Owner, 2026-11-12:** suggestive and explicit assets may ship in the Steam/PC base game.

### 6. Anime Slide Deck Tooling (`docs/deck/`)

A dedicated slide deck generation environment under [`docs/deck/`](deck/README.md) built with `python-pptx`, `Pillow`, and `lxml` (managed via `uv sync --project docs/deck`):
- **Drawing Primitives**: Uses a native Python drawing kit (`scripts/lib.py`, `scripts/kit.py`) to render cards, typed nodes, and charts in the Rogue Play palette.
- **Slide Courses**: Generates `Anime_Art_Production.pptx` (56 slides on models, pipelines, and LoRA training) and `Anime_Game_Asset_Delivery.pptx` (37 slides on manifests, scales, and integration).
- **Picture Provenance**: Validated via `scripts/validate.py`. All slide illustrations must match SHA-256 hashes in `docs/deck/assets/manifest.json` or originate from `game/`.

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
