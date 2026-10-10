# Code Review Rules

- Review for correctness first, then determinism, then simplification, then style. Do not spend review time on formatting that `gdformat` or `clang-format` would catch.
- For `rules_core`, check every changed function for hidden inputs: wall-clock time, unseeded randomness, globals, and hash-order iteration. Flag each one with the exact line.
- Flag missing test coverage with a concrete failing scenario (a seed, an action sequence, or a card combination), not just "add tests."
- Flag any Godot include in `rules_core`, any rule logic in GDScript, and any hard-coded player-facing string.
- Check that the changelog bullet and any roadmap status change are in the same commit.
- Prefer a specific suggested fix over a general description.
- Approve when the change is a net improvement, not only when it is perfect.
