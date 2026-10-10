# C++ Rules (`game/src/cpp/rules_core/`)

Applies to `rules_core` and the GDExtension bridge in `game/src/cpp/register_types.*`.

- C++20, built with the CMake target `rules_core` (static) and `rogue_play_core` (shared, the GDExtension).
- **No Godot headers in `rules_core`.** Only `register_types.*` and the bridge may include godot-cpp. If a rule needs engine data, pass it in as plain values.
- Prefer value types and pure functions: `step(state, action)` returns the next state. Mutating helpers stay private and small.
- Own memory with `std::vector`/`std::array` and value semantics; no raw `new`/`delete`; no `shared_ptr` in simulation state.
- Pre-reserve containers that the step loop grows. Do not allocate on every `step()` call (see [`simulation_determinism.md`](simulation_determinism.md)).
- Keep headers minimal and self-contained; `.hpp` for `rules_core`, `.h`/`.cpp` only where the existing bridge already uses them.
- Public types and functions in `rules_core` get a short doc comment that says *why* the function exists and what invariant it keeps.
- Tests: every behaviour change has a case in `game/tests/native/` run by ctest (`rules_core_tests`). Use concrete expected values, not "does not throw."
