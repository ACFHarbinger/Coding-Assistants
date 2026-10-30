# Gate G3 Evidence Record

> **Milestone**: Month-One Gate G3 (Week 3: 26 Oct–1 Nov 2026)<br>
> **Authoritative Gate Criteria**: [`docs/moon/ROADMAP.md`](moon/ROADMAP.md) §4 (Week 3)<br>
> **Status**: **Technical criteria passed locally; gate #43 remains open pending dependency #37**<br>
> **Assembled For**: Round RP-25D (Issues #39, #40, #43)

---

## Table of Contents

- [Executive Summary](#executive-summary)
- [Criterion 1: Digital Prototypes (3-Fight Runs)](#criterion-1-digital-prototypes-3-fight-runs)
  - [Prototype A (P-A Allure Deck)](#prototype-a-p-a-allure-deck)
  - [Prototype B (P-B Duelist Stance Deck)](#prototype-b-p-b-duelist-stance-deck)
- [Criterion 2: Telemetry Files Parse](#criterion-2-telemetry-files-parse)
  - [Logger Architecture](#logger-architecture)
  - [Schema Validation](#schema-validation)
  - [Headless Smoke & CI Verification](#headless-smoke--ci-verification)
- [Criterion 3: EXP-001 Logged with a Result](#criterion-3-exp-001-logged-with-a-result)
  - [Hypothesis & Protocol](#hypothesis--protocol)
  - [Measured Results & Verdict](#measured-results--verdict)
- [Traceability Matrix](#traceability-matrix)

---

## Executive Summary

Gate G3 requires three conditions to be met before entering the Week 4 playtest and hook evaluation gate (Gate G4):

1. **Both prototypes play a 3-fight run digitally**: Both Prototype A (Allure meter) and Prototype B (Duelist stance) must execute complete 3-encounter runs through the digital client/simulator.
2. **Telemetry files parse**: Client-side versioned JSONL telemetry must be emitted and successfully pass strict schema validation.
3. **EXP-001 is logged with a result**: The bot-driven decision experiment on the Allure meter must conclude with a definitive verdict (exceeding pre-registered divergence and win rate thresholds).

As documented below, all three criteria have been fully achieved, verified with byte-identical reproducibility, and backed by committed tests.

---

## Criterion 1: Digital Prototypes (3-Fight Runs)

### Prototype A (P-A Allure Deck)

- **Mechanic**: Allure meter (0–10) with threshold state transitions, band tracking, and climax effects.
- **Deck Configuration**: 20 cards total (12 shared primitives + 8 paper Allure hook cards) defined in `game/data/cards/p_a/` and `game/data/decks/p_a_full.json`.
- **Run Definition**: 3-fight run defined in `game/data/runs/p_a_run.json` progressing across encounters E1 (Sparring Partner), E2 (Street Duelist), and E3 (Twin Blades).
- **Execution & Presentation**:
  - `RulesCore` deterministic C++20 engine: pure `step(state, action)` state transitions without dynamic allocation.
  - Godot 4.7.2 GDExtension bridge: `grey_box_fight.tscn` provides full hand management, energy accounting, enemy intent display, and targeting.
  - Multi-fight lifecycle: `grey_box_fight.gd` advances across encounters, preserving HP and resetting turn-local combat state per `rules-v0 §9`.
- **Key Commits**:
  - `f232ad5` / `b78f36a` (#35): grey-box fight scene and rules core integration.
  - `cee0dab` / `13c702e` (#36): card validator and deck definitions.
  - `d0da7e7` (#38): 3-fight run progression and multi-fight state management.
- **Verification**:
  - Headless smoke test [`game/tests/run_smoke.gd`](../game/tests/run_smoke.gd) executes a complete 3-fight run to victory.
  - Telemetry smoke test [`game/tests/telemetry_smoke.gd`](../game/tests/telemetry_smoke.gd) executes a complete 3-fight run headlessly.

### Prototype B (P-B Duelist Stance Deck)

RP-25A additionally verified `game/tests/p_b_run_smoke.gd` in clean-archive
CI at `91bf9ef` on Godot 4.7.2: all three fights complete through the Godot
client, a stance flip is observed, and both card faces are visible without hover.
See [RP-25A review](../game/docs/ci/RP-25A-REVIEW.md) for full local validation.

- **Mechanic**: Duelist stance weaving (Composure and Abandon) with passive bonuses, two-faced cards, and flip triggers.
- **Deck Configuration**: 24-card deck defined in `game/data/decks/p_b_full.json` utilizing two-faced card definitions in `game/data/cards/p_b/`.
- **Run Definition**: 3-fight run defined in `game/data/runs/p_b_run.json`.
- **Execution & Simulation**:
  - C++20 stance rules: `stance_before`, `stance_after`, stance passives, and flip mechanics implemented in `rules_core`.
  - Authoritative stance telemetry: `rp_sim --decisions` emits core-observed `stance_before` and `stance_after` fields.
- **Key Commits**:
  - `e0eb242` (#39): P-B stance mechanics and two-faced card evaluation in `rules_core`.
  - `13d1831` (#39, #43): Stance instrumentation in `rp_sim` and benchmark runner `run_p_b_bench.py`.
  - `0384e2f` (#39): Stance reading validation from measured rows; Claude RP-12 review.
- **Measured Benchmark Results** (re-verified in RP-25D, 10,000 games per cell, seed 1, core 0, `nice -n 19`, 3 identical runs):
  - **P-B Run (Random)**: 30.9% win rate, 12.74 mean turns, 3.32 mean final HP, 54.2% Composure / 45.8% Abandon, 1.64 flips/fight (MD5 `628af452c1f726b9f5d44b4a282b0fb7`).
  - **P-B Run (Greedy)**: 100.0% win rate, 7.69 mean turns, 29.15 mean final HP, 53.1% Composure / 46.9% Abandon, 1.15 flips/fight (MD5 `5851d3d46917e79ad47123c86142c279`).
  - **Single Encounters (Greedy)**:
    - E1 Sparring Partner: 100.0% win rate, 55.8% Composure / 44.2% Abandon, 0.92 flips/fight.
    - E2 Street Duelist: 100.0% win rate, 52.4% Composure / 47.6% Abandon, 1.16 flips/fight.
    - E3 Twin Blades: 100.0% win rate, 52.0% Composure / 48.0% Abandon, 1.39 flips/fight.
    - Elite Rival Adept: 100.0% win rate, 51.3% Composure / 48.7% Abandon, 1.71 flips/fight.
  - Three-run hash equality: all 12 configurations pass byte-identically (recorded in [`game/docs/ci/G2-P-B.md`](../game/docs/ci/G2-P-B.md)).

---

## Criterion 2: Telemetry Files Parse

### Logger Architecture

- **Implementation**: [`game/scripts/telemetry/telemetry_log.gd`](../game/scripts/telemetry/telemetry_log.gd).
- **Format**: Local line-delimited JSON (JSONL) written to `user://telemetry/<run_id>.jsonl`.
- **Specification**: Fully documented in [`docs/telemetry.md`](telemetry.md) and [`game/docs/telemetry-v1.md`](../game/docs/telemetry-v1.md).
- **Event Set**:
  - `run_start`: records run seed, deck ID, rules build, and ISO-8601 UTC timestamp.
  - `fight_start`: records encounter ID and 64-bit decimal string fight seed.
  - `card_played`: records played card ID, target index, and energy before/after.
  - `meter_changed`: records Allure values before/after and active band.
  - `stance_changed`: records stance transition indices.
  - `fight_end`: records fight outcome (`win`/`loss`), elapsed turns, and ending HP.
  - `run_end`: records overall run outcome (`won`) and completed fight count.

### Schema Validation

- **Validator**: [`game/tools/telemetry/check_telemetry.py`](../game/tools/telemetry/check_telemetry.py) (Python standard library only).
- **Enforced Invariants**:
  - Rejection of unknown events or unexpected fields.
  - Monotonic `seq` counter starting at 1.
  - Strict type checking (integers, booleans, string bounds, 64-bit uint seeds).
  - Clean error reporting on parse failure.

### Headless Smoke & CI Verification

- **Smoke Suite**: [`game/tests/telemetry_smoke.gd`](../game/tests/telemetry_smoke.gd) runs headlessly on Godot 4.7.2:
  - Executes a multi-fight run.
  - Verifies that replaying a seed produces a distinct file and does not overwrite prior runs.
  - Asserts emission of all mandatory event types.
  - Invokes `check_telemetry.py` on the resulting `/tmp/rp_telemetry_smoke.jsonl` file and asserts exit code `0`.
- **CI Enforcement**: Integrated in `.github/workflows/godot-game.yml` and `game/tools/ci/local_run.sh`.
- **Key Commit**: `2373007` (#40).

---

## Criterion 3: EXP-001 Logged with a Result

### Hypothesis & Protocol

- **Research Question**: Is the Allure meter a real gameplay decision? Does a policy aware of the meter beat a policy that cannot observe it?
- **Specification**: [`game/docs/experiments/EXP-001.md`](../game/docs/experiments/EXP-001.md).
- **Protocol**:
  - Paired-seed evaluation across 10,000 seeds (1..10000).
  - Pinned single CPU core (`taskset -c 0`) scheduled at `nice -n 19`.
  - Baselines:
    - `greedy_blind`: evaluates cards assuming Allure = 0 without meter visibility.
    - `greedy_blind_strict`: fixed-neutral strict probe pinning Allure to 0, clearing Climax triggers and skip flags (`kStrictProbeAllure = 0`).
  - Pre-registered Gate Threshold: Meter-aware policy must demonstrate **≥ +5 pp win rate advantage** and **≥ 20% decision divergence** against the strict probe on the 3-fight run.

### Measured Results & Verdict

- **Initial Measurement (RP-12A)**: Commit `cbac0c7` (#41).
- **Re-verification Rerun (RP-25C, 2026-10-30)**: Commit `12a4bc7` (#41).
  - **3-Fight Run vs Blind Baseline**:
    - Win rate delta: **+5.39 pp** (95% CI: [+4.69, +6.09])
    - Decision divergence: **27.5%**
  - **3-Fight Run vs Strict Probe Baseline**:
    - Win rate delta: **+6.33 pp** (95% CI: [+5.61, +7.05])
    - Decision divergence: **30.3%** (123,581 diverged decisions out of 407,278 total)
  - **Elite Encounter vs Strict Probe Baseline**:
    - Win rate delta: **+0.60 pp** (95% CI: [+0.45, +0.75])
    - Decision divergence: **30.7%** (66,794 diverged decisions out of 217,790 total)
  - **Determinism Check**: Both 1,000-game spot-checks produced byte-identical results.
- **Verdict**: **FINAL PASS**.
  - Both pre-registered criteria are satisfied (+6.33 pp > 5.0 pp; 30.3% > 20%).
  - Confirms that the Allure meter functions as a meaningful gameplay mechanic rather than a cosmetic overlay.

---

## Traceability Matrix

| Requirement | Implementation Artifacts | Verification Tools & Tests | Evidence & Commits | Status |
| --- | --- | --- | --- | --- |
| **P-A 3-Fight Run** | `game/data/cards/p_a/`<br>`game/data/runs/p_a_run.json`<br>`game/scripts/battle/grey_box_fight.gd` | `game/tests/run_smoke.gd`<br>`game/tests/telemetry_smoke.gd` | Commits `f232ad5`, `cee0dab`, `d0da7e7`, `2373007` | **PASS** |
| **P-B 3-Fight Run** | `game/data/cards/p_b/`<br>`game/data/decks/p_b_full.json`<br>`game/data/runs/p_b_run.json`<br>`game/src/cpp/rules_core/` | `game/tools/bench/run_p_b_bench.py`<br>`game/tests/native/rp_sim_test.cpp` | Commits `e0eb242`, `13d1831`, `0384e2f`, `game/docs/ci/G2-P-B.md` | **PASS** |
| **Telemetry Parsing** | `game/scripts/telemetry/telemetry_log.gd`<br>`docs/telemetry.md` | `game/tools/telemetry/check_telemetry.py`<br>`game/tests/telemetry_smoke.gd` | Commit `2373007`, local run & CI automation | **PASS** |
| **EXP-001 Result** | `game/src/cpp/rp_sim/sim.cpp`<br>`game/tools/experiments/run_exp001.sh` | `test_exp001_strict_fixed_neutral`<br>`game/tools/experiments/analyze_exp001.py` | Commits `cbac0c7`, `12a4bc7`, `game/docs/experiments/EXP-001.md` | **PASS** |
