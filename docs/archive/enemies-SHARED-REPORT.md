# Enemy and boss design: shared brainstorm report

> **Purpose.** One place where the agent team proposes the features of mob enemies, elites and bosses, so the owner and claude can go through the proposals, brainstorm together and converge on a final **enemy bible** (`docs/design/enemy_bible.md`, written after this report closes).
> **Round:** RP-37 (see `.agent/cache/AGENT_BUS.md`). **Opened:** 2026-11-10 by claude.
> **Starting point:** [`docs/design/enemy_design.md`](../design/enemy_design.md) (draft: tiers, the current four enemies, a rules-support table, a boss template, co-op scaling). Read it first; propose changes to it rather than repeating it.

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
- **Concept:** Realize `The Twin Sovereigns` / `Twin Posts` (`enemy_design.md` §5, `cursor-10`, `grok-10`) as an asymmetric human-plus-construct royal pair so their silhouettes never collide: **Vaelen, The Ivory Reliquary** (a broad, towering non-human construct of carved bone-porcelain and oxidized bronze that shields and anchors) and **Nyxara, The Obsidian Thorn** (a slender adult sovereign in dark emerald and obsidian velvet who strikes with twin whip-swords). While both live, a glowing **Sovereign Tether** links them (`grok-10`: 50% post-block damage hops once to the partner). Killing either shatters the tether and triggers **Widowed Sovereignty** (Phase 2 enrage on the survivor). This brainstorm wrote Nyxara as 31. That look is dropped, and that age is not theirs. **Owner, 2026-11-13:** Vaelen and Nyxara are both 30.
- **Abilities / intents:** Vaelen cycles `Block`, `Attack`, `Weak`; Nyxara cycles `Attack x2`, `Charge`, `Heavy Attack`; shared `Link` passive (`grok-10`)
- **Hook it tests:** multi-target prioritization, cleave/splash efficiency, block-strip timing, and co-op role splitting
- **Boss-only mechanic (if boss):** **Sovereign Tether** (`grok-10` deterministic 50% post-block damage hop) + survivor phase transition (`grok-2`)
- **Visual hook / silhouette:** extreme shape contrast—one wide, blocky **ivory-and-bronze** pillar construct on the left, one tall, sweeping **obsidian-and-emerald** S-curve duelist on the right, joined by an emerald-amber tether line
- **Human / non-human:** paired non-human construct (Vaelen) + adult human woman (Nyxara, T1 regal opaque gown, mature facial geometry). The brainstorm's 31 is not her age. **Owner, 2026-11-13:** Vaelen and Nyxara are both 30.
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

**Evidence read:** `docs/design/enemy_design.md` (tiers, §6 co-op scaling); the four encounter JSONs in `game/data/encounters/p_a/` (player HP 40; E1 22 HP, E2 28, E3 34, Elite 45 with the authored cycles); card data (`strike` = 6 damage / 1 energy; sample decks draw 5, 3 energy); `rules-v0.md` §7–§9 via the other sections; the RP-30E experiment numbers (greedy policy, 10,000 paired games: p_a win rate 87.91%, mean HP lost 29.40 of 40). No `rp_sim` run was made this round (writing only); every number below is proposed from arithmetic on those anchors and must be re-derived by the sim before adoption.

**Measured anchors I use:**
- Current per-fight *exposure* (sum of unmitigated enemy damage over a fight at authored numbers, assuming design-length fights): E1 ≈ 0.5× player HP, E2 ≈ 0.6×, E3 ≈ 0.75×, Elite ≈ 1.15×. The whole current p_a run cost the greedy bot 29.4/40 HP ⇒ the bot mitigates roughly 55–60% of exposure with block/Weak/Climax.
- Player output: a starting hand runs ~12–15 damage/turn; rewards should lift boss-fight output to ~18–25/turn. HP budgets below assume that growth.

**Reference games, compressed:** *Slay the Spire* runs three acts, each ending in a boss whose pattern is a published cycle with a spike every N turns; difficulty scaling (Ascension) changes numbers, never the pattern; the final boss owns a soft enrage so decks cannot stall forever. *Ship of Fools* is the co-op lesson: its boss mechanics divide responsibilities between players and the helm rotates — hits change *who* is threatened, not only how hard. Shared lesson for our three bosses: Boss 1 is a readable duel (telegraph exam), Boss 2 a deck-consistency/stance exam, Boss 3 a target-management exam; each owns one special rule (owner decision 2), and a *turn ceiling* (not hidden enrage) guarantees every fight ends.

---

### kimi-1. Pressure-ratio budgets: the one rule behind every number   [rank 1 of 12]   status: proposed
- **Kind:** mechanic
- **Concept:** Express every fight budget as **pressure ratio** = expected unmitigated exposure ÷ player HP (40), with bands per tier: mob 0.5–0.9, elite 1.0–1.4, boss 2.2–3.0 (solo). Fight length stays inside the §3 targets (mob 3–5, elite 5–7, boss 8–12 turns). Any enemy row must state its ratio; any sim change that moves a fight outside its band or length target is a retune request, not a silent commit. This is the acceptance rule the other sections' numbers get judged by.
- **Abilities / intents:** n/a (budget framework over existing vocabulary)
- **Hook it tests:** all — it is the envelope
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** n/a
- **Human / non-human:** n/a
- **Solo vs. co-op:** solo ratios as above; co-op measured against TTK invariance (kimi-2), not raw ratio
- **Rules support needed:** none
- **Cost:** small (a line in the bible + a sim assertion)
- **Risk / failure mode:** ratio becomes folklore and numbers drift; fights get tuned by feel again
- **Drop test:** if two consecutive tuning rounds adjust numbers without quoting measured exposure, the framework is not being used — drop it from the bible rather than pretending it governs
- **Tested?** no (framework only; anchors measured from authored data)

### kimi-2. Co-op scaling formulas (numbers for §6)   [rank 2 of 12]   status: proposed
- **Kind:** mechanic
- **Concept:** Turn the draft's "+60–80% HP" into exact, sim-checkable rules: (a) enemy HP ×1.7 for two players, tuned so boss TTK stays within ±15% of solo TTK (two players deal ≈1.75× damage, so ×1.7 starts right); (b) new `all` target hits each player for **65% of the solo amount, rounded down** (A16 → 10 to each, total 20 ≈ 1.25× solo — damage rises less than HP, per §6); (c) phase ceilings stay a **fraction of max HP**, so phases arrive in the same turn window solo or co-op (±1 turn); (d) invariants: Brace stays one pip (co-op gains no second Climax skip), Allure stays the shared meter, and no single-target intent may exceed 50% of one player's HP unless it sat on a badge for a full turn.
- **Abilities / intents:** the `target` tag values `all`/`lowest_hp`/`highest_allure` from grok-11
- **Hook it tests:** Climax skip fairness, co-op telegraph, solo parity
- **Boss-only mechanic (if boss):** bosses are where `all` and Brace first combine; the pip never scales
- **Visual hook / silhouette:** a name/target word on the badge (grok-11); no art change
- **Human / non-human:** all enemies
- **Solo vs. co-op:** this *is* the co-op column; solo behaviour unchanged
- **Rules support needed:** §6 acceptance plus the 50%-of-HP fairness cap as a validator rule
- **Cost:** small (formulas + sim runs)
- **Risk / failure mode:** ×1.7 under-tuned for synergistic duo decks (TTK collapses) or over-tuned for uncoordinated ones
- **Drop test:** if co-op boss TTK lands outside ±15% of solo in the first 2,000-game paired run, adjust the multiplier once; if it still misses after two adjustments, co-op numbers go per-boss manual and the formula is dropped from the bible
- **Tested?** no (formulas proposed; 1.75× party-damage factor assumed, to be measured)

### kimi-3. Bot metric pack: what every enemy/boss trial must report   [rank 3 of 12]   status: proposed
- **Kind:** tooling
- **Concept:** Extend the RP-30E harness (it already runs 10k paired games in seconds) so each enemy or boss trial prints: (1) win rate + mean HP lost (existing); (2) fight length p50/p90 vs the tier's target band; (3) **skip value** — % of enemy steps consumed by Climax and % of those that ate a "big" step (≥12 damage or compound), so we can see a boss dying to the skip (target: <50% on a boss with Brace); (4) **danger density** — max unmitigated damage one enemy phase can deal from the shown intents (hard cap 24 = 60% of 40, except Charge/Brace-tagged spikes); (5) **focus variance** (multi-body only) — win-rate spread across target orders; (6) Weak uptime and block efficiency (damage prevented ÷ block granted); (7) telegraph fidelity asserted at 100% by construction (resolved damage was badged ≥1 turn ahead — assert, don't sample).
- **Abilities / intents:** n/a
- **Hook it tests:** all, measured rather than argued
- **Boss-only mechanic (if boss):** metrics 3 and 5 are the boss keep/drop evidence
- **Visual hook / silhouette:** n/a
- **Human / non-human:** n/a
- **Solo vs. co-op:** run the pack twice per enemy; report both rows
- **Rules support needed:** none (reads the existing replay log)
- **Cost:** small (aggregation over the existing log format)
- **Risk / failure mode:** metric theatre — numbers reported, never enforced as gates
- **Drop test:** if a trial lands in the bible without its metric row, the pack failed and the bible must say so
- **Tested?** no (proposed; RP-30E proves the harness can carry it)

