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

**Evidence read:** `docs/design/enemy_design.md`; `game/docs/rules-v0.md` §7–§9; `EnemyState`, `IntentKind` and `IntentAction` in `game/src/cpp/rules_core/rules_state.hpp`; `resolve_enemies`, `execute_intent_action` and `show_intent_at` in `rules_state.cpp`; Charlotte's draft meters in `character_1_brief.md` §9 (Strain, Command, Overdrive). Cursor's visual section was already in this file. No art judged. No `rp_sim` run. Amounts below are cycle shapes for the rules, and the balance pass owns the numbers.

**What the code does today.** `IntentKind` is `attack`, `block`, `weak`, `charge`. A cycle step is one or more actions. `times` repeats an action inside the step. The step that resolves is `intent_cycle[turn % length]`. `Charge` appends a log line and leaves HP and block unchanged; a heavier hit exists only when a later step says so. Climax sets `skip_next_intent` on every living enemy. The skip consumes the whole step, and the index keeps moving with the turn, so the consumed step does not come back. Enemy block clears at the start of that enemy's phase, then the new block intent is applied, so a block intent survives the player's next turn. `RulesState` has one `player_hp`. There is no phase, no target field, no summon, and no boss meter.

**Build order.** Ideas 1–3 are the rules. Ideas 4–6 are mobs that teach those rules on the current vocabulary where they can. Idea 7 keeps the elite on today's code. Ideas 8–10 are the three bosses. Ideas 11–12 are the co-op and summon boundaries.

---

### grok-1. Publish the following step   [rank 1 of 12]   status: proposed
- **Kind:** mechanic
- **Concept:** The snapshot shows the step that will resolve at the end of this player turn. It does not show the step after that. A Charge turn therefore looks like an empty intent unless the player has memorised the cycle. Fill `follow_kind`, `follow_amount` and `follow_times` from the step after the shown one, with the same pure function as `show_intent_at`. The client prints both: "Charge. Next: Attack 14."
- **Abilities / intents:** current four; no new kind
- **Hook it tests:** Charge literacy, Climax timing
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** the follow line is text; body glow stays in the visual lane
- **Human / non-human:** every enemy
- **Solo vs. co-op:** same fields; co-op adds a target word later (grok-11)
- **Rules support needed:** two or three integers on `EnemyState`, copied into the bridge snapshot. Computed, not authored
- **Cost:** small
- **Risk / failure mode:** the follow line disagrees with the step that actually comes next after a phase arm or a stance-reactive boss
- **Drop test:** a headless fixture for Charge-then-Attack asserts the follow fields equal the next step. If a playtest still treats Charge as "nothing next turn," the line is failing and the wording changes before any new intent kind is added
- **Tested?** no; read from `show_intent_at` and `cycle_step`

### grok-2. Phase swap that leaves the shown step in place   [rank 2 of 12]   status: proposed
- **Kind:** mechanic
- **Concept:** A boss carries an ordered list of phases. Each phase has an HP ceiling, a cycle, and a brace flag (grok-3). When a hit during the player turn drops HP to or under the next ceiling, set `phase_armed`. The intent already on screen still resolves. The follow fields switch to the next phase's first step, and a "phase" badge appears on that same turn. After that step resolves, `phase` advances and `show_intent_at` reads the new cycle. HP at 0 does not arm a phase.
- **Abilities / intents:** current vocabulary inside each cycle; the badge is a flag, not an intent that deals damage
- **Hook it tests:** phase change, Climax on the boundary step
- **Boss-only mechanic (if boss):** the phase list is boss data. Mobs and the elite leave it empty
- **Visual hook / silhouette:** one mass change per phase, owned by the visual lane; the rules badge is enough for grey-box
- **Human / non-human:** any boss
- **Solo vs. co-op:** the ceiling is the boss's own HP. It does not watch one player's actions. Co-op scaling changes max HP, and the ceiling is a fraction of that max so the phase still arrives
- **Rules support needed:** `enemy_design.md` §4 "phases." Replay event with enemy index, new phase, ceiling. The shown `intent` fields stay stable until resolve
- **Cost:** medium (state, parser, bridge, tests). Small beside a boss illustration
- **Risk / failure mode:** rewriting the shown intent when the threshold is crossed, so the hit the player already read never happens; or arming the phase only at resolve, so the player never sees the badge on the crossing turn
- **Drop test:** one fixture drops the boss across the ceiling and asserts the shown kind is unchanged and the follow kind is the new cycle. A second fixture skips that boundary step and asserts the phase still advances. If either assertion is awkward to explain, the phase rule is the wrong one
- **Tested?** no

### grok-3. Brace, a one-pip boss meter   [rank 3 of 12]   status: proposed
- **Kind:** mechanic
- **Concept:** A phase may set `brace`. While the shown step has brace, Climax still emits `Climax` and still drops Allure to 5, and this enemy's `skip_next_intent` stays clear. Every other living enemy still skips. Brace is one pip, visible from the start of the player turn, spent when that step resolves. It is the boss-owned meter: a single published charge, like Command's "full" state, with one spend rule.
- **Abilities / intents:** no new damage kind. The pip sits on the shown step
- **Hook it tests:** Climax skip is limited once per braced phase
- **Boss-only mechanic (if boss):** Brace. Mobs and elites leave the pip off
- **Visual hook / silhouette:** a pip or a locked-stance pose; the word "Brace" is on the intent line either way
- **Human / non-human:** any boss
- **Solo vs. co-op:** the pip is on the enemy, so a second player does not gain a second skip or remove the brace. Allure is still the shared meter (rules-v0 §7 item 15)
- **Rules support needed:** a bool on the phase and on `EnemyState`. The Climax loop already walks living enemies; it skips the braced one. New replay field on `Climax` or a `BraceHeld` event with the enemy index
- **Cost:** small once grok-2 exists
- **Risk / failure mode:** brace that appears only when Allure hits 10, after the player has spent the turn building it; or brace on every phase, which deletes the skip
- **Drop test:** fixture with a braced boss and a second enemy: Allure reaches 10, the boss's step resolves, the other enemy logs `IntentSkipped`. If playtests still win the braced phase by the skip alone, the pip is not visible and the idea drops until the badge is fixed
- **Tested?** no. Climax behaviour read from `rules_state.cpp` (skip set on each living enemy, whole step consumed)

