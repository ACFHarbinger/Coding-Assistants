# Paper prototype print list (P-A Allure, P-B Stance)

Generated 2026-10-13 by `gen_print_list.py` from `docs/prototypes/PAPER-PROTOTYPE-CARDS.md` (Q20 locked 2026-10-13).
Print `print-list.pdf` (A4, 63 × 88 mm boxes, cut on the lines). One box is one physical card.

Totals: P-A 24 cards (10 in the starting deck), P-B 24 cards (10 starting), plus 4 enemy cards shared by both.
Both prototypes have 20 distinct cards; Strike and Block have 3 copies each, so each deck has 24 physical cards.

Paper notes: P-B's Advance has no stance effect (flavour only, per the card doc). Start P-B in Composure (Q17 default).

## P-A Allure (24 cards, 10 starting)

| Name | Cost | Effect | Set | Copies | Starting |
| --- | --- | --- | --- | --- | --- |
| Strike | 1 | Deal 6 damage to one enemy. | shared | 3 | 2 |
| Block | 1 | Gain 5 block. | shared | 3 | 2 |
| Draw | 0 | Draw 2 cards. | shared | 1 | 1 |
| Energy | 0 | Gain 1 energy this turn. | shared | 1 | 0 |
| Weak | 1 | Apply 1 Weak to one enemy (it deals 25% less for 2 of its turns). | shared | 1 | 1 |
| Feint | 1 | Deal 4 damage. Draw 1. | shared | 1 | 1 |
| Parry | 1 | Gain 4 block. If you took no hit last enemy phase, gain 2 more block. | shared | 1 | 0 |
| Advance | 2 | Deal 9 damage. +1 Allure. | shared | 1 | 0 |
| Withdraw | 1 | Gain 6 block. Discard 1 card. | shared | 1 | 1 |
| Focus | 1 | Your next attack this turn deals +3. | shared | 1 | 0 |
| Pressure | 2 | Deal 4 damage to all enemies. | shared | 1 | 0 |
| Recover | 1 | Heal 4. Exhaust (remove from this fight). | shared | 1 | 0 |
| Tempt | 1 | Deal 5. +2 Allure. | hook | 1 | 1 |
| Tease | 0 | +1 Allure. Draw 1. | hook | 1 | 1 |
| Hold Back | 1 | Gain 6 block. −1 Allure (min 0). | hook | 1 | 0 |
| Escalate | 2 | Deal 4. +3 Allure. If Allure ≥ 7, deal 4 more. | hook | 1 | 0 |
| Soften | 1 | Apply 1 Weak. +1 Allure. | hook | 1 | 0 |
| Break Point | 1 | If Allure ≥ 7, deal 12. Otherwise deal 5 and +2 Allure. | hook | 1 | 0 |
| Afterglow | 0 | If Climax/Break fired this fight, heal 6 and draw 1. Otherwise +1 Allure. | hook | 1 | 0 |
| Mutual Gaze | 2 | +2 Allure. Enemy loses 3 block. If in Abandon, also deal 6. | hook | 1 | 0 |

## P-B Stance (24 cards, 10 starting)

| Name | Cost | Effect | Set | Copies | Starting |
| --- | --- | --- | --- | --- | --- |
| Strike | 1 | Deal 6 damage to one enemy. | shared | 3 | 2 |
| Block | 1 | Gain 5 block. | shared | 3 | 2 |
| Draw | 0 | Draw 2 cards. | shared | 1 | 1 |
| Energy | 0 | Gain 1 energy this turn. | shared | 1 | 0 |
| Weak | 1 | Apply 1 Weak to one enemy (it deals 25% less for 2 of its turns). | shared | 1 | 1 |
| Feint | 1 | Deal 4 damage. Draw 1. | shared | 1 | 1 |
| Parry | 1 | Gain 4 block. If you took no hit last enemy phase, gain 2 more block. | shared | 1 | 0 |
| Advance | 2 | Deal 9 damage. | shared | 1 | 0 |
| Withdraw | 1 | Gain 6 block. Discard 1 card. | shared | 1 | 1 |
| Focus | 1 | Your next attack this turn deals +3. | shared | 1 | 0 |
| Pressure | 2 | Deal 4 damage to all enemies. | shared | 1 | 0 |
| Recover | 1 | Heal 4. Exhaust (remove from this fight). | shared | 1 | 0 |
| Weave Strike | 1 | Composure: Deal 5. Flip. / Abandon: Deal 8. | hook | 1 | 1 |
| Weave Guard | 1 | Composure: Gain 7 block. / Abandon: Gain 4 block. Deal 3. | hook | 1 | 1 |
| Pivot | 0 | Composure: Flip. Draw 1. / Abandon: Flip. Gain 1 energy. | hook | 1 | 0 |
| Measured Cut | 2 | Composure: Deal 10. Gain 3 block. / Abandon: Deal 14. | hook | 1 | 0 |
| Lunge | 1 | Composure: Deal 4. Flip. / Abandon: Deal 6 to all enemies. | hook | 1 | 0 |
| Anchor | 1 | Composure: Gain 5 block. If in Composure, retain this. / Abandon: Deal 5. Flip to Composure. | hook | 1 | 0 |
| Tempo | 1 | Composure: Draw 2. Discard 1. / Abandon: Draw 1. +1 energy next turn. | hook | 1 | 0 |
| Cross | 2 | Composure: Deal 6. Flip. Gain 4 block. / Abandon: Deal 11. Flip. | hook | 1 | 0 |

## Enemies (4, shared)

| Name | HP | Intent cycle (repeat) |
| --- | --- | --- |
| Sparring Partner | 22 | Attack 6 → Attack 8 → Block 5 |
| Street Duelist | 28 | Attack 7 → Apply Weak → Attack 10 |
| Twin Blades (one unit) | 34 | Attack 5×2 → Block 8 → Attack 12 |
| Rival Adept (elite) | 45–50, provisional | Attack 9 → Block 10 + Attack 6 → Charge (telegraph) → Attack 16 |

Rival Adept's solo HP is 45–50, provisional until playtesting. The encounter file currently uses 45.

Block clears at the start of the owning side's next turn (rules-v0 Q21).
