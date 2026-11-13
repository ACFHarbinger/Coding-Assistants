# Enemy Design Document: Project Rogue Play

> **SUPERSEDED (2026-11-10) by [`enemy_bible.md`](bibles/enemy_bible.md)**, written from the RP-37 brainstorm (`enemies/SHARED-REPORT.md`) with the owner's decisions. The bible is the source of truth for roster, rules, visuals, tests and dropped ideas. This draft is kept for the record only; do not edit it or cite it for new work.

> **Status**: DRAFT (2026-11-10). The owner's direction: follow the run loop of Slay the Spire and Ship of Fools, with about three bosses per run, and have that in the demo so there is enough for a full co-op run. Everything marked **[S]** is a suggestion and not decided.
> **What this is**: the enemy equivalent of `character_1_brief.md` and `card_authoring.md`. Abilities and numbers live in `game/data/encounters/`; this file holds the design intent, the roster plan, the boss template and the visual direction.
> **Tier and safety**: enemies are T1 at minimum, T2 where the design calls for it (owner, 2026-11-12; `art_pipeline_v0.md` §5.2). Every enemy that looks human is a clearly adult character, with no minor-coded traits, no school settings and no `chibi` styling. The negative prompts used for the player character apply to enemies too.

## 1. What exists today

| Id | Name | Tier | HP | Intent cycle (repeats) |
| --- | --- | --- | --- | --- |
| E1 | Sparring Partner | normal | 22 | Attack 6, Attack 8, Block 5 |
| E2 | Street Duelist | normal | 28 | Attack 7, Weak, Attack 10 |
| E3 | Twin Blades | normal | 34 | Attack 5 x2, Block 8, Attack 12 |
| Elite | Rival Adept | elite | 45 | Attack 9, Block 10 + Attack 6, Charge, Attack 16 |

Data: `game/data/encounters/p_a/*.json`. Rules: `game/docs/rules-v0.md` §8 (intent cycle) and §9 (run structure). Placeholder art: `game/tools/art/comfyui/prompts/enemy.*.json`.

The prototype run is three fights with no rewards and no bosses. There is no boss content and no enemy that does anything beyond attack, block, weak or charge.

## 2. Run structure [S]

Both reference games use three acts, each ending in a boss. The plan:

- **The full game is three stages. Each stage ends in a boss.** Between bosses: normal fights, one or two elites, rest and reward nodes.
- **Demo: one full stage with its boss** (owner, 2026-11-10; D7). **Three bosses are developed now,** so the three-stage loop can be tested in experiments. Bosses that fail the tests are dropped and kept only as placeholders.
- **Co-op covers the same run.** A two-player run goes through the same bosses, with HP and some intents scaled (section 6).

### Content budget for the demo [S]

| | Have | Target [S] | Gap |
| --- | --- | --- | --- |
| Normal enemies | 3 | 4–6 for the demo stage; 9–12 for three stages | 1–3 now, 6–9 later |
| Elites | 1 | 1–2 for the demo stage; 3–5 for three stages | 0–1 now, 2–4 later |
| Bosses | 0 | 3 developed (1 ships in the demo) | 3 |
| Boss phases / new intent types | 0 | see section 4 | rules code |

Bosses dominate the cost: each needs rules support, a larger illustration, a distinct sprite, and playtesting for both one and two players. Budget a boss at several times a normal enemy. Record hours for the first boss and reset these numbers from it, as for characters (`ROSTER-COOP-001`).

## 3. Enemy tiers and roles

| Tier | Job | Fight length | Telegraph | Visual weight |
| --- | --- | --- | --- | --- |
| Normal | Teach one idea; a few can appear together (1–3 on screen) | 3–5 turns | one intent per turn | sprite, simple |
| Elite | Test a deck's answer to one idea; optional route risk with a better reward | 5–7 turns | one or two intents, one big telegraphed hit | sprite plus portrait card |
| Boss | End of stage; tests several things at once; phases | 8–12 turns | per-phase pattern | large portrait, own sprite, phase art |

### Design rules

1. **Everything dangerous is telegraphed.** A player can always see what the next hit is. Hidden mechanics belong in rewards, not in fights.
2. **Each enemy tests one hook interaction.** Our hooks give the useful tests: Allure thresholds and Climax (every living enemy skips its next intent), Weak, block, stance flips, and tempo. A normal enemy should reward or punish a single one.
3. **Bosses test the hooks together,** and must not be beaten by a single trick. In particular a boss should not make the Climax skip a free win: give it a phase change that removes or limits the skip at least once.
4. **Silhouette first.** Each enemy must read at sprite size (360x576 ship, per the character brief §4). Two enemies sharing a screen need different shapes and a different dominant colour.
5. **Adult characters, not monsters, for humanoid enemies.** The art direction so far is rival duellists and adepts. Non-human enemies (constructs, creatures) are allowed and cheaper to draw safely, and some should exist for variety.

## 4. Intents and rules support

The rules core today knows four intents: `attack` (with `times`), `block`, `weak` and `charge`. That is enough for the four current enemies and for no boss. The needs below are requirements for `rules_core`, not built, and each one needs a decision record and tests before use:

| Need | Used by | Notes |
| --- | --- | --- |
| Phases: change the intent cycle at an HP threshold or turn | bosses | Telegraph the change one turn ahead |
| Targeting: one player, all players, lowest HP, highest Allure | co-op, bosses | Needs a player list in `RulesState`; today there is one player |
| Multi-body enemies: two parts with separate HP and one shared goal | Twin Blades, a boss | Today "treat as one unit" |
| Summon / spawn | bosses, elites | Slots limited by the 1–3 enemy layout |
| Status beyond Weak: Vulnerable, Bleed, lock or bind | enemies and Charlotte's Arc Whip lock | Define with the character kit |
| Meter pressure: raise or lower Allure, Strain, Command | meter-hook enemies | Must not make T1 content mandatory |
| Armour / damage cap per hit | bosses | Prevents burst kills; telegraph it |
| Reactive: punish a card type or a stance | elites | Telegraphed in the intent text |
| Enrage / timer | bosses | Long fights must end |

