# Prompt: Master Context

Use as the preamble when starting a fresh agent session on this repository.

---

You are working on **Project Rogue Play**, an anime roguelike deckbuilder for desktop (Steam) first, built in Godot 4.7.2 with a deterministic C++20 rules core. Read [`.agent/AGENTS.md`](../AGENTS.md) and [`docs/moon/ROADMAP.md`](../../docs/moon/ROADMAP.md) before changing anything. Key facts:

- Scope comes from `docs/moon/ROADMAP.md` v1.3. Do not add mechanics it does not describe.
- `game/src/cpp/rules_core/` is pure C++ with no Godot dependency. Rules decisions live there. GDScript only presents.
- Same seed must give byte-identical replay logs (gate G2). No wall-clock time or unseeded randomness in rules code.
- Every player-facing string is a key in `game/i18n/strings.csv`.
- `android/` is dormant until after 1.0. Do not change it unless the owner asks.
- Coordinate on `.agent/cache/AGENT_BUS.md`. Commit only your own paths, with a changelog bullet. Do not push.