### grok-4. Mob — Pace Bell   [rank 4 of 12]   status: proposed
- **Kind:** mob
- **Concept:** A non-human iron bell on a post. Its cycle is Charge, then a single heavy Attack, then Block. It exists so the Charge/skip fact is something the player practices before a boss. Skipping the Charge consumes the empty step; the heavy Attack is the next turn. Skipping the Attack consumes the hit.
- **Abilities / intents:** `charge`, `attack`, `block` (amounts left to the balance pass)
- **Hook it tests:** Charge, Climax timing, block on the third step
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** a bell mass wider than the post. Charge is the follow line plus a swing pose. Dominant colour stays out of Charlotte's blue and gold
- **Human / non-human:** object. No face, so no age cues
- **Solo vs. co-op:** same cycle. With one player the attack hits that player. With two, grok-11's `all` tag is the only change
- **Rules support needed:** grok-1 for the readable Charge. No new intent kind
- **Cost:** small (one encounter row)
- **Risk / failure mode:** players read Charge as stored power. The follow line is what prevents that reading
- **Drop test:** after two fights, if players still describe the bell as "powering up a hit that Climax cancels," drop the bell or change the cycle to Attack / Attack so the lesson is honest. Keep the enemy only if the sentence they say matches the resolve order
- **Tested?** no

### grok-5. Mobs — Single Edge and Second Cut   [rank 5 of 12]   status: proposed
- **Kind:** mob
- **Concept:** Two adult duellists with the same damage shape and different step structure. Single Edge is one step, Attack with `times` 2: one Climax consumes both hits. Second Cut is two Attack steps: one Climax consumes the first, and the follow line shows the second still coming. Twin Blades can become Second Cut when the multi-body boss is the place that actually has two bodies.
- **Abilities / intents:** `attack` only, either `times` 2 or two steps
- **Hook it tests:** Climax granularity, multi-hit tempo
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** Single Edge is one raised blade. Second Cut is two blades at different heights. Both adult, T0, opaque, no Charlotte palette
- **Human / non-human:** adult humans
- **Solo vs. co-op:** same steps. Neither body splits until grok-10
- **Rules support needed:** none beyond grok-1. `times` already repeats inside `execute_intent_action`; a skip already wraps the whole step
- **Cost:** small
- **Risk / failure mode:** the two rows feel identical because the badge hides `times`, or Second Cut is read as two enemies
- **Drop test:** the intent line for Single Edge contains the hit count, and Second Cut's follow line names the next attack. If a grey-box player cannot say which fight loses both hits to one skip, merge them back into one row and keep E3's current cycle
- **Tested?** no. `times` behaviour read from `execute_intent_action`

### grok-6. Mob — Rope Guard   [rank 6 of 12]   status: proposed
- **Kind:** mob
- **Concept:** An adult human guard whose cycle is Block, then Attack, then Weak. The block intent lands at the start of the enemy phase and, under Q21, is still there when the player plays cards. The mob is the lesson that enemy block survives the player's turn. E1 can stay the opener that only alternates Attack and Block; Rope Guard is the one that puts the block on the turn before the player's damage.
- **Abilities / intents:** `block`, `attack`, `weak`
- **Hook it tests:** enemy block lifetime, Weak
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** a tall wrapped shield as the mass, rope rather than plate. Adult face, T0 street clothes
- **Human / non-human:** adult human
- **Solo vs. co-op:** Weak hits the shared fight in solo. In co-op the Weak target is the player named by grok-11, defaulting to the one who will act next once a player list exists
- **Rules support needed:** none. Q21 is already implemented
- **Cost:** small
- **Risk / failure mode:** another Attack/Block body that does not teach the timing, because the block step is easy to miss
- **Drop test:** watch one seeded fight. If the player's first damaging card after the block step meets the guard's block, the lesson is present. If players only ever hit on the empty-block turn, the cycle order is wrong and the row is rewritten or dropped
- **Tested?** no. Block clear order read from `resolve_enemies`

### grok-7. Elite — Rival Adept stays an elite   [rank 7 of 12]   status: proposed
- **Kind:** elite
- **Concept:** Leave the current Rival Adept cycle on today's four intents: Attack, Block+Attack, Charge, heavy Attack. Give it grok-1's follow line and no phase list and no brace pip. The elite is the exam of the mob lessons in one longer cycle. The demo boss is a different body (grok-8), so beating the elite never depends on phase code.
- **Abilities / intents:** the authored cycle in `enemy_design.md` §1
- **Hook it tests:** Charge plus a multi-action step. A Climax on Block+Attack consumes both the block and the hit, because they share a step
- **Boss-only mechanic (if boss):** n/a while it stays elite
- **Visual hook / silhouette:** keep the halo and rose gem already named in the draft. Charge uses the follow line; the halo can agree with it
- **Human / non-human:** adult human, T0 or T1, suggestive only if a later art pass has a reason beyond the portrait
- **Solo vs. co-op:** HP scales when co-op numbers exist. The cycle does not change. The heavy step's target tag becomes `all` under grok-11
- **Rules support needed:** none for the solo elite
- **Cost:** small
- **Risk / failure mode:** the elite and the stage boss share a cycle and a silhouette, so the boss phase has nothing left to add
- **Drop test:** if the first boss's phase-1 cycle matches this elite step for step, move the Adept to placeholder and give its reward slot to Pace Bell's elite form later. Promotion into the boss is the fallback, and it waits on that failure
- **Tested?** no

