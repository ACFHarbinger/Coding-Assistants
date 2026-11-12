# Technical Design Document: Project Rogue Play

*Technical specifications, engine boundaries, and architecture invariants for Project Rogue Play, derived from [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md).*

---

## 1. Architectural System Overview

**Project Rogue Play** uses a decoupled architecture separating game presentation from deterministic combat simulation:

- **Presentation Client (`game/`):** Built with **Godot 4.7.2** using GDScript for UI, scene lifecycle, rendering, input handling, and audio.
- **Simulation Core (`game/src/cpp/rules_core/`):** A dependency-free **C++20** library implementing game rules, data structures, and state transitions.
- **Native Extension Interface (`game/src/cpp/`):** A **GDExtension** bridge using `godot-cpp` (pinned to `godot-4.5-stable` for Godot 4.7 forward compatibility) exposing `RulesCore` classes.
- **Simulation Harness (`game/src/cpp/rp_sim/`):** A standalone C++ CLI tool for headless bot play and high-throughput balance experiments.

---

## 2. Core Invariants

1. **Pure State Transitions:**
   ```cpp
   RulesState step(const RulesState& state, const Action& action);
   ```
   State transitions take an immutable state and action and return a new state. Transitions produce zero side-effects outside the returned state.
2. **Zero Dynamic Allocation in Simulation Hot Path:** No heap allocations (`new`, `malloc`, dynamic container resizing) occur during `step()` execution. State structures use fixed-size buffers and stack allocation.
3. **Seeded PRNG Streams:** The simulation core uses independent SplitMix64 pseudo-random streams for combat resolution and reward generation, guaranteeing platform-independent, byte-identical replays across machines.
4. **Data-Driven Cards:** Cards are defined in validated JSON schemas, eliminating hardcoded card behaviors.
5. **Strict i18n from Day One:** Player-facing strings are resolved via Godot translation CSV (`game/i18n/strings.csv`). Hardcoded player strings are prohibited.

---

## 3. Presentation and content tiers

**Owner, 2026-11-12.** Explicit adult content is allowed in the Steam/PC base game and may affect gameplay. The earlier "one rules core, two presentation tiers" split is superseded.

- Allure meter values (0–10) and threshold events stay as specified in `rules-v0.md`. This note does not change any number.
- Assets are classified in content manifests into tiers:
  - **T0 (Neutral asset tag):** UI, frames, system text and other assets with no adult content. A manifest tag only; there is no T0 cut of the game (ROADMAP D8).
  - **T1 (Suggestive):** suggestive portraits and text in the base game.
  - **T2 (Explicit):** explicit illustrations and text in the base game. A validator check that still rejects a T2 asset unless `depot` is `dlc` was not changed in this documentation pass.

---

## 4. Build & Tooling Specifications

| Component | Technology | Version / Standard |
| --- | --- | --- |
| Engine | Godot Engine | 4.7.2 |
| Rules Core | C++ | C++20 |
| GDExtension | `godot-cpp` | `godot-4.5-stable` |
| Build Tool | CMake | ≥ 3.22 |
| Linter / Formatter | `gdtoolkit` | 4.5.0 (`gdlint`, `gdformat`) |
| Dormant Mobile | Kotlin / Android | Kotlin 2.0 / AGP 8.5 (deferred post-1.0) |
