# Prompt: Architecture Analysis

Use when asked to explain or evaluate the architecture, or to assess the effect of a proposed change.

---

1. Read `docs/ARCHITECTURE.md`, `docs/adr/`, and `.agent/AGENTS.md` §3 first. Do not re-derive the architecture from source when a document already says it.
2. Trace the code (`game/src/cpp/rules_core/`, `game/src/cpp/register_types.*`, `game/scripts/`) and flag any drift between the docs and the code. Name the drift; do not silently trust either side.
3. For a proposed change, state which boundary it crosses (rules core ↔ bridge ↔ GDScript) and whether it keeps `rules_core` free of Godot.
4. If the analysis surfaces a decision worth keeping, draft it as a new record in `game/docs/decisions/` or `docs/adr/`.
