# Performance Benchmarks

Target performance budgets, determinism criteria, and planned benchmark tooling for **Project Rogue Play**.

---

## Table of Contents

- [Target Budgets](#target-budgets)
- [Planned Benchmark Suite](#planned-benchmark-suite)
- [Why These Targets](#why-these-targets)
- [Reporting a Regression](#reporting-a-regression)

---

## Target Budgets

| Metric | Target | Rationale |
| --- | --- | --- |
| Simulation throughput (`rp_sim`) | ≥ 1,000 complete games/min on one core (stretch: 1,000 games/sec) | Required for balance evaluation and MCTS policy search without stalling developer cycles (`docs/moon/ROADMAP.md` §4 Gate G2). |
| Cross-machine determinism | Byte-identical replay logs across multiple machines | Required for seed validation, regression suites, and fair play verification. |
| Simulation heap allocation | Zero allocations in `rules_core::step()` hot path | Prevents GC/heap fragmentation churn and maintains predictable simulation speed. |
| Client frame time (Godot) | ≤ 16.6ms (60fps) sustained during combat and card transitions | Smooth UI feel and immediate tactical responsiveness on standard desktop hardware. |
| Balance regression suite (EXP-003) | 10,000 bot runs completed in < 10 minutes in CI | Enables automated balance diffing and broken card detection on pull requests. |
| Telemetry log throughput | Compact JSONL streaming (< 5 KB per complete run) | Low disk footprint for local telemetry collection and DuckDB/Parquet analysis. |
| Documentation site bundle size | Initial JS payload < 500 KB (lazy-loaded KaTeX / Mermaid) | Fast initial load for the online documentation portal. |

---

## Planned Benchmark Suite

| Suite | Target Tool | Measures | Tracked In |
| --- | --- | --- | --- |
| Simulation Throughput Benchmark | Headless `rp_sim --benchmark` | Games per second, steps per second | `docs/moon/ROADMAP.md` §4 Gate G2 |
| Determinism Verification | Headless `rp_sim --verify-determinism` | SHA-256 hash matching of replay logs across seeds | `docs/moon/ROADMAP.md` §4 Gate G2 |
| Balance Regression (EXP-003) | CI batch runner | Win-rate and HP-loss distribution shifts across 10,000 bot runs | `docs/moon/ROADMAP.md` §6 |
| Client Frame Pacing | Godot Engine Profiler | Frame time consistency, draw call counts, shader cache hits | `game/` |

---

## Why These Targets

- **≥ 1,000 games/min throughput:** Evaluating archetype viability, tuning card numbers with optimization algorithms (CMA-ES, Bayesian optimization), and detecting degenerate combos requires millions of simulated steps. Profiling before optimizing is mandatory: avoid allocations per step or JSON parsing inside the simulation loop.
- **Strict byte-level determinism:** Seeded runs are the foundation of all balancing experiments (**EXP-001**, **EXP-002**, **EXP-003**). Any nondeterminism makes bot results irreproducible and invalidates replay logs.
- **Zero per-step allocations:** Dynamic memory allocation inside the simulation loop introduces non-linear latency and cache invalidation. State structures are pre-allocated and mutated in place.

---

## Reporting a Regression

When reporting a performance or determinism regression:
1. Provide the exact seed, configuration flags, and platform architecture.
2. Include the diff of replay logs or throughput numbers before and after the change.
3. Open a GitHub issue referencing the relevant commit hash and environment details.