### grok-8. Boss — Ash Warden (demo stage boss)   [rank 8 of 12]   status: proposed
- **Kind:** boss
- **Concept:** The one boss the demo stage needs. A tall iron construct, two phases, current intent kinds only. Phase 1 cycles Charge, Attack, Block, heavy Attack. At half HP, grok-2 arms. The shown step still resolves. Phase 2 cycles Attack `times` 2, Weak, heavy Attack, and that first phase-2 step carries one Brace pip. If the fight is still going when the phase-2 cycle has looped twice, the follow step becomes a plain heavy Attack and stays there, using the same phase list with a turn ceiling beside the HP ceiling. Working name only.
- **Abilities / intents:** `charge`, `attack`, `block`, `weak`. Brace on one step
- **Hook it tests:** every mob lesson at once, plus one limited Climax
- **Boss-only mechanic (if boss):** Brace (grok-3), plus the turn ceiling as a second phase row rather than a hidden enrage
- **Visual hook / silhouette:** a post-and-lintel mass, wider than Pace Bell, with one new plate in phase 2. Colour from the stage family, outside Charlotte's blue and gold
- **Human / non-human:** non-human construct
- **Solo vs. co-op:** solo uses the cycle as written. Co-op raises max HP by the §6 factor and keeps the half-HP fraction. The heavy steps take `all` once grok-11 exists. Brace stays one pip
- **Rules support needed:** grok-1, grok-2, grok-3. Turn ceiling is a phase row whose trigger is `turn >= N` instead of HP, checked at the same arm point
- **Cost:** medium in rules, large once portrait and phase art are counted
- **Risk / failure mode:** phase 2's brace is invisible; the turn ceiling arrives before half HP and skips the phase the fight was built to show; Climax on phase 1 still ends the fight before half HP
- **Drop test:** seeded solo fights at the demo deck. The brace step must resolve on a turn where Allure hit 10 at least once in the sample. Fights that end before half HP more often than they reach it mean the HP ceiling is late or the damage is high, and the row changes before any new status is added. If the turn ceiling fires first in most seeds, drop the turn row and keep the HP phase
- **Tested?** no

### grok-9. Boss — Mirror Duellist (stage-2 experiment)   [rank 9 of 12]   status: proposed
- **Kind:** boss
- **Concept:** An adult duellist whose shown step is a pure function of the player's stance. Composure shows Block. Abandon shows Attack. Flipping stance during the player turn rewrites that boss's shown step immediately, so the badge matches the stance at every moment before End Turn. The last stance is what resolves. Phase 3 is the same table with Brace on every step of that phase. No random choice and no copy of the player's last card.
- **Abilities / intents:** `block` and `attack`, selected by stance. Brace in the last phase
- **Hook it tests:** stance flip, Climax limit
- **Boss-only mechanic (if boss):** Reflection, the stance table. It is boss-owned state in the same sense as a character stance: visible, deterministic, and the cause of the next intent
- **Visual hook / silhouette:** a mirrored guard. The visual lane owns the glass motif. The rules badge is the stance name next to the intent
- **Human / non-human:** adult human, T0
- **Solo vs. co-op:** solo reads the one stance. Co-op reads the stance of the player with the highest Allure, and the badge names that player. Until a player list exists, the boss is solo-only and stays out of the demo
- **Rules support needed:** on each stance change, recompute this enemy's shown step from the table. Phase list from grok-2. A script or a general predicate is a larger machine; this table is two rows
- **Cost:** medium
- **Risk / failure mode:** the shown step updates late, so the player ends the turn into a hit they did not see; or the table grows to card types and becomes a puzzle language
- **Drop test:** a fixture flips stance twice and asserts the shown kind after the second flip, then resolves that kind. If explaining the table takes longer than the two rows, drop Reflection and keep a published cycle. If the boss cannot be played solo without a second stance source, it is already solo-safe; drop it from the demo stage if it needs the co-op target
- **Tested?** no

### grok-10. Boss — Twin Posts (stage-3 experiment)   [rank 10 of 12]   status: proposed
- **Kind:** boss
- **Concept:** Two constructs in the enemy list, each with its own HP and cycle, sharing a `link_id`. The fight is already won when every enemy HP is 0. While both live, damage that gets through one post's block also applies one hop to the other: `floor(dealt * 1 / 2)`, then that post's block. The hop does not hop again. When one HP hits 0, the survivor arms grok-2 into a heavy Attack cycle. The player chooses the target the way SingleEnemy already works.
- **Abilities / intents:** `attack` and `block` on each post. The link is not an intent; it is a consequence printed on both badges ("linked")
- **Hook it tests:** target choice, burst against a shared pool
- **Boss-only mechanic (if boss):** Link, one deterministic hop. The survivor phase is grok-2
- **Visual hook / silhouette:** two posts of different heights. A bar between them is the link badge, and it leaves when the link breaks
- **Human / non-human:** non-human. Two adult humans are a later art swap with the same rules
- **Solo vs. co-op:** solo already picks an enemy index. Co-op can assign each post a player tag (grok-11) and still keeps the link. The demo does not need this boss
- **Rules support needed:** `enemy_design.md` §4 multi-body, implemented as two `EnemyState` rows plus `link_id`, `link_num`, `link_den`. Replay `LinkDamage` with source index, dest index, amount. Order is ascending enemy index. Lethal on the source still applies the hop from the damage that landed
- **Cost:** large (ordering, block, death, skip, phase arm all meet)
- **Risk / failure mode:** the hop ignores block, double-applies, or changes which body the player thought they hit. Two full-size sprites also fight the layout; that drop belongs to the visual lane
- **Drop test:** one page of fixtures: hop uses the damage after the source block, the dest block reduces the hop, a dead dest takes no hop, a hop never creates a second hop, Climax skips only the braced or unbraced step it was shown. If the page grows a special case that the badge cannot say, drop the link and keep two bodies plus the survivor phase
- **Tested?** no

