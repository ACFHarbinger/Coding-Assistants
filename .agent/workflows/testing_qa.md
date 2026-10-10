# Workflow: Testing & QA

1. Classify the change: pure rules → ctest case in `game/tests/native/`. Bridge or presentation → headless smoke in `game/tests/*.gd`. Both → both.
2. Write the test first or with the change, with concrete expected values.
3. Add the determinism check (same seed, three runs, identical logs) once a replay log exists.
4. Run `cmake --build game/build --target rules_core_tests -j && ctest --test-dir game/build --output-on-failure` before committing rules changes.
5. Run the headless Godot smoke (see [`AGENTS.md`](../AGENTS.md) §4) before committing bridge or script changes. Record the Godot version.
6. Run `gdlint` and `gdformat --check` on changed GDScript.
