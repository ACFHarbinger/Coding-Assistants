# ROSTER-COOP-001 — second character from the start, and co-op on the roadmap

> **Superseded on roster count by [`docs/moon/ROADMAP.md`](../../../docs/moon/ROADMAP.md) D9 (36 characters at launch: 8 core + 28 templated; record `ROSTER-36-001.md`). Co-op staging stays active.** The "First paid release" and "1.0" rows below are historical. Slice = 2 characters and Demo = 2–3 characters are unchanged. *(Doc-gap fix 9, proposed, applied on the owner's blanket approval 2026-11-24.)*

**Status: ACCEPTED with changes (owner answers, 2026-11-10).** Counts are ranges, character 2 uses different mechanics, local co-op is targeted for the demo, online co-op is a stretch goal. The range tops and the co-op staging details are still my estimates [S].

## Why

The owner wants two characters in the design from the start so the rules, UI and data do not get shaped around one character, and wants co-op to be possible, as in Slay the Spire 2. Co-op needs at least two characters. The earlier plan (`docs/archive/moon/reports/roguelike_deckbuilder_plan.md` §4.5, historical) listed co-op as a version-1 non-goal; this record replaces that for the live plan.

## Roster per stage

| Stage | Before (v1.5) | Now (floor–top) |
| --- | --- | --- |
| Month-one prototypes | 1 character | 1 playable, 2nd character on paper |
| Vertical slice | 1 character, ~25 cards | 2 characters, ~25 cards each (12 shared + ~13 own) |
| Demo | 1 character, 35–45 cards | **2–3 characters**, 35–45 cards each |
| First paid release | 2 characters | **3–5 characters** |
| 1.0 | 3 characters | **4–6 characters** |

The floor is the commitment. The top is reached only if the measured hours per character allow it: log the hours for character 2 (brief, art, cards, rules code, tests) and reset the ranges from that number at the month-4 vertical-slice plan.

## Co-op staging

1. **Now to month 4: party-ready, not co-op.** No new rules code may assume one player. Design only: the co-op rules are written on paper in pair 4 (hook (e), lanes / party relay).
2. **Month 4: prototype.** Hook (e) is tested with two characters on one machine (hot-seat), in `rp_sim` first. This shows whether the rules work before any networking.
3. **Vertical slice to demo: local 2-player**, targeted for the demo. The owner wants it if achievable; a bad month-4 result is the trigger to re-scope.
4. **First paid release or 1.0: online co-op** is a stretch goal (owner, 2026-11-10) and a separate decision, because it needs netcode, lockstep or rollback on the deterministic core, and its own QA. The deterministic, seeded core helps here, but it does not make this cheap.

**Solo runs and pair meters (fix 12, proposed, applied on the owner's blanket approval 2026-11-24).** Single-player runs default to a **2-character party or relay controlled by the player**, so pair meters, combos and side-quests work identically in solo play and local co-op. An optional 1-character solo challenge run fills zero pair meters. See [`docs/design/characters/character_2_brief.md`](../../../docs/design/characters/character_2_brief.md) §2.3.

## What the code assumes today

`RulesState` (`game/src/cpp/rules_core/rules_state.hpp:149`) holds one player as scalar fields: `player_hp`, `player_hp_max`, one hand, one energy pool, one block. `EncounterDef` carries a single `player_hp`. Allure and stance are single values. Actions have no player index, and enemy intents target "the player". Card JSON has no `character` field, so the two prototype folders `p_a/` and `p_b/` stand in for characters but are really hook prototypes.

None of this is wrong for month one. The risk is building more on it. Suggested rules for new code:

- Add a `character` field to cards (`neutral` or a character id) and to starting decks.
- Put per-player state in a `PlayerState` struct and have `RulesState` hold a list of one. Do this when the week-3 prototypes are done, not mid-prototype.
- Give `Action` a player index and enemy intents a target. Keep one player in all tests.
- Keep anything in GDScript that reads player state behind the `RulesCore` bridge, so it does not need to change when the list grows.

## Card audit

Counts come from `game/data/cards/` and `docs/prototypes/PAPER-PROTOTYPE-CARDS.md`.

| Pool | Cards now | Notes |
| --- | --- | --- |
| Shared primitives | 12 | strike, block, draw, energy, weak, feint, parry, advance, withdraw, focus, pressure, recover. Advance and Parry mention Allure or stance in their paper text, so a few are not fully neutral. |
| Allure hook cards (P-A) | 8 | Tempt, Tease, Hold Back, Escalate, Soften, Break Point, Afterglow, Mutual Gaze |
| Stance hook cards (P-B) | 8 | Weave Strike, Weave Guard, Pivot, Measured Cut, Lunge, Anchor, Tempo, Cross; only 8 cards are in `data/cards/p_b/`, each two-faced |
| Character 2 | 0 | not started |

Target for the demo is 35–45 cards per character. With a shared pool of about 12, each character needs roughly 24–30 cards of their own.

| | Have | Needed (own cards) | Gap |
| --- | --- | --- | --- |
| Character 1 (Charlotte) | 16 prototype hook cards | ~26 | ~10, plus balance of the 16 |
| Character 2 | 0 | ~26 | ~26 |
| Shared neutral | 12 | ~12 | 0, but audit the non-neutral ones |

**So we do not have enough for a second character.** About 36 new cards are needed for a two-character demo. The vertical slice (~25 per character) needs about 13 own cards each, so roughly 10 new cards beyond what exists, and none for Charlotte if the 16 are kept.

Caveats:
- The 16 hook cards belong to two competing prototypes. Whether Charlotte keeps both Allure and stance is a month-one decision (`HOOK-001`), so the gap may move.
- Character 2's mechanic is undecided. If she reuses Allure and stance, her cards are mostly rebalanced variants. If she gets a different state, she needs new rules code too. A different archetype is the better test for "not Charlotte-shaped"; this is the owner's call.
- Card art for ~36 more cards is separate from this count.

## Character 2 and mechanics

Character 2 gets different core mechanics from Charlotte. That tests whether the rules are character-shaped, but it means new rules code and an effect type or state beyond Allure and stance, so her ~26 cards cannot be reused variants. Later characters may mix mechanics from the first two or three once those work, which should make them cheaper and pull the top of each range up. The shared pool of 12 stays neutral; the audit should clean Advance and Parry.

## Open questions for the owner

1. What is character 2's core mechanic? Her Grok draft may suggest one.
2. If the month-4 hot-seat test is poor, drop local co-op from the demo or extend the test?
