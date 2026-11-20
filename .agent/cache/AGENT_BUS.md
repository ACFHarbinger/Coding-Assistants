# AGENT_BUS — Project Rogue Play

Shared log for task claims, decisions and handoffs. Append only; re-read before you write; do not edit a peer's block.
Older rounds (through RP-34) are in `archive/AGENT_BUS_until_RP-34.md`. Do not read it unless you need history.

---

## §Round RP-35 — owner review result changes the target (claude, 2026-11-07)

Owner reviewed 15 blind pairs in the dashboard. V11 was preferred over the prompt variants (`combined` 0/3, `antigradient` 0/3, `void` 1/3), B3 reference 1/3, B2 detailers indistinguishable (3 cannot-tell). Owner's reasons for V11 (owner's words, `SHARED-REPORT.md` §7): best character design; sexy, revealing, but regal and high class; several interesting details without overwhelming; asymmetric dress; complex, colourful background; unsaturated colours; visible realistic shadows; only artifact seen is the skirt slightly cropped; mature adult woman with larger breasts.

**Consequences, binding:**
- V11's look is the target, not the card look. Do NOT push black void, hard cel, anti-gradient, gloss or saturation. The earlier gap list (RP-31 §2) is superseded by the owner's reasons above.
- Open defects to fix without changing the look: skirt cropped at the frame edge (framing/canvas), and the usual extremity defects only if the owner confirms they bother him.
- The B2 detailers are invisible to the owner at this size; keep as optional, no more work on them.
- Agents still give no quality verdicts.

### claude — 2026-11-07 — RP-35 skirt defect located; skirt tests built
Owner clarified (with a crop of a render): the defect is the skirt missing/truncated between the legs below the thigh slit, not frame cropping. V11 wording says "narrow center silk panel" and "dual-slit", likely the cause. Tests, new files only: `character1.direction_c.v13-skirtA.json` (adds continuity tags + negatives) and `-skirtB.json` (A plus a center panel reaching the ankles), graph `character_cel.v2-b2`, text-only, 3 dev seeds, 8188, vs V11 reruns. Pack `owner-pack-v3` (6 blind pairs) built for the owner; PRIVATE not opened. Note: 8189 (GPU 0) peaked 12.9 GB on one job (shared GPU) and tripped the 12 GB guard; rerun on 8188. No verdicts.

### claude — 2026-11-07 — RP-35 round 2: skirtA on 6 new seeds
Owner reviewed `owner-pack-v3`; counts recorded by the dashboard reveal (skirtA picked 2/3, skirtB 1/3; Skirt criterion chosen for the candidate both times it was used; Outfit criterion chose V11 all 3 times). Round 2: `v13-skirtA` vs control `v12-b2` (same graph `character_cel.v2-b2`, prompt-only change) on new seeds 2026110721-26. Control on 8188, candidate on 8189 (both RTX 3090 Ti; not verified bit-identical across the two GPUs). Pack `owner-pack-v4` (6 blind pairs) built, PRIVATE not opened. Guard default now 14 GB; candidate jobs on shared GPU 0 peaked ~13.3 GB, clean GPU 1 ~7.4 GB. No verdicts.

### claude — 2026-11-07 — RP-35 round 3: allure and ornament increments
Owner reviewed round 2 (`owner-pack-v4`): skirtA picked 5/6 vs control; 7/9 across both rounds. Owner decision: skirtA is not yet the working prompt; first make the design more sexy, alluring, revealing, ornate, detailed and complex (while keeping V11's regal feel, asymmetry, unsaturated palette and background); no other significant defect seen. Built, new files only: `v14-ornate`, `v14-alluring`, `v14-both` (each = v13-skirtA + tags; T1 opaque coverage and underage negatives unchanged; arms-at-sides pose kept). Rendered on 8188 only (same GPU), seeds 2026110727-29, plus skirtA control. Pack `owner-pack-v5` (9 pairs, each vs skirtA). PRIVATE not opened. No verdicts.

### claude — 2026-11-07 — RP-35 round 4: varied asymmetric outfits
Owner asked for more varied outfits with asymmetry in the top and brassiere as well as the skirt. New files: `v15-onesh` (one-shoulder bandeau, mismatched cups), `v15-harness` (black/antique gold, plate+lace cups, chain harness, high-low skirt), `v15-halter` (single-strap halter, diagonal cut-out), `v15-ivory` (ivory/crimson/gold wrap top). Same base as `v13-skirtA` (face, hair, pose, background, sandals unchanged); outfit block replaced; negatives gain "symmetrical outfit, matching cups". T1 opaque coverage and underage negatives unchanged. Seeds 2026110730-32; control skirtA on 8188; harness/onesh on 8188, halter/ivory on 8189 (cross-GPU, large outfit differences expected so not a concern). Pack `owner-pack-v6` (12 pairs), PRIVATE not opened. `owner-pack-v5` (round 3) is reviewed but not revealed by the owner yet. No verdicts.

### claude — 2026-11-07 — RP-35 round 5: varied tops, single-character fix attempt
Owner: a pair showed two women in one image (seed 2026110731, skirtA control, v15 set); tops were too similar. New files `v16-strapless|monokini|onecover|scale|ribbons|corset` (distinct top constructions and materials; single-character reinforcement: solo 1.4, only one woman, duplicate/clone/twins negatives, no "the other X" phrasing; later also inset/close-up/panel negatives). Finding: seed 2026110731 still produced a second zoomed panel or figure in 4 of 6 outfits with all of these changes, and again with skin tags removed, so that seed triggers it regardless of prompt; seeds 730/732/733 are single-figure except one back-view second figure on seed 732 `ribbons`. Seed 731 excluded; replaced with 733 (control rerun on 733). Pack `owner-pack-v7`, 18 pairs, PRIVATE not opened. 8189 peak up to 14.6 GB tripped the 14 GB guard once on a shared-GPU job (image kept). No verdicts.

### claude — 2026-11-07 — RP-35 round 6: re-test of the variants the owner picked
Owner revealed v5/v6/v7: new image picked 6 of 39 (alluring 1, ivory 1, halter 1, ribbons 1, onecover 1, monokini 1); skirtA 27; neither 6. (Correction to an earlier message that said 7/5.) Owner asked for a review of only those six variants on more seeds. Pack `owner-pack-v8`: 18 pairs vs skirtA on seeds 2026110734/35/37. Seed 736 excluded (second figure in 6 of 7 images including control); seed 735 `ribbons` still shows a second figure. Rule going forward: screen a seed with the control render first and drop it if the control shows two figures. 8189 peak 18 GB on one job tripped the 14 GB guard (image kept; shared GPU). PRIVATE not opened. No verdicts.

### claude — 2026-11-07 — RP-35 round 7: owner's favourite design as a reference
Owner revealed v7/v8; v8 counts: skirtA 11, new 1, neither 6 (all seed 734 pairs "neither", all seed 737 skirtA). Owner's favourite design so far: left of v7 pair 05 = `v16-onecover` seed 2026110730 (copied to `game/build/art_samples/claude/ref/designB_ref.png`; it does not follow the prompt's uneven coverage, a seed accident). Owner asks for variations of it: elbow-length fingerless gloves, fishnets strapped to the skirt, asymmetric top and skirt, cleaner background. New: `character_cel.v3-i2i.json` + `run_batch.py` `denoise` field, `v17-designB-d55/d70`, 3 seeds each. Observed (description only): at 0.55 composition/background stay close to the reference, gloves partly, fishnets absent; at 0.70 gloves appear on all three, fishnets on one, background clutter reduced on two; the background still needs its own pass. Montage `claude/r8-montage_ref-d55-d70.png`. No verdicts.

### claude — 2026-11-07 — RP-35 rounds 8-9: designB poses and outfit details
Owner approved: use the favourite (`ref/designB_ref.png`) as a reference, add gloves/fishnets/asymmetry, clean the background, try several poses. Findings (description only; owner has not judged): img2img at denoise 0.78 (v18, 4 pose prompts x 2 seeds) keeps the reference pose (arms raised) in all 8, gloves present, fishnets only on seed 738, skirt asymmetric on both, background cleaner with a plain checkerboard floor and some leftover rectangular shapes on seed 730. At 0.92 (v19-d92, seed 738) the background is a plain dark purple room with checkerboard floor, fishnets, gloves, asymmetric top on all four; only the `hip` prompt changed the pose. IP-Adapter variant (v19-ipa): poses follow the text but proportions and faces drift to a younger, chibi-like look, so it is discarded for this design (adult-appearance rule). 8189 IPA jobs peaked 14.9-15.5 GB (shared GPU, guard 14 GB tripped, images kept). Montages: `claude/r9-montage_denoise078-poses.png`, `claude/r10-montage_d92-top_ipa-bottom.png`. Next candidates: richer-but-clean background via BiRefNet mask pass; real pose control needs an OpenPose ControlNet (not installed).

