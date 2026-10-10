# Testing & QA Rules

- **Native tests** (`game/tests/native/`, ctest target `rules_core_tests`) cover pure rules: state transitions, card effects, PRNG streams, replay log content. Use concrete expected values.
- **Smoke tests** (`game/tests/*.gd`, headless) cover that the extension loads and that the bridge returns what the rules core computed. Each smoke exits non-zero on failure.
- **Determinism test:** the same seed run three times must give byte-identical replay logs (gate G2). Add it as soon as a replay log exists.
- **Boundary cases:** empty hand, empty deck, zero-energy turn, and a card whose effect is unknown (must fail validation, not be ignored).
- Run the native build and ctest before every commit that touches `rules_core`. Run the Godot smoke before every commit that touches `game/scripts/`, `game/scenes/` or the bridge.
- CI is the authority for "green." A local pass on an older Godot is not CI green; say which version you used.
