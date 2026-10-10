# Testing Guide

The **Project Rogue Play** testing strategy is tiered across native unit tests, headless engine smoke tests, static script analysis, and a high-throughput simulation harness.

| Layer | Location | Framework / Tool | Command |
| --- | --- | --- | --- |
| Native C++ Unit Tests | `game/tests/native/` | CTest / Standalone runner | `ctest --test-dir game/build --output-on-failure` |
| Headless Engine Smoke | `game/tests/` | Godot 4.7.2 Headless | `godot --path game --headless --script res://tests/rules_core_smoke.gd` |
| GDScript Syntax Check | `game/` | Godot 4.7.2 Headless | `godot --headless --check-only -s <script>` |
| GDScript Lint & Format | `game/` | `gdtoolkit` (4.5.0) | `gdlint game/ && gdformat --check game/` |
| Simulation Harness (Planned) | `game/src/cpp/rp_sim/` | Standalone C++ CLI | `./game/build/rp_sim --seed 12345 --games 1000` |
| Android Unit Tests (Dormant) | `android/app/src/test/` | JUnit 4 + `kotlin.test` | `./gradlew testDebugUnitTest` |

## What Goes Where

### 1. Native C++ Unit Tests (`game/tests/native/`)
- Pure state transitions: verifying `step(state, action)` produces exact, deterministic outputs.
- Seeded PRNG streams: validating independent SplitMix64 streams for combat vs. reward events.
- Card effect grammar: testing damage calculation, block absorption, energy depletion, and status application.
- Allure meter logic: ensuring threshold crossings emit appropriate event flags.
- Zero-allocation invariants: ensuring no heap churn occurs during state transitions.

### 2. Headless Godot Smoke Tests (`game/tests/`)
- GDExtension binding: confirming `RulesCore` is registered and accessible via GDScript.
- Localization integrity: verifying translation keys resolve without missing strings.
- Scene loading: ensuring root scenes instantiate cleanly without errors or dangling dependencies.

### 3. Simulation Harness (`rp_sim`, Planned Week 2)
- High-throughput simulation: executing ≥1,000 games per minute on a single CPU core.
- Replay reproducibility: asserting that identical seeds yield byte-identical replay logs across machines.
- Balance experiments: executing automated bot policies (greedy and MCTS-lite) to measure win rates and archetype viabilities (EXP-001, EXP-002, EXP-003).

### 4. Dormant Android Tests (`android/`)
- Unit and instrumented tests for the dormant mobile client (retained for post-1.0 mobile roadmap).

## Continuous Integration (CI)

- **`godot-game.yml`:** Builds C++ `rules_core` with CMake, executes native `ctest`, installs `gdtoolkit`, verifies GDScript syntax and formatting, and runs the headless Godot smoke test against Godot 4.7.2.
- **`docs.yml`:** Validates navigation integrity, builds the documentation website, and deploys to GitHub Pages.
- **`ci.yml`:** Checks the dormant Android Kotlin client (`lint`, unit tests).

## Writing Tests

- Native tests must remain dependency-free and deterministic. Never use wall-clock time or unseeded random sources.
- GDScript smoke tests should exit with code `0` on success and non-zero on assertion failure (`OS.exit_code`).
- Player-facing strings in tests or scenes must be referenced via translation CSV keys, never hardcoded.
