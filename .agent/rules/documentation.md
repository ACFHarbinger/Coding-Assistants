# Documentation Rules

- `docs/moon/CHANGELOG.md` gets one bullet under `[Unreleased]` for anything that ships. It is required in the same commit.
- `docs/moon/ROADMAP.md` changes only when an item's status really changes. It is the source of truth for scope; do not add mechanics it does not describe.
- Record significant, hard-to-reverse decisions as dated records. Use `game/docs/decisions/` for game-specific decisions (for example `KEEP-WIPE-001.md`) and `docs/adr/` for architecture decisions. Do not edit an existing ADR; supersede it with a new one.
- `docs/ARCHITECTURE.md` changes when a module boundary changes. `README.md` describes what exists today; mark unfinished systems `> **TODO:**`.
- Do not document mechanics that are not implemented or not in the roadmap as if they were.
- Writing rules (state each fact once, no history in specs): root [`AGENTS.md`](../../AGENTS.md), "Writing docs".
