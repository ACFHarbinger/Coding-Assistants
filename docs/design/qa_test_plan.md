# QA Test Plan: Project Rogue Play

*Quality assurance strategy, test tiers, and playtesting protocols for Project Rogue Play, derived from [`docs/moon/ROADMAP.md`](../moon/ROADMAP.md).*

---

## 1. Quality Assurance Strategy

The QA strategy is organized around four complementary verification layers:

```
┌────────────────────────────────────────────────────────┐
│                   Human Playtesting                    │
│      (Gate G4: Within-subject 3–5 adult sessions)      │
├────────────────────────────────────────────────────────┤
│             Simulation & Bot Regression (CI)           │
│        (EXP-001/002/003 via headless rp_sim CLI)       │
├────────────────────────────────────────────────────────┤
│               Headless Engine Smoke Tests              │
│       (Godot 4.7.2 headless scripts & gdtoolkit)       │
├────────────────────────────────────────────────────────┤
│                 Native C++ Unit Tests                  │
│       (rules_core_tests via CMake/CTest runner)        │
└────────────────────────────────────────────────────────┘
```

---

## 2. Testing Layers

### 2.1 Native C++ Unit Tests (`game/tests/native/`)
- Pure state transitions: `rules_core::step(state, action)`.
- Verifies deterministic output, seeded PRNG stream independence (SplitMix64), card energy and status resolution.
- Asserts zero heap allocations during the simulation step.
- Executed via `ctest --test-dir game/build --output-on-failure`.

### 2.2 Headless Engine Smoke Tests (`game/tests/`)
- Validates GDExtension class registration (`RulesCore`).
- Confirms scene instantiation and UI string localization resolution (`game/i18n/strings.csv`).
- Executed via `godot --path game --headless --script res://tests/rules_core_smoke.gd`.

### 2.3 Automated Simulation & Experiment Suites (`rp_sim`)
- **Throughput Target:** ≥ 1,000 games/min on a single CPU core.
- **Determinism Check:** Cross-machine byte-identical replay verification from identical seeds.
- **EXP-001:** Validates whether the Allure meter influences decision outcomes by comparing meter-aware bots against meter-blind bots over 10,000 games.
- **EXP-002:** Automated search-based seed validator verifying that unwinnable seeds remain < 2%.
- **EXP-003:** CI regression suite running 10,000 bot games to detect win-rate anomalies across builds.

---

## 3. Human Playtesting Protocol (Gate G4)

External playtesting is conducted with 3–5 adult testers using a strict protocol:
- **Design:** Within-subject design with counterbalanced order (half play prototype A first, half play B first).
- **Session Structure:** 3 complete runs per prototype, followed by a structured 5-question survey:
  1. Fun and engagement rating.
  2. Replay intent: Target median ≥ 4/5 on "I wanted another run".
  3. Hook clarity: Can the tester explain the hook in one sentence without prompt? (Target: ≥ 3/5 testers).
  4. Comfort rating with the adult framing.
  5. Perceived mechanical balance.
- **Data Collection:** Automated local JSONL telemetry logging (`run_start`, `card_played`, `meter_changed`, `fight_end`).
