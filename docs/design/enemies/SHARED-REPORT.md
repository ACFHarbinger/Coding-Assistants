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

**Evidence viewed:** locked card concepts in `game/art/concepts/cards/` (via `card_art_style_study.md` RP-30G: void ground, one jewel accent, emblem backdrops, heavy outer ink, weapon as silhouette mass); Charlotte locks in `character_1_brief.md` (royal indigo/navy/gold, peaked cap, asymmetric hip flare — enemies must not reuse that dominant set); placeholder prompts `enemy.e1_sparring_partner.sprite.json` (wooden dummy, object, plain ground) and the other `enemy.*.json` names. No new generation this round. Did not open live PNG placeholders under `assets/enemies/` if absent.

**Card traits that suit enemies (keep):** pitch void or near-black ground so a 360×576 sprite pops; one named dominant accent; a single geometric emblem behind the figure for intent family (charge ring, shatter, mirror shard); crisp outer ink heavier than interior detail; weapon/tool as a second silhouette mass. **Card traits that do not suit most enemies (drop for mobs):** midriff couture + gold body chains on every foe (reads as Charlotte/card roster, expensive, muddies family look); full-bleed tarot ornament baked into the sprite (UI owns frames).

---

### cursor-1. Form-factor bake-off at shared canvas   [rank 1 of 10]   status: proposed
- **Kind:** visual
- **Concept:** Draft every enemy once as a full standing figure on a 5:8 canvas (832×1344 → ship 360×576), then crop three presentations from the same master: (A) standing arena sprite with BiRefNet cutout, (B) bust-in-tactical-frame (waist-up), (C) tarot plate with intent badges outside the art. Keep one form for ship; archive the other two crops with a drop reason. Do not commission three separate illustrations.
- **Abilities / intents:** n/a (presentation only)
- **Hook it tests:** readability of Charge/Weak/Attack badges against each frame type
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** standing keeps full weapon/leg baseline; bust loses leg mass and weakens multi-enemy shape contrast; tarot adds badge real estate but hides stance torsion
- **Human / non-human:** same crop rules for both
- **Solo vs. co-op:** two sprites side-by-side only works if standing (or tarot at half width); bust-only co-op fights will silhouette-collide
- **Rules support needed:** none
- **Cost:** small (pipeline + three crops per draft); large if three masters are painted
- **Risk / failure mode:** shipping all three forever; UI and art diverge
- **Drop test:** in a 1280×720 grey-box with two enemies, if players cannot name which foe is which from silhouette alone within 1 s, drop bust-only and keep standing (or tarot with oversized badges). If badge clutter hides the Charge glow, drop tarot for that tier
- **Tested?** no (from knowledge + existing UI open question 3)

### cursor-2. Body-telegraph language for Charge and phases   [rank 2 of 10]   status: proposed
- **Kind:** visual | mechanic
- **Concept:** Treat Charge like the locked cards' prop lighting: a visible build on the body or weapon (ember along a blade edge, ring flare behind the shoulders, cracks lighting on a construct). Phase changes alter one silhouette mass (weapon lengthens, second head/arm appears, cloak splits) and one accent, never the whole wardrobe. Intent badges stay; art must not be the only telegraph, but must agree with it.
- **Abilities / intents:** Charge (exists); phase tells (needs phases in rules)
- **Hook it tests:** tempo, block-vs-big-hit; Climax skip must still be readable when phase art swaps
- **Boss-only mechanic (if boss):** bosses own a second "phase skin" asset keyed to HP threshold, like Charlotte's meter outfit shifts
- **Visual hook / silhouette:** Charge = growing glow mass; phase = one mass changes shape
- **Human / non-human:** constructs show Charge as rune light; humans as weapon/stance coil — both adult-coded if human
- **Solo vs. co-op:** same art; co-op only changes badge targets, not the glow language
- **Rules support needed:** phases (enemy_design §4); optional `visual_state` string in encounter data for the client
- **Cost:** medium (one extra boss skin per phase)
- **Risk / failure mode:** glow so loud it reads as a different enemy; or so soft it is invisible at 360×576
- **Drop test:** screenshot Charge turn vs idle at ship size; if a cold viewer cannot point to the charged limb/weapon, drop that Charge design. If phase swap is mistaken for a summon, drop and keep palette/accent-only phase
- **Tested?** no