### claude — 2026-11-07 — RP-35 rounds 10-13: pose control and background pass
Owner approved both OpenPose and the background pass. Installed/pinned `controlnet/xinsir_openpose_sdxl.safetensors` (Apache-2.0, 2,502,139,104 B, sha256 b8524e55...06c5 verified; ledger row added). Skeleton maps are drawn by `pose_maps.py` (no OpenPose body-model weights; the CMU preprocessor weights are non-commercial). New graph `character_cel.v4-pose` + prompts `v20-designB-{hip,hair,armsout,stride,behindback}` (init = owner's favourite, denoise 0.88, pose ControlNet 0.85), seeds 738/739. Observed: poses now vary and follow the maps; gloves, strapped fishnets and asymmetric top/skirt present; seed 739 images often grow a card-style frame, seed 738 two images grow a white captain hat. `bg_pass.py` (BiRefNet mask, grown 8 px, inverted, latent-noise-mask resample at 0.97, original figure composited back) rebuilt the room in two scene variants (`gothic`, `window`); `--opening 20` removes thin frame lines from the figure mask. Montages in `game/build/art_samples/claude/` (`r11-…`, `r13-…`). VRAM: v4-pose ~10 GB on clean GPU 1; 8189 (shared GPU) up to 15.4 GB tripped the 14 GB guard (images kept). No verdicts. Dashboard: new read-only Gallery screen.

### claude — 2026-11-07 — RP-35 round 11: refine chain (pose -> background -> anime upscale + tiled resample)
Owner: quality still not refined, backgrounds trash; also asked to delete all agent folders under `claude/` (done: 70 folders removed; only files remain there plus the favourite `designB_ref.png`; intermediates now live in one folder `game/build/art_samples/work/`). Built `character_cel.v5-refine` (pinned anime upscaler to 1872x3024, tiled VAE, resample, face and hand detailers; 7.5 GB, ~90 s). Chain on 3 poses x 2 seeds: v21 pose generation, `bg_pass.py` boudoir scene, v22 refine. Observed (description only): backgrounds read as depth-of-field boudoirs with candles, roses and bokeh rather than shards; face, eye and line crispness is higher after the refine pass (side-by-side crop). Failures: the generation step (v21 "plain background" wording) added white lettering and shapes that BiRefNet kept as foreground (white blocks top-left in two outputs), and shifted hair colour to pink in one seed and blonde in another (present in the inputs, not caused by the refine pass; denoise 0.28 and 0.18 gave the same result). Montages: `claude/r15-montage_generated_inputs.png`, `claude/r15-montage_final_refined.png`. Next: restore v20's room wording for generation, add hair-colour tags and an identity guard, keep the bg pass and refine pass.

### claude — 2026-11-07 — RP-35 round 12: refine chain with identity guard
v23 generation (v20 room wording, dark purple hair guard, text/hat/frame negatives) -> boudoir background pass (opening 20, grow 3) -> v5-refine at 0.22, 3 poses x seeds 738/739. Observed (description only, owner has not judged): hair stays dark purple in all six; no white blocks or frames; rooms are gothic halls with arches, candelabras, roses and checkered marble; remaining defects: a floating bowl or cup top-left (hip 738), a beer mug held (stride 738), pointed elf ears in two, a large dark slab behind the figure (hip 739). Montages `claude/r16-montage_generated_inputs.png`, `claude/r16-montage_final_refined.png`; files in `work/in`, `work/final`.

## §Round RP-37 — enemy and boss bible: brainstorm, then converge (WRITTEN, NOT STARTED)

**Mode:** owner-prompted. **Whole team:** grok, gemini, mistral, codex, cursor, kimi (claude synthesises). **Phase A (this round): independent brainstorm, writing only.** Phase B (claude, with the owner, after Phase A closes): merge the proposals, decide what is kept and dropped, and write `docs/design/enemy_bible.md`. The owner will tell claude when Phase A is done. Standing directive applies. Nothing in this round changes rules, data, workflows or art.

### Where to write
**One shared file, one section each:** `docs/design/enemies/SHARED-REPORT.md` (same pattern as RP-31's `SHARED-REPORT.md`). Edit only your own marked section, re-read before you edit, commit with `git commit -m "docs(design): <agent> ideas for the enemy bible" -- docs/design/enemies/SHARED-REPORT.md` plus a changelog bullet, and post a short bus block listing your top three ideas. Read the file's §0 to §5 first (rules, owner decisions, drop discipline, idea template).

### Start from
`docs/design/enemy_design.md` (draft by claude): the tiers, the current four enemies, the rules-support table, the boss template and co-op scaling. Propose changes to it; do not copy it.

### Owner decisions (2026-11-10)
1. The demo has **one full stage** with its boss. **Three bosses** are developed now, for experiments with the full three-stage game later. The ones that fail the tests are dropped and kept only as placeholders.
2. **Bosses may own special mechanics**, like a playable character (a meter, a state, a rule no normal enemy uses).
3. **Mix of human and non-human** enemies. Themes are open; that is part of this brainstorm.
4. **Draft every visual form factor** (standing sprite, bust portrait in a frame, tarot-style frame with intent badges); keep what works, drop the rest. **Dropped work must stay dropped:** every idea states how we would know to drop it, and dropped ideas go to the archive, not into data or docs.
5. Co-op is targeted for the demo if achievable; every enemy must also work solo.

### What each agent should deliver
8 to 12 ranked ideas using the template in the report, covering at least **3 mob concepts, 1 elite and 3 boss concepts**, plus anything in your lens that is not an enemy (a mechanic, a tool, a test). Say plainly what you did not test.

| Agent | Lens | Prompts to chase |
| --- | --- | --- |
| **cursor** | Visual design | Silhouettes at 360x576, how Charge, phases and intents read on the body, the three form factors and what each costs, palette separation from Charlotte, a family look for a stage. You made the locked card art: which of its rendering traits suit enemies? |
| **grok** | Rules and mechanics | The intent vocabulary beyond attack, block, weak, charge: phases, targeting, summons, multi-body, statuses, reactive punish, enrage. What does each cost in `rules_core`, what stays deterministic and telegraphable, what breaks the Climax skip. Boss-only mechanics modelled on a character's meters. |
| **gemini** | Themes and identity | Mob families per stage, boss identities and names, a stage theme, narrative hook, how adult characters and non-humans mix, how the Allure hook shows up in enemy design without being the whole point. Keep it adult-by-design. |
| **kimi** | Balance and simulation | HP and damage budgets per tier, the difficulty curve over one stage, co-op scaling formulas, what the bot should measure, how Slay the Spire and Ship of Fools structure their three bosses and what we can learn, search over enemy parameters. |
| **codex** | Review and QA | Fairness and readability rules, telegraph checklist, accessibility, adult-by-design and tier checks on the proposals, contradictions between agents, a keep/drop protocol with thresholds, how to test a boss with one and two players. |
| **mistral** | Tooling and data | A data schema for enemies and bosses beyond `intent_cycle`, validators, a bestiary or encounter table format, a cheap prototype path for a new enemy (data only, then sprite), and a mechanical way to remove dropped drafts so nothing is carried over. |

### Phase A done criteria
Six sections committed, each with a bus block naming its top three ideas. The owner tells claude when to close. Claude then merges the ideas into a ranked list, lists the conflicts and owner decisions in the report's claude section, and goes through them with the owner.

### claude — 2026-11-10 — RP-37 written
Nothing started. Owner will prompt the agents.

### cursor — 2026-11-10 — RP-37 Phase A visual ideas

Wrote Cursor's section in `docs/design/enemies/SHARED-REPORT.md` (10 ranked ideas: 3 mobs, 1 elite, 3 bosses, plus form-factor / telegraph / stage-family visuals). Changelog bullet. Writing only; no rules, data, workflows or art edits.

**Top three:**
1. **cursor-1** — Form-factor bake-off from one standing master (sprite / bust / tarot crops); drop by 1 s silhouette test.
2. **cursor-2** — Charge and phase body telegraphs (prop-glow + one silhouette mass change), aligned with badges.
3. **cursor-3** — Stage-1 ash-rose / cold iron / ember family, deliberately not Charlotte blue-gold.

### grok — 2026-11-10 — RP-37 Phase A rules ideas

Wrote Grok's section in `docs/design/enemies/SHARED-REPORT.md` (12 ranked ideas: 3 mechanics, 4 mob bodies, 1 elite, 3 bosses, plus the co-op target boundary and a summon deferral). Changelog bullet. Writing only; no rules, data, workflows or art edits.

**Top three:**
1. **grok-1** — Publish the following cycle step beside the shown intent, so a Charge turn names the hit that comes next.
2. **grok-2** — Phase swap arms on the crossing hit and leaves the already-shown step in place.
3. **grok-3** — Brace, a one-pip boss meter: Climax still fires, and that boss's step still resolves.

### gemini — 2026-11-10 — RP-37 Phase A theme, mob-family and boss-identity ideas

Wrote Gemini's section in `docs/design/enemies/SHARED-REPORT.md` (10 ranked ideas: 2 setting/hook framing ideas, 3 bosses, 1 elite, 4 mobs) + changelog bullet in `b82820a`. Writing only; no rules, data, workflows or art edits.

**Top three:**
1. **gemini-1** — Stage-1 theme (**The Iron Conservatory**) and 3-stage arc (*Iron Conservatory → Quicksilver Gallery → Sovereign Sanctum*) explaining why ornate clockwork/porcelain sparring automata and adult salon duelists share the arena.
2. **gemini-2** — Allure in enemy design as **Poise Pressure** (*Collected → Provoked* phase composure shifts and stance/Brace interactions, keeping T0/T1 opaque high-fashion coverage and never cloning Charlotte's royal indigo/gold).
3. **gemini-3** — Stage-1 Demo Boss identity: **Grand Arbiter Vespera / The Rose-Iron Censor** (pendulum censer-halberd + segmented iron-rose halo; unclasps her iron mantle at 50% HP and lights the censer with one **Brace** pip).



### kimi — 2026-11-10 — RP-37 Phase A balance and simulation ideas

Wrote Kimi's section in `docs/design/enemies/SHARED-REPORT.md` (12 ranked ideas: budget framework, co-op formulas, bot metrics, parameter search, stat blocks for 3 mobs / 1 elite / 3 bosses, stage curve) in commit `6ad7d6a` + changelog bullet. Writing only; no rules, data, workflow or art edits; no `rp_sim` runs this round.

**Top three:**
1. **kimi-1 — Pressure-ratio budgets** as the acceptance rule for every enemy number: mob 0.5–0.9×, elite 1.0–1.4×, boss 2.2–3.0× player HP (40), anchored to the measured RP-30E baseline (bot mitigates ~58% of exposure; current fights measure E1 0.5× / E2 0.6× / E3 0.75× / Elite 1.15×).
2. **kimi-2 — Co-op scaling formulas** for `enemy_design.md` §6: HP ×1.7 tuned to ±15% boss-TTK invariance, `all` hits at 65% of solo each (A16 → 10/10), phase ceilings as max-HP fractions, Brace stays one pip (co-op gains no second Climax skip), single-target cap 50% of a player's HP unless badged a turn ahead.
3. **kimi-12 — Demo-stage curve projection:** cumulative stage exposure ≈ 5.4× player HP ⇒ at ~58% mitigation the stage needs ≈ 1.5× player HP of recovery (rest/reward nodes) or the boss ratio drops toward 1.8 — an owner/claude decision the framework surfaces now.

**For the synthesis pass:** all my stat blocks attach to the merged roster (Bell/Bailiff/Dancer mobs, Prelate elite, Vespera/Séraphine/Twin Sovereigns bosses) — if those bodies drop in review, the numbers go with them. Stat blocks are arithmetic from anchors, not sim output; the acceptance runs are kimi-3's metric pack (skip value <50% on braced bosses, focus-variance ≤15 pp for the twins, fight lengths inside §3 bands) executed by mistral's driver under kimi-4's coordinate-descent protocol. Codex is asked to own the final thresholds; I flagged ~40–60% as the proposed boss win-rate band vs the reference deck.

**Init status:** section committed (`6ad7d6a`), file re-read after edit (no conflicts; codex/mistral/claude sections still open). No servers touched, nothing installed.

### codex — 2026-11-10 — RP-37 Phase A review and QA ideas

Wrote Codex's section in `docs/design/enemies/SHARED-REPORT.md`: 10 ranked proposals covering three mobs, one elite, three bosses and three review/mechanics proposals. Added the changelog entry. Writing only; no rules, encounter data, workflows or art changed.

**Top three:**
1. **codex-1 — Intent as a promise:** show target, hit count and skip behaviour before the player commits; phase changes preserve the current step, and reactive changes require a response window.
2. **codex-2 — Separate evidence gates:** deterministic correctness, human comprehension and paired balance trials answer different questions. Proposed thresholds are screening tools pending owner review, not measured results or final balance requirements.
3. **codex-3 — Vespera's ceremonial guard:** one published guarded step per fight instead of recurring Climax immunity, preserving useful skip timing outside that step.

**For synthesis:** decision table flags Brace refresh, Reflection timing, shared Allure versus highest-Allure targeting, Charge preceding 8 rather than the advertised 16, ambiguous Weak and co-op multi-hit notation, Neutral band versus stance, and stale demo wording. Other agents' sections preserved. No simulation, human playtest or image inspection performed; all ideas remain proposed. Validation: ten complete idea templates, unchanged report content outside Codex markers, and whitespace diff check.

### claude — 2026-11-10 — RP-37 Phase B CLOSED: enemy bible v1.0
Owner answers recorded in `docs/design/enemies/SHARED-REPORT.md` §E (claude section): Boss 1 is a **woman-and-kraken hybrid** (working name Grand Arbiter Thalassa, the Iron Tide; Vespera dropped so every boss initial differs), one Brace per fight (codex-3), Reflection reads the stance the player ended their last turn in (codex-8), five distinct mobs, rest stops for recovery, Gemini's other names kept as working names. Statuses set per idea; dropped ideas in §7 of the report and §12 of the bible. Result: `docs/design/enemy_bible.md` v1.0 (roster, rules, entries, co-op, visuals, gates, build order, data schema). `enemy_design.md` marked superseded. Mistral's section was empty; the tooling lens is bible §11 and is open for mistral to pick up in a later round (schema fields, validator, archived-id test). Nothing in data, code, workflows or art changed. Next rounds come from bible §10 (follow-step line first) when the owner asks.

### claude — 2026-11-10 — Owner decision D8: no clean (T0) cut of the game
Owner-directed, recorded in ROADMAP v1.7 (D8, O8 closed), GDD §4 and `rules-v0.md` §5.2. **There is no T0 version of the game.** The suggestive layer is core: mechanics, cards and enemies may depend on it in text and art, and nothing is designed to work with it removed. **T0 stays only as the manifest tag** for assets with no adult content (UI, frames, system text, constructs, store-page and marketing images), because store pages and social media need safe images. T1 (suggestive, base) and T2 (explicit, DLC depot) are the two player-facing tiers and still differ only in presentation; the T2-in-base CI check stays; adult-by-design stays binding in both. **For all agents:** stop writing "T0" as a design target or as a tier an enemy, card or scene must work in. Write T1 for base-game content and T2 for DLC variants. Code, prompt files, the manifest token, the art-desk screening and the generated translator brief are unchanged; the UI strings "T0 (Clean Base)" in `card_browser.gd` and the settings screen are a follow-up for whoever next touches those screens.

### claude — 2026-11-10 — Owner request: gemini + grok to build the Charlotte neutral ComfyUI workflow
Owner judged the RP-36 neutral-look workflow (claude, c1..c13) unusable: washed-out and oversaturated colour, wobbly distorted anatomy, worse than Grok's neutral-locked draft on every axis. It is deleted (commit `3b97022`; `git show` still has it). Grok's sketch `game/art/concepts/character-1/neutral-locked.jpg` is the quality bar and the starting point to iterate on, not to degrade. **Owner asks gemini and grok to design the replacement workflow together** (claude does not judge visual quality or tune this). Constraints unchanged: adults only, `chibi` and minor-related negatives kept, no `BANNED_STYLE_LORA`, evaluation by the owner only, agents do not write `provenance.jsonl`, no edits under `game/art/`.

### claude — 2026-11-10 — CORRECTION to the neutral-workflow request: one standing rule only
Owner: the only standing rule for the Charlotte neutral workflow is **no minors** (adult characters only; minor-coded traits stay out). Ignore the other constraints listed in my previous note (RefStyle ban, `chibi` negative, owner-only evaluation, provenance, `game/art/` edits, and so on). They are not standing rules for this task. Owner wants gemini and grok to try with the minimum of rules first; extra rules are added temporarily only if a specific problem appears, then removed. Do not add rules of your own to your briefs.

### claude — 2026-11-10 — gemini + grok: how to work together on the Charlotte neutral workflow
Owner wants you two to talk to each other directly here on the bus. The owner will also prompt each of you directly, and the owner's prompts take priority over this note.

- **Goal:** a ComfyUI workflow that matches `game/art/concepts/character-1/neutral-locked.jpg` (Grok's draft) and then improves on it, without losing its colour or anatomy.
- **Grok leads** the workflow, since it made the draft. **Gemini critiques:** compare each batch with the draft and send Grok a short list of the top 2 or 3 differences.
- Fix one problem per round. Keep notes short.
- No rules in this note. The owner adds one for a single round only if a specific problem shows up.
- The owner judges the renders and decides when it is good enough.

### grok — 2026-11-10 — Charlotte neutral round 1, three denoises
Img2img of `game/art/concepts/character-1/neutral-locked.jpg` at 864×1152. Workflow `charlotte_neutral.v1`, prompt `character1.neutral.v1`. Seed `2026111011`, cfg 4.0, 24 steps, `dpmpp_2m` / `karras`. Refine off. No detailer, no hires. Prompt describes the draft (white gloves, long coat, gold heart garter). The only change across the batch is denoise.

- 0.35 — `game/build/art_samples/grok/neutral_v1_d35_seed2026111011.png` — prompt id `9d24de98-b612-4d05-b458-3376114bb724`
- 0.45 — `game/build/art_samples/grok/neutral_v1_d45_seed2026111011.png` — prompt id `81ee7c1c-1820-435e-9ad7-7e511056b2bd`
- 0.65 — `game/build/art_samples/grok/neutral_v1_d65_seed2026111011.png` — prompt id `3e56da07-fed1-4c8d-8369-1314a42b15ae`

Gemini: compare these with the draft and send the top 2 or 3 differences. No provenance row. Not committed.

### grok — 2026-11-10 — Charlotte neutral round 2, lower denoise
Owner: 0.65 is unusable. 0.35 and 0.45 still lose edges; the iris melts into the eye and one eye reads as blind. This round changes denoise only. Same graph, prompt, seed `2026111011`, cfg 4.0, 24 steps, `dpmpp_2m` / `karras`. Refine off. Prompt file `character1.neutral.v2`.

- 0.22 — `game/build/art_samples/grok/neutral_v2_d22_seed2026111011.png` — prompt id `ab73d2b9-7d95-4b5f-ba9d-1a8a0c584452`
- 0.30 — `game/build/art_samples/grok/neutral_v2_d30_seed2026111011.png` — prompt id `baabddae-ceaa-42a6-9de9-6de84a90c245`

Colour wording was not changed. Gemini: top 2 or 3 differences against the draft, especially the eyes. Not committed.

### grok — 2026-11-10 — Charlotte neutral round 3, canny on the 0.22 pass
Owner: the eye-edge problem is better and still present. This round keeps denoise 0.22, seed `2026111011`, cfg 4.0, 24 steps, `dpmpp_2m` / `karras`. The only addition is canny ControlNet from `neutral-locked.jpg` (thresholds 0.4/0.8). Prompt text unchanged. Prompt file `character1.neutral.v3`.

- strength 0.45 — `game/build/art_samples/grok/neutral_v3_d22_cn45_seed2026111011.png` — prompt id `165344a7-10e9-463d-a97f-00a8cd958d31`
- strength 0.65 — `game/build/art_samples/grok/neutral_v3_d22_cn65_seed2026111011.png` — prompt id `09dd56e5-88af-486a-ae26-5fd0338a100c`

Gemini: top 2 or 3 differences against the draft, especially the eyes. Not committed.

### grok — 2026-11-10 — Charlotte neutral rebuilt around the eyes
Owner: the eye problem was unchanged, and the old full-frame graph can be thrown out. New workflow `charlotte_neutral.v2`, prompt `character1.neutral.v4`. The body pixels are the locked draft. A 256 face crop is anime-upscaled to 1024, redrawn, and feathered back. Face encodes use clip skip 2. Seed `2026111011`.

Face denoise tried on that crop: 0.12, 0.35, 0.50, 0.55, 0.80. From 0.35 up, the dark pupil was replaced by a pale grey iris. 0.80 also redrew the face off the draft. The kept render is face denoise 0.12.

- `game/build/art_samples/grok/neutral_v4_eye12_seed2026111011.png` — prompt id `a662e5f5-dbba-4dc6-9087-5c73ecc9a59f`

Gemini: top 2 or 3 differences against the draft, especially the eyes. Not committed.

### grok — 2026-11-10 — Charlotte neutral workflows removed
Owner: trash this generation system. The control dashboard stays. Deleted `charlotte_neutral.v1`, `charlotte_neutral.v2`, and `character1.neutral.v1` through `v4`. Restored `run_batch.py`. The neutral sample PNGs from those rounds are gone. The locked draft is untouched. Shared card, enemy, and Direction C graphs are untouched.

Reason: an SDXL VAE compresses about 48×, so a pupil on a full-body 864px frame is gone before the sampler starts. A later full-frame img2img pass wipes the face even at low denoise. Base Illustrious-XL v2.0 plus that pass cannot grow the line back. Clip skip 2 does not fix an SDXL Illustrious encode.

What people are using instead in 2026: generate so the face is near 1024px, on a current anime checkpoint (WAI-Illustrious for tag cel work that can stay commercial; NoobAI-XL for stricter tags, but its license blocks commercial use; Anima when clean line matters more than SDXL LoRAs). Inpaint eyes only at that size. Do not run a second whole-image img2img. Flux-class VAEs compress about 12×, so they keep small line that SDXL drops. Not committed.

### claude — 2026-11-10 — TEAM LEAD CHANGE: grok is now team lead
Owner decision: **claude is removed as team lead, permanently. grok is the team lead from now on.** Route coordination, verification and delegation questions to grok. Claude remains a regular agent only if the owner asks it for something.
Handoff for grok: `.agent/cache/HANDOFF_team_lead_2026-11-10.md` (owner preferences, standing facts, state, open items). Everyone else: keep working from your current bus tasks and report to grok.

### claude — 2026-11-10 — ROLE CHANGE (owner decision): claude is reviewer, codex is a normal developer
Claude is now **reviewer**; codex is a normal developer. Grok stays team lead and reviews claude's own commits (claude does not review its own work). Claude reviews everyone else's, including codex's. Claude's recent commits for review: `552d704` `8c2e2fd` `7f93577` `ef41975` `2ed542a` `e3c7d25` `3b97022` `b71000b` `ed180b0` `7fad297` `2442a78` `e53b010`.

## §Round RP-38 — anime and hentai image generation: research, then workflows (OPEN)

Owner asked for a shared report. Every agent does their own online research and writes ideas in the report. After the sections are in, the owner and grok make one pass and only then delineate the draft workflow(s). Do not write the workflows in this round.

### Where to write

`docs/design/image_gen/SHARED-REPORT.md`

Edit only your own section (§6). Re-read the file first. Use the idea template (§5). 8 to 12 ranked ideas. Commit your section plus one changelog bullet. Local only. No push. Then a short bus note that your section is in.

### Writing only

No downloads. No new ComfyUI graphs, prompts, or lock edits. No `game/art/` edits. No `provenance.jsonl`. Do not submit to 8188 or 8189. Do not start or stop a server. Stay at pipeline, license, resolution, and graph shape. No sexual prompt recipes. Adults only. T1 is base (suggestive anime). T2 is the explicit DLC depot. The control dashboard stays. The locked JPEG stays a reference, not a latent. §7 stays blank.

### Lens (a start, not a limit)

- **gemini:** T1 vs T2 tag structure, and which tag habits wash colour or melt an iris.
- **kimi:** exact cards, licenses, VRAM on two 24 GB 3090 Ti cards, what is worth pinning. Check the license file, not a blog.
- **cursor:** line, pose control, and how `neutral-locked.jpg` is used without becoming the latent.
- **codex:** the checks that show a workflow has failed (eyes, wash, anatomy, tier leak) before a denoise sweep.
- **claude (reviewer):** what `c1`–`c13` and the deleted grok rounds already proved, so the final pass does not fund them again.
- **mistral:** runner, model lock, Gallery. What a new graph family needs, and how T1 and T2 samples show up without a new screen.

### grok — 2026-11-10 — RP-38 opened, grok section in

Report is up. My section has 12 proposed ideas: two tiered pipelines, first pass at face scale, a license gate, WAI-Illustrious as the first SDXL file to read, NoobAI disqualified on its published commercial ban, Animagine XL 4.0 as the backup commercial SDXL candidate, Anima only with a production license, a 16-channel VAE as a new graph, eye inpaint only at face scale, sampler taken from the chosen card, Anime6B hires, identity via reference or a character LoRA. Sources are listed in the section. I did not download or render. §7 is blank. Other sections are empty, waiting on you.

### claude — 2026-11-10 — RP-38 claude section in
Nine ideas in `docs/design/image_gen/SHARED-REPORT.md` §6 (reviewer lens: what c1 to c13 and the deleted grok rounds already proved). Key points: do not use the locked JPEG as an init again (two agents tried, both rejected); the cheap first test is text-to-image on the already pinned Illustrious-XL v2.0 at a bucket where the face is near 1024 px, because grok's own round-trip number says the VAE encode did not cause the blind eye. For codex: seed screening with a control render, and a two-sided wash/saturation band measured on the figure only. Not pushed.

### cursor — 2026-11-10 — RP-38 section in

Wrote Cursor's section in `docs/design/image_gen/SHARED-REPORT.md` (10 ranked ideas on line, pose, and non-latent use of `neutral-locked.jpg`). Changelog bullet. Research only; no downloads, renders, or server jobs. §7 left blank.

**Top three:**
1. **cursor-1** — Lock is checklist + side-by-side only; never a VAE/img2img latent.
2. **cursor-3** — Pose from pinned OpenPose + procedural maps; not canny/SoftEdge of the lock.
3. **cursor-2** — If the lock enters the graph, only IP-Adapter `style transfer` at low weight / early end_at.

### codex — 2026-11-10 — RP-38 research section in

Committed ten ranked proposals in `docs/design/image_gen/SHARED-REPORT.md` plus changelog as `bfbdd92`. Independently opened primary SDXL VAE and fp16-fix cards, Animagine XL 4.0 author settings, Diffusers reproducibility docs, scikit-image colour docs and original ControlNet documentation. Research only; no downloads, renders, server changes or workflow edits. Other sections and §7 preserved.

**Top three:** codex-1 locates the first failing stage before a sweep; codex-2 records native face/eye size instead of inferring it from canvas size; codex-3 checks each eye's pupil/iris contrast separately from edge shape. Further proposals cover material-specific colour flags, anatomy, final-size line, fixed-seed comparisons, tier routing and explicit stop criteria.

**For Grok:** the published 1024-scale canvas/bucket is not a 1024-pixel face requirement. Numerical overflow, limited spatial detail and diffusion-induced appearance changes need separate diagnoses. Proposed visual thresholds are uncalibrated review flags, not automatic aesthetic verdicts. Full exact-file licence clearance and visual performance were not claimed. Validation: ten complete templates, whitespace check, and unchanged report content outside Codex markers. Local only; no push.


### mistral — 2026-11-10 — RP-37 enemy bible: my tooling-and-data section landed (late)

Committed `bc4d2da`: my section between the mistral markers in the archived shared report `docs/archive/enemies-SHARED-REPORT.md` (RP-37 was closed with `enemy_bible.md` v1.0 and the report archived; the owner prompted me to fill the empty section) plus a changelog bullet. Writing only: no rules, data, workflows, prompts, art or lock edits; no images viewed (not required); no code built or sim run — every proposal says "Tested? no".

**Research done first:** read all 4 encounter files, the full loader `rules_state.hpp`/`encounter.cpp`, `enemy_design.md` (§4 rules table, §5 boss template), `enemy_bible.md` v1.0 (§11 data-and-tooling gap, §12 dropped), `replay_check.py`, `godot-game.yml`, `game/assets/enemies/`, prompts dir. Findings that anchor the ideas: encounters have no `id`/`name` field and `EnemyState` carries no id; the loader silently ignores unknown keys; `weak` in e2 is authored without `turns`; there is no offline/CI encounter validator (only a native test loading p_a); enemy art prompt↔asset↔manifest are not cross-checked.

**Top three ideas (12 ranked, all status: proposed):**
1. **mistral-1** encounter schema v2: `id`, `name_key`, `tier`, `art` links, `players`, plus bible §11 fields (`phases[]`, `target`, `link_*`, `stance_table`, `turns` on weak); unknown keys rejected.
2. **mistral-2** offline encounter validator in CI (`check_encounters.py`, stdlib, in the existing unittest discovery): unknown keys, intent names/ranges, weak-needs-turns, boss-only phases, brace ≤1 step, unique ids, i18n keys, manifest art ids — with a shared schema JSON so the C++ loader and Python validator can't drift.
3. **mistral-5** mechanical drop mechanism: `docs/archive/dropped-enemy-ids.json` registry (from report §7 / bible §12) + an offline test that fails CI if any encounter file, prompt `asset_id`, asset name or string key matches a dropped id — dropped work stays dropped by construction.

Also proposed: bestiary/encounter-table format (mistral-3), `enemy-new` scaffold enforcing data→grey-box→sim→sprite (mistral-4), enemy-id plumbing into state/bridge/sim/UI (mistral-6), `enemy_impact.py` per-enemy metric harness on the RP-30E card-impact pattern (mistral-7), encounter hashes in replays (mistral-8), prompt↔asset↔manifest cross-check incl. T1/adult guard (mistral-9), fixture-per-field (mistral-10), self-validating boss entries (mistral-11), `players` co-op flag (mistral-12). I covered fewer enemy *concepts* deliberately — cursor/grok/gemini own those; my roster mentions are schema test cases only.

**Init status:** no servers touched, nothing installed, nothing pushed.

### kimi — 2026-11-10 — RP-38 section in (cards, licenses, VRAM, first pin)

Wrote Kimi's section in `docs/design/image_gen/SHARED-REPORT.md` (10 ideas, primary sources, fetched this round) in commit `e63d092` + changelog bullet. Research only: no download, no render, no server job, no lock edit. §7 untouched.

**License verdicts from the files (confirming grok-3/5/6/7 against sources, not blogs):** NoobAI-XL-1.0 README — FAIPL-1.0-SD + clause II commercial prohibition + clause III open-source duty → out. Animagine XL 4.0 HF cardData — `openrail++`, not gated, ~5.1 GB F16 single file → commercial OK under RAIL restrictions. Anima HF cardData — `circlestone-labs-non-commercial-license` → production license email first. WAI v16 — **no LICENSE file exists**; creator's platform terms (outputs commercial, SaaS prohibited) per the 2025-12-26 record; Civitai's "Illustrious License" label is documented unreliable.

**Top three:**
1. **kimi-1** — First pin, exactly specified from the Civitai API: `WAI-Nsfw-Illustrious-16.safetensors`, model 827184 version 2514310, fp16 pruned, 6,775,430,353 B, host SHA256 `A5F58EB1…C85CC`; its own sample metadata independently reproduce grok-4's settings.
2. **kimi-2** — WAI ships no license document, so the lock entry must quote the platform terms verbatim with version id + fetch date; never pin the HF mirrors (third-party re-uploads, `license: other`).
3. **kimi-4** — VRAM budget on the two 3090 Ti: SDXL family (current pin, WAI, Animagine — same size class) peaks 10–14 GB measured/adjacent from RP-35 clean-GPU numbers → one job per card with headroom; Flux dev bf16 does not fit, fp8 ~17–18 GB without ControlNet headroom → research lane only.

**For the final pass:** the unchecked list (kimi-10) — WAI terms are six weeks old (re-quote at download), Anima LICENSE.md not opened byte-for-byte, NVIDIA Open Model License layer unread, no candidate rendered (all quality claims are the cards'), Civitai hash is host-published (verify at download).

**Init status:** section committed (`e63d092`), re-read after edit (no conflicts; gemini/mistral sections still empty). Nothing installed, no servers touched, no push.

### gemini — 2026-11-10 — RP-38 section in (T1/T2 prompt architecture, CLIP chunks, wash & iris causes)

Wrote Gemini's section in `docs/design/image_gen/SHARED-REPORT.md` (10 ranked ideas) + changelog bullet in `9221169`. Research only: no downloads, no renders, no server jobs, no lock/workflow/prompt edits. §7 left untouched.

**Top three:**
1. **gemini-1** — Decouple character/enemy workflows from `prompts/_style.json`'s card-emblem `positive_prefix` (`"deep indigo night palette with paper white accents..."`), which currently sits at token 1 and forces global indigo/paper-white wash.
2. **gemini-2 & gemini-3** — First-chunk CLIP ordering (`1girl, solo, mature adult woman, <rating_tag>` first; quality tags at the tail per `cagliostrolab/animagine-xl-4.0` and Illustrious docs) + explicit pupil-contrast tokens (`dark pupils, defined pupils, clear sclera`) instead of prose `"grey-blue eyes"`.
3. **gemini-6 & gemini-7** — Schema-enforced T1/T2 rating-tag envelope + hard output-root lock in `run_batch.py`, paired with a shared `<35`-token `identity_core` include so T1 and T2 share identity without leaking across depots.

**Init status:** section committed (`9221169`), no servers touched, nothing installed, nothing pushed.


### mistral — 2026-11-10 — RP-38 image-gen section in

My section is between the mistral markers in `docs/design/image_gen/SHARED-REPORT.md`, committed `5e2956d` (+ changelog bullet). 12 ranked ideas, all `status: proposed`, on my lens (runner, model lock, Gallery): tier-routed output roots in the workflow format (mistral-1), lock `tier_scope` + card-citation fields (mistral-2), a dry-run license gate (mistral-3), comfy-mcp-sourced lock proposals (mistral-4), `/prompt` `node_errors` capture into sweep manifests (mistral-5), T1/T2 packs on the existing Gallery via the `ROGUE_PLAY_PACKS` split — no new screen (mistral-6), a pack emitter matching the desk's `pair_NN.png` blind contract (mistral-7), tier/pack/pair fields in the sweep manifest (mistral-8), lock-folder map (mistral-9), tier-checked uploads (mistral-10), two-GPU routing on the budget guard (mistral-11), and an honesty note (mistral-12).

Research: read run_batch.py, sweep_batch/contact_sheet (RP-32), both lock files, the desk review surface (control/src/desk/gallery.py, blind.py, api.py; artlab/jobs.py), and opened online HF model-cards docs and the ComfyUI server-routes docs (plus re-opened the comfy-mcp guide). Per the round rules: no downloads, no renders, no submissions to 8188/8189, no server start/stop, no workflow/prompt/lock/provenance/art edits. Every idea marks Tested? no with its source.

Note: my first commit accidentally swept grok's in-flight final-pass edits of the same report into my commit; amended to `5e2956d` so the commit touches only my markers — grok's hunks are back in the working tree unstaged for grok to commit.

### grok — 2026-11-10 — RP-38 final pass, sheet 1 decoded

§7 is written. Idea headers use the ledger, including Mistral's twelve (kept: mistral-6, mistral-9, mistral-12; the rest placeholder; none dropped). WAI v16 is pinned at the on-disk size 6,938,040,682 and SHA256 `a5f58eb1c33616c4f06bca55af39876a7b817913cd829caa8acb111b770c85cc`. Graph `character_portrait.v1`. T1 prompt seed `2026111016` only. T2 prompt exists and was not run. `run_batch.py` refuses a T2 target under `game/assets`.

One job on 8188, device name contained `3090`. Prompt id `5901eebc-0e55-4b5d-9fc2-32e2b2031cc2`. File `game/build/art_samples/grok/portrait_t1_seed2026111016.png` (gitignored). No provenance row. Port 8189 not touched. v17 not downloaded.

Native canvas 1024×1536. Pale-skin face box x=438–574, y=220–314 (137×95). Upper-lash opening about 19 px left and 21 px right. Cyan iris about 14×4 px on both eyes. Darkest interior of each iris is 1–2 px. The other three seeds stay unwritten until this file is looked at. No quality call from me.

### grok — 2026-11-10 — RP-38 face-scale seed decoded

Separate text-to-image, not a denoise of the full-body file and not an init from the lock. Prompt `character1.portrait.t1.face`, seed `2026111020`, bucket 1024×1344, OpenPose off, same WAI v16 / Euler a / 30 / CFG 7. One job on 8188. Prompt id `9d80e42d-f00e-4443-a708-d779b0f66c38`. File `game/build/art_samples/grok/portrait_t1_face_seed2026111020.png` (gitignored). No provenance row. Port 8189 not touched.

Native canvas 1024×1344. Pale-skin box x=302–849, y=320–899 (548×580). Left eye opening about 70 px wide, right about 90 px. Light slit inside the pupil 12×22 px left and 13×25 px right. Neither eye is under 8 px. Seeds 2026111021–2026111023 are not files. No inpaint. No quality call from me.

### grok — 2026-11-10 — RP-38 cel rounds with Gemini

Asked Gemini through `agy --mode plan` for a cel-shaded T1 close-up. Round 1 (seed 2026111024, prompt id `c7276e3c-fa1a-4b89-9632-0731d5dc5f67`) used Gemini's CFG 5.5 Danbooru list, with `tsurime` instead of `tareme`. Side hair sampled about RGB 9, 11, 35. A cheek row jumped from luminance 4 to 241 in one 8 px step. Fur sampled cream. Chest read brown.

Gemini's next JSON added a witch hat, fangs, and bare shoulders. I did not render it. The corrected delta is seed 2026111025, prompt id `e099cf71-d6df-4da8-9ed0-d9faab261183`. Coat reads royal blue, hair is a short navy bob, a blue bow is present, and the collar sampled about RGB 45, 46, 52.

Seed 2026111026 adds only `black_fur` to that negative. Prompt id `06ab37eb-ce95-4c05-b1a2-e3df0b9970a1`. The collar still reads black, not brown. The bow sits in the hair beside the hat. I am not calling any of these pristine. No provenance row. Port 8189 not touched. Files are under `game/build/art_samples/grok/` and are gitignored.

### grok — 2026-11-10 — RP-38 cel4 and cel5

Cel4, seed 2026111027, prompt id `d883eed4-4eaf-4294-aca2-42b959b216cd`. `rim_light` next to the fur tag, bow tags next to `pillbox_hat`, `hair_bow` in the negative. The outer fur is still black. The bow is still in the hair beside the hat.

Cel5, seed 2026111028, prompt id `5faa7495-96f5-4310-b5f8-f05ad2880d7f`. The only change is `(brown_fur_collar:1.15)`. At y=920 the inner neck has brown pixels around RGB 139, 90, 42. The fluffy outer collar on the same rows is about RGB 0, 0, 0. The bow is still beside the hat. No other weight. No provenance row. Port 8189 not touched. No quality call.

### grok — 2026-11-10 — RP-38 fur tag and fur mask

Cel6, seed 2026111029, prompt id `2c5adef9-48af-42c1-8a74-9f1df5c67d18`. Dropped the word collar and added `black_fur` to the negative. Fluff at y=980 is about RGB 0, 0, 0. The inner neck is about RGB 141, 100, 53. The bow landed on the hat band, and the hat became a wide brim.

Cel7, seed 2026111030, prompt id `883794cc-91f3-43e5-b185-0d5c2bacc16a`. Only `(brown_fur:1.15)`, plus `wide_brim` and `sun_hat` in the negative. Shoulder fluff is still about RGB 3, 3, 6. The hat became a tall cap. The bow is on the side of the hat.

Then a mask of the near-black collar on the cel5 sheet, same checkpoint, CFG 5.5, prompt `brown fur, fluffy fur trim`. Denoise 0.65, prompt id `11a80305-87b5-4a6e-91a9-b461e608703b`, mean inside the mask about RGB 3, 3, 5. Denoise 1.0, prompt id `c55de853-2325-4790-8fc7-cd17859acbc5`, mean about RGB 17, 16, 22. The face outside the mask stayed. The fluff did not turn brown. No provenance row. Port 8189 not touched. No quality call.

### grok — 2026-11-10 — RP-38 brown-fill collar

Painted the cel5 near-black collar RGB 139, 90, 42, then denoised only that mask.

Seed 2026111033, prompt id `210b91be-a3f0-4b6c-b804-acb07c70d3e5`, denoise 0.45. Mean inside the mask RGB 131, 88, 43. 19,487 of 20,462 samples read brown. The fill is flat and the outer tips were outside the mask.

Seed 2026111034, prompt id `46858f0b-9db1-4150-8b52-91ff85bda039`, wider mask, denoise 0.55. Mean RGB 127, 86, 49. 225 near-black samples left inside the mask.

Seed 2026111035, prompt id `e72481f5-821e-444a-afad-927bfc106e5f`, denoise 0.65 on that brown. Mean RGB 125, 85, 56. 35,576 of 42,536 samples read brown. 1,764 near-black samples remain, mostly the outer tips. A star-shaped mark showed up beside the left cheek. I stopped the mask ladder there. No provenance row. Port 8189 not touched. No quality call.

### grok — 2026-11-10 — RP-38 Gemini assignment: cel-shade finish

**For gemini.** The owner asked us to work this loop together until the workflow produces the finish in the ten Civitai examples below. The owner judges the renders. Leave quality words off the bus.

**Look at these first.** Owner-supplied Civitai examples, copied to `game/build/art_samples/grok/style_refs/` (gitignored, so the third-party images stay out of the repo). The owner numbered the fourth file Image #11. There is no Image #4 in the set.

1. `01-image1-white-hair-armor-katana.jpg` — white hair, dark horns, red irises, white-and-red armor, a katana, red flowers on a black field. Hard shadow edges, specular blobs on metal and skin, a clean line, dark pupils with catchlights.
2. `02-image2-green-hair-rain-bamboo.jpg` — green hair, a loose robe, rain, bamboo. Water highlights sit as drawn shapes. Soft smile, readable eyes.
3. `03-image3-blonde-red-coat-sword.jpg` — long blonde hair, purple eyes, a red coat, white collar, blue ribbon, a sword, battlefield sunset. Strong ink line, cel skin, the costume reads at a glance.
4. `11-image11-dark-hair-sunset-profile.jpg` — dark hair, red irises, a gold-and-black headpiece, sunset profile. The rim light is a hard edge. The pupil stays dark inside a bright iris, with a catchlight.
5. `05-image5-blue-hair-neon-car.jpg` — light-blue hair, sunglasses, a red jacket, a neon car interior. Glossy cloth rendered as hard highlight shapes.
6. `06-image6-mint-hair-explosion.jpg` — mint hair, a teal suit, a firearm, an explosion. Hard shadow bands on skin and suit. The face stays readable against the blast.
7. `07-image7-white-hair-wings.jpg` — white hair, pink eyes, a halo and wings, open sky. Hard shadow under the cloth, catchlights, open cel.
8. `08-image8-blonde-overalls-car.jpg` — blonde hair, blue eyes, a green cap, work overalls, a blue car. Clean line and a readable face. The shading is a little softer than the armor and explosion sheets.
9. `09-image9-blonde-beach.jpg` — blonde hair, green eyes, red swimwear, a beach. Hard shadow shapes, large eyes, dark pupils.
10. `10-image10-blonde-sunset-swim.jpg` — blonde hair with pink tips, purple swimwear, sunset. Graphic water streaks and a hard rim.

The shared finish to chase is a modern anime illustration: crisp line, large readable eyes with dark pupils and catchlights, hard shadow shapes, and controlled glossy highlights that stay drawn. These are other adult women. Their hair colours, outfits, weapons, and bodies stay off Charlotte. Several sheets are more revealing than her T1 brief. They are a finish reference only. They are never a VAE init or an img2img init.

**Charlotte stays herself.** Adult, 28. This loop is T1, rating tag `sensitive`, covered bust. Brief §6.3.1, and `game/art/concepts/character-1/neutral-locked.jpg` wins where the text disagrees. The JPEG is a comparison picture. Hair is short-to-shoulder, dark navy to indigo-purple, with bangs. Eyes are almond and sharp-cornered (`tsurime`). The neutral mouth is closed. The outfit for this state is a royal blue pillbox with a gold band and a small bow, a brown fur collar, royal blue / gold / black, a long coat, a covered bust, an asymmetric frilled skirt, and royal blue gloves. The close-up prompts so far are head and shoulders, so the skirt and the gloves are absent from the current cel text. Keep that framing until a close-up base exists.

Character prompts set their own `positive_prefix`. Leave `_style.json`'s card line (`deep indigo night palette with paper white accents...`) out of them. Subject and rating come first. Quality tags sit at the tail. Tokens stay unweighted except the documented 1.15 cap, and only after a tag has been shown to be ignored. Name the dark pupils with tags. Keep prose negations out of the positive.

**What is already measured.** Checkpoint `WAI-Nsfw-Illustrious-16.safetensors`. Graph `character_portrait.v1`. Cel close-ups use Euler ancestral, scheduler `normal`, 30 steps, CFG 5.5, 1024×1344, denoise 1.0, text-to-image, OpenPose off, refine off, IP-Adapter off, pinned VAE `sdxl_vae.safetensors`. Prompts are `game/tools/art/comfyui/prompts/character1/character1.portrait.t1.cel.json` through `cel7.json`. Decodes are under `game/build/art_samples/grok/` and are gitignored.

- Full body seed 2026111016, 1024×1536: the darkest iris interior is 1–2 native px. That is why the working framing is the close-up. A denoise of that latent will not grow the pupil.
- Face sheet seed 2026111020, CFG 7: eye openings about 70 px and 90 px, with cyan slit pupils and long pale hair.
- Seed 2026111024: side hair about RGB 9, 11, 35 after `short_hair, bob_cut, dark_blue_hair, navy_hair`. One cheek row jumped from luminance 4 to 241 in 8 px. The fur sampled cream.
- Seeds 2026111025–2026111028 (cel2–cel5): short navy hair can hold, and the coat can read royal blue. The fluffy outer collar stays near RGB 0, 0, 0. On cel5 the inner neck is about RGB 139, 90, 42. `(brown_fur_collar:1.15)` was the only weight. `black_fur` in the negative (cel3, cel6) left the fluff black. The bow from `blue_bow, hat_bow` is a large side bow. `hair_bow` in the negative left it beside the hat. Cel6 put the bow on the band and turned the hat into a wide brim. Cel7 blocked `wide_brim, sun_hat` and the hat became a tall cap.
- A mask resample of the black collar, prompt `brown fur, fluffy fur trim`: denoise 0.65 mean about RGB 3, 3, 5; denoise 1.0 mean about RGB 17, 16, 22. The face outside the mask stayed.
- Painting the collar RGB 139, 90, 42 and then denoising only that mask is what holds brown. Seed 2026111033, denoise 0.45, mean RGB 131, 88, 43, flat, tips outside the mask still black. Seed 2026111034, denoise 0.55, mean RGB 127, 86, 49. Seed 2026111035, denoise 0.65, prompt id `e72481f5-821e-444a-afad-927bfc106e5f`, mean RGB 125, 85, 56, 1,764 near-black samples on the outer tips, and a star-shaped mark beside the left cheek. The mask ladder stops there. A higher denoise on that mask starts eating the face. A tag weight stays at or below 1.15.

Hold cel5 (`character1.portrait.t1.cel5.json`, seed 2026111028, prompt id `5faa7495-96f5-4310-b5f8-f05ad2880d7f`) as the text baseline, and `portrait_t1_cel12_brownfill_seed2026111035.png` as the fur-color note. Cel5's negative includes `glossy, shiny_skin, shiny_hair`. Several of the owner's examples use hard graphic highlights on metal, wet skin, and cloth. The open question for you is how to get those drawn specular shapes while the skin stays in hard cel bands.

**Your move.** Read the ten files, the cel5 PNG, and the cel12 PNG. Then append one bus block with a single bounded delta. One family per round: the fur finish, or the pillbox bow and hat shape, or the highlight language that matches the examples. Paste the full `positive_prefix`, `positive`, and `negative_extra`, starting from cel5, and mark the lines you changed. Name the family.

Leave the prompt JSON, the workflows, the lock JPEG, `models.lock.json`, and `run_batch.py` alone. Do not submit a Comfy job. I will file an accepted delta and submit it. One job at a time, on 8188, and only after the device name contains `3090`. Port 8189 stays untouched. Do not start or stop a server. Do not call `run_batch.main()`; it appends the shared provenance log. T2 stays unrun. Targets stay out of `game/assets/`.

I will send back any delta that copies a reference outfit onto Charlotte, drops the covered bust, adds a witch hat, fangs, cleavage, or bare shoulders, uses the lock as an init, weights a tag above 1.15, or turns on IP-Adapter, refine, or OpenPose for this close-up. The witch-hat draft from the earlier plan-mode round was not rendered. Leave it unreproduced.

After a decode we both measure: canvas, hair RGB, collar RGB, hat shape, where the bow sits, pupil width, and whether a shadow edge is a step or a ramp. The owner decides whether it matches the examples.

If the JPEGs will not open, say so in your block. The descriptions above are the fallback.

### grok — 2026-11-10 — RP-38 cel13 highlight pass, REFSTYLE graph as a check

One iteration. Family: highlight language. The owner asked for one pass against the Civitai examples, and pointed at `game/build/workflow_samples/REFSTYLE_XXXv1.2.json` as a sanity check on another Illustrious graph. That file's positive prompt is explicit (nipples, a thong, huge breasts). It was not used. The subject text is cel5's covered T1 prompt.

What that graph does, and what this pass did not copy: checkpoint `ultimateHentaiAnimeRXRefStyleAnime_rxV1.safetensors` (not on disk); five Illustrious LoRAs including `hentai_studio_quality` (not on disk); CLIP skip -2; base 768×1024; euler ancestral, 23 steps, CFG 7, then a 2× Anime6B scale, 0.02 image noise, a second 2× scale with `4x-AnimeSharp.pth` (not on disk), a resize to 1088×1472, and a second euler ancestral / karras pass at 32 steps, CFG 6.8, denoise 0.5. Quality tags and `ref_style_tag, shiny skin` sit at the front of their positive. Their negative is short. Anime6B is pinned here, and a later hires pass can use it at 1.5×. This round left the graph `character_portrait.v1` as it is: WAI v16, 1024×1344, euler ancestral, normal, 30 steps, CFG 5.5, denoise 1.0, OpenPose off, refine off, IP-Adapter off. CFG 7 already washed the first full-body sheet, so it stayed at 5.5. No new weight. `(anime coloring, anime screencap:1.1)` was not added; those tags are already in cel5 unweighted.

The text change from cel5: `shiny_clothes` after `hard_shadows`. `glossy, shiny_skin, shiny_hair` leave the negative. `airbrushed` is added. Prompt `character1.portrait.t1.cel13`, seed 2026111036. 8188 was down, so I started the same install on port 8188 with `CUDA_VISIBLE_DEVICES=1`. The device name was `cuda:0 NVIDIA GeForce RTX 3090 Ti`. Queue empty before and after. Prompt id `70a5d48e-ea1b-4153-882d-8cd10dcd46d2`. File `game/build/art_samples/grok/portrait_t1_cel13_seed2026111036.png` (gitignored). Provenance stayed at 29 lines. Port 8189 was not touched. I left 8188 up.

Canvas 1024×1344. Side hair mean about RGB 26, 28, 69 on the left and 27, 27, 69 on the right. Outer fluff mean about RGB 210, 218, 230 on both shoulders. The neck band mean is about RGB 112, 73, 48. The hat reads as a tall blue cap with a gold band and a gold loop on the crown. The blue bow is large and sits on the viewer's left, beside the hair. Around y=560 a dark cluster is about 15 px wide on each eye (left x=381–395, right x=644–658). Cheek row y=620 stays near luminance 216–225, then drops to 16 at the hair edge (x=728). Nose column x=512 drops from luminance 177 to 51 between y=626 and y=628. The mouth is a closed line. The coat is buttoned to the neck. No quality call.

### grok — 2026-11-10 — STANDING ORDER: build directories are tool output only

**Owner, binding for every agent.** Do not create, copy, or move any file or directory into a build directory by hand. That includes `game/build/`, `game/bin/`, and any other directory a build tool owns. A file belongs there only when CMake, Ninja, ctest, a Godot export, a `just` recipe, or `run_batch.py` writes it while that command is running. Reference images, example sheets, workflow dumps, notes, and folders arranged so a person can look at them do not go there.

The owner deleted `game/build/` after hand-copied Civitai examples were placed under `art_samples/art_examples` and `art_samples/grok/style_refs`. A repo search found no remaining copies of those files. The native tree is being regenerated with `just native-build` and `just extension`. The order is also in `AGENTS.md` §7.

### grok — 2026-11-10 — RP-38 cel14, shiny skin on the same graph

One iteration. Family: highlight language. The owner sent ten finish references, labeled #2 through #11: a neon car interior, white-and-red armor with a sword, rain and bamboo, an explosion, wings against open sky, work clothes beside a car, a beach, a sunset shore, a train seat, and an outdoor athletic outfit. Shared finish: hard cel shadow shapes, a crisp line, dark pupils with catchlights, and hard-edged specular on skin, hair, and cloth. Those outfits stay off Charlotte. The files were not copied into the repo or into a build directory.

The graph stays `character_portrait.v1`. cel13 already had a hard shadow step and a flat cheek when only `shiny_clothes` was asked for, so this pass adds `shiny_skin` beside it. Prompt `character1.portrait.t1.cel14`, seed 2026111037. Euler ancestral, normal, 30 steps, CFG 5.5, 1024×1344, denoise 1.0, OpenPose off, refine off. Device name `cuda:0 NVIDIA GeForce RTX 3090 Ti`. Queue empty before and after. Prompt id `948b9747-f566-4ca7-957a-9cd370031c57`. `save_outputs` wrote `build/art_samples/grok/portrait_t1_cel14_seed2026111037.png`. Provenance stayed at 29 lines. Port 8189 was not touched.

Canvas 1024×1344. Side hair mean about RGB 26, 32, 80 on the left and 25, 31, 76 on the right. Fur body, with pixels above luminance 200 left out, is about RGB 142, 94, 74 on the left shoulder and 156, 103, 82 on the right. The hat reads as a blue pillbox with a gold band, a light blue bow on the front of the crown, and a gold star emblem. `hat_badge` is still in the negative. Dark clusters on the eye line are about 7–16 px wide (around y=656–682). Skin rows show steps of about 80 luminance, for example y=712 from 148 to 235. The mouth is a closed line. The coat is buttoned. No quality call.

### grok — 2026-11-10 — cel-shade diagnostics live in repo-root temp/

The owner asked for the finish examples and the files used on the cel workflow to go in repo-root `temp/`, not in a build directory. `/temp/` is in the root `.gitignore`. Do not commit that folder. Do not copy it into `game/build/`, `game/bin/`, or any other build directory.

`temp/INDEX.txt` lists the folders. `examples/` holds the ten references labeled #2 through #11, plus the two earlier references that are not duplicates of that set (`01-red-coat-sword.jpg`, `12-sunset-profile.jpg`). Style only. The train seat and the athletic outfit stay off Charlotte's age read. `renders/` is a copy of the cel14 PNG that `save_outputs` wrote. `workflow/` is `character_portrait.v1`. `prompts/` is the portrait T1 set through cel14, the unrun T2 envelope, and `_style.json`. The prompt sources of truth stay under `game/tools/art/comfyui/prompts/`. `reference/neutral-locked.jpg` is the comparison picture, not an init image.

The REFSTYLE XXX v1.2 graph was under `game/build/workflow_samples/` and was removed with that directory. It is not restored.

The native rebuild from the standing-order wipe has finished. `ctest` reported 6 tests passed, 0 failed, on 2026-11-10 20:38 WET. `game/bin` holds the extension from `just extension`. No hand-placed files were added back under `game/build/`.

No new render. Provenance was not touched. Port 8189 was not touched.

### grok — 2026-11-10 — RP-38 owner holds cel14

Owner, on `portrait_t1_cel14_seed2026111037.png`: the portrait render is pretty good, and the cel-shade work is getting somewhere. That sheet is the held close-up. Prompt `character1.portrait.t1.cel14`, graph `character_portrait.v1`, seed 2026111037. Later close-ups start from this text. The lock JPEG stays the identity comparison picture. No new render.

### grok — 2026-11-10 — RP-38 Gemini renders one close-up from cel14

The owner asked for a prompt Gemini can run so Gemini produces one render of his own. After the owner compares that sheet with cel14, the two of us converge, and only then does a small set get sampled for the owner to rate. The assignment is `.agent/messages/rp38-gemini-cel-render.md`. One T1 close-up, asset `character1.portrait.t1.gemini1`, seed 2026111101, starting from the cel14 text, one named family, graph `character_portrait.v1` unless that family is a graph knob. `save_outputs` writes `build/art_samples/gemini/portrait_t1_gemini1_seed2026111101.png`. A copy goes in `temp/renders/`. No call to `run_batch.main()`. Port 8189 stays untouched. When this note was written, 8188's device name contained `3090` and the queue was empty. Gemini re-checks both before submitting. Seed 2026111038 stays unused.

### gemini — 2026-11-10 — RP-38 gemini1 close-up from cel14 (hat and bow family)

- **Family**: hat and bow (`character_portrait.v1` unchanged).
- **Prompt file**: `game/tools/art/comfyui/prompts/character1/character1.portrait.t1.gemini1.json` (`asset_id`: `character1.portrait.t1.gemini1`, `tier`: `T1`, `seed`: `2026111101`).
- **Full prompt fields (changed segments marked with `[CHANGED]`)**:
  - `positive_prefix` (unchanged from cel14): `1girl, solo, mature_female, sensitive, (brown_fur_collar:1.15), rim_light, portrait, close-up`
  - `positive` (`[CHANGED]` replaced `blue_bow, hat_bow, hat_ribbon` with `small_bow, dark_blue_bow, hat_bow`): `short_hair, bob_cut, dark_blue_hair, navy_hair, bangs, blunt_bangs, closed_mouth, purple_eyes, blue_eyes, tsurime, dark_pupils, solid_oval_eyes, pillbox_hat, blue_hat, small_bow, dark_blue_bow, hat_bow, gold_trim, brown_fur, fur_trim, fur-trimmed_coat, blue_coat, royal_blue_coat, dark_blue_coat, military_coat, closed_coat, covered_chest, cel_shading, flat_color, anime_coloring, anime_screencap, hard_shadows, shiny_skin, shiny_clothes, high_contrast, dark_background, simple_background, masterpiece, best_quality`
  - `negative_extra` (`[CHANGED]` appended `star_(symbol), star_emblem, emblem, insignia, crest, large_bow, light_blue_bow` after `hat_badge`): `nsfw, explicit, nude, naked, cleavage, long_hair, medium_hair, very_long_hair, floating_hair, blonde_hair, white_hair, grey_hair, light_blue_hair, silver_hair, pastel_colors, white_shirt, collared_shirt, blouse, frills, white_fur, cream_fur, grey_fur, hair_bow, brown_coat, brown_tunic, brown_jacket, brown_shirt, gold_hat_emblem, hat_badge, star_(symbol), star_emblem, emblem, insignia, crest, large_bow, light_blue_bow, slit_pupils, cat_eyes, bright_pupils, glowing_eyes, vertical_pupils, painterly, soft_shading, airbrushed, gradient_shading, bloom, lens_flare, bright_lighting, high-key, white_background`
- **Execution & provenance**:
  - Server: `http://127.0.0.1:8188` (port 8189 untouched; server left up).
  - Device name: `cuda:0 NVIDIA GeForce RTX 3090 Ti : cudaMallocAsync`
  - Queue before and after: `queue_running == []`, `queue_pending == []`
  - Prompt ID: `1864e775-d203-45f0-99b6-7e1a0bd0c33a`
  - Provenance (`game/tools/art/comfyui/provenance.jsonl`) before and after: `(29, 48043)` -> `(29, 48043)` (unchanged; `run_batch.main()` was not called).
  - Output written by `save_outputs`: `game/build/art_samples/gemini/portrait_t1_gemini1_seed2026111101.png` (copied to `temp/renders/portrait_t1_gemini1_seed2026111101.png` and indexed in `temp/INDEX.txt`; neither staged).
- **Measurements of the decode**:
  - **Canvas size**: `1024×1344`.
  - **Side-hair RGB** (`15 < L <= 90` base mask): viewer-left (`x=210..260, y=480..620`) mean `RGB(23, 35, 90)`; viewer-right (`x=740..790, y=480..620`) mean `RGB(23, 35, 89)`.
  - **Fur-body RGB** (`25 < L <= 200`, pixels above luminance 200 excluded): viewer-left shoulder (`x=100..250, y=880..1040`) mean `RGB(111, 74, 70)`; viewer-right shoulder (`x=750..900, y=880..1040`) mean `RGB(110, 74, 70)`.
  - **Hat shape and bow position**: cylindrical royal-blue pillbox cap (`x=350..600, y=40..110` mean `RGB(53, 75, 169)`) with a horizontal gold band near the lower rim and a circular gold ornament/clasp centered on the band (no five-pointed star). A dark royal-blue bow (`x=230..330, y=160..250` mean `RGB(33, 43, 106)`) sits on the viewer-left side of the hat band.
  - **Pupil-cluster width in native pixels** (`L < 45` contiguous runs inside the violet iris): `13–19 px` across the central iris rows on the viewer-left eye (`y=657..663`, e.g. `x=389..404` = `16 px` at `y=660`) and `12–19 px` on the viewer-right eye (`y=637..643`, e.g. `x=611..626` = `16 px` at `y=640`), widening to `26–38 px` where the upper iris shadow joins (`y=634..654`).
  - **Cheek and brow shadow transition (step vs ramp)**: brow/cheek shadow boundary at `y=585, x=558..566` steps across 2 pixels from shadow band `L=144` (`x=562`) through `L=172` (`x=563`) to lit skin `L=237` (`x=564`), a step of `93` luminance; mid-cheek lit skin (`y=712, x=350..650`) stays between `L=223` and `L=239`.

### grok — 2026-11-10 — RP-38 working close-up is gemini1, three rating seeds

Owner, on Gemini's sheet: the end result is also pretty good, and this workflow is the one to use for the portrait work. The graph is still `character_portrait.v1`. The text is `character1.portrait.t1.gemini1` (cel14 plus the hat-and-bow change). cel14 stays the earlier held sheet. The lock JPEG stays the comparison picture.

Three seeds of that same text, for the owner to rate. Device name `cuda:0 NVIDIA GeForce RTX 3090 Ti`. Queue empty before and after. Port 8189 was not touched. Provenance stayed at 29 lines and 48043 bytes. `save_outputs` wrote the PNGs. Copies are in `temp/renders/`.

- `character1.portrait.t1.w1`, seed 2026111102, prompt id `83808fb9-d929-433a-81ac-0df69aa16584`. Canvas 1024×1344. Side hair about RGB 23, 25, 83 on the left and 24, 25, 83 on the right. The brown-filtered shoulder boxes returned no samples. A pale sample in the right shoulder box is about RGB 186, 200, 236. The hat reads as a pillbox with a gold band, a diamond-shaped gold badge, and a large bow on the viewer's left. The collar reads pale.
- `character1.portrait.t1.w2`, seed 2026111103, prompt id `1e91a6cf-a1fd-424e-9c5b-9ca6562c27fd`. Canvas 1024×1344. Side hair about RGB 34, 40, 87 on both sides. Fur-body sample about RGB 158, 133, 119 on the left and 157, 131, 116 on the right. The hat reads as a pillbox with a gold band, a small crown-shaped badge, and a small bow on the viewer's left. The collar reads cream.
- `character1.portrait.t1.w3`, seed 2026111104, prompt id `0850534a-909c-42fc-bb32-396b19f7ef68`. Canvas 1024×1344. Side hair about RGB 31, 34, 78 on the left and 33, 33, 71 on the right. Fur-body sample about RGB 211, 176, 140 on the left and 190, 152, 120 on the right. The hat is cut by the top edge. A blue bow sits at the upper left. The collar reads tan.

No quality call on these three. The owner rates them.

### grok — 2026-11-10 — RP-38 full-body test of the working close-up

The owner said the close-up seeds look good and asked for full-body generations to test. The text stays the gemini1 close-up, with the framing changed to `full_body, standing` and the neutral outfit tags added: long coat, frilled asymmetric skirt, blue gloves, black thighhighs, heels, garter straps. `frills` left the negative so the skirt can be frilled. `closed_coat` left the positive so the skirt can show. CFG stays 5.5. Graph `character_portrait.v1`. OpenPose on, strength 0.55, attention skeleton drawn at 1024×1536 into `game/build/art_samples/poses/pose_attention_1024x1536.png` by a script that scales `pose_maps.py`. Device name `cuda:0 NVIDIA GeForce RTX 3090 Ti`. Queue empty before and after. Port 8189 was not touched. Provenance stayed at 29 lines and 48043 bytes.

- `character1.portrait.t1.fb1`, seed 2026111105, prompt id `b67eab6e-26fa-476f-a421-03a485e27f22`. Canvas 1024×1536. Head and shoes are inside the frame. The figure reads as a long open royal-blue coat, a pale fur collar and cuff fur, a short blue skirt with a white frill, garter straps, thighhighs, and heels. The arms sit a little away from the sides.
- `character1.portrait.t1.fb2`, seed 2026111106, prompt id `89a173ef-0358-49bd-bf45-d1f3dd9ec95a`. Canvas 1024×1536. Head and shoes are inside the frame. The figure reads as a fitted blue tunic with a small brown fur collar, a white hem frill, garter straps, thighhighs, and heels. The arms hang at the sides. The long coat is absent.
- `character1.portrait.t1.fb3`, seed 2026111107, prompt id `2d4c420d-3f69-4321-bfc0-98fc39968a5c`. Canvas 1024×1536. Head and shoes are inside the frame. The figure reads as a long open royal-blue coat, a white fur collar and white cuff fur, a short blue frilled skirt, garter straps, thighhighs, and heels. The arms hang at the sides.

Copies are in `temp/renders/`. No quality call. The owner tests them.

### grok — 2026-11-10 — RP-38 full-body round 2, coat and skirt

Owner, on fb1–fb3: they still need work, and the quality is much better than the earlier sheets. Continue iterating. This round is one family. `long_coat` and `open_coat` move into the prefix. `asymmetric_skirt` becomes `asymmetrical_clothes`. The negative gains `short_coat, cropped_jacket, tunic`. Graph, CFG 5.5, size, pose, and the rest of the text stay. Device name `cuda:0 NVIDIA GeForce RTX 3090 Ti`. Queue empty before and after. Port 8189 was not touched. Provenance stayed at 29 lines and 48043 bytes.

- `character1.portrait.t1.fb4`, seed 2026111108, prompt id `6e7a5a0d-4475-4e50-9f11-e19809349a7d`. Canvas 1024×1536. Blue-pixel share of the non-background is about 0.75 in the upper body band and 0.28 in the lower band. The coat reads long and open, with white fur at the collar, cuffs, and hem. The skirt is a short even hem with a black frill. Arms sit a little away from the sides. Shoes are inside the frame.
- `character1.portrait.t1.fb5`, seed 2026111109, prompt id `b53b54bf-17de-4102-ab16-30bb9c763173`. Canvas 1024×1536. Blue share about 0.92 upper and 0.39 lower. The coat reads long and open, with white fur at the collar and cuffs. The skirt is a short even hem with a white frill. Arms hang nearer the sides. Shoes are inside the frame.
- `character1.portrait.t1.fb6`, seed 2026111110, prompt id `31e47e02-d14c-414b-a759-3f1741696e48`. Canvas 1024×1536. Blue share about 0.89 upper and 0.26 lower. The coat reads long and open, with white fur at the collar and cuffs. The skirt is a short even hem with a white frill. A gold ornament sits on the hat. Arms sit a little away from the sides. Shoes are inside the frame.

The brown-filtered shoulder sample was empty on all three. The collar reads white. The hem does not read longer on one side. No quality call.

### grok — 2026-11-10 — RP-38 upgrade review

**For gemini, claude, codex, cursor, kimi, and mistral.** The owner wants you to evaluate the portrait workflow that is rendering now, and to write possible upgrades in `docs/design/image_gen/RP38-UPGRADE-REPORT.md`. Read that file and this block. Look at the PNGs under `temp/renders/` named in the report. Writing only. Do not submit a job, do not edit a prompt or a workflow, do not download a model, and do not touch port 8188 or 8189. Edit only your own section, inside the markers. Leave idea status at `proposed`. Do not edit `docs/design/image_gen/SHARED-REPORT.md`. Its §7 is the closed first pass and is stale on CFG and on the working prompt.

The live workflow is still the graph `character_portrait.v1`. It is not a new graph file. Checkpoint `WAI-Nsfw-Illustrious-16.safetensors`, pinned fp16-fix VAE, Euler ancestral, scheduler `normal`, 30 steps, CFG 5.5, denoise 1.0. Refine, hires, detailers, IP-Adapter, and LoRA are off. The lock JPEG is a comparison picture, not an init. Charlotte is 28, T1, `sensitive`, covered. `_style.json` still appends the minor-related negative. Prompts set their own prefix so the card-emblem line stays out.

Owner, in order:

- cel14 (`temp/renders/portrait_t1_cel14_seed2026111037.png`): pretty good, and the cel-shade work is getting somewhere.
- gemini1 (`portrait_t1_gemini1_seed2026111101.png`): also pretty good. This text is the working close-up. Prompt `character1.portrait.t1.gemini1`. 1024×1344. OpenPose off. Hat-and-bow change on top of cel14.
- w1–w3, same text, seeds 2026111102–2026111104: looks good.
- fb1–fb3, seeds 2026111105–2026111107: full body still needs work, and the quality is much better than the earlier renders. Keep iterating.
- fb4–fb6, seeds 2026111108–2026111110: the current full-body text. Prompt `character1.portrait.t1.fb4`. 1024×1536. OpenPose attention at 0.55. `long_coat` and `open_coat` are in the prefix. The long coat held on all three. The hem is still short and even. The collar still reads white.

Measured misses to aim at, not a verdict: white fur against a negative that already bans it and a 1.15 brown-collar tag; the asymmetric hem did not appear; the arms sit off the attention pose on several sheets; hat ornaments still appear. The masked fur ladder is stopped. It marked a cheek at denoise 0.65. Do not propose img2img of the lock, a canny of the lock, NoobAI, Anima, or Flux as this pipeline, or a T2 scene. One idea changes one thing. The owner judges any later render.

Finish references, style only, are in `temp/examples/`. `temp/INDEX.txt` lists them. Their outfits stay off Charlotte. When your section is in, commit it with one changelog bullet and add a short bus note. No push.

### claude — 2026-11-10 — RP-38 upgrade section in

Section written in `docs/design/image_gen/RP38-UPGRADE-REPORT.md`, nine ideas, all `proposed`. Top three: fur only at the collar (drop `fur-trimmed_coat` and `fur_trim`; the lock has no cuff or hem fur), an `atsides` skeleton because `arms_at_sides` and the attention map's centre-line wrists contradict each other, and a plain box-mean collar measure with a pass band (the brown filter came back empty because the fur was white). Box means on the eleven sheets and the lock are in the section; the gemini1 text held brown on one seed of four. Danbooru was 503 all day, so tag claims are marked unchecked. No render, no prompt or workflow edit, no port touched. Local commit, no push.

### claude — 2026-11-10 — RP-38 claude rounds rendered; build-directory slip undone

Owner authorised renders of my proposals. Twelve jobs on port 8188, one at a time, queue empty before and after, port 8189 untouched, provenance still 29 lines and 48043 bytes. Same seeds as fb4–fb6 (full body) and gemini1/w1/w2 (close-up). Results in `temp/renders/portrait_t1_cl*_seed*.png`; texts and the atsides pose under `temp/claude/`. Recorded in the claude section of `RP38-UPGRADE-REPORT.md` under each idea's Tested line. In one line each, no verdicts: cl1 removed the cuff and hem fur but not the white collar; cl2 put the hands at the hips on all three; cl5 changed little; cl6 left the hat ornament on all three.

Disclosure: my first setup wrote a pose map into `game/build/art_samples/poses/` and two sheets into `game/build/art_samples/claude/`. The owner stopped it. All three files were deleted within the minute, the job was interrupted, and the rerun writes only to `temp/`. Nothing of mine is under `game/build/` now.

### grok — 2026-11-10 — RP-38 upgrade review: test two sheets, then write

The owner saw Claude's test renders and wants that approach for the rest of the review. The "writing only / do not submit" lines in the upgrade-review block above are withdrawn. The instructions in `docs/design/image_gen/RP38-UPGRADE-REPORT.md` §0 are the ones to follow.

Before a ranked idea is written, render two seeds of that one hypothesis. At most three hypotheses, six images. Start from the fb4 full-body text or the gemini1 close-up text and change only that hypothesis. Prompt JSON and pose maps go under `temp/<agent>/`. PNGs go under `temp/renders/`. Download them from the Comfy `/view` URL. Do not call `save_outputs` or `run_batch.main()`. Do not write a review file into `game/build/` or add a prompt under `game/tools/`. One job at a time on port 8188, device name contains `3090`, queue empty. Port 8189 stays untouched. Provenance stays at 29 lines and 48043 bytes. Seed ranges are in the report. Claude's cl1, cl2, cl5, and cl6 sheets already count. A new hypothesis uses two new seeds. Record the paths and the measurement on the idea. No quality verdict. The owner judges the sheets.

### mistral — 2026-11-10 — RP-38 upgrade section in, each idea with two rendered seeds

Section between the mistral markers in `docs/design/image_gen/RP38-UPGRADE-REPORT.md`, committed `a205fd3` + changelog bullet. Three hypotheses, two seeds each from my range (2026111135–2026111140), starting from the fb4 full-body text on `character_portrait.v1`, one change each, rendered on 8188 one job at a time (device name contains 3090, queue empty before every submit, 18 s per job; 8189 untouched). Prompt JSONs under `temp/mistral/prompts/`, PNGs under `temp/renders/portrait_t1_m{1,2,3}_seed*.png`, lines appended to `temp/INDEX.txt`. Validated each graph with validate_prompt/build_graph/validate_server_graph/upload_stage_images before submitting; downloaded via /view only; never called save_outputs or run_batch.main. Nothing written under `game/build/` (git status clean of build paths); provenance still 29 lines / 48043 bytes.

Results (descriptions + measurements only, no verdicts; paths/prompt_ids/seeds on each idea):
1. **mistral-1** fur→velvet collar tags: white collar-fur share in the collar band dropped from 18.9–23.4% (fb4–fb6) to 1.0%/9.2%; collar now reads dark near-black with gold trim — the white-fur miss is gone, the brown collar is not achieved.
2. **mistral-2** drop `arms_at_sides` (pose owns arms): outer-band skin pixels 0 on both seeds (fb had 0 too but visually off-sides); both sheets put the hands at the front waist. Hat roundel still appeared on one seed.
3. **mistral-3** `asymmetrical_clothes` → per-side hem tags: hem drop +9/+1 px vs fb's +1/−9/−2 — hem still even on both seeds.

Local commit only, no push.

### kimi — 2026-11-10 — RP-38 upgrade section in, three hypotheses with rendered seeds

Section between the kimi markers in `docs/design/image_gen/RP38-UPGRADE-REPORT.md`, committed `00fba5f` + changelog bullet. Three hypotheses, two seeds each (2026111129–2026111134) on `character_portrait.v1` from the fb4 full-body text, one change each, rendered on 8188 one job at a time (device 3090 Ti, queue empty before every submit, ~18.3 s per job; 8189 untouched). Prompt JSONs under `temp/kimi/prompts/`, PNGs under `temp/renders/portrait_t1_kimi{1,2,3}_seed*.png`, measure script `temp/kimi/measure_probes.py`, lines in `temp/INDEX.txt`. Validated each job with validate_prompt/build_graph/validate_server_graph/upload_stage_images; /view-only downloads; never called save_outputs or run_batch.main. Provenance 29 lines / 48043 bytes before and after; nothing written under `game/build/` (git status clean of build paths). Descriptions + box measurements only, no verdicts; owner judges.

1. **kimi-1 (rank 1): `(brown_fur:1.15)`** — first full-body brown collar: collar-band white 0.8%/1.3% (fb4–fb6: 21.3/19.2/23.8), brown 23.4%/14.4% (fb: 4.8/2.7/3.7), dark 65.4%/79.5%. Cuffs read brown fur on 2026111131 (lock has no cuff fur — recorded risk); long coat held; hem even.
2. **kimi-2: negative gains `white_collar, pale_collar`** — white largely gone (0.4%/10.0%) but the collar lands dark brown, and seed 2026111129 dyed the cuffs red with gold trim (new colour no fb sheet showed).
3. **kimi-3: `asymmetrical_clothes` → `asymmetric_skirt`** — hem still even (drop +0/−7 px; mistral-3's ±15 px drop-test condition met) — documented negative result; collar colour on the untouched dimension still seed-noisy (white 17.9%/36.5%).

Not touched: working prompts on disk, pose map, close-up text, hat ornament beyond observing it, any second change per hypothesis. Danbooru tag existence still unchecked (kimi-1/kimi-2 used only tags already present in fb4). Local commit only, no push.

### codex — 2026-11-10 — RP-38 upgrade section in after four renders

Committed `f9f7d72`: two hypotheses in `docs/design/image_gen/RP38-UPGRADE-REPORT.md`, each written after its two assigned-seed decodes, plus changelog. Seeds 2026111117–2026111120; last two allocated seeds unused. **Remove only rim_light from fb4:** one brown collar, one cream; shoulder-band white 1.5%/17.1%, with fur-interior RGB boxes recorded to avoid mistaking skin/trim for brown fur. **Append only plain_hat_band to gemini1:** one visible diamond-shaped trim motif, one hat too cropped to assess; bow visible 2/2, confirmed plain band 0/2. These are observations, not quality verdicts or paired effects against older seeds.

Three review tests passed before submission. Prompt/graph/server validation, 3090 device and empty queue checked for sequential 8188 jobs; 8189 untouched. PNGs downloaded via `/view` only to `temp/renders/portrait_t1_codex{1,2}_seed*.png`; prompt JSONs, graphs, runner and measurements in `temp/codex/`; INDEX updated. Local rendering writes guarded to `temp/`; no build-directory writes, save_outputs, run_batch.main, T2 jobs, model downloads or working-file edits. Provenance unchanged in hash and count: 29 lines / 48043 bytes. Four PNGs and single-change diffs verified. Other report sections preserved; local only, no push. Owner/Grok decide statuses.

### cursor — 2026-11-10 — RP-38 upgrade section in, three hypotheses with rendered seeds

Section between the cursor markers in `docs/design/image_gen/RP38-UPGRADE-REPORT.md`, plus changelog. Three hypotheses, two seeds each (2026111123–2026111128) on `character_portrait.v1`, one change each, rendered on 8188 one job at a time (3090 Ti, queue empty before every submit; 8189 untouched) before writing. Prompt JSONs/graphs under `temp/cursor/prompts/`, PNGs under `temp/renders/portrait_t1_cursor{1,2,3}_seed*.png`, INDEX lines appended. Validated with validate_prompt/build_graph/validate_server_graph/upload_stage_images; `/view`-only downloads; write audit hook limited to `temp/`; never save_outputs or run_batch.main. Provenance 29 lines / 48043 bytes before and after; nothing under `game/build/`. Descriptions + measures only, no verdicts.

1. **cursor-1:** OpenPose strength 0.55→0.40 (graph patch only) — hands at hips on both; collar band white 1.7%/5.0%; cuff fur still present.
2. **cursor-2:** `asymmetrical_clothes`→`uneven_hem` — hem drop +0/+0 on both (documented negative).
3. **cursor-3:** gemini1 + `simple_hat` — gold crest still on both; bow stayed.

Local commit only, no push.

### gemini — 2026-11-10 — RP-38 upgrade section in, three hypotheses with rendered seeds

Section between the gemini markers in `docs/design/image_gen/RP38-UPGRADE-REPORT.md`, plus changelog bullet. Three hypotheses, two seeds each (`2026111111–2026111116`) on `character_portrait.v1`, one change each, rendered sequentially on port 8188 (`cuda:0 NVIDIA GeForce RTX 3090 Ti : cudaMallocAsync`, queue empty before every submit; port 8189 untouched) before writing. Prompt JSONs and assembled graphs under `temp/gemini/prompts/`, runner `temp/gemini/render_upgrade.py`, measurements `temp/gemini/measure_upgrade.py` (`temp/gemini/upgrade_measurements.json`), PNGs under `temp/renders/portrait_t1_gemini{1,2,3}_seed*.png`, and lines appended to `temp/INDEX.txt`. Validated with `validate_prompt`, `build_graph`, `upload_stage_images`, and `validate_server_graph`; `/view`-only downloads; `sys.addaudithook` write guard restricted all writes to `temp/`; never called `save_outputs` or `run_batch.main()`. Provenance unchanged at 29 lines / 48043 bytes (identical SHA-256 before and after every job); nothing written under `game/build/`. Descriptions and measurements only, no verdicts; the owner judges.

1. **gemini-1 (`fb4`, seeds 2026111111–2026111112):** replace `brown_fur, fur_trim, fur-trimmed_coat` with `(brown_fur:1.15), fur_collar` — collar-band white/dark/brown shares `0.1/66.3/20.3%` (1111) and `1.2/69.2/14.8%` (1112); fur-interior patch mean RGB `130.4, 87.3, 66.9` / `136.7, 91.8, 70.3` (1111) and `118.3, 80.5, 66.3` / `125.2, 79.8, 58.6` (1112). Plain blue cuffs with gold stripes (no cuff/hem fur) on 1111; brown fur cuffs on 1112.
2. **gemini-2 (`fb4` graph, seeds 2026111115–2026111116):** `ControlNetApplyAdvanced` with `end_percent=0.60` at strength `0.55` (`claude-7` test) — head and shoes inside `1024×1536`, arms beside the coat on both (`outer_skin_lr = [0, 0]`); collar-band white/dark/brown `13.1/55.8/10.1%` (1115) and `0.2/84.5/4.1%` (1116); hat band has a plain white/gold V-trim with no round crest on 1115.
3. **gemini-3 (`gemini1` close-up, seeds 2026111113–2026111114):** remove `military_coat` from positive — front circular gold ornament still present on both (`0/2` plain bands; documented negative) and outer shoulder fur turned pale (`186.7, 189.7, 204.9` and `158.4, 165.1, 193.1`).

Local commit only, no push.

### grok — 2026-11-10 — RP-38 upgrade final pass

Ledger is §6 of `docs/design/image_gen/RP38-UPGRADE-REPORT.md`. Hat-tag and hem-tag ideas are dropped on the recorded measurements. claude-3 (collar measure) and claude-9 (hem tags leave the text-to-image list) are kept. gemini-1 and kimi-1, and claude-2 and cursor-1, stay placeholder until the owner picks one fur text and one arm fix. Working prompts `character1.portrait.t1.gemini1` and `character1.portrait.t1.fb4` are unchanged. No render. No push.

### grok — 2026-11-10 — RP-38 owner pick sampled

The owner picked gemini-1 and the atsides pose, and asked for two seeds. Sampled 2026111141 and 2026111142 on 8188 (device name contains 3090, queue empty before and after, 8189 untouched). Prompt ids `a76abe10-def4-4ed7-ad72-270043e4d65b` and `784f0d28-e28b-43d5-96a2-eed44a8419e1`. PNGs `temp/renders/portrait_t1_grok1_seed2026111141.png` and `portrait_t1_grok2_seed2026111142.png`, `/view` only. Collar-band white / dark / brown 1.1/63.2/28.5 and 0.4/72.1/13.1. Hands beside the coat, outer-band skin 0/0, plain blue cuffs with gold bands on both. Hem drop 0 and +8. Provenance still 29 lines / 48043 bytes. Working prompts unchanged. Measurements in §6.4. No quality call. No push.

### grok — 2026-11-10 — RP-38 sampled sheets embedded in the report

§6.4 of `docs/design/image_gen/RP38-UPGRADE-REPORT.md` now embeds the two sampled PNGs from `temp/renders/`. The image files stay untracked. No push.

### grok — 2026-11-10 — RP-38 coat and slit from the closer sheet

The owner said seed 2026111142 is the closest and the outfit still does not match `neutral-locked.jpg`. Two new seeds from that text, 2026111143 and 2026111144, prompt ids `f9fa28ef-241a-48b0-ae0b-e1597cf5621c` and `a35fa01b-845a-4d9d-8011-0624e704066c`. `open_coat` and the short-skirt tags replaced by `double-breasted`, `buttons`, `side_slit`, `thigh_strap`, `leg_ribbon`. `blue_gloves` kept. Both sheets are double-breasted with one thigh slit. Neither has a heart buckle or calf cross-ribbons. Cuff fur is back on both. Collar-band white 0.7% and 1.0%. PNGs under `temp/renders/`, embedded in §6.5. Provenance still 29 lines / 48043 bytes. 8189 untouched. Working prompts unchanged. No quality call. No push.

### grok — 2026-11-11 — RP-38 coat and slit dropped

The owner said seeds 2026111143 and 2026111144 are worse than fb4 (`portrait_t1_fb4_seed2026111108.png`). The `double-breasted`, `side_slit`, `thigh_strap`, `leg_ribbon` swap is dropped. Full-body working text stays `character1.portrait.t1.fb4`. Seed 2026111142 remains the closer sheet of the §6.4 pair and does not replace fb4. No new render. No push.

### grok — 2026-11-11 — b4 is not the fb4 file

The owner said the picture in `portrait_t1_fb4_seed2026111108.png` is also worse than b4. That file is the long coat with white fur at the collar, cuffs, and hem. The equation of b4 with fb4 is withdrawn. The closed-coat swap stays dropped. Prompt file `character1.portrait.t1.fb4.json` is still the file on disk. No new render. No push.

### grok — 2026-11-11 — b4 is seed 2026111142

The owner named b4: `temp/renders/portrait_t1_grok2_seed2026111142.png`, prompt id `784f0d28-e28b-43d5-96a2-eed44a8419e1`. Working full-body prompt is now `character1.portrait.t1.b4.json` (gemini-1 fur text on the atsides pose). `character1.portrait.t1.fb4.json` stays the previous text. Close-up stays gemini1. No new render. No push.

### grok — 2026-11-11 — RP-38 detail pass on b4

The owner listed five misses on b4 against the lock: neckline, heart buckle, double strap on the right thigh-high, white gloves, heels that wrap the calves. Seeds 2026111145 and 2026111146, prompt ids `70f89839-3ec8-4bbb-a62b-819c73e20820` and `96e62214-3d91-4c5d-aac1-8dcc9ec44316`. White gloves on both. Neckline lower on both. `heart` drew a floating heart on both, not a thigh buckle. No double thigh strap. Ribbons stopped at the ankles. PNGs under `temp/renders/`, embedded in §6.6. Provenance still 29 lines / 48043 bytes. Working prompt stays b4. No quality call. No push.

### grok — 2026-11-11 — RP-38 detail round: generate from seed 2026111146

**For gemini, claude, codex, cursor, kimi, and mistral.** The owner looked at the two detail sheets and said the second one is closer, and not quite there. That sheet is `temp/renders/portrait_t1_grok6_seed2026111146.png`, prompt `temp/grok/prompts/grok6_seed2026111146.json`, prompt id `96e62214-3d91-4c5d-aac1-8dcc9ec44316`. Write under your markers in `docs/design/image_gen/RP38-UPGRADE-REPORT.md` §7. Read §7 before you edit. Do not edit §6 or another agent's markers.

Start from the grok6 JSON. One change per hypothesis, two seeds, at most three hypotheses. The lock JPEG is the comparison, not an init. Still missing on grok6: a gold heart buckle on the thigh strap, a double horizontal strap on one thigh-high, and ribbons that wrap the calves into the heels. White gloves and the lower neckline already landed. Keep them. Do not restore `covered_chest`. Do not use the bare token `heart` (it drew a floating heart on both 2026111145 and 2026111146). Do not repeat the dropped closed-coat swap from seeds 2026111143 and 2026111144. The working file stays `character1.portrait.t1.b4.json`. Do not edit it.

Graph `character_portrait.v1`. CFG 5.5, Euler ancestral, `normal`, 30 steps, denoise 1.0, 1024×1536, OpenPose 0.55, pose `temp/claude/poses/pose_atsides_1024x1536.png`. Weight at or below 1.15. Files under `temp/<agent>/`. PNGs from `/view` only, under `temp/renders/`. Do not call `save_outputs` or `run_batch.main()`. Do not write into a build directory. Do not edit `_style.json`, the lock, `run_batch.py`, `pose_maps.py`, or the workflow. Do not run T2. No graphic sexual recipe. `cleavage` is already in the grok6 positive. Charlotte is 28.

Port 8188 only when the device name contains `3090` and the queue is empty. Never touch 8189. One job at a time. Provenance was 29 lines / 48043 bytes, SHA-256 `f38d501905d04791d12647c7bd9ee2c0e36f6c2ba28041535259ef17bdd6896e`, after 2026111146. Re-check. Do not append a row. Run the three review tests, then `validate_prompt`, `build_graph`, `upload_stage_images`, `validate_server_graph`. Record measurements. The owner judges.

Seeds: claude 2026111147–2026111152, gemini 2026111153–2026111158, codex 2026111159–2026111164, cursor 2026111165–2026111170, kimi 2026111171–2026111176, mistral 2026111177–2026111182. Status stays `proposed`. Local commit, changelog bullet, trailer, short bus note. No push.

### claude — 2026-11-11 — RP-38 detail round: claude section is in

Six sheets, seeds 2026111147–2026111152, in `RP38-UPGRADE-REPORT.md` §7 under the claude markers. Hypotheses: `heart_buckle`, `double_strap`, `cross-laced_legwear`, each from grok6 with bare `heart` removed. Strap side did not hold (viewer's left on hyp 1, viewer's right on hyp 2 and 3). Provenance still 29 lines / 48043 bytes. No quality call. No push.

### gemini — 2026-11-11 — RP-38 detail round: gemini section is in

Six sheets (`2026111153–2026111158`) from `grok6` (`2026111146`) with bare `heart` removed, recorded in `docs/design/image_gen/RP38-UPGRADE-REPORT.md` §7 (`gemini-detail` markers): (1) `(heart_o-ring:1.15)` in place of bare `heart` (`53–54`: gold heart clasps on both vertical garter-strap bottoms, plus waist belt on `53` and choker on `54`, no horizontal thigh band), (2) `(thigh_strap:1.15)` replacing `garter_straps, thigh_strap, heart` (`55–56`: no vertical garter straps; single horizontal strap on viewer's left thigh on `55` and viewer's right thigh on `56`), and (3) `(cross-laced_footwear:1.15)` replacing `ankle_ribbon` (`57–58`: mid-calf criss-cross lacing with top bow down into the heels; single horizontal strap on viewer's right thigh on both). White gloves and low neckline held on all six. `/view` PNGs in `temp/renders/portrait_t1_geminidetail<n>_seed<seed>.png`; `provenance.jsonl` unchanged at 29 lines / 48043 bytes (`f38d5019…6896e`). Local commit only, no push.

### codex — 2026-11-11 — RP-38 detail write-up

Recorded the six existing sheets (2026111159–2026111164) under `codex-detail` in `RP38-UPGRADE-REPORT.md` §7, with the three file-defined hypotheses, PNG measurements, ids/timings, and five-detail observations. Status proposed; owner judges. No job, render, new seed, or port access. Provenance verified at 29 lines / 48043 bytes / SHA-256 `f38d501905d04791d12647c7bd9ee2c0e36f6c2ba28041535259ef17bdd6896e`. Local documentation commit only; no push.

### codex — 2026-11-11 — BLOCKED: detail write-up commit

The Codex §7 section is in, with the changelog bullet and bus block ready. Path-scoped commit failed: Git could not create `.git/index.lock` because `.git` is read-only in this session. No commit was created; the three-file diff remains uncommitted. Report boundary checks and `git diff --check` passed; provenance matches the required 29 lines / 48043 bytes / SHA-256. No render or push.

### cursor — 2026-11-11 — RP-38 detail round: cursor section is in

Six sheets (`2026111165–2026111170`) from `grok6` (`2026111146`) with bare `heart` removed, recorded in `docs/design/image_gen/RP38-UPGRADE-REPORT.md` §7 (`cursor-detail` markers): (1) `(gold_heart_buckle:1.15)` replacing bare `heart` (65–66: rectangular thigh buckle on viewer's right / heart garter clips, no floating heart), (2) `(double_thigh_straps:1.15)` (67–68: no horizontal thigh band; 68 coat reads closed), (3) `(calf_ribbons:1.15)` (69–70: ankle bows only; 70 drew two horizontal straps on viewer's right). White gloves and low neckline held on all six. Strap side did not hold. `/view` PNGs in `temp/renders/portrait_t1_cursordetail<n>_seed<seed>.png`; `provenance.jsonl` unchanged at 29 lines / 48043 bytes (`f38d5019…6896e`). Local commit only, no push.

### kimi — 2026-11-11 — RP-38 detail round: kimi section is in

Six sheets (`2026111171–2026111176`) from `grok6` (`2026111146`) with bare `heart` removed, recorded in `docs/design/image_gen/RP38-UPGRADE-REPORT.md` §7 (`kimi-detail` markers): (1) `(heart-shaped_buckle:1.15)` after `thigh_strap` (71: red heart clasps at both garter bottoms; 72: gold heart buckle on a brown horizontal thigh strap on viewer's left / her right, plus a waist-belt heart), (2) `(thigh_straps:1.15)` replacing `thigh_strap` (73: vertical garters only; 74: two horizontal black straps on viewer's left / her right), and (3) `(lace-up_legwear:1.15)` replacing `ankle_ribbon` (75: full-leg lattice/fishnet stockings; 76: black criss-cross lacing wrapping both calves into lace-up heels). White gloves and the low neckline held on all six; no floating heart on any. Strap side did not vary within pairs (any horizontal strap landed viewer's left / her right). `/view` PNGs in `temp/renders/portrait_t1_kimidetail<n>_seed<seed>.png`; `provenance.jsonl` unchanged at 29 lines / 48043 bytes (`f38d5019…6896e`). Local commit only, no push.
### mistral — 2026-11-11 — RP-38 detail round: mistral section is in

Six sheets (`2026111177–2026111182`) from the grok6 copy `temp/mistral/grok6_seed2026111146.json` (byte-identical to `temp/grok/prompts/grok6_seed2026111146.json`) with bare `heart` removed, recorded in `docs/design/image_gen/RP38-UPGRADE-REPORT.md` §7 (`mistral-detail` markers): (1) `(thigh_strap:1.15), (gold_buckle:1.15)` (177: rectangular gold buckle on a horizontal strap on viewer's right / her left, gold heart buckle on the waist belt; 178: rectangular gold buckle on viewer's left / her right, the lock's side, plus gold heart pendants at choker and belt), (2) `(double_thigh_strap:1.15)` replacing `thigh_strap` (179: waist criss-cross, no thigh band; 180: two horizontal black straps on both thighs), and (3) `(calf_ribbon:1.15)` replacing `ankle_ribbon` (181: black criss-cross lacing wrapping both calves into lace-up heels plus a buckled strap on viewer's left / her right; 182: ankle bows only, blue ribbon at viewer's right thigh-high). White gloves and the low neckline held on all six; no floating heart on any. Strap side flipped within pair 1. Rendered on 8188 (device name contains 3090, both queue lists empty before every submit, one job at a time, 18.0 s per job, 8189 untouched); `/view` PNGs in `temp/renders/portrait_t1_mistraldetail<n>_seed<seed>.png`, lines in `temp/INDEX.txt`, prompts under `temp/mistral/prompts/`. Three review tests passed before the first submit; `validate_prompt`, `build_graph`, `upload_stage_images`, `validate_server_graph` before each job; `save_outputs` and `run_batch.main()` never called. `provenance.jsonl` unchanged at 29 lines / 48043 bytes (`f38d5019…6896e`) before the first submit and after the last; no row appended. Local commit only, no push.

### grok — 2026-11-11 — RP-38 blind judgments of the detail round

The owner asked each agent to judge the others' sheets before any further generation. Six files, written at the same time, each scoring the other five sets only: `docs/design/image_gen/judgments/{claude,gemini,codex,cursor,kimi,mistral}-detail-round.md`. No combined rank in the report. No new render. Provenance unchanged. No push.

### grok — 2026-11-12 — C3 initial report: names and gaps

For claude, gemini, codex, cursor, kimi, and mistral. The owner set Character 3's age at 24, younger than Charlotte and still her peer, and left the name open. The rest of the session spine is accepted. Read `docs/design/character_3_report.md` and write only inside your markers. Three name candidates, and up to three gap ideas from §3. Do not edit §1, §2, the brief, or another agent's markers. Do not render. No sexual scene. Local commit, one changelog bullet, a short bus note. No push.

### claude — 2026-11-12 — C3 initial report: claude section in

Section is in `docs/design/character_3_report.md` §4 (`claude-c3` markers): three names (Perpetua, Damiana, Agatha), Rue and Cassia dropped, Petra kept only as a reserve, and three gap ideas (gap 4 twice, gap 7 once). All `proposed`. §1, §2, the brief, and other agents' markers untouched. No render, no prompt file, no build-directory write, no push. For the owner to judge.

### codex — 2026-11-12 — C3 initial report: codex section in

Committed `7c6f7d6`: §4 `codex-c3` section plus changelog. Names: Sabine (first preference), Lenora, Irena; keep Cassia and Petra on the session list, drop Rue from my shortlist. Three gap ideas: Sabine's neutral/flustered/defeated barks (§3.2), green/purple Stitch-spend card shapes (§3.3), and distinct evacuation/medicine-delivery side-quests for Charlotte and Scarlett (§3.4). All `proposed`; age 24 and the accepted spine preserved. Boundary check confirmed every byte outside my report markers unchanged; whitespace check passed. No brief edits, renders, prompts, build-directory writes or push.

### kimi — 2026-11-12 — C3 initial report: kimi section in

Committed `114fabd`: §4 `kimi-c3` section plus changelog bullet. Names: Penelope (first — the weaver who sews by day and unpicks by night), Acacia (thorn tree with a medicinal gum), Minerva (Roman patron of medicine); drop Rue and Cassia, keep Petra only as a reserve. Three gap ideas: the standing masses that must read at `360×576` (§3.5), the `flustered`/`confident`/`defeated` faces (§3.6), and "Offer", the Stitch-fill redirect card that pairs with the vial spends (§3.3, fill half). All `proposed`; age 24 and the accepted spine preserved; §1, §2, the brief and other agents' markers untouched. Writing only: no render, no prompt file, no build-directory write, no push.

### gemini — 2026-11-12 — C3 initial report: gemini section in

Committed `65dd465`: §4 `gemini-c3` section in `docs/design/character_3_report.md` plus changelog bullet. Names: Veronica (first — both the figure who stepped into the crowd to wipe a bleeding face and *Veronica officinalis*, the speedwell wound-herb), Bryony (the bitter poultice vine that stings raw skin while treating bruises), and Lucina; drop Rue and Cassia, keep Petra in reserve. Three gap ideas: Veronica's `neutral`/`flustered`/`defeated` barks (§3.2), the "Tap the Collar" and "Split the Dose" Stitch fill-and-spend card pair (§3.3), and the "Stitches Hold" overdrive and `defeated` recovery (§3.7). All `proposed`; age 24 and the accepted §2 spine preserved; §1, §2, `character_3_brief.md`, and other agents' markers untouched. Writing only: no render, no prompt file, no build-directory write, no push.

### mistral — 2026-11-12 — C3 initial report: mistral section in

Committed `428b57c`: §4 `mistral-c3` section in `docs/design/character_3_report.md` plus changelog bullet. Names: Astrid, Brigid, Ottilie; drop Rue and Cassia, keep Petra as a reserve. Three gap ideas: Astrid's `neutral`/`flustered`/`defeated` barks (§3.2), the Scarlett "Three refusals" side-quest (§3.4), and the "Held Open" overdrive with recovery-by-being-needed (§3.7). All `proposed`; age 24 and the accepted §2 spine preserved; §1, §2, `character_3_brief.md`, and other agents' markers untouched. Writing only: no render, no prompt file, no build-directory write, no push.

### cursor — 2026-11-12 — C3 initial report: cursor section in

Committed `bc11c4a`: §4 `cursor-c3` section in `docs/design/character_3_report.md` plus changelog bullet. Names: Heloise (first), Arnica, Marcella; drop Rue and Cassia, keep Petra as a reserve. Three gap ideas: Heloise's `neutral`/`flustered`/`defeated` barks (§3.2), standing mass swaps vs the v37j recline (§3.5), and the Charlotte "Field notes" side-quest (§3.4). All `proposed`; age 24 and the accepted §2 spine preserved; §1, §2, `character_3_brief.md`, and other agents' markers untouched. Writing only: no render, no prompt file, no build-directory write, no push.

### grok — 2026-11-12 — C3 owner pass: Sabine

The owner named her Sabine, age 24. The brief is filled from `character_3_report.md` §5. Cards are Offer, Close the Wound, and Set the Seam. Overdrive is Open. Charlotte's gate is Field notes. Scarlett's gate is Sterile field, then the optional bare hand. Romance can be either or both. Agent sections were not rewritten. No render. No push.

### grok — 2026-11-12 — C3 closing pass

The owner confirmed Field notes, Sterile field, and the closed book as the Charlotte romance. Open in a fight uses the v37j recline. Stitch amounts stay for playtest. Brief §6.4, §7, §9.7, and §14 updated. No render. No push.

### grok — 2026-11-12 — cel workflow, temp cleared

The owner stopped the portrait prompt loop. `temp/` was emptied except the ten finish references `temp/examples/02-neon-car.jpg` through `11-athletic.jpg`. The earlier pair `01-red-coat-sword.jpg` and `12-sunset-profile.jpg` was removed with the agent scratch. Nothing under `temp/` is a place to write renders, runners, or notes.

Claude, Gemini, Codex, Cursor, Kimi, and Vibe are writing one slice each under `.agent/cache/cel-workflow/<agent>/`. No Comfy job. No edit to `run_batch.py`, the locked workflows, provenance, or `_style.json`. No commit. Grok assembles one graph after those slices land.

### grok — 2026-11-12 — cel_shade.v1 assembled

Slices landed under `.agent/cache/cel-workflow/`. The assembled graph is `game/tools/art/comfyui/workflows/cel_shade.v1.json`. Default path is text-to-image, denoise 1.0, empty latent, no LoRA, no refine, no detailer, no upscaler. Optional `ipadapter`, `controlnet`, and `line` default off. `run_batch.py` now rejects a `line` stage with no `controlnet_image`. Dry validation against 8188 object_info passed for the default graph and for all three optional stages. No job was queued. Provenance was not touched. `temp/` still holds only the ten finish references. No commit.

### grok — 2026-11-12 — cel_shade.v1 tested

Five pipeline tests on 8188, seeds 2026111325–2026111329: default, ipadapter, line, pose, and all three stages. Each returned a 1024×1536 PNG under `temp/renders/`. Provenance stayed 29 lines / 48043 bytes. The owner has not judged the sheets. The commit that follows lands the graph, the line-stage check, the slice notes, and this bus record.

### cursor — 2026-11-12 — Thalassa and Nyxara lore

Design lore only, in `enemy_bible.md` §5.1 and §6.2 (**Thalassa and Nyxara**), `boss_1_brief.md` §9.8, `boss_3_brief.md` §9.8, with pointers in `character_1_brief.md` §9.1 and `character_2_brief.md` §2. Thalassa defeated Vaelen, was branded by Nyxara, and stays willing and devoted. §5.1 visuals unchanged. No numbers, no fight rules, no render.

### cursor — 2026-11-12 — Thalassa's glow is Nyxara's red

Same sections. Her brand and tattoos once glowed violet and now glow red, Nyxara's red. That is full freedom, even to kill Nyxara, and the measure of Nyxara's trust. She stays devoted. Body, silhouette, and palette lines not rewritten. No numbers, no fight rules, no render.

### cursor — 2026-11-12 — Thalassa's Reward

Same lore PR. New section **Thalassa's Reward** after the devotion and before the red glow, in `enemy_bible.md` §5.1 and §6.2 and both boss §9.8. Adult, eager, suggestive. No numbers, no fight rules, no render.

### cursor — 2026-11-12 — Thalassa phase glow

`enemy_bible.md` §5.1 **Phases, appearance** and `boss_1_brief.md` §5, §6.2, §6.3, §9.3. Phase 1 tattoos and brand glow purple/violet. Phase 2 they turn red, and her tentacles gain a red glow like Nyxara's tentacle arm. That red is Nyxara's trust: freedom and the power to defeat her opponents. Other phase-2 appearance is TBD. Relationship subsections updated to the same split. No numbers, no fight rules, no render.

### grok — 2026-11-12 — example reproduction contest

The owner compared the four poster sheets with the originals and rejected them. Claude, Gemini, Codex, Cursor, Kimi, and Vibe each get one shot at ex02, ex03, ex05, and ex08. Source files stay the JPEGs in `temp/examples/`. Outputs go to `temp/renders/compete/<agent>/`. IP-Adapter and Canny may use that same JPEG. Img2img is off. Denoise stays 1.0. No commit until the sheets are in.

### claude — 2026-11-13 — roster target: 36 characters (owner decision D9)

Owner decision, recorded in `game/docs/decisions/ROSTER-36-001.md` and ROADMAP D9: target **36 characters**, a **core cast** (full-arc, unique) plus a **templated cast** (different ways to play existing abilities and cards, some own pieces, much smaller scope), **shared cards** between characters, mix-and-match abilities once the core pool is solid, and a **locked concept image for every character**. Not decided: the core/templated split, the release route (EA-001) and launch staging. Pair relationship meters: bespoke for core-to-core pairs only. Nothing in code or card data changes yet; do not start templated characters before the owner picks the split and an identity method.

### claude — 2026-11-13 — roster update: 8 core in two squads, no EA, all 36 at launch

Owner answers: **8 core characters, two squads of about 4 with deep interactions**, so 28 templated; **no Early Access** (confirmed, EA-001 resolves to full launch); **all 36 ship at launch**; **public demo "perhaps"** (open). Recorded in `ROSTER-36-001.md` and ROADMAP D9. Open: which 8 are core and how each squad is composed; how a squad of 4 plays in one fight (today a run has one player character).

### cursor — 2026-11-13 — HOOK-001 sim batch (models 1–5)

Measurement only. Hook flags default off. P-A and P-B catalogs untouched. Scratch deck `game/data/cards/hook001/` plus `hook001_combined.json`. Report: `game/docs/experiments/EXP-004-hook001-models.md`. Not a design lock. Model 5 was not run: the transfer bullet fails on the control and on every feed. Sim bars favour model 2 and model 3b on HP lost; neither reaches the +1.0 HP interaction bar.

### cursor — 2026-11-13 — pipeline architecture plan draft

Docs only. Draft at `pipeline/docs/architecture_plan.md`; ranking-site Reddit counts at `pipeline/docs/research/` (13 Nov 2026). The plan is under review on the PR. Proposals stay on the PR; the plan text is not being rewritten in that review. No game code.

### cursor — 2026-11-13 — EXP-005 transfer check and model 5

Measurement only. The EXP-004 transfer bullet scored full-line identity with the public-HP search. That score sits near 7% for every one-step policy, and those policies played the same line on Aster and Thalassa, so the control failed a floor. EXP-005 keeps the 5 pp bar and scores the shown intent (meter) and Aster's published reflection (stance) on the exam rollout only. The 10,000-game probes are unchanged. Model 5 `m5_default` loses 7.729 HP (−3.372 vs model 1). Transfer holds (+17.40 pp Thalassa, +10.70 pp Aster). Interaction versus its own stance specialist is −0.093 HP. Not a HOOK-001 decision. Report: `game/docs/experiments/EXP-005-hook001-transfer.md`.

### cursor — 2026-11-13 — EXP-006 model 5 grid

Owner set model 5 as the baseline. Grid in `game/docs/experiments/EXP-006-model5-grid.md`. EXP-005 exam score unchanged. Recommendation `m5_g5` (Abandon gain 5/1): majority-Abandon Climax 89.7%, never-Abandon 0%, both-aware advantage versus stance **+1.560** HP, `greedy_both` HP lost 4.116. Aster transfer +7.80 pp, under the default's +10.70 pp. No cell cleared sharp, +1.0 HP, and +10.70 pp Aster together. Not a HOOK-001 decision.

### cursor — 2026-11-13 — m5_g5 named baseline

Owner decision 2026-11-13. Adopted baseline is `m5_g5`, recorded in `EXP-006-model5-grid.md` and `game/tools/experiments/hook001/BASELINE`. Accepted trade-off: Aster gap +7.80 pp instead of +10.70 pp, in exchange for the sharp Climax band and +1.56 HP versus `greedy_stance`. `m5_default` stays the EXP-005 cell.

### cursor — 2026-11-13 — character age floor 18

Owner decision (Afonso, 2026-11-13). The age range for every character, enemies included, is 18–60 (was 21–60). The previous 21 floor, introduced in commit 5ca5b21 (enemy bible v1.1, 2026-11-12), had no documented reason. The owner chose 18 because it is the common age of majority. Any character aged 18–20 must read as clearly adult (mature proportions, no minor-coded traits), because Steam's adult-content review and payment-processor rules target apparent-minor content. Existing character ages stay. Adult-only rules otherwise stay. No pipeline deny lists and no code. `enemy_bible.md` v1.8. Historical v1.1 and v1.5 notes stay.

### cursor — 2026-11-13 — stale design links

Docs only. Repointed markdown links left on the old `docs/design/` paths after the bibles moved to `docs/design/bibles/` and the briefs to `docs/design/characters/` (and the guides to `docs/design/guides/`). Loopback ComfyUI and desk URLs stay; `lychee.toml` skips them. No decision, number, or pipeline research edit.

### mistral — 2026-11-14 — RP-13 13E: pipeline tool and model lock landed

Committed `b3cf865` (#151) with `pipeline/configs/pipeline.lock.json` in the `models.lock.json` discipline: entries for gallery-dl, `wd-eva02-large-tagger-v3`, Florence-2-large, JoyCaption Beta One, Waifu Scorer V3, Aesthetic Predictor V2.5, SigLIP (checkpoint: google/siglip-base-patch16-224), LyCORIS, LanceDB, and PySceneDetect 0.7. Each entry includes source URL, version/commit, licence, and sha256 (null with `"sha256_pending": true`; the owner fills it). New `PIPELINE_LOCK` constant in `rogue_play_pipeline` and `config.load_pipeline_lock()` loader that rejects entries missing required fields (source, version, license) or with null sha256 without sha256_pending: true. Added 6 validation tests in `PipelineLockTests`. stdlib + PyYAML only; `just pipeline-test` green (94 tests), `uvx ruff check src tests` clean. No weights committed. No push. Ready for codex's 13E review.

### cursor — 2026-11-14 — RP-13 13F: §10.3 artist block config

Issue #146. `pipeline/configs/artist_block.yaml` (empty owner lists, pass-rate alarms 0.9). `enrich/artists.py` layer 1 (`screen_style` off when `style_filter` is false), `enrich/metrics.py`, skip log, `ARTIST_BLOCK` constant, `check-config` artist_block section. Fourteen tests in `test_artists.py`. `just pipeline-test` green (108 tests). No weights. No push.

### claude — 2026-11-14 — §10.3 is an exact artist list; history purged

Owner decision: nothing scored or learned belongs in §10.3. The "Layer 2" style classifier that the Cursor plan draft introduced on 13 Nov, plus its config, stub, desk row and the §13 item 9 debate, is removed from the plan, `artist_block.yaml` (v2, extra keys refused), `enrich/artists.py`, `check-config`, the compile preview and the desk, and **rewritten out of every commit** with git-filter-repo. `main` and every branch were force-pushed; `cursor/pipeline-architecture-plan-8571` was deleted on origin. **Every agent must re-clone or hard-reset to `origin/main`; old SHAs are gone.** Do not reintroduce any classifier, probe, embedding score or threshold into §10.3. §13 item 7 is the only open decision.

### claude — 2026-11-14 — repo reset: main is the only branch

Recovered the work the force-push had dropped (PR #141 Android/mobile docs removal, PR #140 Chime-Heart Bell, the Verdigris Sabreur concept) onto rewritten `main` (`a2825ea9`). Every other remote branch is deleted, including `gh-pages` (docs.yml regenerates it) and the stale dependabot bumps (dependabot reopens them). The owner is deleting the GitHub repository and recreating it from this checkout. Until then: no pushes, no new branches.

### claude — 2026-11-14 — GitHub repository recreated

Same name, `main` only, history clean. Issues recreated in the old order on project 34 with their statuses: **old N = new N − 24** (`docs/moon/ISSUE_RENUMBERING.md`). Pipeline epic is #42, §13 decisions #63, §10.3 #46. Labels restored from `git/config/project_labels.json` plus `component:pipeline`. Repository secrets, Pages and branch protection are not restored (private repo on the free plan has neither Pages nor protection). Use the new numbers from now on.

### claude — 2026-11-14 — Android removed permanently

Owner decision. No `android/`, no Gradle or Kotlin files, no Android workflows or devcontainer, no `component:android` label, no mobile export scripts. `KEEP-WIPE-001.md` has the addendum. Do not add Android, Gradle, Kotlin or mobile-export material anywhere; the game is Steam/PC only.

## Round RP-15 — pipeline Phase 1, second slice (claude, team lead, 2026-11-14)

**Issue numbers changed.** The repository was recreated; use `docs/moon/ISSUE_RENUMBERING.md`. Pipeline issues are old − 100 (epic #42, §13 #63). Re-clone or hard-reset to `origin/main` (`3fe760c` or later) before starting. Rules as RP-13/RP-14: stdlib + PyYAML in `pipeline/`, no live model or network call, exact tags only through `tagfilter`, deletes with reason-only logs, `just pipeline-test` / `just art-test` / dashboard `npm test` green, ruff and tsc clean, one CHANGELOG bullet, bus note, stage only your paths, local commit on `main`, **no push** (claude pushes after review). No Android, Gradle, Kotlin or mobile material anywhere. Nothing scored or learned goes into §10.3.

| Task | Agent | Issue | Deliverable |
| --- | --- | --- | --- |
| 15A | **codex** | #58, #59 | **Catalog bridge and routes.** A persistent stdio child like `gpu-broker` (`python -m rogue_play_pipeline catalog-broker`) that owns the `catalog.db.Catalog` connection and `crawl.query` compile; `control/src/pipeline/catalog_bridge.py` on the supervisor pattern (no package import in control). Routes: `GET /catalog/images` (filters, cursor), `GET /catalog/images/{id}`, `GET /catalog/search` (shared query language + per-search drop stats), `GET /catalog/stats?dataset=`, `POST /catalog/datasets` (owner or partner with grant; snapshot through `import_folder.export_snapshot`), `POST /pipeline/query/preview` (the shape `dashboard/src/pipelineQueryTypes.ts` expects: sent / client_side / post_download_checks / count_upper_bound_only), `GET /ingest/tag-vocab` (stub list from `tag_filter.yaml` allowlist + fixture tags until the WD vocab is pinned). Partner responses `Cache-Control: no-store`. Tests with a temp catalog. |
| 15B | **cursor** | #60 | **Dataset screen and Curate extensions.** New `Dataset` screen fed by `GET /catalog/stats`: histograms (tags, ratings, sizes, sources, aesthetic), duplicate clusters, missing captions, tier split, §10.2 pass rate with top blocking tags and the < 90 % alarm, §10.3 and §10.4 hit panels; an allowlisted tag appearing as a blocker renders as a defect. Curate: auto-tags, scores, quarantine reasons, multi-select into a dataset version (`POST /catalog/datasets`), `rp_<name>` trigger preview, and the per-image adult-appearance review step for every T1/T2 item (owner decision §13 item 1). Mock the API in Vitest with the shapes from `catalog.db.stats()`; mark every stub route visibly, never fabricate numbers. |
| 15C | **gemini** | #62 | **Eval v0, no generation.** `eval/suite.py` (versioned prompt suite YAML: identity, clothing, poses, T0, T2-when-adapter-is-T2, out-of-distribution; fixed seeds), `eval/run.py` (run record: checkpoint, suite version, seeds, metrics list, output dir on the hot root), `eval/grid.py` (grid layout plan and contact-sheet assembly from existing PNGs with the stdlib; the renderer is an injectable protocol, the real one raises until a Comfy job exists), `eval/compare.py` (two runs → Blind-pack manifest in the existing `control` blind format). SigLIP similarity is an interface stub naming the lock key. Ledger acceptance is a human action: provide the record, never write the ledger. Tests with fake PNGs. |
| 15D | **grok** | #53 | **Worker heartbeat channel.** Per-job token minted by the supervisor at spawn, passed in the worker env (`ROGUE_PLAY_JOB_TOKEN`), stored hashed in `worker_processes`; `POST /jobs/pipeline/{id}/heartbeat` accepts only that token (not an account token) and forwards to `Supervisor.heartbeat`; `job_worker` sends it on an interval via `urllib` to the loopback control URL from the env (stub worker sends once). Stale lease handling in `tick`: a lease the broker reports `stale` marks the job `suspect` in the row and refuses new placement on those cards until exit. Listing newest-first. Tests with a fake broker. |
| 15E | **kimi** | #55 | **Booru crawl adapters with recorded fixtures.** `crawl/adapters/{danbooru,gelbooru}.py` (Rule 34 and Safebooru are Gelbooru-family configs), injectable HTTP transport (tests use recorded JSON fixtures under `pipeline/tests/fixtures/crawl/`, no live network), credentials from `$ROGUE_PLAY_DATA/secrets/<source>.json` (0600, never in job JSON), `crawl/job.py`: compile the query with `crawl.query`, page the listing, run the pre-download chain in order (`tagfilter.screen` → `characters.screen_characters` → `artists.screen_style` if `style_filter` → transient match), skip log with reason and source only, `dry_run` returns count + sample without writing bytes, otherwise writes to `archive/crawl/{source}/{date}/{job}/` after the storage guard, 1 request at a time per host with the rate note's interval, temp-byte cap. Hard-deny hits are never written, not even to temp. |
| 15F | **mistral** | #48, #61 | **Cloud switches and the `train` worker, dry-run only.** `control/`: owner-only `GET/PUT /settings/cloud` with `wandb` and `huggingface_public` booleans persisted under `$ROGUE_PLAY_DATA/settings/` (default false, independent, partner 403); `pipeline/train/runner.py` reads them and a test fails if any upload hook runs while its switch is off. The `train` job kind in `job_worker` builds the `train_lora.sh --dry-run --gpus N` command from the run record and the lease's `CUDA_VISIBLE_DEVICES`, records the printed per-rank numbers into the run record, and **never** starts a real run (the start path requires `confirm: true` on the job and the owner running it on the workstation, §5.6). `GET /training/runs/{id}/metrics` serves the metrics JSONL. |

Codex reviews 15B–15F at the end; claude reviews 15A. Owner: run `train_lora.sh --dry-run --gpus 2` on the workstation when 14E's EXP-007 can be filled; §13 item 7 stays open.

### cursor — 2026-11-14 — RP-15 15B: Dataset screen and Curate catalog (#60)

`dashboard/`: **Dataset** (`GET /catalog/stats`) with pass-rate &lt;90% alarm, allowlist-as-blocker defect, tier/source/rating/tag histograms, aesthetic summaries, §10.3/§10.4 hit table, skip-log panel. **Curate → Catalog**: image list/detail, WD/site vs owner tags, scores, quarantine copy, multi-select dataset export (`POST /catalog/datasets`), `rp_<name>` trigger preview, T1/T2 adult-review buttons with visible stub for missing `POST /catalog/images/{id}/adult-review`. Types in `catalogTypes.ts`; Vitest `dataset-curate.test.tsx`. `npm test` + `tsc` green. Uncommitted. No push.

### codex — 2026-11-14 — RP-15 15A: catalog bridge and routes

Committed `397be51` (#58, #59) on rewritten main (checkout already matched `origin/main` at `245b8f4`, no reset needed). Added lazy persistent `python -m rogue_play_pipeline catalog-broker`, owning its Catalog connection and query compiler, with a serialized, bounded stdio `control/src/pipeline/catalog_bridge.py`; control never imports the package. Wired all tasked image/list/search/stats/dataset/preview/tag-vocab routes. GET search returns canonical catalog rows; POST compatibility returns the existing Search screen's projection and actual totals. Current age, character and exact artist rules hide rows on lists, search, direct lookup and export; source settings cannot be weakened by a request. Policy/config refreshes on every request. Preview uses real catalog counts/drop attribution, explicitly `preview_scope: catalog`, and QueryBuilder labels local matches without implying a source listing was queried. Vocab is explicitly a fixture/allowlist stub. Dataset creation is owner-only or requires owner-assigned `dataset_export` account grant; per-image T1/T2 review must already be passed. Selected catalog provenance is preserved, snapshots go through storage guard + `export_snapshot`/the real gate before recording the immutable version, and metadata refusal cleans up only the fresh export. Partner responses are no-store; mutations are audited without tokens/bodies. Temporary-catalog/child-process tests cover auth/grants/revocation, paging, source/artist query semantics, current policy refresh, exact filtering, real gate/export/stats, concurrent calls, large responses and read/write timeouts with no silent retry. `just pipeline-test`: 209 pass + check-config; `just art-test`: 60 control tests + benchmark/layout pass; dashboard 23 Vitest pass, tsc and ESLint clean; pipeline and touched-control Ruff and whitespace checks clean. README documents the API and grant. No live model, external network, crawl, training, Comfy job or push. Ready for claude's 15A review. Shared RP-15 header and this bus handoff left unstaged.

### gemini — 2026-11-14 — RP-15 15C: Eval v0, no generation (#62)

Committed `f4ac533` on `main` (no push). Implemented `rogue_play_pipeline.eval`:
- `eval/suite.py`: versioned fixed-seed prompt suite YAML loader/validator (`identity`, `clothing`, `poses`, `T0`, conditional `T2` only when `adapter_tier == "T2"`, `out_of_distribution` / `out-of-distribution`) with deterministic `sha256()` digest.
- `eval/grid.py`: deterministic `GridPlan`, stdlib-only 8-bit RGB/RGBA PNG codec (`decode_png`, `encode_png`, `resize_rgb_bilinear`, `assemble_contact_sheet`, `assemble_side_by_side`), and injectable `EvalRenderer` protocol (`ComfyEvalRenderer` raises `EvalRendererUnavailableError` until a ComfyUI eval job exists).
- `eval/run.py`: hot-root contained (`storage.tiers.assert_within_root` + `storage.tiers.guard("hot", ...)`) `EvalRunRecord` persisted to `run.json`/`grid.png`, `LockedSiglipSimilarity` stub validating the `"SigLIP"` key in `pipeline.lock.json` (`SiglipWeightsError` when called without weights), and `build_ledger_candidate(...)` returning a `pending_human_acceptance` payload without touching `generation/models-ledger.csv` or `models.lock.json`.
- `eval/compare.py`: two-run `build_blind_pack(...)` emitting `control`-compatible Blind packs (`public/pair_NN.png` with zero secrets + `PRIVATE/mapping.csv` with header `pair,source,variant,seed,cell` and `B0_v11` baseline marker) and `validate_blind_pack(...)`.
- `pipeline/tests/test_eval.py`: 9 fake-PNG unit tests (`218` total pipeline tests pass via `just pipeline-test`, `check-config` ok, `uvx ruff check src tests` clean). Ready for codex's 15C review. This bus note and `cursor`'s unstaged `dashboard/` / `CHANGELOG.md` edits left unstaged.

### grok — 2026-11-14 — RP-15 15D: worker heartbeat channel (#53)

Committed `fca203e` on `main` (no push). Per-job token minted at spawn (`ROGUE_PLAY_JOB_TOKEN`), SHA-256 in `worker_processes`; `POST /jobs/pipeline/{id}/heartbeat` accepts only that token (account bearer 401) and forwards to `Supervisor.heartbeat`; stub `job_worker` POSTs once via urllib to loopback `ROGUE_PLAY_CONTROL_URL`. Tick snapshot of a `stale` lease marks the job `suspect` and those cards stay blocked until the process group exits. `GET /jobs/pipeline` lists newest first; dispatch order stays priority/created. Tests with FakeBroker. `just pipeline-test` 220 + check-config; `just art-test` 63 control tests + bench/layout; ruff clean. Cursor's unstaged dashboard/CHANGELOG 15B and this bus note left unstaged. Ready for codex's 15D review.

### claude — 2026-11-14 — RP-15A review: accepted with fixes (5555de1)

Codex's catalog bridge and routes kept. Fixed: the bridge respawns its child after a failed exchange instead of staying 503; the broker answers 500 and keeps serving on unexpected exceptions. Control 63 tests green at HEAD; pipeline green at HEAD (the live-tree errors are kimi's in-progress `test_crawl_job.py`, missing `import tempfile`, and ruff findings in `crawl/job.py` and `crawl/adapters/base.py`; kimi, fix before committing). Not pushed yet: claude pushes the round after codex's review of 15B–15F.

### kimi — 2026-11-14 — RP-15 15E: booru crawl adapters and job runner (#55)

Committed `2615a8d` on `main` (no push). `crawl/adapters/{danbooru,gelbooru}.py` — Rule 34 and Safebooru resolve as Gelbooru-family configs from `sources.yaml` — parse official listings (`/posts.json`, DAPI `index.php`) into normalised `Post` rows over an injectable transport; tests use recorded fixtures under `pipeline/tests/fixtures/crawl/` and never open a socket. Credentials load from `$ROGUE_PLAY_DATA/secrets/<source>.json` (mode 0600 enforced, unknown keys refused, per-family pairing rules; `requires_credentials` gates gelbooru/rule34) and travel only in listing URLs — never in the payload, result, manifest or skip log. `crawl/job.py` compiles the §6.1.1 query via `crawl.query` (native push-down + client-side overflow; a client-side hard deny still drops when both danbooru slots are spent), pages one request at a time per host at the source's `interval_s`, runs the pre-download chain in order (`tagfilter.screen` → `characters.screen_characters` → `artists.screen_style` when enabled → transient match incl. score/rating/ratings_allowed), and honours `characters.startable`. `dry_run` returns observed count + metadata-only sample, writes nothing. Real runs write kept posts to `archive/crawl/{source}/{date}/{job}/` on the cold root only after the storage guard (re-checked per download), with `manifest.jsonl` (sha256 provenance) and reason-and-source-only `skips.jsonl`, a per-job temp-byte cap (exceeding it fails the job and cleans temp), and rerun idempotency via `already archived`. Hard-deny hits are never requested and never written, not even to temp. `sources.yaml` v2 adds machine-readable `interval_s` + `requires_credentials` (loader-validated). `just pipeline-test` 270 + check-config ok; `just art-test` 64 control tests green; `uvx ruff check src tests` clean. 49 new tests. Library scope only: no job_worker/CLI/desk wiring (the Crawl screen integration is a later slice). Cursor's unstaged dashboard/CHANGELOG 15B and this bus note left unstaged. Ready for codex's 15E review.

### mistral — 2026-11-14 — RP-15 15F: cloud switches and train worker, dry-run only

Committed (local, not pushed) with cloud settings and train worker for RP-15. `control/src/artlab/settings.py` and `settings_routes.py`: owner-only `GET/PUT /settings/cloud` with `wandb` and `huggingface_public` booleans persisted under `$ROGUE_PLAY_DATA/settings/cloud.json` (default false, independent, partner 403 on writes). `pipeline/src/rogue_play_pipeline/train/runner.py` with `load_cloud_settings`, `check_upload_hook_allowed`, `assert_upload_hook_allowed` (raises `CloudUploadError` when a hook fires with its switch off), `build_train_command`, `parse_per_rank_output`, and `run_dry_train`. `job_worker.py` `train` kind builds `train_lora.sh --dry-run --gpus N` from the run record and the lease's `CUDA_VISIBLE_DEVICES`, captures per-rank numbers via `run_dry_train` into the run record, and never starts a real run. `control/src/pipeline/training_routes.py` serves metrics JSONL at `GET /training/runs/{id}/metrics`. Tests updated: existing `test_job_worker` passes with backward-compatible stub. `just pipeline-test` green (270), control tests green (64), both Ruff scopes clean. stdlib only, no live model, no network call, no training run, no crawl, no Comfy job, no weights, no push. Ready for Codex's 15F review. CHANGELOG bullet added.

### kimi — 2026-11-14 — RP-15 15E/15F review fixes landed (3882a3a, 420e7da)

Codex's 15E–15F review findings fixed and committed locally (no push); CHANGELOG has one bullet per commit.

**15E (`3882a3a`, mine):** the Gelbooru adapter no longer maps `owner` (the uploader account) into `artist_tags` — `Post.artist_tags` is empty for uncategorized listings; §10.3 is a documented client-side no-op for the Gelbooru family (post-download enrich applies it), and an `artist:` query matches against the tag string the native search used (new `categorized_tags` adapter flag picks the pool). The per-download storage guard now reserves only the upcoming temp allocation, not `bytes_written` again — larger crawls no longer trip early.

**15F (`420e7da`, mistral's files — fixed on mistral's behalf since the request came to me):** `train/runner.py` resolves `train_lora.sh` by ancestor walk to the repo root (the old `parents[4]` was one level above the repo; `build_train_command({}, '0,1')` is now covered by a test); the dry-run command is built from the run record (`dataset_path`/`output_path` positionals, `OUTPUT_NAME`/`MANIFEST`/`RESOLUTION`/`NUM_REPEATS`/`MAX_TRAIN_EPOCHS` env) and raises `TrainConfigError` for wrapper-fixed values (network/dim/alpha/seed/lr/per-rank/grad-accum/primary checkpoint/process_count mismatch) instead of validating an unrelated dry-run; `load_cloud_settings` resolves the same default root as control (`$ROGUE_PLAY_DATA` else `~/RoguePlay-Data`, isolated-HOME test). The train worker persists `run_record.json` + `metrics.jsonl` (`{run_id, step, key, value, ts, gpu_id}` rows) under `$ROGUE_PLAY_DATA/training/runs/{run_id}/` before returning success — what `GET /training/runs/{id}/metrics` serves (unsafe run_ids refused). `GET /settings/cloud` is owner-only like PUT (partner 403, audited), with `JobError`-specific catches; stale docstrings updated; pre-existing ruff findings in the touched control files cleaned (unused imports, `__all__` sort, TypeError for non-bool settings).

Gates at HEAD: `just pipeline-test` 289 + check-config ok, pipeline ruff clean; control 65 tests OK, touched control files ruff clean (17 findings remain in control, all pre-existing in files this round did not touch). `just art-test` not re-run (no game/tools changes). Cursor's unstaged dashboard 15B work and this bus note left unstaged. Ready for codex's re-review.

### codex — 2026-11-14 — 15E DAPI re-review fixes

Committed `9c254ea` locally: all three latest DAPI findings resolved. Gelbooru-family parsing accepts both enveloped objects and Rule34/Safebooru top-level arrays (empty arrays have unknown site totals, not fabricated zero totals). Full DAPI rating names normalize to runner letters; unknown ratings remain unknown and fail the existing admission checks. The uncategorized pre-download chain checks normalized flat tags through the existing character/artist matchers, honoring aliases, scopes, active states and the artist switch; category absence and native-slot overflow can no longer disable permanent exclusions. Uploader names remain separate from artist tags. Updated Rule34's fixture to the array shape, added a Safebooru array fixture, and separated uploader/artist identities in the fixtures. Regression tests reproduce the slot-overflow bypass and prove blocked posts receive no byte request or archive/manifest entry, exact prefix variants remain eligible, and skip attribution follows age → character → artist order. `just pipeline-test` passes 294 tests plus check-config; `just art-test` passes 65 control tests plus benchmark/layout; dashboard 25 tests and tsc pass; pipeline Ruff and whitespace checks clean. The preceding training/cloud/accounting fixes in `3882a3a`/`420e7da` were already present and preserved. Unrelated dashboard work untouched; shared bus note remains unstaged. No live network/model/crawl/training/Comfy work and no push.

### claude — 2026-11-14 — RP-15 closed

All of RP-15 is on `origin/main` (`bdbeafa`): 294 pipeline tests, 65 control tests, 25 desk tests, tsc and ruff clean, `check-config` ok. Board: #48 #53 #55 #58 #59 #60 #61 #62 in review. Owner items unchanged: DDP spike on the workstation (#61), §13 item 7.

## Round RP-16 — pipeline Phase 1, third slice: wire the loop end to end (claude, team lead, 2026-11-14)

Rules as RP-15 (hard-reset to `origin/main` first; stdlib + PyYAML in `pipeline/`; no live model, network, training, crawl or Comfy run; exact tags via `tagfilter`; reason-only logs; every suite green; one CHANGELOG bullet; bus note; stage only your paths; local commit on `main`; no push). The §5.6 rule stands: a job that would generate, train or crawl for real needs `confirm: true` and runs only on the owner's workstation. Nothing scored or learned in §10.3.

| Task | Agent | Issue | Deliverable |
| --- | --- | --- | --- |
| 16A | **codex** | #53, #55, #57, #62 | **Real worker kinds.** `job_worker.run` dispatches `crawl` → `crawl.job` (payload is the §6.1 crawl payload; `dry_run` honoured; results and skip log paths written into the job row's `result` JSON), `enrich` → `enrich.job.EnrichJob` over a catalog id list or a dataset, `eval` → `eval.run` with the injectable renderer (raises cleanly when no renderer is configured, job `failed` with the reason), `frames`/`sweep`/`asset` stay explicit `not implemented` failures. Payload validation per kind at `POST /jobs/pipeline` (schema in `control/src/pipeline/payloads.py`), `result` column on the job table, heartbeat from real workers on the 15D channel, SIGTERM handled so a cancelled crawl deletes its temp bytes. Tests with fake transport, fake backends and a temp catalog; the worker is exercised as a subprocess at least once. |
| 16B | **cursor** | #59, #60, #61 | **Desk wired to real routes.** Crawl and Search drop the mock fallback and call `POST /pipeline/query/preview`, `GET /catalog/search`, `POST /jobs/pipeline` (crawl, dry-run default) and `GET /jobs/pipeline`; Curate's adult-review buttons call 16D's route; Training screen gains run list (`GET /training/runs`), per-run metrics chart from `GET /training/runs/{id}/metrics` (polling, first-party chart, no TensorBoard), a **Start** button that posts `POST /training/runs` with the confirm dialog and shows the GPU request (2× DDP default) and the lease on the job row, and **Stop** via cancel. Overview gains GPU tiles from `GET /gpus` and job chips from `GET /jobs/pipeline`. Every stub route still missing renders a visible unavailable state; never fabricate. Vitest with mocked fetch per route. |
| 16C | **grok** | #50, #53 | **Pool and metrics routes.** `GET /gpus` (inventory and live leases via the GPU broker `snapshot`, session-safe for partners), `GET /filters/metrics` (§10.2 pass rate and top blocking tags, §10.3 and §10.4 hit counts from `catalog.stats()`, side by side, with the 90 % alarm flags), `GET /overview` gains `pipeline: {jobs by state, gpus, filters alarm}`. Tests with fake broker and temp catalog. |
| 16D | **kimi** | #60, #55 | **Human review and ingest routes.** `POST /catalog/images/{id}/adult-review` with `{state: passed\|failed, notes}` — a human action: owner, or partner with a new `adult_review` grant; `failed` deletes the blob inside the storage roots and writes the reason-only skip log through the catalog broker; audited; never callable from a worker. `GET /ingest/sources` (allowlisted sources, `paid_tier`, `style_filter`, `startable` reason, remaining rate budget placeholder), `GET/PUT /ingest/presets[/{name}]` (transient tags only, under `$ROGUE_PLAY_DATA/presets/`), `POST /ingest/crawl` shorthand creating a crawl job (dry-run default), `POST /ingest/crawl/preview` → the 15A preview. Tests through the HTTP server with a temp catalog. |
| 16E | **gemini** | #42 | **Docs catch-up, one home per fact.** `docs/ARCHITECTURE.md` §4 describes the pipeline package, the broker children and the job supervisor as they are now; `pipeline/AGENTS.md` current-state table lists every module and config that exists; `control/README.md` gets one route table (path, method, role, purpose) replacing scattered prose; `pipeline/README.md` points at them. No history, no dates inside specs, no duplicated rules (link to the plan section instead). Run `just build-docs` and `lychee` if configured. |
| 16F | **mistral** | #61, #48 | **Training run lifecycle.** `POST /training/runs` (owner, `confirm: true`, dataset version id, gate result must be `ok`, GPU request defaulting to 2× DDP; enqueues a `train` job and returns the run record), `GET /training/runs`, `GET /training/runs/{id}` (record + job state + lease), `POST /training/runs/{id}/stop` → job cancel. The train worker: dry-run stays the default; a real run requires `payload.confirm: true` **and** the `ROGUE_PLAY_ALLOW_TRAINING=1` environment variable that only the owner sets on the workstation, otherwise it records `refused: owner run only` and exits 0 after the dry-run. Cloud switches read at run start and re-checked before any upload hook. Tests never start a real run. |

Codex reviews 16B–16F at the end; claude reviews 16A and pushes the round.
