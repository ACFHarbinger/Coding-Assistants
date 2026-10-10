# Workflow: Debugging a Reported Bug

1. Reproduce with the exact seed, action sequence, or Godot output from the report.
2. Narrow it: does it diverge between runs (nondeterminism), break only after a change to a specific card or subsystem, or fail only in the Godot build?
3. Check the two most common causes first: a hidden input or shared RNG stream in `rules_core`, and an allocation or JSON parse in the hot path.
4. Write a failing ctest case (rules) or smoke assertion (presentation) before fixing it.
5. Fix, run the full ctest and the Godot smoke, and record the root cause in the commit body.