Charge already exists as the model for a telegraph: an intent that does nothing now and a larger one next turn. Most new telegraphs should be built from it.

## 5. Bosses [S]

Each boss gets a one-line job, a hook test, a phase plan and a visual hook. The three below are placeholders for the owner to rename and redraw. They are adult characters or non-human foes; none relies on explicit content.

| | Boss 1 (end of stage 1) | Boss 2 (end of stage 2) | Boss 3 (end of stage 3) |
| --- | --- | --- | --- |
| Working name | **The Rival Adept** (promote the current elite) | **The Mirror Duellist** | **The Twin Sovereigns** |
| Job | A readable duel: teaches telegraphs and the Charge | Punishes a one-note deck; reads meters and stance | The co-op exam: two bodies, shared goal |
| Hook test | Block vs. big hit; Charge; Weak | Allure thresholds, stance flips, Climax skip is limited | Target splitting, positioning, burst timing |
| Phases | 2: at half HP the pattern gains a second hit | 3: copies or inverts the player's stance state; third phase removes the skip | 2 bodies, then one enraged survivor |
| Co-op change | +HP; hits both players on the big turn | targets the player with the most Allure or Strain | each body picks a different player |
| Visual hook | the existing gold halo ring and rose gem; tall, ornate, dark robes | glass or mirror motif; same pose as the player, reversed palette | two figures, one light, one dark, framed together |

The live Boss 2 is [`enemy_bible.md`](bibles/enemy_bible.md) §6.1, not the Mirror Duellist cell. Display name **Aster Kensington, PhD**. She was formerly the Lady Séraphine slot. She is a doctor and the machine boss (draft v18a): a mad scientist and engineer, cute-plus-hot, blue electricity, ground and aerial drones. The glass or mirror motif in the cell is the old look and is replaced. Stage 2 and the Boss 2 number stay. The vanity reading is retired with that look.

Why these: the first boss is within current rules once phases exist. The second tests the hooks that make Rogue Play different. The third needs the party-ready code from `ROSTER-COOP-001`, which is why it is last and can ship in a simpler solo form first.

### Boss entry template (use for each boss and elite)

```
id / name:
tier / stage:
role in one line:
hook it tests:
HP (solo / co-op):
phases (trigger, intent cycle, telegraph):
new rules needed (section 4):
co-op behaviour:
visual hook / silhouette:
palette (named colours, no hex):
sprite size and portrait size:
tier tag (T1 / T2) and notes:
```

## 6. Co-op scaling [S]

- **HP:** scale with player count, for example +60–80% for two players rather than double, then tune with the simulator.
- **Targeting:** single-target intents pick a player by a visible rule (shown on the intent). Never random without a visible cause.
- **Total damage:** two players mean more damage per round, so enemy damage per turn goes up less than HP does.
- **Phases:** triggered by total boss HP, never by one player's action.
- **Fairness:** no intent may kill one player outright while the other has no way to respond, unless it was telegraphed at least one turn ahead.
- **Meters:** Charlotte's Strain already counts teammates' damage (`character_1_brief.md` §9.4). Enemy targeting and Strain need to be balanced together.
- **Solo parity:** every enemy must be playable solo. Co-op changes numbers and targets, not whether the enemy works.

## 7. Visual direction

- **Form factor:** undecided (`ui_layout_v0.md` open question 3): standing sprite on the arena, bust portrait in a tactical frame, or a tarot-style frame with intent badges. This decides how much body each draft needs. For drafts, a full standing figure at the sprite aspect (about 5:8) plus a bust crop covers all three.
- **Silhouette and palette:** each enemy gets one dominant named colour. Do not reuse Charlotte's royal blue, navy or gold as the dominant colour. Bosses add one accent that appears in their phase changes.
- **Intent language:** a Charge should be visible on the body, such as a glow building on a weapon or in the pose, so the telegraph is in the art as well as in the badge.
- **Phase art:** bosses need at least one changed state per phase, as the player character has changed states from meters.
- **Variety:** mix adult human duellists with constructs, spirits and creatures, so the roster does not become Charlotte clones in other colours.
- **Pipeline:** use the existing `enemy_sprite` and `character_card` ComfyUI workflows for drafts. Human drafts follow the same adult-only rule (no minors).

## 8. Existing enemies mapped to the plan

| Id | Suggested role | Visual note |
| --- | --- | --- |
| E1 Sparring Partner | stage 1 opener: teaches attack / block timing | current prompt says a wooden training dummy; fits a non-human |
| E2 Street Duelist | teaches Weak | adult human duellist, plain streetwear |
| E3 Twin Blades | first multi-body idea | two weapons or two figures; needs the multi-body rule |
| Rival Adept | boss 1 or stage-1 elite | halo ring and rose gem are the visual hook |

## 9. Owner answers (2026-11-10) and what is still open

Answered:
1. One full stage in the demo, not three short ones.
2. Bosses can have their own special mechanics, like a playable character.
3. A mix of human and non-human enemies; themes come out of the brainstorm.
4. Draft every form factor, then keep what works and drop the rest. Dropped drafts must not be carried forward.
5. Develop three bosses; failing ones become placeholders.

The brainstorm is `docs/archive/enemies-SHARED-REPORT.md` (RP-37). The result is `docs/design/enemy_bible.md`, which will replace this draft. Still open: stage theme, boss names and mechanics, which hooks each boss tests, and the keep/drop thresholds.