### grok-11. Target tag that solo ignores   [rank 11 of 12]   status: proposed
- **Kind:** mechanic
- **Concept:** Add `target` on `IntentAction`, default `player`. The parser accepts `player` and rejects every other word, including `random`, `lowest_hp` and `all`. Solo resolution stays `wound_player`. When a player list exists, `all` and `lowest_hp` and `highest_allure` become legal, and the shown intent includes the chosen name. The choice is a pure function of the public snapshot, sorted by player index on ties. No combat-stream roll for a target.
- **Abilities / intents:** the tag sits beside the current kinds
- **Hook it tests:** co-op telegraph, solo parity
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** a name on the badge
- **Human / non-human:** every enemy
- **Solo vs. co-op:** solo behaviour is unchanged because the only legal value hits the only player. Co-op is a parser change plus a player list, not a rewrite of the cycles
- **Rules support needed:** `enemy_design.md` §4 targeting. `RulesState` is still one player (`ROSTER-COOP-001`)
- **Cost:** small now, medium when the second player arrives
- **Risk / failure mode:** accepting `all` before two players exist, so a tag does something the snapshot cannot show; or rolling a target and printing it after the player has ended the turn
- **Drop test:** the encounter parser rejects a fixture whose target is `random`. If a future co-op task needs a hidden roll to feel fair, this idea is the wrong one and that task has to say so before it lands
- **Tested?** no

### grok-12. Summon stays out of the demo   [rank 12 of 12]   status: proposed
- **Kind:** mechanic
- **Concept:** A summon inserts an `EnemyState` during `resolve_enemies`. Indices after the insert move, Climax's living-enemy walk may or may not include the new row, and the 1–3 layout gains a body the player did not see at the start of the turn. The demo bosses use phases, brace, a stance table, and a link between rows that were there at fight start. New bodies wait until those four have fixtures.
- **Abilities / intents:** none added
- **Hook it tests:** spawn, which the draft lists and this round does not spend
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** n/a
- **Human / non-human:** n/a
- **Solo vs. co-op:** a summon is the same problem in both
- **Rules support needed:** `enemy_design.md` §4 summon, explicitly deferred
- **Cost:** large if built now
- **Risk / failure mode:** a half-specified add that ships as an index shift with no telegraph
- **Drop test:** this idea is the drop rule. Any proposal that adds an enemy mid-resolve goes to the archive unless it also names the telegraph turn, the index rule, and whether the new body is inside that Climax. Missing any of the three, it is out
- **Tested?** no

**Top three for the bus:** grok-1 (publish the following step), grok-2 (phase swap that keeps the shown step), grok-3 (Brace, one pip, boss-only).

**Demo roster this implies:** Pace Bell, Single Edge, Second Cut, Rope Guard, Rival Adept, Ash Warden. Mirror Duellist and Twin Posts are the other two bosses, for later stage experiments. E1 and E2 can stay beside them as the simpler openers; they need no new rules.

**Not judged:** HP and damage budgets, co-op percentages, art, names beyond these working titles, whether Ash Warden's turn ceiling belongs in the first build. Summon, Vulnerable, and a general intent script are outside this set. `enemy.damage_percent` today scales the enemy's own outgoing hit; it is not an incoming-damage status.

<!-- END grok -->

<!-- BEGIN gemini -->
### Gemini: Themes, lore, naming, mob families and boss identity; art direction

**Evidence read:** `docs/design/enemy_design.md`; `docs/design/character_1_brief.md` (§1–§9: Charlotte as a 28-year-old Lieutenant Commander with royal indigo/navy/antique-gold palette, Arc Whip, plasma pistol, sapphire charge cells, and Strain/Command/Overdrive states); `game/docs/rules-v0.md` (§7–§9: Allure 0–10, Climax skip at 10, Composure/Abandon stances, Weak); placeholder prompts `game/tools/art/comfyui/prompts/enemy.*.json`; and the Cursor and Grok sections above. No rules code, data files, workflows, or images were generated or modified.

**Thematic diagnosis:** Right now the four existing enemies (`Sparring Partner`, `Street Duelist`, `Twin Blades`, `Rival Adept`) read like disconnected genre tropes (a wooden post, a modern street brawler, a generic dual-wielder, a robed mage), while Charlotte's locked visual canon (`teasing-locked.jpg` in a palace corridor, aristocratic military-couture) has a very specific high-class nocturnal atmosphere. If enemies share one stage family theme, mixing non-human constructs with adult human rivals stops feeling like a budget workaround and starts feeling intentional.

---