### cursor-3. Stage-1 family look: ash-rose and iron, not Charlotte blue   [rank 3 of 10]   status: proposed
- **Kind:** visual
- **Concept:** One demo-stage family palette: **ash rose**, **cold iron**, **ember amber** accents on near-black ground. Shared craft motif: iron rivets and rose-stamp seals (echo Rival Adept's rose gem without copying Charlotte's gold heart). Every stage-1 mob/elite/boss uses that set; silhouettes still differ by mass (dummy block, duelist S-curve, twin-weapon X, adept halo ring).
- **Abilities / intents:** n/a
- **Hook it tests:** visual separation from the player while keeping a coherent stage
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** family = colour + motif; identity = silhouette
- **Human / non-human:** mix allowed inside the palette (dummy = iron wood; duelist = ash-rose cloth; adept = iron halo + rose)
- **Solo vs. co-op:** unchanged
- **Rules support needed:** none
- **Cost:** small (prompt/style guide); medium if recolouring existing placeholders
- **Risk / failure mode:** every enemy becomes a pink Charlotte; or palette so tight that foes blur together
- **Drop test:** put Charlotte teasing lock beside three stage-1 enemies at ship size; if a cold viewer picks the wrong figure as the player twice in five trials, drop and reassign accents. If two enemies share a screen and are confused, widen silhouette before widening palette
- **Tested?** no (Charlotte palette from brief; Adept rose gem from enemy_design §5)

### cursor-4. Mob — Sparring Dummy (E1 non-human, keep and harden)   [rank 4 of 10]   status: proposed
- **Kind:** mob
- **Concept:** Keep E1 as a wooden training dummy: rectangular torso, peg arms, rope wraps, carved adult-proportion face plaque (not chibi). Reads instantly as non-human and teaches attack/block. At 360×576 the block torso is the unique mass among humanoid foes.
- **Abilities / intents:** Attack, Block (current)
- **Hook it tests:** block timing / telegraph literacy
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** vertical plank + stub arms; iron wood + ash-rose rope; Charge (if ever added) = cracks glowing ember in the wood
- **Human / non-human:** non-human object; no minor traits
- **Solo vs. co-op:** same; co-op may add a second dummy with a different rope colour, not a clone pose
- **Rules support needed:** none beyond current
- **Cost:** small
- **Risk / failure mode:** cute mascot creep; face plaque reads childlike
- **Drop test:** if playtesters call it "the kid dummy" or treat it as comedy only and ignore block lessons, replace face with blank grain and keep, or drop for a shield rack construct
- **Tested?** prompt only (`enemy.e1_sparring_partner.sprite.json`); no image judged

