# Workflow: Rules Core Change

Applies to anything under `game/src/cpp/rules_core/` and its tests.

1. Read [`rules/cpp.md`](../rules/cpp.md) and [`rules/simulation_determinism.md`](../rules/simulation_determinism.md).
2. Check `docs/moon/ROADMAP.md` and `game/docs/rules-v0.md` (if it exists). If the mechanic is not in either, stop and raise it on the bus.
3. Name the determinism risk of the change: which PRNG stream it draws from, and whether replay logs change.
4. Write the ctest case first, with a concrete seed and expected log or state.
5. Implement the smallest change. Keep `step()` free of per-call allocation.
6. Build and run: `cmake --build game/build --target rules_core_tests -j` then `ctest --test-dir game/build --output-on-failure`.
7. If the bridge changed, build `rogue_play_core` and run the headless Godot smoke (see [`AGENTS.md`](../AGENTS.md) §4).
8. Add the changelog bullet, update the roadmap only if an item status changed, and commit with the paths you touched.
