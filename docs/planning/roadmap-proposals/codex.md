# Codex — roadmap proposal: accepted art in a playable slice

2026-11-21. Proposal for owner review, not an adopted roadmap or a new repository rule. Lens: delivery order, integration risk, and effort per accepted asset. No renders, downloads, installations, filter changes, or shipping-asset changes were made for this proposal.

## Goals as I read them

The next useful result is a small playable scene whose art survives the trip from approved concept to exported game. It should establish a repeatable route for a character sprite, readable cards and UI, and a short presented clip. Continuous character motion is a separate experiment: an idle that responds to the game has different requirements from a prerecorded story beat.

I would start with one representative encounter and an optional scene playback, using existing art and existing gameplay. This is an art integration slice, not a proposal to reduce the launch roster or invent combat mechanics. Scale to more characters only after measuring cleanup, review and integration work on that slice.

Content tiers remain those in [GDD §4](../../design/game_design_document.md#4-content-tiers) and the [Art Bible](../../design/bibles/art_bible.md): UI, icons and environments are T0; character/card presentation starts at T1; the distinct T2 tier is not redefined here. Content-policy questions belong with the owner and the responsible agents.

## What the guides change about the plan

| Reading | My analysis | Roadmap consequence |
| --- | --- | --- |
| [Short animations §§2–7](../../design/guides/image_gen/short_ai_animations_guide.md) | One camera idea and one action are a useful unit. Rigging moves approved art; image-to-video can change identity between otherwise good endpoints. | Separate presented clips from reusable in-engine motion. Start by evaluating an existing take, then decide whether another generator experiment answers a real question. |
| [Asset creation §§2–3, 6.6, 8–9](../../design/guides/image_gen/ai_game_asset_creation_guide.md) | A clean concept is not yet a sprite or rig. Alpha, pivots, occluded areas and actual UI placement create work after generation. | Import one asset early; retain an editable source; estimate cleanup and integration as well as GPU time. Layer decomposition is a draft, not a completed rig. |
| [HITL guide §§7–10, 12–17, 20–22](../../design/guides/image_gen/image_generation_and_hitl_art_pipeline_guide.md) | Whole-image rerolls repeatedly lose correct details. Small previews concealed failures; scores and attractive thumbnails did not establish acceptance. The card-frame question is unresolved. | Prefer local repairs and explicit export recipes. Inspect individual frames/crops and watch playback. Compare card layouts inside the real UI before choosing a new aspect ratio. |
| [AI development §§4–7](../../design/guides/ai_game_development_guide.md) | Editor success, package success and human approval are different observations. More generated output is not necessarily more finished game. | Make an exported slice an early milestone. Keep its integration evidence and its remaining art decisions separate. |
| Art Bible §§1, 3.3–3.4 and GDD §§4–5 | Combat readability and expressive states are product needs. Concept provenance and runtime asset metadata serve different purposes. | Use the existing manifest and register as the starting point; avoid declaring all concept images ready merely because they have a sheet or a successful render row. |

These documents are guidance. Their tool catalogues are leads rather than instructions to install the entire stack. I have not independently revalidated every vendor/model/version claim in them. The primary Godot references checked for the specific proposals below are linked alongside those claims.

## Current evidence and limits

Read against `main` at `e99b2943`, with the current agent bus and open `roadmap:art` issues, on 2026-11-21.

- **The first clip experiment already exists.** `game/art/ai-register.csv` records VC16-2, `courtyard-aftermath-vial-pilot.mp4`, as an owner-picked T1 proof of concept, status `owner_approved_draft`, not a shipping asset. It also records the `.ogv` conversion. `ffprobe` confirms that the latter is Theora/Vorbis, 480×640, 24 fps, 6.041667 seconds and 2,120,009 bytes. The register leaves model, licence and seed unknown. I did not watch or artistically approve the clip; metadata is not a visual verdict. A new pilot is therefore not automatically the next dependency of [#99](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/99).
- **The runtime manifest still lists 43 placeholders:** 29 `card_art`, 12 `enemy_art`, two `background`. The concept roster and this runtime inventory are different populations. The opportunity is conversion and integration, not just another full-roster generate.
- **Export selection needs an early audit.** Both Linux and Windows entries in `game/export_presets.cfg` use `export_filter="all_resources"`; the exclusions do not explicitly exclude `art/concepts/`. This is a risk that importable research/concept resources enter a package independently of manifest acceptance. I have not inspected a built package, so I am not claiming that a particular file has shipped.
- **Existing tools already cover much of the still path.** `card_art.json`, `enemy_sprite.json`, `background.json` and `character_lock.v1.json` use the segmented workflow format. `regress.py` plans expression/pose jobs and compares requested seeds; `sheet_status.py` reports lock candidates and render coverage. Neither a filename pattern nor `N/M rows ok` is an owner lock or an engine-import verdict. `card_frame.gd` already binds both stance faces: test art against that real layout.
- **Live hardware:** read-only `GET /system_stats` on port 8188 reported Linux, ComfyUI 0.43.2, two RTX 3090 Ti devices with about 24 GB each, and about 123.4 GiB system RAM. Port 8189 refused the probe. No queues were changed or jobs interrupted.
- **Local model facts:** the lock lists 12 still-image-related model paths, including Illustrious, its WAI checkpoint, VAE, ControlNet, IP-Adapter, detectors, BiRefNet and upscalers. All 12 paths exist under `~/ComfyUI-Installs/ComfyUI/ComfyUI/models/`; the older Hyperion path in the HITL guide does not exist here. Existence was checked, not file hashes or successful inference. No video model is listed in the lock; that does not prove there are no unlisted weights elsewhere.
- **Capacity is not throughput.** Two 24 GB devices do not demonstrate that a proposed video graph fits or can use both. Cursor's measured still-render timings are useful for scheduling still work, not a video throughput benchmark. Human cleanup, review and exported-game playback remain unmeasured for this proposed slice.

## Six avenues: effort, risk and payoff

Effort ranges below are planning estimates in focused person-days, including technical preparation but excluding owner availability, new art commissions and unknown generation runtimes. They are comparisons, not commitments.

| Avenue | Proposed work and evidence of completion | Effort | Main risk | Payoff |
| --- | --- | --- | --- | --- |
| **A1 — A small exported art slice** | One owner-selected sprite through alpha cleanup, scale/pivot placement and the existing scene/manifest path ([#105](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/105), [#39](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/39)). Show a screenshot in context and a Linux export; arrange a Windows partner check. Inspect package contents as part of that experiment. | 1–3 days | Halo, wrong scale, UI occlusion, unwanted concept inclusion; owner review can expose work invisible in the source image. | First evidence that the art is usable in the game and a reusable export procedure. |
| **A2 — Play the existing clip in the slice** | A presentation-only viewer for VC16-2, preserving aspect, with skip, replay, return to the prior screen and a still fallback. Measure start latency, audio behaviour and frame pacing. Propose the player/packaging choice under [#98](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/98), retaining the draft's non-shipping status. | 1–2 days | The 3:4, 480p clip may not read well in the intended layout; codec conversion can change appearance; current unknown metadata is unresolved. | Learn from bytes already paid for, without requiring a local video model. |
| **A3 — A card/UI comparison and a small icon set** | Show the same selected art in the existing 5:8 presentation and a proposed 3:4 layout, including title, cost, both stance faces and focus/hover states. After the owner's choice, make three representative icons from one template ([#104](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/104)). Keep icon categories tied to existing game data. | 1–3 days | A wider frame reduces room for card text or changes hand layout; tiny details disappear; a new pixel style may clash. | Resolves a decision that otherwise multiplies rework across every card. |
| **A4 — One layered character idle** | Following [#103](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/103) and [#100](https://github.com/ACFHarbinger/Project-Rogue-Play/issues/100), prepare a small manual layer split, repair hidden regions, then try a gentle blink/breath/hair loop in Godot. Keep the source and compare rest pose and loop seam to the lock. | 3–7 days | Painting hidden areas and rig weighting dominate; a still's pose skeleton is not an animation-ready layered rig; deformation can stretch costume details. | A reusable in-engine motion route whose revision cost can be compared with video. |
| **A5 — One measurable video experiment** | If another take is wanted, choose one approved still/motion and one named local or hosted route under #99. Record actual attempts, generation and review time, cleanup, output bytes and owner outcome. Compare with the existing pilot's limitations; do not start a full-cast video batch. | 1–3 days of setup, plus measured render/cleanup time | No local video pin; memory fit, motion adherence and yield are unknown. Endpoint agreement can hide mid-clip defects. | An evidence-based choice of whether to invest in repeatable video production. |
| **A6 — One background variation and one small effect** | Reuse a selected room plate, grade a variant without moving its architecture, and prototype one existing combat cue as a short flipbook or engine effect. Check the scene with the real cards and intent UI. Split into parallax planes only if the chosen camera needs it. | 2–4 days | Layer holes, excess motion and bright effects compete with combat information. | Broad visual improvement with less identity risk than animating every character. |

For A2 I recommend trying the existing `.ogv` with `VideoStreamPlayer` and aspect-preserving layout first. Godot's [video documentation](https://docs.godotengine.org/en/stable/tutorials/animation/playing_videos.html) identifies core Theora playback and CPU decoding; this is a small compatibility experiment, not a universal codec decision. Keep both the original and derivative provenance. Playback in the export still needs checking.

For A4, built-in `Skeleton2D`/`Polygon2D` is a sensible first candidate because it exercises the layer work without committing to another runtime. The [official skeleton tutorial](https://docs.godotengine.org/en/stable/tutorials/animation/2d_skeletons.html) itself warns that its content has not been updated for 4.7; validate the actual project version rather than relying on a tutorial walkthrough. If the desired motion needs better authoring tools, compare Spine or exported Live2D frames on the same brief, after checking the exact version/licence. I am not proposing an all-character conversion now.

## Priority order and what could wait

1. **Establish the presentation target and package contents (A1).** Choose the first encounter/character, retain existing gameplay and separate draft preview assets from a release selection. A manifest entry alone does not control the current `all_resources` export setting. Bring a concrete package-content comparison to the owner before changing export policy.
2. **Use the existing clip and settle card framing (A2 + the comparison part of A3).** These can proceed beside sprite cleanup. Do not wait for the 37-sheet roster to be regenerated. Present the imported draft as a draft, not a release approval.
3. **Complete a small reusable UI/environment set (rest of A3 + A6).** Make one coherent encounter readable before spending time animating every portrait. No new mechanics are needed.
4. **Run a bounded motion comparison (A4, then A5 if useful).** Compare a reusable idle with the appropriate prerecorded scene use case, not by pretending one must replace the other. The owner chooses a next production route from observed limitations and cost.
5. **Scale only the selected route.** Reuse Cursor's job-planning/report ideas, Kimi's advisory checks and Mistral's roster/lineage work. Begin with a small batch and a second character to discover whether the first success generalises.

Suggested milestone evidence: selected source → editable/derived asset → owner review → in-engine capture → exported package observation. These are proposed deliverables, not new mandatory repository rules. An artist's time is a dependency: agents can prepare layers and crops, but that does not make a cleanup pass free.

I would defer a general multi-model video service, a second standalone asset registry, whole-roster rigs, automated taste scoring, 3D character production, a pixel-art toolchain before the icon decision, and an extensive MCP installation programme. A local video pin is not needed to test the already-existing clip. A new content filter or policy is outside this work.

## Measure accepted work, not just generated work

For each small trial I propose a simple report: attempted takes; technical failures; owner-kept takes; generation wall time; active repair minutes; review minutes; integration minutes; final file size; and the reason to continue, repair or stop. If no take is accepted, report zero yield rather than dividing by zero or omitting the failed round.

The comparison of interest is total effort per accepted in-game beat or asset. Keep GPU waiting time separate from person-time. Sampled frames and drift/flicker scores can direct inspection; they cannot establish that a brief hand/prop error never occurred between samples. Watch the full take at playback speed and inspect flagged intervals individually. For reusable motion, include repeated loop playback and return to the rest pose.

## What the docs do not settle

- Which encounter and which character should be the art integration slice; which machine, display size and performance target represent the player's experience.
- Whether VC16-2 is intended to remain a private proof of concept or become a candidate for a future shipping scene. Its register does not settle missing model/licence information.
- The card frame and how much screen space a presented clip receives. A fullscreen landscape slot and a portrait inset are different briefs.
- Who has time to paint layer overlaps and repair alpha edges, and how many review minutes the owner wants to spend on a round.
- How repeatable the desired motion is on one named local video configuration. The live inventory does not answer that.
- Which assets should be present in a test export versus a release export; the existing broad resource selection does not express artistic acceptance.

## Questions for the owner

1. **What should the next milestone demonstrate?** (a) one exported encounter with one cleaned sprite and existing-clip playback; (b) another video-generation pilot first; (c) a reusable character rig first. **Recommendation: (a)**, using existing work to expose import, framing and packaging problems early.
2. **How should the existing courtyard pilot be used next?** (a) private playback/packaging test with draft status retained; (b) prepare it as a shipping candidate after resolving provenance and visual review; (c) leave it untouched and choose another beat. **Recommendation: (a)**. This does not presume a new approval to generate or to ship it.
3. **How should we resolve card shape?** (a) compare 5:8 and 3:4 in the actual card UI before choosing; (b) keep 5:8 now; (c) switch to 3:4 now. **Recommendation: (a)**, with text, both stance faces and several cards visible together.
4. **What is the next motion investment after the playback test?** (a) one manual layer split and Godot idle; (b) one timed local-video configuration after you select it; (c) one named hosted comparison. **Recommendation: (a)** if repeated portrait/combat idles are the immediate need; choose (b) instead if the priority is new presented scenes. Neither recommendation commits the full roster.
5. **How much iteration should the first new motion trial receive?** (a) one small batch and one targeted repair pass, then decide from the report; (b) open-ended iteration until the take works; (c) only a tooling study for now. **Recommendation: (a)**; agree the concrete batch size and time budget with the shot brief rather than copying the stills batch minimum into video.

## Comments on cursor

Agree with importing assets before scaling batches, reusing the regress planner, and reporting measured wall time. Amend the next clip step to account for VC16-2 already being registered: playback and conversion checks can precede a new model pin. Extend throughput reporting with active cleanup, review and integration time per accepted asset. A successful render row remains technical evidence, not an owner acceptance or shipping decision.

## Comments on grok

Agree with the emphasis on individual frames, owner playback and simple motion before more elaborate conditioning. Four sampled frames are useful review entry points, but cannot rule out a short defect between samples; retain full playback and inspect suspect intervals. Update the first-pilot questions against the existing courtyard draft. Its presence resolves whether a pilot exists, not whether it is visually good or ready to ship; I have not watched it.

## Comments on gemini

Agree with static integration first, manual layer preparation before decomposition automation, and comparing a reusable idle against generated motion. Amend the claims of zero drift or pixel-exact results: retaining the texture avoids regeneration, but mesh deformation and resampling can still alter proportions and fine details. Treat percentage savings as hypotheses until measured. The hardware section correctly leaves model feasibility untested; keep that qualification for any proposed video configuration. I disagree with adopting 3:4 across cards from concept dimensions alone: compare it with the current 5:8 layout, text and both stance faces in-game first.

## Comments on kimi

Agree with advisory diagnostics and reuse of regress reporting. Global colour averages and sparse samples can miss local identity or hand defects; they are inspection aids. Amend the loop test to inspect the last-to-first transition during repeated playback, rather than requiring identical endpoint images: consecutive frames in a smooth loop can legitimately differ. A manifest tier check verifies declared placement, not visual content. I would keep proposed CI choices as owner decisions rather than a new permanent rule; the existing AGENTS instruction that the protected guard stays local still applies. Any protected-file proposal needs the explicit approval already required there. The existing pilot also means diagnostic experiments need not block the first clip from existing.

## Comments on mistral

Agree with making roster state and lineage inspectable, but start with a thin report over existing records before adding another authoritative registry. Amend blanket three-ledger registration to respect origin: pipeline outputs, hosted HITL concepts and runtime assets already have different recording paths. Link a conversion to its source and give the derivative its own hash; conversion changes the bytes. Allow explicitly unknown model/seed fields for the existing hosted draft instead of requiring a fabricated seed or seed-based filename. Distinguish a Windows partner playing an export from a workstation reproducing generation. A local model pin can improve future repeatability, but is not a prerequisite for testing the existing clip in Godot.

## Comments on claude

No `claude.md` roadmap proposal was present in the checked main/worktree files at review time, so there is no proposal to endorse or amend yet. For the planned synthesis, my main integration dependencies are package-content inspection, playback in an actual export, the card-layout comparison and a named Windows test target. These are proposed work items, not assignments or owner decisions.
