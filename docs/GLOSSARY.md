# Glossary

| Term | Meaning |
| --- | --- |
| ADR | Architecture Decision Record — a short document capturing a significant, hard-to-reverse technical decision and its rationale. |
| Adult-by-Design | Core content standard: all characters are clearly adults, consent is explicit in every scene, no school settings or minor-coded traits, and content adheres strictly to platform and payment rules. |
| Allure | The core adult mechanic meter (values 0–10) evaluated deterministically in `rules_core`, triggering threshold events and modifying card evaluations. |
| Composure / Abandon | Dual character psychological/tactical states associated with the Allure meter that modify card effects and trigger scene variations. |
| Content Tiers (T0 / T1 / T2) | Content manifest classification: **T0** = neutral asset tag (no adult content; a tag only, there is no T0 cut of the game, ROADMAP D8); **T1** = suggestive (M-rated base game, the core presentation); **T2** = explicit (Steam Adults-Only DLC depot only). |
| EA-001 | Decision task evaluating Steam Early Access eligibility for mature-themed titles vs. a direct full 1.0 release. |
| EXP-001 | Month-one balance experiment testing whether the Allure meter creates a meaningful decision delta across 10,000 seeded bot games. |
| EXP-002 | Seed checker experiment using search over `rules_core` to classify seeds as unwinnable (<2%), trivial, or interesting. |
| EXP-003 | Balance regression test suite in CI running 10,000 bot games to detect win-rate and HP-loss distribution shifts across builds. |
| G1 / G2 / G3 / G4 | Month-one project gates: G1 (paper prototypes & skeleton), G2 (simulation harness & determinism), G3 (digital prototypes & EXP-001), G4 (adult playtests & month-one hook decision). |
| GDExtension | Godot's native plugin interface enabling C++ libraries (`godot-cpp`) to be dynamically loaded without recompiling the Godot engine. |
| Hook | A distinctive gameplay or thematic hook tested in two-prototype pairs (e.g. Hook f: adult content as a mechanic; Hook c: stance-weaving duelist). |
| HOOK-001 | Month-one decision document recording the evaluation, retention, or fusion of prototypes P-A (Allure) and P-B (Stance). |
| KEEP-WIPE-001 | Architectural decision document recording the removal of legacy tower-defense files and the retention of the build/CI skeleton in `game/`. |
| One Rules Core, Two Presentation Tiers | Architectural principle where gameplay rules, numbers, and balance are identical between base game and DLC, with explicit content delivered as a presentation pack keyed to event IDs. |
| P2 | Second programmer role (≤10 h/week) responsible for data-driven cards, Godot integration, and tooling. |
| Replay Log | Deterministic log of actions and initial seeds allowing byte-identical reconstruction of any game run across machines. |
| `rp_sim` | Headless C++ CLI simulation harness for high-throughput batch simulation (≥1,000 games/min) and balance testing. |
| `rules_core` | Dependency-free C++20 simulation library implementing deterministic state transitions (`step(state, action)`). |
| SplitMix64 | Fast, deterministic 64-bit pseudo-random number generator used for independent combat and reward PRNG streams. |
| Stance | Combat mode in the stance-weaving duelist hook (c); cards feature two distinct faces and the active stance determines which face executes. |
| U | Primary project owner (10–15 h/week) responsible for rules design, art practice, and ML experiments. |
