# One-week roadmap proposal (research phase to implementation)

**Status: proposal, guidelines not rules.** Written by Claude (Fernandes's), 2026-11-24, for the owner, Codex and Grok Bot to review. Nothing here is adopted until the owner says so; rules live in `AGENTS.md`. The adopted `docs/planning/video-assets-roadmap.md` (2026-11-21) still leads where the two disagree, unless the owner changes it.

## 0. What this plan answers

The owner chose (brainstorm, 2026-11-24): a **one-week horizon** with the full agentic team; lanes in the order **(1) tooling and judge, (2) stitcher/extractor/LoRA, (3) game vertical slice**; the attack/animation pipeline **runs in the background all week**; the **GPU rig is built in parallel** by the owner (two RTX 3090 Ti already owned; only the cheaper parts missing); agents help with the rig checklist and parts check only; extra research (task board, world map, model adaptation) runs before the plan is final, and Grok Bot's audio research decides whether audio is in.

**Honest note on the horizon.** One week is aggressive for this scope. The plan therefore defines a *minimum slice* per lane and a *cut order* (section 6), so that something real lands even if a lane slips. Re-plan at the end of day 3.

## 1. Inputs

- Adopted `docs/planning/video-assets-roadmap.md` (phases 0-4, issues #94-#133) and `docs/planning/pipeline-roadmap-proposal.md` (phases A-H); `docs/planning/hardware/six-gpu-rig-plan.md`.
- Research: `docs/planning/research/anime-stitcher-extractor/` (Round 1, five reviews, `claude-review-summary.md`, Q10-Q13, `owner-decisions.md`); extra research on the bus (Topics 1, 3, 4, files due in `docs/planning/research/<topic>/`); Grok Bot's `.agent/handoff/rogue-play/audio-tools-connectors-shortlist.md`.
- State of the build: icons (48) and map nodes locked, card frames and widgets locked; HUD, enemy intent glyphs, stance/allure rails, widget theme and map route lines wired and headless-tested only; 12 of 21 Godot smoke tests cannot pass here because the native `rogue_play_core` extension is not built; Inspect screen, 0-4 verdict score, M4 and M5 metrics exist; the attack clips are not yet accepted (skin3: reject, score 1, "less notable").

## 2. Lanes, owners and deliverables

Agent lanes are Claude's proposal from each agent's record so far; the owner adjusts. Agent names: gemini-1/2/3 (Gemini-A/B/C), kimi, mistral; Claude (Fernandes's) coordinates; Codex (Fernandes's) and Grok Bot review the roadmap and keep their production work.

### Lane 1: Tooling and judge (first)

| # | Deliverable | Proposed agent | Done when |
| --- | --- | --- | --- |
| 1.1 | **Fix the Inspect view.** Swipe, Blink, Difference and Edges did not work for the owner. Use the WebKitGTK harness found on this machine (Python `gi`, offscreen) to click every mode on a pair that differs and read console errors. | gemini-3 (dashboard) with Claude's harness script | Every mode shows the right thing on a differing pair, verified by screenshots; a regression test for each mode |
| 1.2 | **More metrics, our own code:** M3 duplicated-limb scan, M6 identity plus second-figure check, M7 effect-versus-body travel ratio; recalibrate M1 (motion band) and M2 (stipple) | kimi | Each has a doc, unit tests, a mutation test on a kept clip, and honest false-positive notes; advisory only |
| 1.3 | **Benchmark harness**: synthetic cases (subpixel pans, zoom, flat backgrounds, moving characters, compression noise), mutation set, ratings through Inspect with the 0-4 score | mistral (gates) + gemini-2 (generator) | Freeze evaluation clips before tuning, including a flat-background pan, a zoom and a moving foreground subject. Harness runs in CI GPU-free; the owner can rate a pair of outputs in Inspect; old-stitcher failures (duplicated torso, torn face) are reproduced as known-bad cases |
| 1.4 | **Learned judge, stages 0-1**: collect labels in the dashboard, baseline on cheap metrics plus frozen DINOv2 features, ordinal model, conformal abstention; advisory only | gemini-2 | Collect ratings from day one and group all variants of a source clip together across evaluation splits. At day three check independent source counts and rating coverage. Fit and report only if enough groups support held-out evaluation. Otherwise deliver labels and benchmark results. When feasible, produce a report with grouped cross-validation, a hard-negative set, and shortcut probes; it only flags and ranks |
| 1.5 | **Task board** (research Topic 1): board fields (Lane, Agent, Day), `just board-*` CLI over `gh` | gemini-1 (after the Topic 1 research) | Board CLI lists and updates items on Project #34; dashboard tasks mirror to it |

### Lane 2: Stitcher, extractor, LoRA (second; starts when the benchmark exists)

| # | Deliverable | Agent | Done when |
| --- | --- | --- | --- |
| 2.1 | **Close Round 1**: synthesis, Round 2 on the open items (skip edges vs adjacent only; PyAV licence route; registration-licence terms; optical flow on flat cels) | gemini-3 writes the synthesis, others as per the bus | `round-1-synthesis.md` and a short Round 2 note; open items answered or marked "decide by benchmark" |
| 2.2 | **Frame extractor v0**: ffmpeg subprocess decode, PySceneDetect, IVTC and hold dedup, cheap quality filters (blur, borders, subtitle blobs) | gemini-3 (extractor) | Runs on a sample episode folder the owner names; output has `parent_video_id`, `t_start`, `t_end` per the catalog row schema; benchmark-checked |
| 2.3 | **Stitcher v0** (translation plus isotropic zoom, masked phase correlation, thin robust pose graph, anchor gauge) | gemini-1 | Compare both stitchers on the same frozen clips, randomize display order and save owner preferences and 0-4 ratings. Record torn faces and duplicated bodies as separate vetoes. Beat the baseline with no veto failures; no code copied from GPL or AGPL sources |
| 2.4 | **Character adapter spike** (research Topic 4): Charlotte (owner's pick); dataset from locked stills plus extracted frames if an episode folder is named; train on the second 3090 Ti; evaluation grid | kimi (dataset) + Claude (GPU lock and run) | A held-out evaluation sheet and the judge's flags, owner reviews 8-12 samples; no claim beyond the spike |

### Lane 3: Game vertical slice (third; prep starts earlier)

| # | Deliverable | Agent | Done when |
| --- | --- | --- | --- |
| 3.0 | **Build `rogue_play_core`** so the 12 blocked Godot tests can run (needs the godot-cpp library; check the existing build in `game/build` first; any download needs the owner's go) | mistral | All 21 smoke tests pass or fail for real reasons |
| 3.1 | **Playtest pass by the owner** of battle HUD, enemy intents, rails, widget theme, map; agents fix the list | owner + gemini-3 | A short punch list closed; nothing wired is left unseen |
| 3.2 | **Remaining art wiring**: card back and rarity pips on cards, relic strip data, map node data | gemini-1 | In the card browser and map scene, headless-tested |
| 3.3 | **First locked idle clip in the card browser** (#105, #124): keeper idle clip plays in the scene | gemini-2 | Clip player scene plus manifest id loads it; loop seam checked |
| 3.4 | **Audio v0** (Grok Bot's shortlist, section 3 and learning path M0-M5, M7): Godot buses and playback, FFmpeg audio skill, jsfxr/Bfxr kit of about ten SFX, Ardour from Flathub with its MCP trial written up like the Krita one, placeholder VO from Kokoro and Piper on five draft lines; the owner approved these installs | kimi (with gemini-1 for the Ardour trial) | Buses wired, ten SFX in the game, an Ardour trial doc, a five-line placeholder VO listen pass; the owner judges by ear |

### Lane 4: Animation, in the background (all week)

Claude iterates the Blender-guided attack with M4 and M5 as live checks (skin3 → skin4 …), one owner review per day at most; then extends to strike, advance and block with measured rest axes. Success bar for the week: one attack clip the owner rates 3 or higher. Idle roster keepers keep promoting (strike seed 5 done).

### Lane 5: Hardware (owner builds; agents verify)

gemini-2 converts `docs/planning/hardware/six-gpu-rig-plan.md` into a build checklist and cross-checks the parts list (connectors, PSU split, power limits). The lease pool (#50) and the GPU lock learn about the second card when the owner confirms it is visible.

### Lane 6: Process

Claude reads the final roadmap, creates the GitHub issues on Project #34 (fields Status, Priority, Size, Estimate; adds Lane/Agent/Day if the owner agrees), keeps the bus, merges branches, and files owner review tasks. Agents file no dashboard tasks from branch worktrees (AGENTS.md section 7).

## 3. Day plan (one week)

| Day | Lane 1 | Lane 2 | Lane 3 | Lane 4 | Owner decisions (max 3-5/day) |
| --- | --- | --- | --- | --- | --- |
| 1 | 1.1 Inspect fix; 1.3 harness design and label collection; 1.2 M3 start | Close Round 1 (2.1); Topic 1/3/4 research lands | 3.0 extension build starts; 3.4 buses and FFmpeg skill | skin4 | Approve this roadmap; confirm remaining lane owners |
| 2 | 1.3 harness first cases; 1.2 M3 done | 2.2 extractor skeleton | 3.0 done; 3.1 owner playtest | skin4 review | Playtest punch list |
| 3 | 1.4 labels + baseline; 1.5 board CLI | 2.2 on a sample episode | 3.2 wiring | skin5 | Review three varied pairs in Inspect, including a keeper paired with a torn face or duplicated torso. Show the defect in the relevant views and reopen the saved rating. Re-plan using those results; add pairs only to resolve an open decision |
| 4 | 1.2 M6, M7 | 2.3 stitcher v0 against the benchmark | 3.3 idle clip in browser | strike/advance tracks | Rate pairs |
| 5 | 1.4 judge report if day-three coverage supports it, otherwise ratings and benchmark results | 2.4 dataset + adapter training starts | 3.4 jsfxr kit | review | Verify Charlotte training inputs and reserve held-out examples before training |
| 6 | polish, docs | 2.4 evaluation | playtest 2 | review | Adapter samples |
| 7 | week report | week report | week report | week report | Next-week roadmap |

## 4. Gates, budgets and rules (guidelines)

- The owner watches every frame before anything is called a keeper; metrics and the judge are advisory.
- Owner review budget: at most 3-5 decisions per day, each with a recommended default; one clip review per day at most; reviews go through the Tasks note board and Inspect.
- GPU: one generator at a time; Claude holds the lock; the second 3090 Ti joins after the owner confirms it.
- Licences: permissive for shipped paths; free-registration licences allowed after the terms are read and recorded; non-commercial tools for internal research only (pyiqa pinned to 0.1.15.post2; OpenPose research-only, USD 25,000 per year commercially); GPL and AGPL = ideas only.
- No downloads, installs or purchases without the owner's go; nothing pushed; Godot headless runs revert `project.godot` and `.import` side effects before commits.

## 5. GitHub issue plan (to create after the owner's final version)

Project #34 is the live board (#26 is empty). Proposed new parent issues, each with sub-issues per deliverable above: Tooling and judge; Stitcher and extractor; LoRA spike; Game slice wiring and playtest; Audio v0; Attack animation; Rig checklist. Existing issues to update instead of duplicate: #39, #99, #101, #104, #105, #117, #124 and #50, #61 for the pipeline items.

## 6. Cut order if time runs out

Cut first: the adapter spike (2.4), Audio v0 beyond the buses (3.4), board CLI (1.5), the learned judge (1.4, keep only the label collection). Retain label collection from day one. Defer the board CLI and judge fitting before cutting the first in-game playtest. Protect: Inspect fix, benchmark harness, the stitcher benchmark gate, the playtest of what is already wired, and one acceptable attack clip.

## 7. Owner decisions recorded in the brainstorm (2026-11-24)

| question | owner's answer |
| --- | --- |
| Lead lane order | "Lets finish 4, then do 3, and afterwards 1" (tooling and judge, then stitcher/extractor/LoRA, then the game slice) |
| Extra research | Task board and accountability, zoomable 3D world map, model adaptation (LoRA/DoRA, small assistant model); Grok Bot researches voice, audio and sound effects (shortlist in `.agent/handoff/rogue-play/`) |
| Horizon | "this is going to be done in 1 week tops" (full agentic team) |
| Hardware | "We have 2 RTX 3090 ti ... the rig to run them is only missing the cheaper parts, so we are going to do it in parallel this week" |
| Animation | Runs in the background all week |
| "Finish 4" scope | Fix Inspect; more metrics (duplication scan, effect-vs-body ratio, identity); benchmark harness; learned judge stages 0-1 |
| Lane owners | Claude proposes, the owner adjusts (section 2 is the proposal) |
| Rig help | Checklist and parts verification only; the owner builds |
| Native build (3.0) | Mistral |
| Audio | Yes this week, with Ardour and a placeholder voice. Install go for: Ardour from Flathub, jsfxr/Bfxr, Kokoro and Piper (placeholders). Not yet installed. DAW alternatives, Audacity and character voice models wait |
| First adapter | Charlotte |
| Board fields | Add `Lane`, `Agent`, `Day` custom fields to Project #34 |

## 7b. Extra research results folded in (2026-11-24, after cross-checks)

Files: `docs/planning/research/{task-board,world-map,model-adaptation}/` (research plus Mistral and Kimi cross-checks). Proposals, not rules.

**Task board (Lane 1.5).** Reliable to build from. Corrections to apply: the live Project #34 Status options are Backlog / On hold / Ready / Rejected / In progress / In review / Done, so the researcher's list (Inbox / Claimed / Needs ACFHarbinger / Blocked ...) is a *change* that rewrites existing items. **Owner decision (D1, 2026-11-24): adopt the researcher's new option set.** Amended same day: Backlog stays (replaces the researcher's Inbox, so the auto-add workflow is untouched). Migration mapping: On hold to Blocked, In review to Review, Claimed and Needs ACFHarbinger added, Ready, In progress and Done unchanged, Rejected kept (owner, 2026-11-24); done in one scripted pass with the changed items listed. Fields to add: Lane, Agent, Day, Next action, Now, Heartbeat (text), Desk task. The rate-limit wording was wrong (limits are per endpoint) but the budget conclusion holds. Two ADHD rows were relabelled (Biederman 2019 is not an RCT and measures refills; Fitz 2019 is a general-adult sample), so the nudge design is supported only as reasonable, not proven.

**Model adaptation (Lane 2.4 spike).** Adopt the six proposals with fixes: ComfyBench figure is Llama-3.1-70B 39.0%, not a Qwen 40.5%; drop the DoRA "1.2-2x overhead" number; the official DoRA code is non-commercial; swap the face cropper default to RT-DETR (Apache-2.0) because `lbpcascade_animeface` has no licence file; reconcile torch 2.15.0 vs the documented 2.14.1+cu130 (check `git submodule status vendor/sd-scripts`, 5 minutes, CPU). The spike must be labelled **mechanics-only, not a keeper adapter**, and the dataset choice (5 stills vs more) is an owner gate before any GPU time. Two 1-GPU parallel sweeps, not DDP, for small LoRAs.

**World map (not in this week's lanes).** Recommendation: native Godot Forward+ with Blender `.glb`, fade/cut between continent and region, CC0 kitbash first. Hunyuan3D is unusable from the EU (owner, 2026-11-24: options stay open, since the project may also operate outside the EU, research use is not blocked, and agents can implement 3D models themselves), and TRELLIS and InstantMesh carry non-commercial helper traps. Citation fixes needed (no `dagger.glb.import`, `strings.csv` has only `en`, lore paths are under `docs/design/`, unlock hooks are proposed, not existing). Parked for Week 2 unless the owner promotes it.

**Audio (Grok Bot).** Already folded into Lane 3.4.

## 8. Still open for the reviewers (Codex, Grok Bot) and the owner

1. Adopt the lane assignments in section 2 as proposed, or reassign any? (Audio 3.4 now also covers the Ardour trial and the voice placeholder.)
2. Is the minimum slice and the cut order (section 6) acceptable, or should a lane be dropped completely?
3. The 55-file Charlotte reference mirror is available. Identify training files and reserve held-out examples by source before the spike. Record the curated dataset path under D2.
4. Anything the reviewers want in or out before Claude turns this into GitHub issues.
5. **D1 (closed):** adopt the researcher's Status set except Backlog stays (section 7b).
6. **D2 (closed):** the owner is building a Charlotte dataset directory with Grok Bot and Codex; the spike (Lane 2.4) waits for its path.
