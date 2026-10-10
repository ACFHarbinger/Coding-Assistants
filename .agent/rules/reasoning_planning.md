# Reasoning & Planning Rules

- Before implementing a system, check `docs/moon/ROADMAP.md`, `game/docs/decisions/`, and `docs/adr/` for decisions that already bound the design. Do not re-decide a settled decision without a new record.
- Name the failure mode you are protecting against before writing the fix: a replay that diverges across runs, a rules change that breaks a saved seed, a scene that loads before the extension is ready.
- Prefer the smallest change that fixes the reported problem. Do not rewrite `rules_core` wholesale unless the task asks for it.
- When scope is ambiguous between a quick prototype and a shippable build, match the roadmap's current gate.
- For anything that touches the build, CI, or release, plan the rollback before you change it.
