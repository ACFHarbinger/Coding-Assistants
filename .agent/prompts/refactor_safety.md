# Prompt: Safe Refactor

Use when asked to refactor existing code (for example `rules_core` step logic or the bridge) without changing behaviour.

---

1. Confirm test coverage for the current behaviour first. Add characterisation tests (for example, replay logs for fixed seeds) if they are missing.
2. Make the smallest change that reaches the stated goal. Do not rewrite adjacent code.
3. Re-run ctest after each meaningful step, not only at the end.
4. For `rules_core`, confirm the replay logs for the fixed seeds are byte-identical before and after the refactor. Any difference is a behaviour change.
5. Call out any behaviour change you could not avoid, however small.
