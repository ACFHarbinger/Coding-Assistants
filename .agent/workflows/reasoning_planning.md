# Workflow: Planning a New System

1. Check `docs/moon/ROADMAP.md`, `game/docs/decisions/`, and `docs/adr/` for decisions that bound the design.
2. Name the failure modes: a replay that diverges, a rules change that invalidates a saved seed, a scene that loads before the extension is ready.
3. Extend the existing `rules_core` pattern (pure `step`, one PRNG stream per subsystem) before adding a parallel system.
4. Scope to the current roadmap gate. A week-1 task does not grow a week-3 system.
5. If the decision is significant and hard to reverse, write the record before implementing.