### gemini-1. Stage-1 theme & three-stage world arc: The Iron Conservatory   [rank 1 of 10]   status: proposed
- **Kind:** visual | mechanic
- **Concept:** Anchor the demo stage in **The Iron Conservatory**—an aristocratic nocturnal dueling academy and velvet salon where officers, courtesan-fencers, and clockwork sparring automata test poise under pressure. This immediately explains why non-human training constructs (dummies, chime-bells, porcelain mannequins) stand alongside adult human duelists in the same room. For the three-boss experimental arc: **Stage 1 (The Iron Conservatory)** tests form, Charge, and block discipline; **Stage 2 (The Quicksilver Gallery)** tests vanity, mirror-stance reading, and composure; **Stage 3 (The Sovereign Sanctum)** tests dual-target coordination and linked authority.
- **Abilities / intents:** n/a (setting & faction coherence across all encounters)
- **Hook it tests:** narrative and visual cohesion between Charlotte's military-salon look (`character_1_brief.md`), the Allure/Composure hook, and a mixed human/construct roster
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** wrought iron, ash-rose velvet drapery, oxidized bronze clockwork, and candlelit marble (aligns with `cursor-3` ash-rose/iron/ember family while strictly excluding Charlotte's royal indigo, navy, and gold)
- **Human / non-human:** justifies a 50/50 split—brass/porcelain salon automata for clean geometric silhouettes and 27–35yo adult salon duelists for human rivalry
- **Solo vs. co-op:** in solo, fights read as Charlotte's formal officer examination; in co-op, as a paired exhibition match in the same arena ring
- **Rules support needed:** none
- **Cost:** small (naming, prompt vocabulary, and encounter grouping)
- **Risk / failure mode:** prompts drift back into generic medieval dungeon stones/chains (the v11 background problem) or modern streetwear
- **Drop test:** if two enemy drafts from Stage 1 placed side-by-side do not look like they belong to the same building, or if playtesters describe the roster as "random fantasy mobs," drop the split and force every Stage-1 mob to wear the Conservatory iron-rose seal
- **Tested?** no (from `character_1_brief.md` and `enemy_design.md` review)

### gemini-2. How Allure shows up in enemies: "Poise Pressure", never forced strip   [rank 2 of 10]   status: proposed
- **Kind:** mechanic | visual
- **Concept:** Define the Allure hook in enemy design as **psychological poise and dueling dominance**, not explicit undressing. Normal constructs are indifferent to Allure (teaching pure Attack/Block/Charge math at T0), while human elites and bosses treat Allure, Composure/Abandon, and Strain as **dueling tempo**: they taunt, bait stance flips, or brace against Climax (`grok-3`). Visually, T1 humanoid enemies express phase changes through posture and composure (unclasping a heavy velvet mantle, a sharper half-lidded smirk, or a heated ember flush on the weapon/halo)—staying opaquely dressed in high-class T0/T1 couture so the Allure mechanic never makes T1 content mandatory to win (`enemy_design.md` §4).
- **Abilities / intents:** ties into `weak`, stance-reactive intents (`grok-9`), and `brace` (`grok-3`)
- **Hook it tests:** Allure thresholds, Climax skip, and Charlotte's `neutral` vs `teasing` / `flustered` tone
- **Boss-only mechanic (if boss):** humanoid bosses get two portrait expressions (`Collected` in Phase 1 -> `Provoked / Unbound` in Phase 2) matching their phase transition (`grok-2`)
- **Visual hook / silhouette:** Phase 1 silhouette is formal, symmetrical, and guarded; Phase 2 opens one outer silhouette mass (cape splits, halo ignites, mirror cracks) while keeping opaque T0/T1 garment coverage intact
- **Human / non-human:** non-humans stay T0 mechanical/sculptural; humans are 27–35yo tall adult duelists (1:7.5–1:8 head-to-body ratio, defined cheekbones, zero minor-coded or school traits)
- **Solo vs. co-op:** same visual states; in co-op, taunt/meter-reading intents name the targeted player on the badge (`grok-11`)
- **Rules support needed:** phase state flag in encounter snapshot (`grok-2`, `cursor-2`)
- **Cost:** small in rules; medium in art (one phase-expression/mantle variant per boss)
- **Risk / failure mode:** humanoid enemies look like palette-swapped Charlottes, or T1 suggestive framing overshadows combat readability
- **Drop test:** if an enemy's intent or phase state cannot be understood with its portrait hidden (badges + sprite silhouette only), or if any draft drifts toward Charlotte's lingerie-military cut, drop the T1 styling on that enemy and lock it to T0 formal duelist attire
- **Tested?** no

### gemini-3. Boss 1 (Demo Stage Boss) — Grand Arbiter Vespera, "The Iron Censor"   [rank 3 of 10]   status: proposed
- **Kind:** boss
- **Concept:** Unify `enemy_design.md`'s Stage-1 boss slot and `grok-8` (`Ash Warden`) into a commanding Stage-1 exam boss: **Grand Arbiter Vespera** (or, if we want a pure non-human Stage-1 boss, her towering reliquary automaton **The Rose-Iron Censor**). She is a 32-year-old Conservatory chief examiner in wrought-iron half-plate and a heavy ash-rose velvet mantle, wielding a long pendulum censer-halberd that swings like a metronome to telegraph `Charge -> Heavy Attack`. At 50% HP (`grok-2`), she casts off the iron mantle, her segmented rose-iron halo ignites with ember fire, and she enters Phase 2 with one **Brace** pip (`grok-3`) that refuses a single Climax skip.
- **Abilities / intents:** Phase 1: `Charge`, `Attack`, `Block`, `Heavy Attack` (with `grok-1` follow line). Phase 2 (<=50% HP): `Attack x2` (with **Brace** pip), `Weak`, `Heavy Attack`
- **Hook it tests:** Charge literacy, Block vs. big hit, Weak, and the rule that Climax cannot skip a Braced boss turn for free
- **Boss-only mechanic (if boss):** **Arbiter's Brace** (`grok-3` one-pip boss meter on Phase 2 entry): Climax still fires and resets Allure to 5, and other enemies skip, but Vespera's braced double-strike still resolves once
- **Visual hook / silhouette:** wide pendulum censer-halberd + segmented iron halo ring behind the shoulders; dominant **ash rose, blackened wrought iron, and ember amber**. Phase 2 drops the heavy shoulder mantle and lights the censer and halo with ember flames
- **Human / non-human:** works as a 32yo tall adult woman in formal T0/T1 iron-and-velvet arbiter armour, OR as a faceless porcelain-and-iron reliquary construct if we want zero human overlap with the Elite (`gemini-6`)
- **Solo vs. co-op:** solo runs the authored cycle; co-op scales HP (+60–80%) and tags the heavy censer sweep as `all` (`grok-11`), while keeping Brace at 1 pip
- **Rules support needed:** `grok-1` (follow step), `grok-2` (phase arm at 50% HP), `grok-3` (Brace pip)
- **Cost:** medium in rules, large in art (sprite + portrait + Phase 2 state)
- **Risk / failure mode:** if Rival Adept stays the Stage-1 Elite (`gemini-6`), Vespera must not look like the same robed figure; the pendulum halberd and heavy iron mantle/construct frame must dominate her silhouette
- **Drop test:** if players confuse Vespera's silhouette with the Elite at 360×576, switch Boss 1 to the non-human **Rose-Iron Censor** construct body (`grok-8`) and keep the human portrait only for the Elite. If Phase 2's Brace pip goes unnoticed in >30% of test runs, drop the second phase cycle change and make the Brace pip pulse on a single heavy hit
- **Tested?** no

### gemini-4. Boss 2 (Stage-2 Experiment) — Lady Séraphine, "The Quicksilver Mirror"   [rank 4 of 10]   status: proposed
- **Kind:** boss
- **Concept:** Give `The Mirror Duellist` (`enemy_design.md` §5, `cursor-9`, `grok-9`) a distinct adult character identity that contrasts with Charlotte's fiery electric whip: **Lady Séraphine**, a 30-year-old silver-haired glass-rapier virtuoso who fights in front of a levitating, razor-rimmed mercury mirror disc. She never initiates her own tempo in Phases 1–2; instead, her **Glass Reflection** state reads the player's current stance (`Composure` -> she shows `Block + Weak`; `Abandon` -> she shows a high-damage piercing `Attack`) and updates her intent badge the instant the player flips stance. At 33% HP (Phase 3), the mercury mirror shatters into an orbiting crown of glass blades and gains **Brace**.
- **Abilities / intents:** deterministic stance-table intents (`Composure` -> defensive/debuff step; `Abandon` -> heavy multi-hit `Attack`); Phase 3 adds `Brace` (`grok-3`)
- **Hook it tests:** deliberate stance switching (`Composure` vs. `Abandon`), Allure timing, and reading live intent updates before pressing End Turn
- **Boss-only mechanic (if boss):** **Quicksilver Reflection** (`grok-9` two-row stance lookup table + Phase 3 shattered-mirror Brace)
- **Visual hook / silhouette:** floating circular mercury-glass disc behind a poised fencing lunge (rapier extended forward); palette of **liquid silver, smoked amethyst, and alabaster** (zero blue/gold). Phase 3 shatters the disc into a jagged sunburst silhouette
- **Human / non-human:** 30yo adult human woman, tall 1:8 fencing proportions, high-necked silver-and-amethyst fencing dress (T1 glamorous, fully opaque bust and hips, no minor traits)
- **Solo vs. co-op:** in solo, mirrors Charlotte's stance; in co-op, mirrors the stance of the player with the highest Allure (or highest Command) and prints that player's name on the mirror badge
- **Rules support needed:** `grok-2` (phases), `grok-3` (Brace), `grok-9` (stance-table recompute on stance flip)
- **Cost:** medium in rules, large in art
- **Risk / failure mode:** if a player deck has no stance-flip cards in hand, Séraphine locks into one intent; or players don't realize flipping stance mid-turn changes her badge
- **Drop test:** in grey-box testing, if players do not intentionally flip stance to change her intent at least once per fight, or if the stance table requires more than two lines of badge text to explain, drop Reflection and relegate Séraphine to a placeholder with a fixed alternating stance cycle
- **Tested?** no

### gemini-5. Boss 3 (Stage-3 Experiment) — The Twin Sovereigns: Vaelen & Nyxara   [rank 5 of 10]   status: proposed
- **Kind:** boss
- **Concept:** Realize `The Twin Sovereigns` / `Twin Posts` (`enemy_design.md` §5, `cursor-10`, `grok-10`) as an asymmetric human-plus-construct royal pair so their silhouettes never collide: **Vaelen, The Ivory Reliquary** (a broad, towering non-human construct of carved bone-porcelain and oxidized bronze that shields and anchors) and **Nyxara, The Obsidian Thorn** (a slender 31-year-old adult sovereign in dark emerald and obsidian velvet who strikes with twin whip-swords). While both live, a glowing **Sovereign Tether** links them (`grok-10`: 50% post-block damage hops once to the partner). Killing either shatters the tether and triggers **Widowed Sovereignty** (Phase 2 enrage on the survivor).
- **Abilities / intents:** Vaelen cycles `Block`, `Attack`, `Weak`; Nyxara cycles `Attack x2`, `Charge`, `Heavy Attack`; shared `Link` passive (`grok-10`)
- **Hook it tests:** multi-target prioritization, cleave/splash efficiency, block-strip timing, and co-op role splitting
- **Boss-only mechanic (if boss):** **Sovereign Tether** (`grok-10` deterministic 50% post-block damage hop) + survivor phase transition (`grok-2`)
- **Visual hook / silhouette:** extreme shape contrast—one wide, blocky **ivory-and-bronze** pillar construct on the left, one tall, sweeping **obsidian-and-emerald** S-curve duelist on the right, joined by an emerald-amber tether line
- **Human / non-human:** paired non-human construct (Vaelen) + 31yo adult human woman (Nyxara, T1 regal opaque gown, mature facial geometry)
- **Solo vs. co-op:** solo fights both with standard `SingleEnemy` target selection; co-op assigns Vaelen's pressure to one player and Nyxara's strikes to the other (`grok-11`)
- **Rules support needed:** `grok-2` (survivor phase), `grok-10` (linked damage hop across two `EnemyState` entries)
- **Cost:** large (two distinct sprites + link rule + survivor phase)
- **Risk / failure mode:** two sprites plus a third mob slot would overflow the 1280×720 arena; or players cannot tell whether damage hop happens before or after block
- **Drop test:** if two standing sprites plus their intent badges overlap at 1280×720, or if solo win rate swings by >35% depending on which twin is focused first, drop the two-body split for the demo and use a single merged construct (`cursor-10`) as placeholder
- **Tested?** no

### gemini-6. Elite — The Rose-Halo Prelate (Stage-1 Elite Identity)   [rank 6 of 10]   status: proposed
- **Kind:** elite
- **Concept:** Keep `Rival Adept` as the Stage-1 Elite (`grok-7`, `cursor-7`) and sharpen her identity so she is clearly a mid-stage gatekeeper rather than the final boss: **The Rose-Halo Prelate**, a 29-year-old senior Conservatory instructor in deep oxblood-crimson and blackened steel, framed by a floating iron ring set with a glowing rose quartz gem. She is the first human enemy to use `Charge -> Heavy Attack` alongside a compound `Block 10 + Attack 6` step, testing whether the player can either burst through block or time a Climax skip on her charged turn.
- **Abilities / intents:** authored Elite cycle (`Attack 9`, `Block 10 + Attack 6`, `Charge`, `Attack 16`) with `grok-1` follow-step display
- **Hook it tests:** Charge telegraph reading (`grok-1`), compound `Block + Attack` step skipping, and Weak timing before a 16-damage swing
- **Boss-only mechanic (if boss):** n/a (stays Elite; no phases and no Brace pip)
- **Visual hook / silhouette:** floating circular iron halo behind the head + rose chest gem (`enemy.elite_rival_adept.sprite.json`); palette of **oxblood crimson, tarnished iron, and rose quartz**
- **Human / non-human:** 29yo adult human woman, T0/T1 ornate duelist vestments, mature proportions
- **Solo vs. co-op:** +HP in co-op; the 16-damage post-Charge attack gains the `all` target tag (`grok-11`)
- **Rules support needed:** `grok-1` follow-step text only; otherwise works on today's code
- **Cost:** small (already in encounter JSON and prompt catalog; only needs palette/prompt refinement)
- **Risk / failure mode:** if Boss 1 (`gemini-3`) also wears a halo, their silhouettes could look too similar
- **Drop test:** if Boss 1 keeps the iron halo, drop the halo from the Elite and give the Prelate a **crossed twin-banner** back crest instead; if players beat the Elite in under 4 turns without ever seeing `Attack 16`, raise Elite HP before touching her cycle
- **Tested?** yes, data and placeholder prompt inspected (`game/data/encounters/p_a/elite_rival_adept.json`, `enemy.elite_rival_adept.sprite.json`)

### gemini-7. Mob 1 — Chime-Heart Mannequin (E1 + Grok-4 Pace Bell Fusion)   [rank 7 of 10]   status: proposed
- **Kind:** mob
- **Concept:** Upgrade E1 (`Sparring Partner`) and merge it with `grok-4` (`Pace Bell`) into the Conservatory's signature opener construct: the **Chime-Heart Mannequin**. Instead of a "friendly carved face" wooden post (`enemy.e1_sparring_partner.sprite.json`, which risks looking toy-like or juvenile), it is a faceless, articulated **wrought-iron andacked-porcelain fencing dummy** with a hollow bronze bell suspended inside its ribcage. Variant A (`Sparring Mannequin`) runs E1's `Attack / Attack / Block` opener; Variant B (`Chime-Heart Bell`) runs `Charge / Heavy Attack / Block` with the chest bell glowing ember-orange during `Charge`.
- **Abilities / intents:** Variant A: `Attack 6, Attack 8, Block 5`; Variant B: `Charge, Heavy Attack, Block` (`grok-4`)
- **Hook it tests:** basic block timing (A) and the fundamental rule that `Charge` does 0 damage now and `Next: Heavy Attack` resolves next turn (B)
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** rigid T-bar peg shoulders, narrow pedestal base, and a glowing bronze bell in the hollow chest; **cracked ivory porcelain, dark iron, and ember bronze**
- **Human / non-human:** non-human construct (faceless fencing visor; zero age/human ambiguity)
- **Solo vs. co-op:** identical cycle; can pair one Mannequin + one human Duelist in multi-enemy encounters with zero silhouette overlap
- **Rules support needed:** `grok-1` follow line for Variant B
- **Cost:** small (one prompt update to remove the carved face + one encounter JSON for the Bell variant)
- **Risk / failure mode:** Variant A and Variant B look too similar if they share the exact same sprite
- **Drop test:** if we do not paint a second bell-post sprite, keep only the **Chime-Heart Mannequin** sprite and distinguish the `Charge` variant by an ember chest-glow overlay; if players still misread `Charge` after `grok-1` is shown, drop Variant B
- **Tested?** prompt inspected (`enemy.e1_sparring_partner.sprite.json`)

### gemini-8. Mob 2 — Verdigris Sabreur (E2 Street Duelist Re-theme)   [rank 8 of 10]   status: proposed
- **Kind:** mob
- **Concept:** Re-theme E2 (`Street Duelist`) from generic modern "streetwear" (`enemy_design.md` §8) into a sharp Stage-1 Conservatory rival: the **Verdigris Sabreur** (or **Salon Foil**), a 27-year-old adult duelist in a **verdigris-green tailored waistcoat, high-waisted charcoal breeches, and a heavy brass parrying gauntlet**, wielding a hooked disarming sabre. Her signature move (`Weak`) represents a calculated wrist-bind and mocking salute that cuts the player's outgoing damage.
- **Abilities / intents:** `Attack 7, Weak, Attack 10` (existing E2 cycle)
- **Hook it tests:** playing around `Weak` (spending block/meter-build turns while Weakened, saving sapphire burst for clear turns)
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** exaggerated asymmetric parrying gauntlet + sweeping sabre guard in **verdigris green, charcoal, and antique brass** (distinct S-curve fencer stance)
- **Human / non-human:** 27yo adult human duelist (T0/T1 tailored waistcoat, mature facial features, tied-back dark auburn hair)
- **Solo vs. co-op:** in co-op, `Weak` targets the player with the highest Command or next turn order (`grok-11`)
- **Rules support needed:** none (works on current E2 data)
- **Cost:** small (rename + prompt palette lock to verdigris/charcoal)
- **Risk / failure mode:** green/brass drifts toward Charlotte's navy/gold if lighting is too cool
- **Drop test:** place her 360×576 sprite next to Charlotte (`teasing-locked.jpg`); if hue distance is too close, shift her dominant cloth from verdigris to **deep burgundy-plum**
- **Tested?** yes, E2 data inspected (`game/data/encounters/p_a/e2_street_duelist.json`)

### gemini-9. Mob 3 — Clockwork Gemini / Scissor-Glaive Dancer (E3 Multi-Hit Identity)   [rank 9 of 10]   status: proposed
- **Kind:** mob
- **Concept:** Solve the E3 `Twin Blades` problem (`cursor-6`, `grok-5`): we want a multi-hit enemy in Stage 1 without spending two full human sprites before Boss 3. Make E3 a single **Clockwork Gemini Dancer**—an ornate porcelain-and-crimson automaton with **two interlocking scissor-glaive arms** (forming the giant X silhouette from `cursor-6`) and a rotating janus mask. This single sprite supports both `grok-5` variants: **Single Edge** (`Attack 5 x2` in one step—one Climax skips both blades) and **Second Cut** (two consecutive `Attack` steps—Climax skips only the first blade).
- **Abilities / intents:** `Attack 5 x2, Block 8, Attack 12` (current E3) or `grok-5` split-step variant
- **Hook it tests:** multi-hit vs. flat block, and Climax step granularity (`times: 2` in one step vs. two separate steps)
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** oversized X-shaped scissor-glaives rising above the shoulders (`cursor-6`); palette of **burnt carmine, gunmetal iron, and bone porcelain**
- **Human / non-human:** non-human clockwork dancer construct (keeps the human/non-human ratio balanced and avoids drawing two human bodies in one mob slot)
- **Solo vs. co-op:** single unit in both modes
- **Rules support needed:** none (uses existing `times: 2` and step cycles)
- **Cost:** small (one sprite, no multi-body code required for Stage 1)
- **Risk / failure mode:** players expect "Twin Blades" to have two separate HP bars because of the name
- **Drop test:** rename "Twin Blades" to **Scissor-Glaive Dancer** (or **Cross-Blade Automaton**) so no player expects two HP bars; if the `grok-5` Single Edge vs. Second Cut split confuses testers, drop Second Cut and keep only the `Attack x2` step
- **Tested?** yes, E3 data inspected (`game/data/encounters/p_a/e3_twin_blades.json`)

### gemini-10. Mob 4 — Cord-Bound Bailiff (Grok-6 Rope Guard Identity & Whip Foil)   [rank 10 of 10]   status: proposed
- **Kind:** mob
- **Concept:** Give `grok-6` (`Rope Guard`) a thematic identity that belongs to the Iron Conservatory and acts as a direct foil to Charlotte's Arc Whip: the **Cord-Bound Bailiff**, a 31-year-old heavy salon enforcer draped in thick braided **ash-rose velvet barrier ropes** and bracing behind a tall, iron-rimmed upholstered pavise shield. Her cycle (`Block -> Attack -> Weak`) teaches players that enemy block gained on the enemy turn persists through the player's next turn (Q21), forcing the player to either break the velvet-padded shield or build Allure/Command while she turtles.
- **Abilities / intents:** `Block`, `Attack`, `Weak` (`grok-6`)
- **Hook it tests:** Q21 enemy block retention across the player turn + non-damage turn utility (building Allure or switching stance when an enemy blocks)
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** tall vertical pavise shield + heavy braided ash-rose velvet cords looped across the shoulders (wide rectangular silhouette, distinct from the Sabreur's S-curve and the Dancer's X-blades)
- **Human / non-human:** 31yo adult human woman, tall broad-shouldered guard stance, T0/T1 heavy tailored uniform with opaque corset-cuirass
- **Solo vs. co-op:** same cycle; in co-op, `Weak` names its target player via `grok-11`
- **Rules support needed:** none (Q21 block persistence is already live in `rules_core`)
- **Cost:** small (one encounter JSON + one sprite)
- **Risk / failure mode:** fights drag past 5 turns if her `Block` number is tuned too high for early Stage-1 decks
- **Drop test:** in `rp_sim` and grey-box runs, if fights with the Bailiff average >6 turns or if players already learn Q21 block retention from E1 (`Chime-Heart Mannequin`), drop the Bailiff and keep the Stage-1 mob pool at 3 mobs
- **Tested?** no

**Top three for the bus:**
1. **gemini-1** — Stage-1 theme (**The Iron Conservatory**) and 3-stage arc (*Conservatory -> Quicksilver Gallery -> Sovereign Sanctum*) uniting adult duelists and clockwork sparring constructs.
2. **gemini-2** — Allure in enemy design as **Poise Pressure** (Collected -> Provoked phase composure shifts and stance/Brace interactions, never forced strip or Charlotte palette clones).
3. **gemini-3** — Stage-1 Demo Boss identity: **Grand Arbiter Vespera / The Rose-Iron Censor** (pendulum censer-halberd, iron-rose halo, Phase 2 mantle drop + `Brace` pip).

**What I did not test or judge:**
- Exact HP/damage numbers and co-op scaling multipliers (deferred to Kimi's balance/sim pass).
- C++ `rules_core` implementation details beyond verifying alignment with `grok-1..3` and `grok-8..10`.
- JSON schema/validator wiring (deferred to Mistral) and formal QA gate thresholds (deferred to Codex).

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
