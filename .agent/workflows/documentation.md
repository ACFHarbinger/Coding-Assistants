# Workflow: Documentation Update

1. Identify what changed: a shipped feature → `docs/moon/CHANGELOG.md` (always). A status change in the plan → `docs/moon/ROADMAP.md`. A module boundary → `docs/ARCHITECTURE.md`. A game decision → a new dated file in `game/docs/decisions/`. An architecture decision → a new `docs/adr/` record.
2. Keep `.agent/AGENTS.md` in sync if a command, module boundary, or review rule changed.
3. Check that every command in the docs runs as written. Do not document a command you have not run.
4. Mark anything unfinished with `> **TODO:**` rather than describing it as done.
