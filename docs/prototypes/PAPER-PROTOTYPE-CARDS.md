# Paper prototype card lists (draft for #26)

Status: shared-primitive set locked 2026-10-13 (owner accepted rules-v0 Q20). Other numbers are still paper-test values.
Print list: [`docs/design/print/print-list.pdf`](../design/print/print-list.pdf) (source `print-list.md`).
Assumes owner decisions in rules-v0 §7 (2026-10-12).
Print or copy to index cards. Starting deck = 10 cards marked ★.

## Shared primitives (12) - used by both P-A and P-B

Q20 set (locked 2026-10-13) for the 7 slots beyond the five D3 names: Feint, Parry, Advance, Withdraw, Focus, Pressure, Recover.

| # | Name | Cost | Effect (plain English) | Copies in full 20 | In starting 10 |
| --- | --- | --- | --- | --- | --- |
| 1 | Strike | 1 | Deal 6 damage to one enemy | 3 | ★★ |
| 2 | Block | 1 | Gain 5 block | 3 | ★★ |
| 3 | Draw | 0 | Draw 2 cards | 1 | ★ |
| 4 | Energy | 0 | Gain 1 energy this turn | 1 | |
| 5 | Status: Weak | 1 | Apply 1 Weak to one enemy (deal 25% less for 2 of their turns) | 1 | ★ |
| 6 | Feint | 1 | Deal 4 damage. Draw 1 | 1 | ★ |
| 7 | Parry | 1 | Gain 4 block. If you took no hit last enemy phase, gain 2 more block | 1 | |
| 8 | Advance | 2 | Deal 9 damage. Gain 1 Allure on the duel meter (P-A) or flip stance if played from Composure (P-B face note) | 1 | |
| 9 | Withdraw | 1 | Gain 6 block. Discard 1 card | 1 | ★ |
| 10 | Focus | 1 | Next attack this turn deals +3 | 1 | |
| 11 | Pressure | 2 | Deal 4 to all enemies | 1 | |
| 12 | Recover | 1 | Heal 4. Exhaust (remove from fight) | 1 | |

Starting-deck count above: 2 Strike + 2 Block + Draw + Weak + Feint + Withdraw = 8. Add 2 more ★ from hook sets below per prototype.

Note on Advance: for paper play, treat the second clause as flavor only on the shared card; each hook set has dedicated cards that touch Allure or stance.

## P-A Allure - 8 hook cards

Duel meter 0-10, starts at 0. Bands: 0-3 Composure, 4-6 Neutral, 7-10 Abandon. Hitting 10 triggers Climax/Break (enemy skips next intent; meter drops to 5).

| # | Name | Cost | Effect | Starting |
| --- | --- | --- | --- | --- |
| A1 | Tempt | 1 | Deal 5. +2 Allure | ★ |
| A2 | Tease | 0 | +1 Allure. Draw 1 | ★ |
| A3 | Hold Back | 1 | Gain 6 block. -1 Allure (min 0) | |
| A4 | Escalate | 2 | Deal 4. +3 Allure. If Allure ≥ 7, deal +4 more | |
| A5 | Soften | 1 | Apply 1 Weak. +1 Allure | |
| A6 | Break Point | 1 | If Allure ≥ 7, deal 12; else deal 5 and +2 Allure | |
| A7 | Afterglow | 0 | If Climax/Break fired this fight, heal 6 and draw 1; else +1 Allure | |
| A8 | Mutual Gaze | 2 | +2 Allure. Enemy loses 3 block. If Abandon, also deal 6 | |

P-A starting 10: 2 Strike, 2 Block, Draw, Weak, Feint, Withdraw, Tempt, Tease.

## P-B Stance - 8 two-faced hook cards

Stances: Composure / Abandon. Start in Composure. Card-driven flip only. Passive: Composure +2 block on Block cards; Abandon +2 damage on Strike cards.

Write both faces on one card. Active face = current stance.

| # | Name | Cost | Composure face | Abandon face | Flip? | Starting |
| --- | --- | --- | --- | --- | --- | --- |
| B1 | Weave Strike | 1 | Deal 5. Flip | Deal 8 | yes | ★ |
| B2 | Weave Guard | 1 | Gain 7 block | Gain 4 block. Deal 3 | no | ★ |
| B3 | Pivot | 0 | Flip. Draw 1 | Flip. Gain 1 energy | yes | |
| B4 | Measured Cut | 2 | Deal 10. Gain 3 block | Deal 14 | no | |
| B5 | Lunge | 1 | Deal 4. Flip | Deal 6 to all enemies | yes | |
| B6 | Anchor | 1 | Gain 5 block. If Composure, retain this | Deal 5. Flip to Composure | special | |
| B7 | Tempo | 1 | Draw 2. Discard 1 | Draw 1. +1 energy next turn | no | |
| B8 | Cross | 2 | Deal 6. Flip. Gain 4 block | Deal 11. Flip | yes | |

P-B starting 10: 2 Strike, 2 Block, Draw, Weak, Feint, Withdraw, Weave Strike, Weave Guard.

## Enemies (3) + elite (1) for a 5-6 fight paper run

| Id | Name | HP | Intent cycle (repeat) |
| --- | --- | --- | --- |
| E1 | Sparring Partner | 22 | Attack 6 → Attack 8 → Block 5 |
| E2 | Street Duelist | 28 | Attack 7 → Apply Weak → Attack 10 |
| E3 | Twin Blades (treat as one unit) | 34 | Attack 5×2 → Block 8 → Attack 12 |
| Elite | Rival Adept | 45–50, provisional | Attack 9 → Block 10 + Attack 6 → Charge (telegraph) → Attack 16 |

Rival Adept's solo HP is 45–50, provisional until playtesting. `game/data/encounters/p_a/elite_rival_adept.json` currently uses 45.

Block clears at start of owning side's next turn (rules-v0 Q21).

## Paper play checklist (G1)

- [ ] Cut or write 20 cards for P-A and 20 for P-B (shared primitives duplicated per set)
- [ ] Five solo fights per prototype; note any rules arguments
- [ ] Log fight outcomes (won/lost, final HP, Allure peak or stance flips felt forced)

## Open before freezing numbers

- ~~Accept or edit the 7 proposed primitives (Q20)~~ Accepted 2026-10-13
- Loadout choice for starting stance (Q17) - paper default: always Composure