### kimi-4. Parameter search: coordinate descent, not vibe   [rank 4 of 12]   status: proposed
- **Kind:** tooling
- **Concept:** Each new enemy enters sim as a search, not a guess: fix a **reference deck** (the current p_a catalog, greedy policy), then hill-climb (hp, per-intent amounts, cycle order) one coordinate at a time against kimi-1's bands and the win-rate band (proposed: mob 75–90%, elite 55–75%, boss 40–60% vs the reference deck), paired seeds as in RP-30E. Report the feasible **region**, not one point, so art/rules can trade inside it. Sweep driver belongs to mistral; this is the objective function it optimises.
- **Abilities / intents:** n/a
- **Hook it tests:** keeps numbers honest as cards change (re-run on every card balance patch)
- **Boss-only mechanic (if boss):** boss searches also fix the phase ceiling and the turn-ceiling row as coordinates
- **Visual hook / silhouette:** n/a
- **Human / non-human:** n/a
- **Solo vs. co-op:** solo search first; co-op re-check at kimi-2's multiplier
- **Rules support needed:** none
- **Cost:** small (sims are seconds; ~40–80 runs per enemy)
- **Risk / failure mode:** over-fitting the greedy bot (it never misreads a telegraph); keep the grey-box pass as a second gate
- **Drop test:** if two enemies in a row ship at the search's centre without a human look, the search is decoration — drop it to a verification-only role
- **Tested?** no

