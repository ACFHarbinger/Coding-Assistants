# Prompt: Debug a Reported Issue

Use when asked to investigate a crash, a replay divergence, a failing smoke test, or incorrect game behaviour.

---

Follow [`.agent/workflows/error_debug.md`](../workflows/error_debug.md):

1. Get the exact seed, action sequence, Godot output, and build (commit, Godot version, platform).
2. For divergence, use [`.agent/skills/debug-replay-divergence.md`](../skills/debug-replay-divergence.md).
3. Write a failing ctest case or smoke assertion that reproduces the bug before fixing it.
4. Fix, run the full ctest and the Godot smoke, and summarise the root cause in plain language.
