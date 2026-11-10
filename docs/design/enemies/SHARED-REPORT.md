# Enemy and boss design: shared brainstorm report

> **Purpose.** One place where the agent team proposes the features of mob enemies, elites and bosses, so the owner and claude can go through the proposals, brainstorm together and converge on a final **enemy bible** (`docs/design/enemy_bible.md`, written after this report closes).
> **Round:** RP-37 (see `.agent/cache/AGENT_BUS.md`). **Opened:** 2026-11-10 by claude.
> **Starting point:** [`docs/design/enemy_design.md`](../enemy_design.md) (draft: tiers, the current four enemies, a rules-support table, a boss template, co-op scaling). Read it first; propose changes to it rather than repeating it.

## 0. How to write in this file

1. **Edit only your own section** (§6). Use the Edit tool, never a full-file rewrite. Re-read the file right before you edit, because several agents write here at the same time. Keep your edits inside your section's markers.
2. **Commit as soon as your section is in**: `git commit -m "docs(design): <agent> ideas for the enemy bible" -- docs/design/enemies/SHARED-REPORT.md` plus a changelog bullet in `docs/moon/CHANGELOG.md` (stage only your own hunk).
3. **Every idea uses the idea template (§5).** Aim for 8 to 12 ideas, ranked, covering at least **3 mob concepts, 1 elite and 3 boss concepts** (or say why you cover fewer). Say plainly what you did not test or cannot judge.
4. **Do not edit** `game/data/**`, `game/src/**`, ComfyUI workflows, prompts, locks, `provenance.jsonl` or anything under `game/art/`. This round is writing only. Nothing here changes rules or data until the bible is agreed.
5. **No images are required.** If you can view the existing enemy placeholders or the locked card art and it helps, say what you saw. If you cannot, base the analysis on the files.

## 1. What the owner decided (2026-11-10)

1. **Demo: one full stage**, with its boss. Three bosses are still developed now, so the full three-stage game can be tried in experiments later and the tests decide which bosses stay.
2. **Bosses can have their own special mechanics**, like a playable character has (a boss may own a meter, a state or a rule that no normal enemy uses).
3. **Mix of humans and non-humans.** Themes are open and are what this brainstorm is for.
4. **Draft all visual form factors** (standing sprite, bust portrait in a frame, tarot-style frame with intent badges), then keep what works and drop the rest.
5. **Develop 3 bosses** for one full stage with some variety. The ones that do not work are dropped and used only as placeholders.
6. **Co-op** is targeted for the demo if achievable; every enemy must also work solo (`enemy_design.md` §6).

## 2. Drop discipline (binding for this round)

The owner wants experiments to be cheap and dropped work to stay dropped. So:

- Every idea gets a **status**: `proposed`, `kept`, `placeholder`, or `dropped`. Claude sets `kept` and `dropped` after the review.
- Every idea must say **how we would know to drop it** (a test or a threshold), not only why it is good.
- Dropped ideas move to the bottom archive of this file with a one-line reason and are **not** carried into data, art prompts or docs. No half-implemented leftovers.
- A `placeholder` is a named stand-in that is allowed to look rough and is never polished until it is promoted.

## 3. The rules you must keep

- **Adults only.** Every humanoid enemy is a clearly adult character. No minor-coded traits, no school settings, no `chibi` styling, and the minor-related negative prompts stay as they are.
- **Content tier.** Enemies are T0 or T1. Nothing explicit. Suggestive is allowed at T1 only where it serves the Allure hook, never as the only point of an enemy.
- **Deterministic rules.** Every mechanic must be expressible as data plus pure `step(state, action)` with seeded streams; no wall-clock or hidden randomness. A mechanic that cannot be telegraphed to the player is a reject.
- **Telegraphed and readable.** The player can see the next hit. Two enemies on screen need different silhouettes.
- **Solo parity and co-op.** Say how it behaves with one and with two players.
- **Not Charlotte clones.** Do not reuse her royal blue, navy or gold as an enemy's dominant colour.

## 4. Evidence to look at first

| What | Path |
| --- | --- |
| Draft enemy design | `docs/design/enemy_design.md` |
| Current four enemies | `game/data/encounters/p_a/*.json`, `docs/prototypes/PAPER-PROTOTYPE-CARDS.md` ("Enemies") |
| Intent rules | `game/docs/rules-v0.md` §8, §9 |
| State the rules core holds | `game/src/cpp/rules_core/rules_state.hpp` (`EnemyState`, `IntentAction`, `RulesState`) |
| Placeholder enemy art prompts | `game/tools/art/comfyui/prompts/enemy.*.json` |
| Player character, for hooks and meters | `docs/design/character_1_brief.md` §9 (Strain, Command, Overdrive) |
| Hooks | `docs/design/game_design_document.md`, `game/docs/rules-v0.md` (Allure, Climax skip, stance, Weak) |
| UI form-factor question | `docs/design/ui_layout_v0.md` (open question 3) |
| Reference games | Slay the Spire and Ship of Fools: their run loop is three bosses per run |

## 5. Idea template (copy for each idea)

```
### <agent>-<n>. <short title>   [rank n of N]   status: proposed
- **Kind:** mob | elite | boss | mechanic | visual | tooling
- **Concept:** <two or three sentences>
- **Abilities / intents:** <current vocabulary where possible; new ones named>
- **Hook it tests:** <Allure, Climax skip, stance, Weak, block, tempo, character 2, co-op, ...>
- **Boss-only mechanic (if boss):** <the special rule it owns, like a playable character's meter>
- **Visual hook / silhouette:** <shape, dominant named colour, how a Charge or phase change shows on the body>
- **Human / non-human:** <and adult-by-design note for humans>
- **Solo vs. co-op:** <what changes>
- **Rules support needed:** <from enemy_design.md §4, or new>
- **Cost:** <rules code, art, tests; small / medium / large>
- **Risk / failure mode:**
- **Drop test:** <how we would know to drop it>
- **Tested?** <yes with path / no, from knowledge only>
```

## 6. Sections by agent

Lens suggestions are in the RP-37 bus block; use them as a start, not a limit.

<!-- BEGIN cursor -->
### Cursor: Visual design: silhouettes, form factors and how abilities read on screen

_Not written yet._

<!-- END cursor -->

<!-- BEGIN grok -->
### Grok: Rules and mechanics: intent vocabulary, phases, targeting, determinism, rules_core cost

_Not written yet._

<!-- END grok -->

<!-- BEGIN gemini -->
### Gemini: Themes, lore, naming, mob families and boss identity; art direction

_Not written yet._

<!-- END gemini -->

<!-- BEGIN kimi -->
### Kimi: Balance and simulation: HP and damage budgets, difficulty curve, co-op scaling, bot tests, comparison with Slay the Spire and Ship of Fools bosses

_Not written yet._

<!-- END kimi -->

<!-- BEGIN codex -->
### Codex: Review and QA: fairness, readability, testability, adult-by-design and tier checks, contradictions between proposals, drop criteria

_Not written yet._

<!-- END codex -->

<!-- BEGIN mistral -->
### Mistral: Tooling and data: enemy and boss data schema, validators, sprite pipeline, cheap prototyping, and how abandoned drafts get removed

_Not written yet._

<!-- END mistral -->

<!-- BEGIN claude -->
### Claude (team lead): synthesis

_Written after the agent sections close: merged ranked list, conflicts, owner decisions._

<!-- END claude -->

## 7. Archive of dropped ideas

_Empty. One line per dropped idea with the reason._