### kimi-5. Mob — Chime-Heart Bell (Charge lesson) numbers   [rank 5 of 12]   status: proposed
- **Kind:** mob
- **Concept:** The gemini-7/grok-4 Charge construct with a budget: HP 26 (2–3 damage turns), cycle **Charge, Attack 11, Block 6**; exposure 17 per 3-turn loop ≈ 0.55 ratio. The A11 is the first hit that punishes ignoring the follow line (gemini-7's "Next: Heavy Attack" display) yet never one-shots from 40.
- **Abilities / intents:** `charge`, `attack` 11, `block` 6 (current vocabulary)
- **Hook it tests:** Charge literacy, Climax timing (skip the Charge and the A11 still comes — grok-4's honest lesson)
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** ember chest-bell glow on the Charge turn (gemini-7, cursor-2)
- **Human / non-human:** non-human construct
- **Solo vs. co-op:** unchanged cycle; co-op HP ×1.7; `all` tag never on a mob
- **Rules support needed:** grok-1 follow line
- **Cost:** small
- **Risk / failure mode:** A11 reads as unfair in fight two of the stage, before the player owns block tools
- **Drop test:** sim: reference-deck win rate <75% ⇒ drop A11 to 9; grey-box: players eat A11 unblocked twice ⇒ the lesson, not the number, is failing — gemini-7's drop rule applies
- **Tested?** no (numbers derived, not simulated)

### kimi-6. Mob — Cord-Bound Bailiff (block-retention lesson) numbers   [rank 6 of 12]   status: proposed
- **Kind:** mob
- **Concept:** grok-6/gemini-10 as a tempo tax, not a wall: HP 32, cycle **Block 10, Attack 8, Weak**; exposure ≈ 0.6 ratio, of which a third is the Block turn. The fight teaches Q21 (enemy block survives the player's next turn) and rewards non-damage turns (Allure build, stance) instead of making the player stare at a padded shield.
- **Abilities / intents:** `block` 10, `attack` 8, `weak`
- **Hook it tests:** Q21 block retention, Weak timing, non-damage tempo
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** tall pavise + ash-rose cords (gemini-10)
- **Human / non-human:** adult human (31yo per gemini-10)
- **Solo vs. co-op:** unchanged cycle; co-op Weak names its target once grok-11 lands
- **Rules support needed:** none (Q21 live)
- **Cost:** small
- **Risk / failure mode:** with Weak on top of Block the fight drags past the 5-turn mob cap
- **Drop test:** sim fight length p90 >6 turns ⇒ Block 10 → 8, then Weak moves to step 1; if still >6, gemini-10's drop applies (mob pool stays at 3)
- **Tested?** no

### kimi-7. Mob — Scissor-Glaive Dancer (step granularity lesson) numbers   [rank 7 of 12]   status: proposed
- **Kind:** mob
- **Concept:** E3 stays one body (cursor-6/gemini-9) and carries grok-5's two-variant lesson with a shared shell: HP 30. **Variant A (Single Edge):** `Attack 5×2, Block 8, Attack 12` — one Climax eats both 5s because they share a step. **Variant B (Second Cut):** `Attack 5, Attack 5, Block 8, Attack 12` — the same damage, two steps, so one Climax leaves the follow line showing "Attack 5". Same exposure ≈ 0.7 ratio; the only difference is step structure, which is the thing being taught.
- **Abilities / intents:** `attack` 5 with `times` 2 vs two steps; `block` 8; `attack` 12
- **Hook it tests:** Climax granularity, multi-hit vs block
- **Boss-only mechanic (if boss):** n/a (true multi-body is Boss 3's lane)
- **Visual hook / silhouette:** the X-blade mass (cursor-6); the two variants differ only by a chest glow overlay if a second sprite is unaffordable (gemini-9)
- **Human / non-human:** non-human clockwork dancer (gemini-9)
- **Solo vs. co-op:** single unit both modes
- **Rules support needed:** none beyond grok-1
- **Cost:** small
- **Risk / failure mode:** two variants of one shell is invisible; players read them as the same mob with random damage
- **Drop test:** grok-5's rule: if a grey-box player cannot say which variant loses both 5s to one skip, merge to Variant A only and archive Second Cut for the boss where steps matter more
- **Tested?** no

### kimi-8. Elite — Rose-Halo Prelate (exam gate) numbers   [rank 8 of 12]   status: proposed
- **Kind:** elite
- **Concept:** gemini-6/grok-7 with the exam budgeted: HP 50 (+11% on today's 45), authored cycle kept — **Attack 9, Block 10 + Attack 6, Charge, Attack 16** — exposure ≈ 1.2 ratio over 5–7 turns. One detail worth enforcing: the Climax that lands on the compound step consumes *both* the block and the 6, so a well-timed skip is visibly better than average — the elite should be where the player proves they read steps, not where they out-stat the fight.
- **Abilities / intents:** as authored today
- **Hook it tests:** Charge + compound-step skip (the mob lessons in one longer cycle)
- **Boss-only mechanic (if boss):** n/a (stays elite; phases and Brace belong to the boss)
- **Visual hook / silhouette:** rose-quartz halo (cursor-7); no numbers on art
- **Human / non-human:** adult human (29yo per gemini-6)
- **Solo vs. co-op:** HP 85; the post-Charge A16 becomes `all` at 10 each (kimi-2); no other change
- **Rules support needed:** none beyond grok-1
- **Cost:** small
- **Risk / failure mode:** elite and Boss 1 silhouette/cycle overlap (grok-7's warning)
- **Drop test:** sim: elite beaten in <4 turns with the A16 unseen in >50% of runs ⇒ HP 50 → 58 before any cycle change; grey-box: if she is confused with the boss at 360×576, cursor-7's restyle applies
- **Tested?** no (authored numbers read from `elite_rival_adept.json`)

### kimi-9. Boss 1 — Ash Warden / Grand Arbiter Vespera (demo boss) numbers   [rank 9 of 12]   status: proposed
- **Kind:** boss
- **Concept:** grok-8/gemini-3 with the full budget. Solo HP **110**, phase ceiling 55 (fraction of max). Phase 1: **Charge, Attack 8, Block 8, Attack 16** (exposure 32/loop, spike on the telegraphed 16). Phase 2 (grok-2 arms on the crossing hit): **Attack 8×2 with the Brace pip, Weak 6, Attack 16**; plus grok-8's honest enrage — a **turn ceiling row**: from turn 14 the follow step is a plain Attack 12 loop, so stalls die without a hidden enrage. Total design exposure ≈ 95 over 10–12 turns ≈ 2.4 ratio. Sim acceptance: fights reach half HP in ≥50% of runs, the braced step resolves on an Allure-10 turn at least once per 20 runs, skip value <50%.
- **Abilities / intents:** current four + Brace (grok-3) + phase rows (grok-2)
- **Hook it tests:** every mob lesson at once, one limited Climax, block-vs-big-hit
- **Boss-only mechanic (if boss):** Brace pip + turn-ceiling phase row
- **Visual hook / silhouette:** owned by gemini-3/cursor (halo/censer or construct plates); numbers only require the phase-2 state to be visible
- **Human / non-human:** either per gemini-3's fork
- **Solo vs. co-op:** HP 187; `all` amounts per kimi-2 (A16→10 each, A8×2→5 each); Brace stays one pip; ceiling still 50%
- **Rules support needed:** grok-1/2/3 as specified there
- **Cost:** medium rules, large art (as grok-8 said)
- **Risk / failure mode:** turn ceiling fires before half HP and skips the phase the fight exists to show; Climax on phase 1 ends the fight before 55
- **Drop test:** sim seeds: fights ending before the ceiling >50% ⇒ HP +15 and re-run; turn ceiling first in most seeds ⇒ drop the ceiling row (grok-8's own rule); brace unseen >30% ⇒ badge fix before any stat move, then grok-3's drop
- **Tested?** no (arithmetic from anchors; the acceptance numbers are the sim's to confirm)

### kimi-10. Boss 2 — Lady Séraphine, the Quicksilver Mirror (stance exam) numbers   [rank 10 of 12]   status: proposed
- **Kind:** boss
- **Concept:** grok-9/gemini-4 budgeted. Solo HP **95**, three phases at 66% / 33% ceilings. Stance table (grok-9): **Composure → Block 10 + Weak 5**, **Abandon → Attack 9 ×2**; no neutral row — neutral stance reads as Composure, so a deck that never flips still sees a defended boss, not a blank one. Phase 3 (≤33%): same table, every step Braced (one pip per step, grok-3). Exposure ≈ 8–9/turn, 10–11 turns ≈ 2.2 ratio. Deck-dependency check in sim: reference deck must contain ≥1 stance flip in ≥95% of boss hands before this boss is allowed to keep the table.
- **Abilities / intents:** `block`, `weak`, `attack` selected by stance; Brace in P3
- **Hook it tests:** stance flips, Allure timing, skip limitation
- **Boss-only mechanic (if boss):** the stance table + P3 blanket Brace
- **Visual hook / silhouette:** mirror disc (cursor-9/gemini-4)
- **Human / non-human:** adult human (30yo per gemini-4)
- **Solo vs. co-op:** HP 162; co-op reads the highest-Allure player's stance and names them (grok-9/11)
- **Rules support needed:** grok-2/3/9
- **Cost:** medium rules, large art
- **Risk / failure mode:** a no-flip deck turns the boss into a stats check; mid-turn badge rewrites feel like cheating (grok-9)
- **Drop test:** sim: reference-deck win rate <40% **or** the stance-flip presence check above fails ⇒ table simplifies to a fixed alternating cycle and Reflection is archived (gemini-4's rule); grey-box: no intentional stance flip in a full fight ⇒ same
- **Tested?** no

### kimi-11. Boss 3 — The Twin Sovereigns (target-management exam) numbers   [rank 11 of 12]   status: proposed
- **Kind:** boss
- **Concept:** grok-10/gemini-5/cursor-10 budgeted as two bodies: **Vaelen** HP 60, `Block 8, Attack 8, Weak 6`; **Nyxara** HP 70, `Attack 7×2, Charge, Attack 14`; link = one post-block hop at ½ (grok-10). Combined 130 HP ≈ the other bosses' solo HP once the link's effective HP discount (≈10%) is counted; exposure ≈ 16/turn while both live, ≈ 9/turn after the first falls ≈ 2.5 ratio over 10–12 turns. Survivor arms the heavy cycle (grok-2). **Focus variance is the acceptance metric**: win-rate spread across focus orders must be ≤15 pp, else the link math is punishing the "wrong" target and the fight is a trap.
- **Abilities / intents:** per-body cycles + `link` passive (grok-10)
- **Hook it tests:** target splitting, burst timing, co-op role division
- **Boss-only mechanic (if boss):** the link hop + survivor phase
- **Visual hook / silhouette:** ivory construct vs obsidian duelist (gemini-5)
- **Human / non-human:** one of each (gemini-5)
- **Solo vs. co-op:** co-op ×1.7 each, body-to-player tags (grok-11); solo keeps single-target choice
- **Rules support needed:** grok-2/10/11
- **Cost:** large (largest)
- **Risk / failure mode:** focus-order swing >35% (gemini-5's drop), layout overflow (cursor-10), link timing unreadable
- **Drop test:** sim: focus-variance >15 pp after one link retune ⇒ drop the link, keep two bodies + survivor phase; layout: two standing sprites + badges overlap at 1280×720 ⇒ ship the merged single body (cursor-10) and archive true twin
- **Tested?** no

### kimi-12. The demo-stage curve, and the recovery gap it exposes   [rank 12 of 12]   status: proposed
- **Kind:** mechanic
- **Concept:** Order the demo stage and add the budgets: Mannequin A (E1, 22 HP, ratio 0.5) → Verdigris Sabreur (E2, 28 HP, 0.6) → Scissor-Glaive (30 HP, 0.7) → **branch: Prelate elite** (50 HP, 1.2) → **Vespera/Ash Warden** (110 HP, 2.4). Cumulative stage exposure ≈ 5.4× player HP; at the measured ~58% mitigation that projects to ≈ 90 HP-equivalent of damage taken against a 40 HP pool — **so the stage as budgeted is unplayable without recovery**: it needs ≈ 1.5× player HP of healing/rest/reward value between fights (draft §2 already plans rest and reward nodes; this quantifies them), or the boss ratio comes down toward 1.8. That trade is a claude/owner decision; the framework makes it visible now instead of at playtest.
- **Abilities / intents:** n/a
- **Hook it tests:** the whole stage as one economy
- **Boss-only mechanic (if boss):** n/a
- **Visual hook / silhouette:** n/a
- **Human / non-human:** n/a
- **Solo vs. co-op:** recovery scales with player count or fights do — pick one in Phase B (rewards ×2 players vs enemy ×1.7 keeps the gap)
- **Rules support needed:** none yet; reward/rest node values when those nodes are designed
- **Cost:** small (table + decision)
- **Risk / failure mode:** the recovery number is treated as a heal-sponge excuse and fights stay over-tuned
- **Drop test:** if the first stage playtest needs >2 rest nodes to survive, the per-fight bands — not the node values — are wrong; re-derive from sim
- **Tested?** no (projection from the measured mitigation anchor)

**Top three for the bus:** kimi-1 (pressure-ratio bands as the acceptance rule), kimi-2 (co-op formulas: ×1.7 HP, 65% `all`, pip invariants), kimi-12 (stage curve exposes a ~1.5× HP recovery gap that must be decided).

**Not judged / not tested:** any art question; rules_core feasibility beyond citing grok's section; the sim runs every number here is waiting for (mistral's driver + my metric pack); fairness/accessibility wording (codex); schema fields (mistral). All enemy identities above inherit the cursor/gemini/grok sections — my numbers attach to their bodies, and if their bodies drop, the numbers go with them.

<!-- END kimi -->

<!-- BEGIN codex -->
### Codex: Review and QA: fairness, readability, testability, adult-by-design and tier checks, contradictions between proposals, drop criteria

**Evidence read (2026-11-10):** RP-37 bus, report sections above, `enemy_design.md`, `rules-v0.md` §7–9, and the four `game/data/encounters/p_a/*.json` files. This is a proposed review framework and roster treatment, not a verdict on unbuilt encounters. No simulation, human playtest, image inspection or accessibility test was run. Numbers below are proposed screening thresholds for owner review, not measured results or final balance requirements.

### codex-1. The intent is a promise   [rank 1 of 10]   status: proposed
- **Kind:** mechanic
- **Concept:** Every shown step states target, damage per hit, hit count, status amount/duration, and whether Climax skips it. Separate “resolves this turn” from “following step”; label conditional previews. An HP phase crossing must not replace the current promise. Reactive changes need a preview before the triggering card is committed, or must wait until the next turn.
- **Abilities / intents:** Attack, Block, Weak, Charge; proposed phases, Brace and Reflection.
- **Hook it tests:** planning, skip timing, phase fairness.
- **Boss-only mechanic (if boss):** n/a; contract covers all enemies.
- **Visual hook / silhouette:** numbered action groups; target name and icon; text accompanies colour and glow.
- **Human / non-human:** all; neither art nor animation is the only source of rules information.
- **Solo vs. co-op:** show combined incoming damage per player, including all enemy bodies and repeated hits; count response opportunities in player decisions, not animation time.
- **Rules support needed:** explicit current/following intent snapshots and deterministic preview rules for proposed mechanics.
- **Cost:** medium (preview plumbing and interaction fixtures).
- **Risk / failure mode:** a technically accurate badge appears only after the player has irreversibly spent the answer.
- **Drop test:** zero unexplained preview/resolution mismatches in fixtures for threshold crossing, Weak, block, skip, death and co-op targeting. Any mismatch blocks promotion; after one repair/retest, simplify or drop the responsible mechanic if it still cannot honour the promise.
- **Tested?** no; contract derived from the written rules.

### codex-2. Keep/drop requires three separate kinds of evidence   [rank 2 of 10]   status: proposed
- **Kind:** tooling
- **Concept:** Review correctness first, comprehension second, balance third. A bot win rate cannot prove that a player understood a fight. Pre-register the draft version, deck, policy, seeds, player count, turn unit and pass criteria; allow one revision before recommending a failing feature for the archive. Claude and owner decide its status.
- **Abilities / intents:** all proposed encounter behaviour, including exact whole-step skip semantics.
- **Hook it tests:** reproducibility and whether decisions are understandable and consequential.
- **Boss-only mechanic (if boss):** n/a.
- **Visual hook / silhouette:** test standing, bust and tarot at the same actual gameplay footprint, with static/reduced-motion and greyscale views as well as normal presentation.
- **Human / non-human:** human-like constructs also require clearly adult design; evaluate final assets, not merely age labels in prompts. T0/T1 coverage and mechanical information must remain valid in every phase.
- **Solo vs. co-op:** separate results for one and two players; swap player seats, test legal decks without stance-flip access, and test target ties. Do not claim character-2 coverage until its kit exists.
- **Rules support needed:** replay fixtures and trial metadata; co-op tests wait for a specified party model.
- **Cost:** medium; paper comprehension trials precede polished art.
- **Risk / failure mode:** arbitrary win-rate targets select enemies tailored to one bot, or a tiny human sample is reported as population evidence.
- **Drop test:** correctness requires zero failures in the defined fixture suite. For an initial comprehension screen, five fresh readers each predict two critical turns after one explanation; require at least 9/10 correct target, hit-count and skip predictions. Treat failure as a revision signal, then recommend dropping the confusing feature if the repeat screen fails. Simulate 1,000 paired seeds per supported mode/deck/policy, publish uncertainty and use separate holdout seeds; Kimi's 40–60% win rate and ±15% duration bands remain tuning hypotheses, not automatic rejection gates. Archive discarded mechanics and their parameter sets together; placeholders retain identity only.
- **Tested?** no; sample sizes and gates proposed, no participants recruited.

### codex-3. Vespera: a breakable ceremonial guard   [rank 3 of 10]   status: proposed
- **Kind:** boss
- **Concept:** Keep Gemini's censer-and-halo identity and Grok's phase promise, but make Brace one guarded step at the start of phase two, visible before that player turn begins. Spend it when that step resolves or consumes a skip; do not refill it throughout the phase. The player may delay Climax or spend it knowing only this step resists.
- **Abilities / intents:** Charge, Attack, Block, Weak; one guarded step and two phases.
- **Hook it tests:** saving defence for a known spike and choosing when to build Allure.
- **Boss-only mechanic (if boss):** Ceremonial Guard, one Brace charge per fight, attached to a specified future step; never retroactively protects a skipped current step.
- **Visual hook / silhouette:** adult arbiter with oxblood mantle and broad iron halo; an intact guard segment breaks on expenditure, with a persistent text badge.
- **Human / non-human:** clearly adult human; T0 base, T1 optional without changing the information shown.
- **Solo vs. co-op:** same single charge; target and every hit displayed before either player commits a response. HP scaling remains a trial parameter.
- **Rules support needed:** phase state, one-shot guard state, explicit ordering for phase crossing plus Climax on the same card.
- **Cost:** medium.
- **Risk / failure mode:** phase transition silently cancels a skip already earned, or a guard icon looks like ordinary Block.
- **Drop test:** fixtures must preserve a previously earned current-step skip and allow normal skipping after the guarded step. Apply codex-2 comprehension screen to guard versus Block. If the distinction still fails after revision, drop Guard and retain a phase-only boss experiment.
- **Tested?** no; proposed alternative to repeated Brace, not approved rules.

### codex-4. Mob — Pace Bell, with an honest wind-up   [rank 4 of 10]   status: proposed
- **Kind:** mob
- **Concept:** A squat iron bell automaton teaches that Charge is an empty step, not a cancellable spell. Its queued heavy attack remains visible when the Charge step is skipped. Keep this lesson separate from Weak or reactive mechanics.
- **Abilities / intents:** Charge → Attack → Block; amounts await balance trials.
- **Hook it tests:** choosing which whole step to skip.
- **Boss-only mechanic (if boss):** n/a.
- **Visual hook / silhouette:** broad hanging bell, charcoal frame, amber striker; the next-hit badge remains when Charge animation is skipped.
- **Human / non-human:** non-human object, T0; no childlike face.
- **Solo vs. co-op:** one explicitly named target per strike; a shared lesson without needing simultaneous actions.
- **Rules support needed:** existing cycle plus following-step display; co-op targeting later.
- **Cost:** small solo prototype.
- **Risk / failure mode:** “Charge” implies that interrupting the preparation cancels the follow-up.
- **Drop test:** ask readers to predict the turn after skipping Charge. If codex-2's comprehension screen still fails after a clearer “Pause; next: Attack” label, drop this teaching pattern; do not silently change Charge semantics for this mob.
- **Tested?** no; extends grok-4/kimi-5 with a specific misunderstanding test.

### codex-5. Mob — Cord-Bound Bailiff, a visible block window   [rank 5 of 10]   status: proposed
- **Kind:** mob
- **Concept:** An adult court enforcer raises a rectangular shield before a striking turn. Teach when to spend damage into Block and when to build resources; the displayed shield must expire exactly when ordinary enemy Block expires.
- **Abilities / intents:** Block → Attack → Attack; no retained-block exception.
- **Hook it tests:** block lifetime and damage timing.
- **Boss-only mechanic (if boss):** n/a.
- **Visual hook / silhouette:** tall shield rectangle, rust cloth and pale rope bindings; numerical Block remains outside the illustration.
- **Human / non-human:** mature adult human, practical T0 clothing.
- **Solo vs. co-op:** one enemy Block pool; both players see the remainder after the first player's hit.
- **Rules support needed:** current Block rules; shared target state once co-op exists.
- **Cost:** small.
- **Risk / failure mode:** persistent shield art suggests permanent armour, or players confuse ordinary Block with retention.
- **Drop test:** comprehension screen must correctly identify the vulnerable turn and remaining Block after two attacks. Drop the retained-armour visual implication if it fails; do not add a new status to explain the art.
- **Tested?** no; current block lifetime checked in rules-v0 §7 item 21.

### codex-6. Mob — Scissor-Glaive Dancer, two hits in one step   [rank 6 of 10]   status: proposed
- **Kind:** mob
- **Concept:** Keep E3 as one clockwork body with two blades. Introduce the simultaneous two-hit version first; only add the separate-turn Second Cut variant if players can distinguish it without memorising a recolour.
- **Abilities / intents:** current E3 Attack 5×2 → Block 8 → Attack 12 as the control.
- **Hook it tests:** multi-hit arithmetic, Block depletion, one skip consuming both hits.
- **Boss-only mechanic (if boss):** n/a.
- **Visual hook / silhouette:** adult-proportioned porcelain automaton, vermilion crossed blades; “5 × 2” in one outlined action group.
- **Human / non-human:** non-human humanoid with mature proportions, T0; no doll-child styling.
- **Solo vs. co-op:** both hits name their target; splitting them across players would be a separate authored pattern, never an implicit scale change.
- **Rules support needed:** none for solo control; target mapping for co-op.
- **Cost:** small; medium if a second variant is retained.
- **Risk / failure mode:** two blades or two badges imply two independently skippable turns.
- **Drop test:** readers predict one Climax removing both hits and calculate Block between hits in codex-2's screen. Drop Second Cut if that variant confuses the distinction after revision; keep the existing one-body control.
- **Tested?** current JSON inspected; no playtest.

### codex-7. Elite — Rose-Halo Prelate, the combined-action exam   [rank 7 of 10]   status: proposed
- **Kind:** elite
- **Concept:** Keep Rival Adept's existing compound Block + Attack turn as the exam after the mob lessons. Give this elite no Brace or phase immunity: players should see the payoff from timing Climax to remove the complete compound step.
- **Abilities / intents:** existing Attack 9 → [Block 10 + Attack 6] → Charge → Attack 16.
- **Hook it tests:** compound-step skip, defence and tempo.
- **Boss-only mechanic (if boss):** n/a; reserve new state for bosses.
- **Visual hook / silhouette:** adult prelate with narrow ash-rose robes and a broken iron ring, visually distinct from Vespera's broad halo and censer.
- **Human / non-human:** clearly mature adult human, T0 or optional T1.
- **Solo vs. co-op:** compound actions remain one step; explicitly show which player receives Attack 6 and that Block belongs to the enemy.
- **Rules support needed:** current vocabulary; grouping and target presentation.
- **Cost:** small solo; co-op depends on party support.
- **Risk / failure mode:** treating a successful timed skip as proof the enemy is broken and adding immunity that erases the lesson.
- **Drop test:** require the comprehension screen to predict both skipped actions. Evaluate the fight across decks and seeds; if it is consistently trivial regardless of timing, revise its budget once before dropping its elite role. A single strong skip is a success case, not a failure.
- **Tested?** current elite JSON inspected; no balance claims.

### codex-8. Séraphine: reflection with a response window   [rank 8 of 10]   status: proposed
- **Kind:** boss
- **Concept:** Snapshot the selected player's stance when publishing the boss's next intent and hold that promise through the response turn. Show the alternative stance outcomes in an inspectable two-row rule. This trades Grok's immediate rewriting for predictable timing and avoids demanding that a stance card be in every hand.
- **Abilities / intents:** stance-selected Block/Weak or Attack; phases optional after the basic table works.
- **Hook it tests:** preparing next turn's stance and surviving imperfect draws.
- **Boss-only mechanic (if boss):** Reflection Memory, a visible sampled stance with its sample time; no blanket final-phase Climax immunity.
- **Visual hook / silhouette:** mature adult duellist, silver mirror disc and plum coat; the recorded stance is written on the disc badge.
- **Human / non-human:** adult human, T0 base; identity does not depend on revealing clothing.
- **Solo vs. co-op:** propose visibly alternating the observed player at each publication, with stable player-index tie/order rules. Do not use “highest Allure” until co-op meter ownership is decided.
- **Rules support needed:** stance snapshot, publication timing and party target selection; this is a new alternative, not current behaviour.
- **Cost:** medium.
- **Risk / failure mode:** memory feels disconnected from the current stance, or a no-flip deck faces an unwinnable wall.
- **Drop test:** include a legal deck with no stance flips in paired trials and demonstrate a viable damage/defence route without the hook. Apply the comprehension screen to which stance is being read. If the boss needs guaranteed flip draws or explanations still fail after revision, drop Reflection and retain its visual identity as a placeholder.
- **Tested?** no; character-2 compatibility remains untested and unspecified.

### codex-9. Twin Sovereigns: one link, no chain reaction   [rank 9 of 10]   status: proposed
- **Kind:** boss
- **Concept:** Use two non-human royal constructs: a wide ivory shield bearer and a tall obsidian spear bearer. Keep Grok's one-hop damage link, but preview the direct hit and the linked hit separately. Killing either body schedules the survivor phase without granting an extra immediate action.
- **Abilities / intents:** Attack, Block, one-hop linked damage, survivor phase.
- **Hook it tests:** focus choice, block and paired threats without requiring two humans.
- **Boss-only mechanic (if boss):** Shared Crown: a displayed link fraction, no recursion, deterministic death/phase ordering.
- **Visual hook / silhouette:** wide ivory versus tall obsidian masses, explicit link icon and labels independent of colour; reduced-motion mode keeps both readable.
- **Human / non-human:** non-human constructs, T0; any later humanoid art must be adult by design.
- **Solo vs. co-op:** solo sees the aggregate threat from both bodies; co-op shows each recipient. Two bodies must never gain an unpreviewed combined spike through target reassignment.
- **Rules support needed:** linked damage, source overkill definition, destination Block ordering, simultaneous deaths, stable IDs and phase publication.
- **Cost:** large; keep an unlinked two-body control for comparison.
- **Risk / failure mode:** focusing either target is mechanically identical, or lethal overkill creates unexpected link damage.
- **Drop test:** fixtures cover source death, destination death, both deaths, overkill, Block on both bodies, skip and survivor transition. If one revision cannot explain the hop on a short badge or produce a meaningful target tradeoff versus the unlinked control, drop the link. Do not force focus win rates to match: a readable tactical advantage can be intentional.
- **Tested?** no; no arithmetic or implementation verdict on the proposed link.

### codex-10. Resolve contradictions before spending on content   [rank 10 of 10]   status: proposed
- **Kind:** tooling
- **Concept:** Keep a short decision list in the synthesis so alternative mechanics do not silently become cumulative requirements. Choose one interpretation per prototype; version it before comparing outcomes.
- **Abilities / intents:** Brace cadence, Reflection timing, Charge previews, Weak, targets and link damage.
- **Hook it tests:** consistency across rules, UI and encounter data.
- **Boss-only mechanic (if boss):** n/a.
- **Visual hook / silhouette:** phase assets cannot remove intent badges, change tier accidentally or serve as the sole target indicator.
- **Human / non-human:** apply adult/T0–T1 checks to every phase and all three form factors; no asset was visually reviewed here.
- **Solo vs. co-op:** mutual duel Allure in rules-v0 §7 item 15 does not settle ownership among two players. A shared meter cannot rank players by “highest Allure” without another definition.
- **Rules support needed:** owner decisions first; no new runtime framework proposed.
- **Cost:** small writing cost; prevents incompatible implementations.
- **Risk / failure mode:** agents use identical words for different rules, and later tests appear to agree while exercising different encounters.
- **Drop test:** block promotion of any prototype with unresolved current-step versus following-step semantics, Brace refresh, meter ownership, Weak duration/unit or damage-target interpretation. Choose one branch or leave the mechanic a placeholder; do not ship both accidentally.
- **Tested?** textual comparison only; contradictions below are unresolved proposals, not shipped defects.

**Specific decisions for Claude and the owner:**

| Conflict or uncertainty | Proposed resolution / experiment |
| --- | --- |
| Grok's one-pip wording versus every-step Brace in Mirror phase 3 (grok-9/kimi-10) | Define refresh explicitly. Compare codex-3's one guarded step with a phase-only control; do not equate disabling Climax with testing it. Current rules guarantee every living enemy a skip, so any exception needs a rules decision. |
| grok-2 preserves a published step; grok-9 rewrites it during card play | Pick snapshot Reflection (codex-8), or require pre-commit card previews for the reactive version. Immediate post-card badge updates alone do not prove informed consent to the move. |
| Shared Allure versus “highest-Allure player” targeting | Decide party meter ownership first; visible alternating observation is a provisional alternative. No co-op implementation is authorised by this brainstorm. |
| kimi-9 puts Charge before Attack 8, while describing Attack 16 as the telegraphed spike | A following-step display would associate Charge with 8. Reorder the draft cycle or explicitly announce the later 16; do not make the body glow promise a different next hit. |
| kimi-9 “Weak 6”, kimi-10 “Weak 5” | Specify percent and duration. Current rules describe -25% with turns; these shorthand numbers are insufficient to author safely. |
| kimi-9 co-op “A8×2→5 each” | Preserve multiplicity explicitly: if scaling each hit by 65% and flooring, write “5×2 to each player”; include all four damage events in total threat. |
| kimi-10 calls neutral a stance | rules-v0 distinguishes the Neutral Allure band from Composure/Abandon stances. Select the actual state field; do not create a third stance implicitly. |
| kimi-3's 100% telegraph fidelity and damage caps | Specify the preview snapshot and response window, verify fixtures, and aggregate per target across enemies. A cap on one intent does not cap a two-body turn. Exposure ratios and bot mitigation do not establish human survivability or a measured recovery requirement. |
| kimi-11 focus-variance ≤15 pp | Record variance as a diagnostic. Decide whether a dominant focus order is a readable intended puzzle before rejecting it; equal outcomes can erase target choice. |
| Demo scope wording | Owner decisions and §1 take priority: one full stage ships, three bosses are experiments. The opening sentence of enemy_design.md still describes a full three-boss demo; repair in synthesis, not by expanding scope. |

**Top three for the bus:** codex-1 (intent promise and response window), codex-2 (separate correctness, comprehension and balance gates), codex-3 (Vespera's one guarded step preserves the value of Climax). All ten remain proposed. Nothing was implemented, simulated, rendered or approved; owner-led human tests are future work.

<!-- END codex -->

<!-- BEGIN mistral -->
### Mistral: Tooling and data: enemy and boss data schema, validators, sprite pipeline, cheap prototyping, and how abandoned drafts get removed

_Written late (owner prompted after Phase B closed; the bible v1.0 is out). Statuses below are `proposed` — they are tooling for the bible's open items, not new enemy designs. My research this round: read `game/data/encounters/**` (4 files), the loader `game/src/cpp/rules_core/encounter.cpp` (all 211 lines), `EnemyState`/`EncounterDef` in `rules_state.hpp`, `enemy_design.md` (tiers, §4 rules-support table, §5 boss template), `enemy_bible.md` v1.0 (§11 data-and-tooling, §12 dropped), `replay_check.py`, the CI workflow, `game/assets/enemies/`, and the prompts dir. I did not view images (not required by §0.5) and wrote no code — this round is writing only. What I did not test: every validator/script below is proposed, not built; no sim runs._

Why I cover fewer enemy concepts: the lens assigned to me is tooling and data, and cursor/grok/gemini already own the visual and rules concepts. Instead of duplicating their roster, my enemy-facing ideas use the merged roster (Mannequin, Chime-Heart Bell, Sabreur, Dancer, Bailiff, Prelate, Thalassa, Séraphine, Twin Sovereigns) as schema and validator test cases. Concrete facts that shape the tooling: (a) encounter JSON has **no `id`/`name` field** — the file name is the only id, and `EnemyState` carries no id either, so phases/links/i18n/drop-tests all need id plumbing; (b) the loader silently ignores unknown keys, so a typo'd field passes — the offline validator must reject unknown keys; (c) encounters are only validated by a native test loading `p_a` (`validator_test.cpp`), there is **no offline/CI encounter validator** — the workflow's validate step covers cards only; (d) `weak` intents are authored without `turns` in e2 (`{"intent":"weak"}`), while rules-v0 §8 says Weak is -25% for N turns — the schema must make `turns` required; (e) enemy art lives as `game/assets/enemies/<id>.png` + `_sprite.png` with `prompts/enemy.<id>.art.json` sidecars, and nothing cross-checks prompt ↔ asset ↔ manifest today.

Ideas ranked:

### mistral-1. Encounter schema v2 with ids, tier and art links   [rank 1 of 12]   status: proposed
- **Kind:** tooling (data schema)
- **Concept:** Version the encounter format (`"format": "rp-encounter@2"`) and extend it: `id` (unique, kebab-case, matches file name), `name_key` + `intent text keys` into `strings.csv`, `tier` (`mob|elite|boss`), `art: {sprite, portrait}` asset ids, `players` (default 1), plus the bible-§11 fields as they land (`phases[]`, `target`, `link_*`, `stance_table`, `turns` on weak). Loader rejects unknown keys under v2.
- **Abilities / intents:** n/a (schema). `weak` gains required `turns` (1 or 2 per rules-v0 §8); `charge` unchanged.
- **Hook it tests:** all — this is the carrier for every hook's data (phases for Climax limits, link for twins, stance_table for Séraphine).
- **Boss-only mechanic (if boss):** `phases[]` with `hp_ceiling|turn_ceiling`, `brace: true` on at most one step (bible decision), `target: "player"` only until the party model.
- **Visual hook / silhouette:** `art.sprite` / `art.portrait` point at `game/assets/enemies/<id>*.png` entries in the asset manifest.
- **Human / non-human:** schema field `body: human|construct|hybrid` drives the adult-by-design check (human rows must carry an age note in the bible, enforced by codex's checklist, not by the schema).
- **Solo vs. co-op:** `players: 1|2`; co-op-only fields (`target` ≠ player) rejected while `players` is 1.
- **Rules support needed:** loader change in `encounter.cpp` + `EnemyState.id`; bridge snapshot field. None of it changes `step` semantics.
- **Cost:** small-to-medium rules code, doc, fixtures. Tests: one fixture per field in `game/tests/native/fixtures/encounters/`.
- **Risk / failure mode:** unknown-key rejection breaks existing v1 files — migrate all 5 encounter files in the same commit that lands the loader flag, or keep v1 accepted with a warning until migration.
- **Drop test:** n/a (tooling). Drop if the owner prefers schema-less files; then ids stay filename-only and the drop-test (mistral-5) keys on file names.
- **Tested?** No — read the loader and current files only; no code written.

### mistral-2. Offline encounter validator in CI   [rank 2 of 12]   status: proposed
- **Kind:** tooling (validator)
- **Concept:** `game/tools/ci/check_encounters.py` (stdlib, mirrors `check_card_strings.py`): validates every `game/data/encounters/**/*.json` against the schema — unknown keys, intent names, amount/times ranges, `weak` requires `turns`, `phases` only when `tier: boss`, `brace` on ≤1 step, unique ids, `name_key` present in `strings.csv`, `art` ids resolvable in the asset manifest. Plus a ctest case and a workflow validate step (proposed; workflow edit is Phase B).
- **Abilities / intents:** catches the e2-style bare `{"intent":"weak"}`.
- **Hook it tests:** n/a.
- **Boss-only mechanic (if boss):** phase/brace/target rules above.
- **Visual hook / silhouette:** art-id resolution is the visual pipeline's gate.
- **Human / non-human:** flags `body: human` rows missing the adult note in the bible (cross-file check, report-only).
- **Solo vs. co-op:** rejects co-op fields at `players: 1`.
- **Rules support needed:** none — pure Python over JSON + csv + manifest.
- **Cost:** small; ~200 lines + tests. Runs offline in the existing unittest discovery.
- **Risk / failure mode:** schema drift between validator and loader — single source: generate the validator's field list from a shared JSON (`encounter.schema.json`) that the C++ loader also reads via a codegen step or a test asserting both lists match (offline test compares the two).
- **Drop test:** if the owner wants no new CI surface, keep it as a manual `just` recipe instead of a workflow step.
- **Tested?** No — proposed. Precedent verified: `check_card_strings.py`/`check_manifest_ids.py` already run in the offline suite.

### mistral-3. Bestiary / encounter table for runs and stages   [rank 3 of 12]   status: proposed
- **Kind:** tooling (data format)
- **Concept:** `game/data/encounters/bestiary.json`: an ordered table — `stages: [{id, rows: [{encounter: "p_a/e1…", kind: mob|elite|boss, weight, min_players}]}]` — so `runs/*.json` reference table rows (`{"bestiary": "p_a_stage1", "row": 2}`) instead of hardcoded paths, and stage assembly (5 mobs → elite → boss per bible §2) is data, not code.
- **Abilities / intents:** n/a.
- **Hook it tests:** stage curve (kimi-12's recovery gap) becomes editable data.
- **Boss-only mechanic (if boss):** `kind: boss` rows must be last in a stage; validator enforces.
- **Visual hook / silhouette:** each row may override art for stage variants.
- **Human / non-human:** row-level `body` override.
- **Solo vs. co-op:** `min_players` gates co-op rows; run validator checks the run's player count.
- **Rules support needed:** `load_run_json` learns the table reference; sim/bridge read rows through it. Small.
- **Cost:** small. Tests: offline validator + one native fixture run.
- **Risk / failure mode:** indirection hides which file a run uses — mitigate by having the validator print resolved paths in `--verbose` and by keeping one encounter file per row.
- **Drop test:** drop if the owner prefers direct paths in run files (current state); then this is skipped entirely.
- **Tested?** No.

### mistral-4. `enemy-new` scaffold + cheap prototype path (data → grey box → sim → sprite)   [rank 4 of 12]   status: proposed
- **Kind:** tooling (prototype path)
- **Concept:** `game/tools/ci/enemy_new.py` mirroring `card_new.py`: prints a v2 encounter row, the `strings.csv` rows, the `prompts/enemy.<id>.art.json` stub and the grey-box smoke assertion; writes only with `--out`; refuses existing ids and any id in the dropped registry (mistral-5). Enforced order: validated data row → grey-box badge smoke (`game/tests/*_smoke.gd`) → `rp_sim --encounter` cell → sprite prompt. The tool refuses to emit the art prompt until the row passes `check_encounters.py` and the sim cell has run (checks a stamp file).
- **Abilities / intents:** stub carries the current four intents with `turns` on weak.
- **Hook it tests:** any; the point is a new enemy is data-only until it proves readable in grey box.
- **Boss-only mechanic (if boss):** stub includes `tier: boss` + empty `phases: []`, which the validator rejects until filled — so a boss cannot ship phase-less by accident.
- **Visual hook / silhouette:** sprite prompt stub only after gates; placeholder sprite is the existing grey box, never polished (per §2 placeholder rule).
- **Human / non-human:** `body` field required; human stubs must include the adult note or the validator warns.
- **Solo vs. co-op:** stub has `players: 1`; co-op variant is a second row, not a fork.
- **Rules support needed:** none for the tool; the stamp is a file under `game/build/` (untracked).
- **Cost:** small (script + 2 tests: refuses dropped id, refuses art before stamp).
- **Risk / failure mode:** stamp files can be forged — acceptable, it is a convenience gate, not security; CI's validator is the real gate.
- **Drop test:** the tool itself is dropped if the owner prefers hand-written rows (card-new precedent says the pattern is wanted).
- **Tested?** No — proposed; pattern verified against `card_new.py`/`card_check.py`.

### mistral-5. Mechanical drop mechanism: dropped-id registry + repo scan   [rank 5 of 12]   status: proposed
- **Kind:** tooling (drop discipline)
- **Concept:** `docs/archive/dropped-enemy-ids.json` — every id/name/slug from §7 and bible §12 (e.g. `vespera`, `rose-iron-censer`, `ash-warden`, `second-cut`, `summon`). An offline test (`test_dropped_ids.py`) scans `game/data/**`, `game/tools/art/comfyui/prompts/**`, `game/assets/**`, `game/i18n/strings.csv`, run files and this report's §7 for any occurrence of a dropped id as a file name, JSON id, prompt asset_id or string key, and fails CI with the exact location. Dropped work stays dropped by construction: reviving one requires deleting it from the registry in the same commit, which is visible in review.
- **Abilities / intents:** n/a.
- **Hook it tests:** n/a.
- **Boss-only mechanic (if boss):** covers dropped boss bodies/mechanics.
- **Visual hook / silhouette:** covers dropped art (prompt/asset ids).
- **Human / non-human:** n/a.
- **Solo vs. co-op:** n/a.
- **Rules support needed:** none; pure file scan.
- **Cost:** tiny. Test runtime milliseconds.
- **Risk / failure mode:** false positives on substrings (`bell` inside `doorbell`) — match whole tokens: file stems, JSON string values equal to the id, and `asset_id == id`; document the matching rule in the registry header.
- **Drop test:** n/a.
- **Tested?** No — but the matching rule is specified precisely enough to implement mechanically.

### mistral-6. Enemy id plumbing into state, bridge, sim and UI   [rank 6 of 12]   status: proposed
- **Kind:** tooling + mechanic enabler
- **Concept:** carry `id`/`name_key` from the encounter file into `EnemyState` (index-stable) and the bridge snapshot, so the Godot UI, combat log, telemetry and `rp_sim` JSONL can name enemies (`"enemy": "chime_heart_bell"`). Needed by phases (per-body cycles), links (twin bodies), the drop scan, and i18n intent text. Uses the merged roster as fixtures: 5 mobs, Prelate elite, Thalassa/Séraphine/Twins bosses.
- **Abilities / intents:** intents stay per-body; the id is the key, not a mechanic.
- **Hook it tests:** enables per-boss hook telemetry in the bot metric pack (kimi-3).
- **Boss-only mechanic (if boss):** `link_id` on twin bodies resolves through the id table.
- **Visual hook / silhouette:** id → asset id mapping for the sprite shown.
- **Human / non-human:** n/a.
- **Solo vs. co-op:** ids must be unique per fight; validator enforces.
- **Rules support needed:** `EnemyState` field + bridge + snapshot serializer; determinism unaffected (id is data, not RNG).
- **Cost:** small rules change + bridge + smokes.
- **Risk / failure mode:** replay logs change shape (new field) — bump the replay format version and pin in cross-machine replay test.
- **Drop test:** if the owner prefers filename-only ids, the sim/UI use the file stem; this idea drops.
- **Tested?** No.

### mistral-7. `enemy_impact.py` — per-enemy ablation/metric harness on the RP-30E pattern   [rank 7 of 12]   status: proposed
- **Kind:** tooling (simulation harness)
- **Concept:** a sibling of `game/tools/experiments/card_impact.py` (built in RP-30E, 10k paired seeds, greedy, core 0/nice 19, 95% intervals): `enemy_impact.py --encounter-dir game/data/encounters --deck … --run …` runs every encounter (and, later, every bestiary row) on the fixed seed set and reports win rate / mean HP lost / turns per enemy with paired intervals, plus per-intent-step breakdown. This is the executor for kimi-3's metric pack and codex-2's balance gate — today nothing measures an enemy in isolation; EXP-001 measured policies.
- **Abilities / intents:** all current intents; new intents get rows automatically.
- **Hook it tests:** each enemy's hook test (bible §9) becomes a measured row.
- **Boss-only mechanic (if boss):** phase steps appear in the breakdown once phases land.
- **Visual hook / silhouette:** n/a.
- **Human / non-human:** rows carry `body` for filtering.
- **Solo vs. co-op:** `--players 2` once the party model lands; until then solo only.
- **Rules support needed:** none — uses `rp_sim --encounter`, already present.
- **Cost:** small (script + offline test with a fake sim, same pattern as `test_card_impact.py`).
- **Risk / failure mode:** greedy-bot numbers are projections (kimi-12 says human playtests override) — label outputs "bot projection, not a verdict".
- **Drop test:** drop if the owner prefers EXP-style one-off scripts; the pattern is already proven though.
- **Tested?** No — but the card-side twin ran green in RP-30E (151→170 offline tests OK; determinism proven).

### mistral-8. Encounter hash in replays/telemetry (data-drift gate)   [rank 8 of 12]   status: proposed
- **Kind:** tooling (determinism gate)
- **Concept:** extend `replay_check.py` (which pins e1 today) to hash every encounter file (fnv1a over the canonical parsed def, like `log_fnv1a`) and record it in the replay header/manifest; a data edit then shows up as a hash change in the diff, so balance A/Bs never mix enemy-data versions silently. Pairs with the sweep manifest from RP-32 (graph sha ↔ encounter sha).
- **Abilities / intents:** n/a.
- **Hook it tests:** n/a.
- **Boss-only mechanic (if boss):** phase ceilings hashed with the def.
- **Visual hook / silhouette:** n/a.
- **Human / non-human:** n/a.
- **Solo vs. co-op:** hash includes `players`.
- **Rules support needed:** serializer for EncounterDef (canonical JSON of the parsed struct) — small.
- **Cost:** small.
- **Risk / failure mode:** hash changes on key-order edits — canonicalize (sorted keys) before hashing.
- **Drop test:** n/a.
- **Tested?** No; `log_fnv1a` precedent exists in sim output.

### mistral-9. Prompt ↔ asset ↔ manifest cross-check for enemy art   [rank 9 of 12]   status: proposed
- **Kind:** tooling (art pipeline)
- **Concept:** extend the encounter validator (mistral-2) or add `check_enemy_art.py`: for each `prompts/enemy.<id>.art.json`, assert `asset_id` matches the id, the target asset exists under `game/assets/enemies/` and in `manifest.json`, the referenced string keys exist, and the prompt's tier tag matches the bible (T0/T1; hybrid boss Thalassa marked T1 with opaque-coverage tags per the owner's working rule). Catches orphan sprites and tier leaks before a render is wasted.
- **Abilities / intents:** n/a.
- **Hook it tests:** T1/Allure staging rules for enemies (gemini-2 Poise Pressure never strips coverage).
- **Boss-only mechanic (if boss):** boss art prompts additionally require the bible's visual-hook line.
- **Visual hook / silhouette:** this is the silhouette gate: one 5:8 standing master, three crops, per cursor-1.
- **Human / non-human:** human enemy prompts must contain the adult wording and the minor negatives intact (same guard as `test_art_content_guard.py` from RP-32).
- **Solo vs. co-op:** n/a.
- **Rules support needed:** none.
- **Cost:** small; reuses the RP-32 content guard.
- **Risk / failure mode:** prompt files are owner-edited mid-flight — validator must only fail on structural/tier issues, never on wording.
- **Drop test:** n/a.
- **Tested?** No — but the RP-32 guard's pattern is proven in the offline suite.

### mistral-10. Fixture-per-field for every new rules field   [rank 10 of 12]   status: proposed
- **Kind:** tooling (test fixtures)
- **Concept:** `game/tests/native/fixtures/encounters/` — one minimal encounter per new field (`phase_hp_ceiling.json`, `brace_once.json`, `target_player.json`, `link_twins.json`, `stance_table.json`, `weak_turns.json`), each with a decision-record reference; `validator_test.cpp` loads them all and asserts the parsed values, so a loader change that drops a field fails ctest. Mirrors the cards' `fixtures/` pattern.
- **Abilities / intents:** covers every new intent word grok adds (beyond attack/block/weak/charge).
- **Hook it tests:** all.
- **Boss-only mechanic (if boss):** most fixtures are boss fixtures.
- **Visual hook / silhouette:** n/a.
- **Human / non-human:** n/a.
- **Solo vs. co-op:** `players: 2` fixture for co-op fields.
- **Rules support needed:** none — fixtures only.
- **Cost:** tiny per field.
- **Risk / failure mode:** fixtures rot — the offline test asserts the fixtures dir is referenced by the native test (no orphans).
- **Drop test:** n/a.
- **Tested?** No.

### mistral-11. Boss entries as self-validating data   [rank 11 of 12]   status: proposed
- **Kind:** tooling (schema)
- **Concept:** encode `enemy_design.md` §5's boss-entry template into the schema: a `tier: boss` row must carry `job`, `hook_test`, `phases` (non-empty), `co_op` note and `visual_hook` (free text in the JSON or a bible reference); the validator enforces presence, codex's checklist reads the same fields. Boss data is then reviewable by machine before any art.
- **Abilities / intents:** n/a.
- **Hook it tests:** each boss names its hook test as data.
- **Boss-only mechanic (if boss):** this is the boss-rule.
- **Visual hook / silhouette:** `visual_hook` field + palette field (named colours, no hex — validator regex).
- **Human / non-human:** `body` required on bosses too (Thalassa = hybrid).
- **Solo vs. co-op:** `co_op` field required.
- **Rules support needed:** none beyond mistral-1.
- **Cost:** small.
- **Risk / failure mode:** free-text fields invite essays — cap lengths in the validator (e.g. ≤ 280 chars).
- **Drop test:** n/a.
- **Tested?** No.

### mistral-12. Co-op data path: `players` in encounter and run files   [rank 12 of 12]   status: proposed
- **Kind:** tooling + mechanic enabler
- **Concept:** `players: 2` on encounter and run files, threaded to `rp_sim --players 2` (and later the bridge) so co-op scaling (HP ×1.7 per bible §7) is data-driven and testable in the sim before any party UI exists; validator rejects `target` ≠ `player` and link fields while `players` is 1.
- **Abilities / intents:** co-op targeting words (`all`, `lowest_hp`) parse but are rejected until the party model — the loader knows them, the validator gates them.
- **Hook it tests:** Twin Sovereigns' target exam.
- **Boss-only mechanic (if boss):** boss co-op behaviour from the bible.
- **Visual hook / silhouette:** n/a.
- **Human / non-human:** n/a.
- **Solo vs. co-op:** this is the solo/co-op switch; default 1 keeps every current file valid.
- **Rules support needed:** party model is `ROSTER-COOP-001` — this only carries the data flag until then.
- **Cost:** small.
- **Risk / failure mode:** a `players: 2` file run on today's single-player core must fail loudly, not mis-simulate — validator + sim guard.
- **Drop test:** drop if co-op moves off the demo scope; the field is ignored at players=1 anyway.
- **Tested?** No.

<!-- END mistral -->

<!-- BEGIN claude -->
### Claude (team lead): synthesis

**Written 2026-11-10 after Phase A closed.** Five of six agents wrote (cursor, grok, gemini, kimi, codex). Mistral's section is empty; the tooling and data lens is covered in §C below as a gap. Every idea keeps `status: proposed` until the owner answers the questions in §B; the statuses are then set in this file and the bible is written from it.

#### A. What converged

The five sections agree far more than they disagree. Grok wrote the rules, gemini named the bodies, cursor gave them silhouettes, kimi budgeted them and codex wrote the gates. The merged roster, in demo order:

| Slot | Merged name | Built from | Lesson / job | Rules it needs |
| --- | --- | --- | --- | --- |
| Mob 1 | **Sparring Mannequin** (E1, faceless iron-and-porcelain fencing dummy) | cursor-4, gemini-7 | attack / block timing | none |
| Mob 2 | **Chime-Heart Bell** (hanging iron bell construct) | grok-4, gemini-7, kimi-5, codex-4 | Charge is an empty step; the hit is next turn | grok-1 follow line |
| Mob 3 | **Verdigris Sabreur** (E2, adult duellist, verdigris and brass) | cursor-5, gemini-8 | Weak | none |
| Mob 4 | **Scissor-Glaive Dancer** (E3 as one clockwork body, X blades) | cursor-6, grok-5, gemini-9, kimi-7, codex-6 | two hits in one step; one skip eats both | none |
| Mob 5 | **Cord-Bound Bailiff** (adult enforcer, pavise shield, velvet cords) | grok-6, gemini-10, kimi-6, codex-5 | enemy block survives the player's turn (Q21) | none |
| Elite | **Rose-Halo Prelate** (Rival Adept kept as the elite) | cursor-7, grok-7, gemini-6, kimi-8, codex-7 | compound Block+Attack step, Charge; no phases, no Brace | grok-1 |
| Boss 1 (demo) | **Grand Arbiter Vespera** (human) or **Rose-Iron Censer** (construct), working name Ash Warden | cursor-8, grok-8, gemini-3, kimi-9, codex-3 | every mob lesson at once; one limited Climax | grok-1, grok-2, grok-3 |
| Boss 2 (experiment) | **Lady Séraphine, the Quicksilver Mirror** | cursor-9, grok-9, gemini-4, kimi-10, codex-8 | stance exam: her intent is a two-row function of stance | grok-2, grok-3, grok-9 |
| Boss 3 (experiment) | **Twin Sovereigns: Vaelen (ivory construct) and Nyxara (obsidian duellist)** | cursor-10, grok-10, gemini-5, kimi-11, codex-9 | target exam: two bodies, one damage hop, survivor enrage | grok-2, grok-10, grok-11 |

Five normals, one elite, one demo boss: inside the `enemy_design.md` §2 budget (4–6 normals, 1–2 elites). Human / non-human split: mobs 2/3, elite human, bosses depend on question 1.

Agreed beyond the roster:

- **Theme (gemini-1, cursor-3):** stage 1 is **The Iron Conservatory**, a nocturnal duelling academy and salon, in ash rose, cold iron and ember amber on a near-black ground. It explains why constructs and adult duellists share a room. Stage 2 the Quicksilver Gallery, stage 3 the Sovereign Sanctum.
- **Allure in enemies (gemini-2):** "Poise Pressure". Constructs ignore Allure; human elites and bosses treat it as duelling tempo. Phase changes show as posture and one opened silhouette mass, never as removed coverage.
- **Rules, in build order (grok-1, grok-2, grok-3, grok-11, grok-12):** publish the following step ("Charge. Next: Attack 14"); phases that never rewrite the step already on screen; Brace as a visible one-pip boss meter; a `target` tag whose only legal value today is `player`; no summons until phases, brace, the stance table and the link have fixtures.
- **The intent is a promise (codex-1):** the shown step resolves as shown. Nothing reactive may change it after the player has spent the answer.
- **Form factor (cursor-1):** one standing master per enemy at 5:8, three crops (standing, bust-in-frame, tarot plate), keep one, archive two. No enemy gets three illustrations.
- **Body telegraphs (cursor-2):** Charge is a visible build on weapon or body; a phase changes one silhouette mass and one accent.
- **Evidence (kimi-1 to kimi-4, codex-2):** pressure-ratio bands per tier (mob 0.5–0.9, elite 1.0–1.4, boss 2.2–3.0 of player HP), co-op formulas (HP ×1.7, `all` hits at 65% each, phase ceilings as fractions of max HP, Brace never scales), a bot metric pack on the RP-30E harness, coordinate-descent search against a reference deck, and three separate gates: fixtures for correctness, a five-reader comprehension screen, then balance. Bot win rate never proves comprehension.

#### B. Decisions for the owner (my recommendation first)

1. **Boss 1 body: human or construct?** Gemini offers both. The Prelate elite is already a human with a halo. *Recommend:* Vespera as a human boss with the pendulum censer-halberd and heavy mantle, no halo; the Prelate keeps the ring but as a narrow broken iron ring (codex-7), so the two silhouettes differ. The construct Censer is archived as the fallback body, not drafted. Reason: the demo ships one boss and the game sells on characters. If you prefer the human/non-human mix among bosses, choose the construct and the mix becomes 1 construct, 1 human, 1 pair.
2. **Brace cadence.** Three versions: one pip per braced phase (grok-3), Brace on every step of Séraphine's last phase (grok-9, kimi-10), one charge per fight on one announced step (codex-3). *Recommend:* codex-3. One Brace per fight, attached to the first step of phase 2, visible from phase arm. Climax stays the hook; a phase that ignores it tests nothing. Séraphine's blanket Brace is dropped and she gets the same one charge.
3. **Séraphine's Reflection timing.** Grok rewrites her shown step the instant stance flips; codex snapshots the stance when the intent is published. *Recommend:* codex-8. She reads the stance you ended your last turn in, the badge names it, and the shown step never moves. It keeps codex-1's promise and makes the fight a planning exam rather than a reaction test. Resolved by the code: there is no neutral stance (`Stance` is Composure or Abandon, Composure by default), so the table always has a row.
4. **Co-op targeting by meter.** Allure is a shared duel meter (rules-v0 §7 item 15, option B), so "highest-Allure player" is undefined. *Recommend:* drop meter-based targeting. Co-op targets by `all`, `lowest_hp`, or alternation by player index. Séraphine in co-op reads the stance of the player who acted last. This waits on the party model anyway (`ROSTER-COOP-001`).
5. **Second Cut (two Attack steps on the Dancer shell).** *Recommend:* drop. Same shell, invisible difference, and the two-step lesson is already taught by the Bell (Charge step, then Attack step). Single Edge stays as the Dancer's cycle.
6. **Mannequin and Bell: one shell with two variants, or two bodies?** *Recommend:* two bodies. A variant shown only by a chest glow is the same mistake as Second Cut. Cost is one more small construct sprite.
7. **Boss 1 cycle order.** Kimi's phase 1 reads Charge, Attack 8, Block 8, Attack 16, so the follow line would promise the 8 after the Charge. *Recommend:* Attack 8, Block 8, Charge, Attack 16, so the Charge telegraphs the spike.
8. **Weak notation.** Weak is -25% for `turns` turns (rules-v0 §8). "Weak 6" and "Weak 5" in the stat blocks are not authorable. *Recommend:* enemy Weak intents are always -25%; the authored number is turns, 1 or 2.
9. **Focus variance on the twins.** Kimi wants a ≤15 pp gate; codex wants a diagnostic, since a readable best order is a puzzle, not a flaw. *Recommend:* diagnostic. The gate is that no focus order is unwinnable (win rate floor for each order), not that orders match.
10. **The recovery gap (kimi-12).** The budgeted stage is about 5.4× player HP of exposure. At the measured bot mitigation that is about 90 HP of damage against 40, so the stage needs roughly 1.5× player HP of healing and rewards between fights, or the boss ratio drops toward 1.8. *Recommend:* decide run economy, not enemy numbers: one rest node per stage healing 30% of max HP, reward nodes as planned, and the boss budget starts at ratio 2.0 with the sim moving it. This is a projection from a greedy bot, so the first human playtest overrides it.
11. **Form factor for your Grok drafts.** *Recommend:* draw every enemy as a full standing figure at 5:8 (832×1344 master). The bust and tarot crops come from that master. The cheapest way to draft all three and prune, as you decided.
12. **Names.** Gemini's names (Vespera, Séraphine, Vaelen, Nyxara, Prelate, Sabreur, Bailiff, Dancer, Mannequin, Bell) are working names until you accept or replace them.

#### C. Gaps and what fills them

- **Mistral did not write.** Tooling and data proposals, to be assigned in Phase B or written by claude:
  - Encounter JSON fields, named as grok has them: `phases[]` (each with `hp_ceiling` or `turn_ceiling`, `intent_cycle`, `brace`), `target` on intent actions (parser accepts only `player` today), `link_id` / `link_num` / `link_den` on linked bodies, and a `stance_table` for the Mirror. Each field lands with a decision record and fixtures, after the week-3 prototypes.
  - A validator that rejects unknown target words, a `phases` list on a non-boss, Brace on more than one step unless the bible says so, and Weak without `turns`.
  - Drop mechanism: dropped ideas live only in §7 of this file. A test asserts that no encounter id, prompt id or asset name in the repo matches an archived id, so a dropped draft cannot be carried forward by accident.
- **Nothing was tested.** Every section says so. The first Phase B tasks after the owner's answers are grok-1 (the follow line), the Bell and Bailiff encounter rows (today's vocabulary), and kimi's metric pack on the existing harness.
- **Character 2** is untested against every boss (codex-8). The bible marks each boss's hook test as Charlotte-only until character 2's kit exists.

#### D. Merged ranked list (top 15, by agreement and by what unblocks the rest)

1. grok-1 follow line. 2. codex-1 intent promise. 3. grok-2 phases that keep the shown step. 4. gemini-1 Iron Conservatory theme with cursor-3 palette. 5. codex-3 one Brace per fight (over grok-3's per-phase pip). 6. cursor-1 form-factor bake-off. 7. kimi-1 pressure-ratio bands with codex-2's three gates. 8. Boss 1 Vespera / Ash Warden (grok-8, gemini-3, kimi-9). 9. Chime-Heart Bell (grok-4, gemini-7, kimi-5, codex-4). 10. Rose-Halo Prelate stays elite (all five). 11. Cord-Bound Bailiff (grok-6, gemini-10, kimi-6, codex-5). 12. Scissor-Glaive Dancer, one body (five agents). 13. gemini-2 Poise Pressure. 14. Séraphine with snapshot Reflection (gemini-4, codex-8). 15. Twin Sovereigns with one-hop link (gemini-5, grok-10, codex-9), last because it needs the most rules and the party model.

**Archive candidates** (moved to §7 once the owner confirms): Second Cut as a mob variant; Brace on every step of a phase; immediate-rewrite Reflection; highest-Allure targeting; Mannequin/Bell as one shell; the Rose-Iron Censer body (fallback only); summon (grok-12 is the drop rule).

#### E. Owner answers (2026-11-10) and statuses

1. **Boss 1 body:** neither pure human nor construct. A **woman and kraken hybrid**, a half-human half-monster staple of ecchi anime. Tentacles are a combat threat at T1 (strikes and binds, opaque coverage); explicit treatment is DLC-layer only.
2. **Brace:** once per fight.
3. **Reflection:** option B, the snapshot of the stance the player ended their last turn in.
4. **Mobs:** five distinct bodies.
5. **Recovery:** rest stops, as in the genre. Some characters will have healing or protective abilities and cards, and run objects (artifacts, potions) will help; those are run-structure items.
6. **Names:** Vespera renamed, because every boss name starts with a different letter and Vaelen has V. Working name **Thalassa, the Iron Tide** (alternatives offered: Ondine, Calypso, Morwenna). Other working names kept until replaced.

The housekeeping items (no meter-ranked targeting, Boss 1 cycle reordered so Charge telegraphs the 16, Weak authored as turns, focus variance as a diagnostic, 5:8 standing masters) are applied in the bible.

**Result:** `docs/design/enemy_bible.md` v1.0. Statuses per idea:

| Status | Ideas |
| --- | --- |
| **kept** | cursor-1, 2, 3, 4, 5, 6, 7, 9; grok-1, 2, 3 (cadence per codex-3), 4, 6, 7, 11, 12; gemini-1, 2, 4 (timing per codex-8), 5, 6, 8, 9, 10; kimi-1, 2, 3, 4, 5, 6, 8, 12 (resolved as rest stops); codex-1, 2, 3, 4, 5, 6, 7, 8, 9, 10 |
| **kept with changes** | cursor-8 / grok-8 / gemini-3 / kimi-9 (Boss 1 body is the hybrid, no halo, cycle reordered, Charge Meter dropped); cursor-10 / grok-10 / gemini-5 / kimi-11 (variance is a diagnostic); grok-9 / kimi-10 (snapshot timing, one Brace, no neutral row); grok-5 / kimi-7 (Single Edge only); gemini-7 (two bodies, not one shell) |
| **placeholder** | the merged single-body Twin Sovereign (cursor-10 fallback), used only if the two-sprite layout fails |
| **dropped** | see §7 |

<!-- END claude -->

## 7. Archive of dropped ideas

Closed 2026-11-10 with the owner. Nothing here goes into data, prompts, art or docs; `enemy_bible.md` §12 mirrors this list and §11 asks for a test that no repo id matches it.

- **Vespera as a pure-human Boss 1, and the Rose-Iron Censer / Ash Warden construct body** (gemini-3, grok-8 body, cursor-8 body): owner chose a woman-and-kraken hybrid; the name clashed with Vaelen's initial.
- **Brace once per phase** (grok-3 cadence) and **Brace on every step of a final phase** (grok-9, kimi-10): one Brace per fight; a phase that ignores Climax tests nothing.
- **Charge Meter pierce** (cursor-8 boss mechanic): double-counts with Charge and Brace.
- **Immediate-rewrite Reflection** (grok-9 timing): breaks the intent promise; codex-8's snapshot kept.
- **Targeting by highest Allure or Command** (cursor-9, grok-9, gemini-4, gemini-8 co-op notes): Allure is a shared duel meter; no per-player rank exists.
- **Second Cut as a mob variant** (grok-5, kimi-7 variant B): same shell, invisible difference; the Bell already teaches two steps.
- **Mannequin and Bell as one shell with a glow variant** (gemini-7 fallback): a glow-only variant is not read; two bodies.
- **Focus variance ≤ 15 pp as a gate** (kimi-11): a readable best order is a puzzle; kept as a diagnostic only.
- **Summons** (enemy_design §4 row): no telegraph turn, index rule or Climax rule; grok-12 is the standing drop rule.
- **Three illustrations per enemy for the three form factors**: one master, three crops (cursor-1).