### cursor-5. Mob — Street Duelist (E2 human, palette break)   [rank 5 of 10]   status: proposed
- **Kind:** mob
- **Concept:** Adult human street fighter teaching Weak. Silhouette: short jacket, one raised guard arm, narrow stance (no peaked cap, no asymmetric frill skirt). Dominant colour **verdigris** or **oxblood** under stage-1 ash-rose accents — never royal indigo. Hair short or tied; face mature.
- **Abilities / intents:** Attack, Weak (current)
- **Hook it tests:** Weak
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** raised forearm / buckler as the unique mass; Weak turn = desaturated rim or cracked-weapon emblem (borrow `weak` card chevron language, not Charlotte's look)
- **Human / non-human:** adult human, T0/T1 streetwear, opaque coverage
- **Solo vs. co-op:** same sprite; intent may target lowest-HP player later
- **Rules support needed:** none for solo
- **Cost:** small–medium
- **Risk / failure mode:** ends up in Charlotte's blue/gold and reads as a clone
- **Drop test:** side-by-side with Charlotte at ship size — if confused for her, recolour or drop. If Weak is never noticed because art does not change, add badge-only and drop body desaturation
- **Tested?** no

### cursor-6. Mob — Twin Blades as one silhouette (E3 until multi-body ships)   [rank 6 of 10]   status: proposed
- **Kind:** mob
- **Concept:** Until multi-body rules exist, draw E3 as **one** adult figure with a crossed dual-blade X as the signature mass (not two people). When multi-body lands, promote to two half-width figures that still share the X when overlaid. Avoid two full Charlotte-scale bodies on a normal fight.
- **Abilities / intents:** Attack ×2, Block, big Attack (current)
- **Hook it tests:** multi-hit / tempo
- **Boss-only mechanic (if boss):** n/a (boss-3 owns true multi-body)
- **Visual hook / silhouette:** X-blades above the head/shoulders; ash-rose wraps on iron steel
- **Human / non-human:** adult human or masked construct; adult-by-design if human
- **Solo vs. co-op:** one unit until multi-body; then each blade-half can badge a different player
- **Rules support needed:** multi-body later (enemy_design §4)
- **Cost:** small now; medium when split
- **Risk / failure mode:** two full bodies too early clutter co-op; or X unreadable at ship size
- **Drop test:** at 360×576, if the X is not the first shape named, thicken blades or drop to a single glaive mob
- **Tested?** no

### cursor-7. Elite — Rival Adept (portrait + sprite, rose halo)   [rank 7 of 10]   status: proposed
- **Kind:** elite
- **Concept:** Keep Rival Adept as the stage-1 elite (or promote to Boss 1). Visual: tall ornate silhouette, **gold halo ring and rose gem** as the unique mass (already in enemy_design). Standing sprite for arena; bust crop for the elite reward / intent card. Palette stays iron + rose, not Charlotte blue.
- **Abilities / intents:** Attack, Block+Attack, Charge, big Attack (current)
- **Hook it tests:** Charge literacy before the boss
- **Boss-only mechanic (if boss):** if promoted, add phase-2 second hit + Charge glow doubles on the halo
- **Visual hook / silhouette:** halo ring behind head/shoulders; Charge fills the ring with ember
- **Human / non-human:** adult human adept, T1 optional for Allure-adjacent rivalry without explicit content
- **Solo vs. co-op:** +HP; big hit badges both players when co-op exists
- **Rules support needed:** phases only if promoted to boss
- **Cost:** medium (sprite + portrait)
- **Risk / failure mode:** halo reads as UI chrome; rose gem copies Charlotte's gold heart too closely
- **Drop test:** if halo is mistaken for a selected-target reticle in grey-box, restyle to a broken iron ring. If elite is trivialised by Climax skip every time, that is a rules drop for the elite pattern, not a visual drop
- **Tested?** no (design doc visual note only)

### cursor-8. Boss 1 — The Charged Rival (readable duel boss)   [rank 8 of 10]   status: proposed
- **Kind:** boss
- **Concept:** Stage-1 boss: promote Adept or a near-twin. Job is telegraphs and Charge. Two phases at half HP: phase 2 adds a second telegraphed hit and brightens the halo. Large portrait for the fight header; standing sprite for body language; optional tarot plate for the pre-fight reveal only.
- **Abilities / intents:** Charge, Attack, Block, Weak; phase-altered cycle
- **Hook it tests:** block vs big hit; Charge; Weak
- **Boss-only mechanic (if boss):** **Charge Meter** on the boss (visible pips): after N Charges without being Weakened, next hit ignores block once — telegraphed by a full-halo flash one turn ahead (boss-owned rule, like a character meter)
- **Visual hook / silhouette:** tall robe + halo; phase 2 = split cloak / longer weapon mass
- **Human / non-human:** adult human
- **Solo vs. co-op:** +HP; full-halo hit targets both; meter fill rate unchanged so solo is not starved
- **Rules support needed:** phases; armour or pierce-once; boss meter field
- **Cost:** large
- **Risk / failure mode:** meter + Charge double-counts cognitively; Climax skip trivialises phase 1
- **Drop test:** if >50% of playtests never see the halo flash before the pierce hit, drop the meter and keep simple phase-2 double attack. If the boss is solo-beaten only by Climax every run, add skip-limit phase (rules) or drop this boss to placeholder
- **Tested?** no

### cursor-9. Boss 2 — Mirror Duellist (stance / meter punish, reversed silhouette)   [rank 9 of 10]   status: proposed
- **Kind:** boss
- **Concept:** Glass/mirror motif: adult figure in a **reversed** silhouette of the player's current stance language (wide vs closed), palette **silvered glass + violet shard**, never Charlotte blue. Emblem: cracked mirror disc behind the torso (card-style). Visually sells "copies you" without sharing her wardrobe.
- **Abilities / intents:** stance-reactive attacks; meter pressure; phase that limits Climax skip
- **Hook it tests:** Allure thresholds, stance flips, Climax skip not free
- **Boss-only mechanic (if boss):** **Reflection** — a boss state that queues the player's last stance or Allure band into the next intent (shown as a mirror-badge with the copied word); third phase shatters the mirror and removes skip once
- **Visual hook / silhouette:** mirror disc mass; phase 3 = shattered disc spikes
- **Human / non-human:** adult human or mirror-construct with adult proportions
- **Solo vs. co-op:** targets highest Allure/Strain player when co-op; Reflection names the player on the badge
- **Rules support needed:** targeting by meter; phases; skip suppression; Reflection state
- **Cost:** large
- **Risk / failure mode:** looks like Charlotte in silver; Reflection too opaque to read
- **Drop test:** silhouette confusion with Charlotte → drop and redesign. If playtesters cannot predict the mirrored intent from the badge + disc crack pattern, drop Reflection for a simple published cycle
- **Tested?** no

### cursor-10. Boss 3 — Twin Sovereigns (two-body exam, light/dark pair)   [rank 10 of 10]   status: proposed
- **Kind:** boss
- **Concept:** Two adult figures framed together (or one construct with two heads) — one **ivory/ash**, one **obsidian/ember** — sharing a stage-clear goal. Early solo ship: one body with two weapon masses; co-op unlocks true two-body. Tarot form factor is strongest here (two portraits in one plate); standing sprites must stay half-width or staggered depth so 1–3 layout holds.
- **Abilities / intents:** split targeting; shared HP or linked phases; enrage when one falls
- **Hook it tests:** target splitting, burst timing, co-op
- **Boss-only mechanic (if boss):** **Shared Crown** — a visible link bar between the two; while linked, damage to one applies a telegraphed fraction to the other; breaking the link (phase) enrages the survivor
- **Visual hook / silhouette:** paired light/dark masses; link bar as the Charge/phase tell
- **Human / non-human:** two adult humans, or human + construct; no minor coding
- **Solo vs. co-op:** solo fights a merged sovereign; co-op splits bodies to players
- **Rules support needed:** multi-body; targeting; enrage; link damage rule
- **Cost:** large (largest art + rules)
- **Risk / failure mode:** two full-size sprites crush layout; link bar unreadable; unfair focus-fire
- **Drop test:** if two sprites cannot both plant feet in a 1280×720 fight without overlapping badges, ship merged form only and mark true twin as placeholder. If solo players cannot finish because link math softens both, drop link and keep sequential enrage only
- **Tested?** no

**Top three for the bus:** cursor-1 (form-factor bake-off), cursor-2 (Charge/phase body telegraphs), cursor-3 (stage-1 ash-rose/iron family vs Charlotte).

**Not judged / not tested:** live balance numbers, rules_core cost of Reflection/Shared Crown (grok/kimi), final stage lore names (gemini), schema/validators (mistral), formal fairness rubric (codex).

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
