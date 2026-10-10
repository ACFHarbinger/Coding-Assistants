# Workflow: Code Review

1. Read the diff for correctness: does it do what the commit message claims, and does it cover the boundary cases in [`rules/testing_qa.md`](../rules/testing_qa.md)?
2. For `rules_core` changes, check every changed function for hidden inputs (clock, unseeded RNG, globals, hash-order iteration) and per-step allocation. See [`rules/simulation_determinism.md`](../rules/simulation_determinism.md).
3. For GDScript changes, check that no rule logic and no hard-coded player-facing string was added. See [`rules/gdscript.md`](../rules/gdscript.md).
4. Check that the changelog bullet is in the same commit and that the commit only touches the paths it claims.
5. Leave actionable comments: a suggested diff, not only a description of the problem. Approve when the change is a net improvement.
