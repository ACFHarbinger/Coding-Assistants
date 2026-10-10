# Skill: Add a Card Effect

Use when a card or hook needs a new effect in the grammar (target, amount, condition, trigger) defined in `game/docs/rules-v0.md`.

1. If the effect is not in the grammar, stop and raise it on the bus. Do not add grammar silently.
2. Add the effect type to `rules_core` with a pure evaluation function; take the PRNG stream it needs as an argument.
3. Add the effect to the card JSON schema and validator. An unknown effect must fail CI (roadmap week 2).
4. Add a ctest case with a concrete seed and an expected state change, plus one case for an invalid effect.
5. Add the player-facing text as `i18n/strings.csv` keys.
6. Changelog bullet; commit `feat(game): add <effect> card effect` with the paths you touched.
