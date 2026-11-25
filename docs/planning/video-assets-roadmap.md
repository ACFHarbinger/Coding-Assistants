# Video and assets roadmap

**Adopted 2026-11-21 by the owner.** Lead: Rogue Play. Claude files GitHub issues from this document afterwards; this file is the source for those issues.

This document supersedes `docs/planning/roadmap-proposals/roadmap-draft.md` (draft of 2026-11-21). The seven agent proposals in that folder remain background. Guides in `docs/` stay guidelines; binding rules live in `AGENTS.md` and in config/policy files.

## 1. How to read this

- **Decisions** in §2 are the owner's answers, recorded on 2026-11-21. Do not reopen them in a ticket without a new owner decision.
- **Phases** in §3 are the working order. Phase 0 has no GPU generation. The new video pilot is Phase 1. The assets phase keeps the scope of the draft's old Phase 1, renumbered as Phase 2. Then the rig (Phase 3) and scale (Phase 4).
- **Tickets** in §6–§11 are issue-sized. Claude should open one GitHub issue per ticket (or update the reused issue), with the `Done when` list as the acceptance checklist. Labels follow the existing `roadmap:art` / `roadmap:epic` practice. Reuse the issue number in the ticket header when one is given; otherwise the issue is **new**.
- **Lanes** are a starting assignment hint, not a lock: Godot/import, manifest/CI, clip schema, filter files, rig/Krita, video gen, owner.
- **Owner-go** means the owner names the file, service, or install and says to proceed *before* any download, pin, service call, or new tool install.
- Filter and deny-list implementation stays with Kimi and Mistral (see `AGENTS.md` §1). Other agents do not edit those files.

## 2. Decisions log (2026-11-21)

Recorded from the owner's answers to the draft §5 questions, plus the follow-up choices needed to finalise this roadmap.

1. **Next milestone (Q1):** (b) a new video pilot comes first. Phase order is Phase 0 (decisions and audits, including the clip sheet schema and dry-run, the Godot video-support check, the export-content audit, threshold proposals, and shortlists) → the video pilot (the draft's Phase 2) → assets (the draft's Phase 1, scope kept as written) → rig (Phase 3) → scale (Phase 4).
2. **Video routes for the first new takes (Q2):** explore **all three** routes: (a) a local model the owner names, with its licence, plain image-to-video; (b) one hosted service; (c) a pinned first-and-last-frame model. Each route needs an explicit owner-go before any download, pin, or service call. A hosted refusal is a recorded result, not a failure.
3. **Source stills for the new takes (Q3):** two types: (b) a combat card with a weapon (general capability) and (c) a romance or allure still (fidelity in NSFW contexts). Three routes × two stills = a **six-cell pilot**. Tier handling for the romance/allure cells stays with Kimi and Mistral. A clip's tier is a link to its source still's tier, not a second value.
4. **Who picks the stills and the first sprite character:** agents shortlist 2–3 **locked** stills per cell type, and candidates for the first sprite character; the owner picks. This is a Phase 0 ticket.
5. **Card shape (Q4):** (a) compare 5:8 and 3:4 in the real card UI, then the owner chooses.
6. **Pixel-art icons (Q12):** (a) illustrated cel-style icons only; no pixel art.
7. **Texture filter (Q5):** (a) project default texture filter changes to linear. (Q12 was decided first so this default needs no pixel-art exception.)
8. **Rigs vs clips (Q6):** (a) rigs by default for characters; a few video clips for presented moments.
9. **First rig target (Q7):** (a) Godot `Skeleton2D`.
10. **Layer split (Q8):** (a) a manual layer split in Krita, while the decomposition model's licence is verified.
11. **Eye pass (Q9a):** (c) the owner watches **every frame** of each clip. That is the eye-pass gate. Agents may still do a pre-check; it is not the gate.
12. **Motion thresholds (Q9b):** (a) motion thresholds (drift, smear/recolour, flicker) **are gates**. Agents propose starting values in Phase 0; the owner approves them before the pilot runs. Do not reuse stills `--max-drift 6` (T73 lesson).
13. **Conventions (Q10a):** (a) clips and assets reuse the stills conventions (kebab ids, per-directory `manifest.json` with sha256, provenance rows, models pinned in `pipeline/data/comfyui/models.lock.json` before first use) and one roster tool.
14. **Clip prompt guard (Q10b):** clip prompts use **exactly** the same deny-file guard as stills. This is a binding rule. The list itself lives in `config/banned_tags.txt` (see `AGENTS.md` §1). Do not copy or restate the terms. Implementation stays with Kimi and Mistral.
15. **CI and GPUs (Q10c):** CI **may** use a GPU after a video model is pinned. The default PR gate stays GPU-free (dry-run and unit checks). GPU jobs run on a dedicated runner or job, not on that default gate.
16. **Existing courtyard clip VC16-2 (Q11):** (a) private playback and packaging test; draft status kept. Model, licence and seed stay `unknown` (the tool did not report them).
17. **First real sprite scene (Q13):** the **card browser** (not the fight scene). `#105` is worded that way below.
18. **Godot video-support check (Q14):** yes. Claude checks Godot 4.7.2 video support and tests one encoded clip, with no new dependency. The result becomes the `#98` decision record (player, format, packed vs streamed, audio).
19. **Iteration budget (Q15):** (b) open-ended. Add a short status report after each batch so the owner can stop at any time.
20. **`#99`** is the new six-cell pilot. Playback of the existing courtyard clip is a **new** ticket under `#98`.
21. **Shipping policy:** in-engine import is allowed for evaluation. Shipping an asset needs an owner lock and a note in `docs/moon/ROADMAP.md` or the GDD. `docs/moon/ROADMAP.md` §1 is updated to say this.
22. **Export audit** is a Phase 0 ticket. `#108` (packaged-build smoke) becomes the automated gate once a Linux export exists.
23. **Claude's ComfyUI file claim** in `AGENTS.md` §3 is closed as of 2026-11-21.
24. **Assets phase scope** is the draft's old Phase 1, kept as written, then renumbered (now Phase 2). The `#105` scene is the card browser, per decision 17.
25. **P0-1 / `#109` stills (2026-11-22):** the owner picked `game/art/concepts/cards/measured_cut-locked.jpg` for the combat-card-with-weapon cell, `game/art/concepts/romance/seraphine-sabine/sparring-kiss.jpg` for the romance/allure cell, and asked to try both `game/art/concepts/character-1/teasing-locked.jpg` and `game/art/concepts/elite-2/nightshade-draft.jpg` as the first sprite character. `nightshade-draft.jpg` is `owner_approved_draft` and has no `ai-register.csv` row; a register row, and a lock status as the owner decides, is an owner / Kimi-Mistral follow-up before it is used as a source. Recorded in `docs/planning/roadmap-proposals/shortlists.md` §5.
26. **P0-6 / `#113` thresholds (2026-11-22):** the owner accepted Kimi's starting values in `docs/planning/roadmap-proposals/thresholds.md` (flicker median <= 2.5 and p95 <= 5.0, smeared flag false, smear cells <= 4 per frame; drift, recolour and desat advisory; all measured on the `.ogv`). They are recalibrated after the pilot.
27. **P0-3 / `#111` manifest v2 (2026-11-22):** (1) per-directory `manifest.json` as source of truth, central file generated; (2) the loader switches to `import_path` with `path` as fallback now (`game/scripts/ui/asset_manifest.gd`); (3) a clip's source still must name a tier before any clip links to it, so `measured_cut` is fine and `afterglow` / `tempt` are out of the pilot; (4) `sprite_frames` is a single looping `.ogv` (revisit under `#100` if the rig needs frames).
28. **P0-7 / `#114` card aspect (2026-11-22):** try both 5:8 and 3:4 in the real card UI. The card body text box must be taller in the trial, or it shows nothing (text is cut off at both widths).
29. **Pilot route (2026-11-22):** Wan 2.2 14B, **local**, is the standard for the #99 pilot (no hosted service for now). Plain image-to-video comes first; first-and-last-frame is an optional later step if a cell needs quality or fidelity improvements (it then needs an approved end still). Fast 4-step branch first, the 20-step branch afterwards for keepers.
30. **#100 (2026-11-22):** the owner agrees with the split in `docs/planning/animation-approach-100.md`: `Skeleton2D` cutout rigs for transparent character idles, looping `.ogv` for opaque full-frame scene/card loops. The rig pilot character is chosen after #105 shows the cutouts.
31. **`nightshade-draft.jpg` (2026-11-22):** the owner agrees to an `ai-register.csv` row as an unlocked `owner_approved_draft`; Mistral applies it (content registry). It is not locked while the `TODO(owner)` retint is open.
32. **Stills leftovers (2026-11-22):** #128, #129 and #130 are closed (verified by Gemini, T86).

33. **Clip quality and review loop (2026-11-22):** the owner judged the measured-cut takes "still too awkward looking ... not good to go"; none is a keeper and the pipeline needs further improvement before any clip ships. From now on agents file a **dashboard owner task** (AGENTS.md section 7) naming exactly what the owner must view and judge, instead of asking in chat. The owner's verdict notes in the Review screen drive the next prompts.

34. **Why the takes failed (owner notes, 2026-11-22):** all six measured-cut takes rejected. Reasons: only the arm and hand move while the body is frozen, so the movement is aimless and unreadable ("I have no idea what she is trying to do"); the knife looks like it floats, not gripped; in the 20-step take the knife clips through the skin of her hand. Best of the batch: `v2_seed7_fast` (still too undynamic); `v2_seed23_fast` had the best grip. This reverses the earlier "hold the torso still, one micro-action" advice: prompts must move the whole body with a clear purpose and a firm grip. First whole-body takes (`body`, `feint`, fast seed 7) are with the owner.

35. **Owner reads on the upright takes (2026-11-22):** `slash` rejected (arm contorts on the swing back, elbow looks dislocated); `step-thrust` **maybe, the best so far**: dynamic, reads as an offensive knife move, but robotic movement, awkward grip, and a face that never changes although she is making a physical effort. Next: facial effort in the prompt (done, `step-thrust-effort`), then a motion guide (Wan 2.2 Fun Control, needs the owner's go for ~28.6 GB of Apache-2.0 weights) and/or an end pose.

## 3. Phase table

Nothing below is on GitHub until Claude files or updates the issues.

| Phase | What it shows | Rough time | Existing issues |
| --- | --- | --- | --- |
| **0. Decisions and audits** (no generation) | Clip sheet schema and dry-run; Godot 4.7.2 video-support check and `#98` record; export-content audit; motion-threshold proposals; locked-still and first-sprite shortlists; card-aspect comparison; texture-filter change; deny-file guard confirmation for clip prompts | about 1–2 days, some items may run in parallel | `#98`; new tickets; feeds `#99`, `#104`, `#105`, `#108` |
| **1. Six-cell video pilot** (owner-gated) | One take path per cell (3 routes × 2 still types) under `#99`, with owner-go per route, approved thresholds as gates, and the owner watching every frame | open-ended, with a status report after each batch | `#99` (parent) plus six new sub-issues |
| **2. Art in the build** (draft Phase 1 scope, as written) | First locked sprite in the card browser through the manifest (`#105`); card, background and icon sizes (`#39`, `#101`, `#104`); faction symbols and the world map as stills (`#94`, `#96`); manifest and `asset_status.py` with CI checks; existing VC16-2 `.ogv` played in a simple viewer as a draft-status packaging test (new ticket under `#98`); `#108` once a Linux export exists | about 1–2 weeks | `#105`, `#39`, `#101`, `#104`, `#94`, `#96`, `#98`, `#108` |
| **3. Rigged idle** | Manual layer split of one character, Godot `Skeleton2D` idle and expression face overlays (`#103`, `#100`); the owner chooses the approach from the result | about 1–2 weeks | `#103`, `#100` |
| **4. Scale or polish** | Only what phases 1–3 prove: background variants and combat flipbook effects, more characters on the chosen rig, more presented clips, editors and MCPs the owner approves (`#102`) | untimed | `#102` and later work |

**Deferred (unchanged from the draft, except where a decision already closed an item):** a multi-model video service as a product, a second registry, whole-roster rigs, automated taste scoring, 3D character production, a pixel-art toolchain (`#104` is decided: no pixel art), and a broad MCP install programme. `#102` remains a later, owner-gated choice, not a default install sweep.

**ComfyUI leftovers** (sprint 14 candidates) are small, non-blocking tickets in §11. None of them block the phases above. A clip-ready `regress.py` refactor waits until the Phase 0 clip schema is approved.

## 4. Guidelines

These are guidelines, not repo rules, except the deny-file pointer in decision 14 / ticket P0-9, which points at the existing binding rule in `config/banned_tags.txt` and `AGENTS.md` §1.

**Clip and asset production**

- Start from a locked still that already passed review. Prefer one camera idea and one action per clip (see `docs/design/guides/image_gen/short_ai_animations_guide.md` §2).
- Reuse the stills machinery where it fits: `pipeline/src/assets/images/regress.py` planning (`--seed`, per-seed table, skip-aware compare, `--dry-run`), `sheet_status.py` status words, and the sheet schema habit.
- Metrics and regress compare the file the engine loads (`import_path`), not the raw generator output.
- Record attempts, GPU time, repair and review minutes, file size, and outcome. Zero yield is reported as zero. A hosted refusal is recorded the same way, and is not a failure.
- Idles are not made with image-to-video. Rigs are the default for characters; video is for a few presented moments.
- In-engine import is for evaluation until an owner lock and a ROADMAP or GDD note say the asset may ship.

**Review (attached to the `#99` pilot tickets)**

Community practice, [@patch2ptach](https://x.com/patch2ptach/status/2124027005129851055) on X, 2026-11-21: before each batch reaches the owner, an agent with a "character artist" reviewer role (a separate chat or agent from the generator) does a structured advisory pre-check. The owner watching every frame remains the gate.

**Tooling (attached to `#102` and Phase 4)**

Community practice, same source: for editors and MCPs, prefer headless CLI scripting over an MCP server where both exist (fewer tokens per iteration, runs in the background without the GUI, and suits the GPU workstation and CI).

**Rig and Krita work (attached to the Phase 3 `Skeleton2D` / Krita tickets)**

Community practice, same source: the agent proposes the fix in plain language before editing, and explains any jargon.

## 5. Shipping and evaluation

- Agents may import locked stills and clips into the Godot project so the owner can evaluate them in-engine.
- An imported file is not a shipping asset. Shipping needs (1) an owner lock and (2) a note in `docs/moon/ROADMAP.md` or the GDD.
- The existing courtyard clip (VC16-2, `game/art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.mp4` and the `.ogv` copy) stays `owner_approved_draft` / not a shipping asset. Its model, licence and seed stay `unknown`.

## 6. Phase 0 tickets — decisions and audits

**Evidence update, 2026-11-22:** The checklists below preserve the original acceptance criteria and have not all been reconciled with the issues. On main, the shortlists and owner picks are in `roadmap-proposals/shortlists.md` §5; the clip schema and GPU-free dry run exist, with two initial sheets; the manifest draft and loader change are in `roadmap-proposals/manifest-v2.md` and `game/scripts/ui/asset_manifest.gd`; the video-support check is in `godot-video-support-check.md`; the export audit and approved exclusions are in `export-content-audit.md` and `game/export_presets.cfg`; and the owner accepted the starting motion thresholds in decision 26. The card comparison was captured, but the owner has not yet selected an aspect ratio. A packaged export still needs verification. Consult the individual evidence and issue before treating any whole ticket as complete.

### P0-1. Shortlist locked stills and the first sprite character

- **Reuse / new:** new
- **Parent:** `#97`, `#101`
- **Lane:** owner (pick); any agent may draft the shortlist
- **Dependencies:** none
- **Owner-go:** not required to shortlist; required before any new generation off a shortlisted still
- **Done when:**
  - [ ] A shortlist of 2–3 **locked** stills (paths under `game/art/concepts/` and `game/art/ai-register.csv` rows) is written for the combat-card-with-weapon cell type.
  - [ ] A shortlist of 2–3 **locked** stills is written the same way for the romance/allure cell type.
  - [ ] A shortlist of candidate characters for the first sprite (`#105`) and the later rig (`#103` / `#100`) is written, with a one-line reason each.
  - [ ] The owner has picked one still per cell type and one first-sprite character, recorded on the agent bus or in the issue.
- **Picks (2026-11-22):** see decision 25 and `docs/planning/roadmap-proposals/shortlists.md` §5. Combat card: `measured_cut-locked.jpg`. Romance/allure: `sparring-kiss.jpg`. First sprite: try both `character-1/teasing-locked.jpg` and `elite-2/nightshade-draft.jpg` (Nightshade register row is a follow-up).
- **Out of scope:** generating new stills; pinning a video model; importing the sprite.

### P0-2. Clip sheet schema and dry-run

- **Reuse / new:** new
- **Parent:** `#97`
- **Lane:** clip schema
- **Dependencies:** conventions in decision 13; review by Kimi and Mistral on schema shape
- **Done when:**
  - [ ] A clip sheet schema exists (fields include source still, route, seed, `fps`, `duration_s`, `import_path`, model or service ref, and metric columns for drift, smear/recolour, and flicker).
  - [ ] Naming follows `<sheet-id>_<beat>_seed<N>` plus the engine format from P0-4, or records a justified exception.
  - [ ] `pipeline/src/assets/images/regress.py` (or a thin wrapper it calls) can `--dry-run` a clip sheet without a GPU and without writing outputs.
  - [ ] A unit or dry-run check is documented so the default PR gate can run it GPU-free.
- **Out of scope:** a live encode; changing protected filter files; the later clip-ready refactor in S14-6, beyond what this dry-run needs.

### P0-3. Manifest schema v2 draft

- **Reuse / new:** new
- **Parent:** `#101`
- **Lane:** manifest/CI
- **Dependencies:** none to start; should stay consistent with P0-2
- **Done when:**
  - [ ] A schema draft for `game/data/assets/manifest.json` (and per-directory `manifest.json` files) covers `kind` values `clip` and `sprite_frames`, plus `fps`, `loop`, `frames`, `duration_s`, `import_path`, `source`, and sha256.
  - [ ] `tier` on a clip is specified as a link to the source still, not a second stored value.
  - [ ] The draft says that a locked asset needs a manifest row with sha256, a provenance row, and an `game/art/ai-register.csv` row, and that CI should fail when the three disagree (implementation is P2-6).
- **Out of scope:** implementing `asset_status.py` and wiring CI (P2-6); migrating every placeholder row.

### P0-4. Godot 4.7.2 video-support check and the `#98` decision record

- **Reuse / new:** reuse `#98`
- **Parent:** `#97`
- **Lane:** Godot/import (Claude)
- **Dependencies:** none. The existing courtyard `.ogv` may be used as the test file; no new dependency.
- **Done when:**
  - [ ] Claude has checked which formats Godot 4.7.2 plays in this project (Theora `.ogv` already has a first data point; MP4 and WebM are still to be checked) and has tested one encoded clip, with no new dependency.
  - [ ] A decision record is written on `#98` (or a linked doc under `game/docs/` or `docs/`) covering: player node, format, packed vs streamed, and audio.
  - [ ] Desktop vs web export differences are noted if they showed up; "not tested" is an acceptable note.
- **Out of scope:** shipping the courtyard clip; changing export filters (P0-5); a new video player feature beyond what the check needs.

### P0-5. Export-package content audit

- **Reuse / new:** new
- **Parent:** `#106`
- **Lane:** manifest/CI
- **Dependencies:** none. Feeds `#108` (P2-8).
- **Done when:**
  - [ ] Both presets in `game/export_presets.cfg` have been read (`export_filter="all_resources"`; `exclude_filter` does not list `art/concepts/*` as of the audit date).
  - [ ] A built or exported package has been inspected, or the issue records why a build could not be produced, and lists which concept stills or draft clips would be included under the current filters.
  - [ ] A recommended `exclude_filter` (or other packaging change) is proposed for the owner; no filter change ships without owner approval.
- **Out of scope:** turning on `#108` itself (P2-8); deleting concept art.

### P0-6. Motion-threshold proposals

- **Reuse / new:** new
- **Parent:** `#97`
- **Lane:** clip schema; owner approves
- **Dependencies:** P0-2 should exist so the proposed fields have a home. Must be approved **before** Phase 1 generation.
- **Done when:**
  - [ ] Starting values are proposed for max frame-drift, smear/recolour, and flicker, with a short rationale. Stills `--max-drift 6` is not reused (T73).
  - [ ] The owner has approved the starting values, or written replacements, on the issue or the agent bus.
  - [ ] The approved numbers are the Phase 1 gates (not advisory).
- **Out of scope:** running the pilot; changing stills thresholds.

### P0-7. Compare card aspect in the real card UI

- **Reuse / new:** new
- **Parent:** `#101`
- **Lane:** Godot/import; owner chooses
- **Dependencies:** none. The later size work in Phase 2 waits on the choice.
- **Done when:**
  - [ ] 5:8 and 3:4 are shown side by side in the real card UI (`game/scenes/ui/card_browser.tscn` or the in-fight card view, with text, both stance faces, and several cards visible together).
  - [ ] The owner has chosen 5:8 or 3:4, recorded on the issue.
- **Out of scope:** cropping or restaging the whole card set (Phase 2, after the choice); changing the texture filter (P0-8).

### P0-8. Project default texture filter to linear

- **Reuse / new:** new
- **Parent:** `#101`
- **Lane:** Godot/import
- **Dependencies:** decision 7 (already made). Pixel-art icons are out (decision 6), so no nearest exception is required.
- **Done when:**
  - [ ] `game/project.godot` sets `textures/canvas_textures/default_texture_filter` to linear (not `0` / nearest).
  - [ ] A short note in the issue or a comment records why, and that pixel-art icons are not planned.
  - [ ] The card browser (and, if cheap to check, one other UI scene) has been looked at in the editor or a smoke path after the change.
- **Out of scope:** a per-asset filter scheme; pixel-art tooling.

### P0-9. Clip prompts under the stills deny-file guard

- **Reuse / new:** new
- **Parent:** `#97`
- **Lane:** filter files (Kimi and Mistral only)
- **Dependencies:** none to start; should be in place before Phase 1 prompt files appear.
- **Owner-go:** required if this work changes a protected file listed in `AGENTS.md` §1.
- **Done when:**
  - [ ] Clip prompt and clip tag/catalogue files, when they appear, are covered by **exactly** the same deny-file guard as stills. The binding list is `config/banned_tags.txt` (see `AGENTS.md` §1). The terms are not copied or restated in docs or tickets.
  - [ ] The guard test's tracked-file scan is extended if needed, by Kimi or Mistral, with owner approval when a protected file changes.
- **Out of scope:** any other agent editing protected files; inventing a second deny list.

## 7. Phase 1 tickets — six-cell video pilot

`#99` is the parent programme. Each cell is its own sub-issue. Iteration is open-ended; after every batch the implementing agent writes a short status report (attempts, GPU or service time, repair and review minutes, file size, metric results against the approved gates, and outcome) so the owner can stop at any time.

**Shared `Done when` for every cell (P1-A1 through P1-C2):**

- [ ] The owner has given an explicit owner-go for this cell's route (named local file and licence, named hosted service, or named first-and-last-frame model) **before** any download, pin, or service call.
- [ ] The source still is the owner's pick from P0-1, is locked, and is recorded in the clip sheet `source` field. The clip's tier is a link to that still's tier.
- [ ] For romance/allure cells, Kimi and Mistral have handled tier questions; other agents do not decide tier content.
- [ ] The Phase 0 clip schema (P0-2) and approved thresholds (P0-6) are in use. Metrics are gates. Comparison is against the file the engine loads (`import_path`).
- [ ] A "character artist" reviewer agent, in a separate chat or agent from the generator, has written a structured advisory pre-check before the batch is sent to the owner (guideline, §4). This pre-check is not the gate.
- [ ] The owner has watched **every frame** of the takes under review (the eye-pass gate) and recorded a verdict, or has stopped the cell.
- [ ] Provenance, a per-directory `manifest.json` row with sha256, and a `game/art/ai-register.csv` row exist for keeps. Model, licence and seed are recorded when the tool reports them.
- [ ] A status report exists for each batch, including zero yield and hosted refusals (a refusal is a recorded result, not a failure).
- [ ] The default PR gate stayed GPU-free. Any GPU CI job used a dedicated runner or job (decision 15).

**Out of scope for every cell:** locking the clip without the owner; shipping the clip; starting a second route in the same sprint as an unapproved download; using image-to-video for idles; editing protected filter files.

### P1-0. Six-cell pilot programme

- **Reuse / new:** reuse `#99`
- **Parent:** `#97`
- **Lane:** video gen; owner
- **Dependencies:** P0-1 (picks), P0-2, P0-4 (output format), P0-6 (approved thresholds), P0-9 (guard in place or scheduled with Kimi/Mistral before prompts are written)
- **Done when:**
  - [ ] The six sub-issues are filed and linked from `#99`.
  - [ ] Each cell has a closing report (completed take, documented zero yield, recorded hosted refusal, or owner stop).
  - [ ] A one-page summary compares the three routes and the two still types, to inform Phase 4.
- **Out of scope:** treating the existing courtyard clip as this pilot (that clip is P2-7).

### P1-A1. Route A, combat still — local plain image-to-video

- **Reuse / new:** new (sub-issue of `#99`)
- **Parent:** `#99`
- **Lane:** video gen
- **Dependencies:** P1-0 shared gates; owner names the local model and licence
- **Done when:** the shared Phase 1 checklist, for this route and still type.
- **Out of scope:** see shared list.

### P1-A2. Route A, romance/allure still — local plain image-to-video

- **Reuse / new:** new (sub-issue of `#99`)
- **Parent:** `#99`
- **Lane:** video gen; tier questions to Kimi and Mistral
- **Dependencies:** same as P1-A1
- **Done when:** the shared Phase 1 checklist, for this route and still type.
- **Out of scope:** see shared list.

### P1-B1. Route B, combat still — one hosted service

- **Reuse / new:** new (sub-issue of `#99`)
- **Parent:** `#99`
- **Lane:** video gen
- **Dependencies:** P1-0 shared gates; owner names the service
- **Done when:** the shared Phase 1 checklist, for this route and still type. A service refusal is recorded and closes the cell without being treated as a process failure.
- **Out of scope:** see shared list; do not try a second hosted service on this ticket without a new owner-go.

### P1-B2. Route B, romance/allure still — one hosted service

- **Reuse / new:** new (sub-issue of `#99`)
- **Parent:** `#99`
- **Lane:** video gen; tier questions to Kimi and Mistral
- **Dependencies:** same as P1-B1. Hosted services may refuse this cell; that is a recorded result.
- **Done when:** the shared Phase 1 checklist, for this route and still type, including a recorded refusal if it happens.
- **Out of scope:** see shared list.

### P1-C1. Route C, combat still — pinned first-and-last-frame model

- **Reuse / new:** new (sub-issue of `#99`)
- **Parent:** `#99`
- **Lane:** video gen
- **Dependencies:** P1-0 shared gates; owner names and approves the pin
- **Done when:** the shared Phase 1 checklist, for this route and still type, and `pipeline/data/comfyui/models.lock.json` (or the named-services section of the schema) records the pin before first use.
- **Out of scope:** see shared list.

### P1-C2. Route C, romance/allure still — pinned first-and-last-frame model

- **Reuse / new:** new (sub-issue of `#99`)
- **Parent:** `#99`
- **Lane:** video gen; tier questions to Kimi and Mistral
- **Dependencies:** same as P1-C1
- **Done when:** the shared Phase 1 checklist, for this route and still type, plus the lock/schema record as in P1-C1.
- **Out of scope:** see shared list.

## 8. Phase 2 tickets — art in the build

Scope is the draft's old Phase 1, kept as written, with `#105` targeting the card browser and the existing-clip playback split into a new ticket under `#98`.

### P2-1. First locked sprite in the card browser

- **Reuse / new:** reuse `#105`
- **Parent:** `#101`
- **Lane:** Godot/import
- **Dependencies:** P0-1 (character pick); P0-3 (schema draft); P0-8 recommended so the sprite is judged under linear filtering
- **Done when:**
  - [ ] One locked character sprite for the owner's picked character is imported and visible in `game/scenes/ui/card_browser.tscn` (the card browser, not the fight scene).
  - [ ] The sprite is reachable through the manifest (`game/data/assets/manifest.json` or the agreed per-directory file), with sha256, a provenance row, and a `game/art/ai-register.csv` row.
  - [ ] The import is marked for **evaluation**, not shipping, unless the owner has also locked it and added a ROADMAP or GDD note.
- **Out of scope:** a full roster import; fight-scene placement (a later ticket, if wanted); shipping by default.

### P2-2. Wire placeholders and apply ship sizes

- **Reuse / new:** reuse `#39`
- **Parent:** `#101`
- **Lane:** Godot/import
- **Dependencies:** P0-7 (card aspect chosen) before final card crops
- **Done when:**
  - [ ] Placeholder art is wired into card, enemy and background components as `#39` already requires.
  - [ ] Card, background and icon ship sizes follow the owner's aspect choice (P0-7) and the icon decision (illustrated cel-style only).
  - [ ] The work is visible in the card browser and in the components `#39` names.
- **Out of scope:** building the full icon set (P2-3); faction marks (P2-4); the world map (P2-5).

### P2-3. Icon template (illustrated cel-style only)

- **Reuse / new:** reuse `#104`
- **Parent:** `#101`
- **Lane:** Godot/import
- **Dependencies:** decision 6 (no pixel art) is already made; close or retitle the pixel-art-scope half of `#104` as decided.
- **Done when:**
  - [ ] `#104` records that icons are illustrated cel-style only; no pixel-art toolchain is added.
  - [ ] A shared icon template (size, padding, outline weight, light direction) is in the repo and ready for later icons.
- **Out of scope:** drawing the whole icon set; Aseprite or other pixel tooling.

### P2-4. Faction symbols and banners as stills

- **Reuse / new:** reuse `#94`
- **Parent:** `#101`
- **Lane:** Godot/import
- **Dependencies:** existing `#94` scope; "as stills" here means whatever is already locked, not a new research pass
- **Done when:** the stills portion of `#94` that is already locked is imported for evaluation through the manifest, or the issue lists which marks are still unblocked and why.
- **Out of scope:** later interactive views called out as remaining work on `#94`; unlocking new faction art that the owner has not started.

### P2-5. World map as stills

- **Reuse / new:** reuse `#96`
- **Parent:** `#101`
- **Lane:** Godot/import
- **Dependencies:** existing `#96` owner pick
- **Done when:** a locked map still, if the owner has picked one, is imported for evaluation through the manifest; otherwise the ticket records that the owner pick is still outstanding and stops there.
- **Out of scope:** a full lore-doc rewrite; shipping the map.

### P2-6. Roster tool and CI checks

- **Reuse / new:** new
- **Parent:** `#101`
- **Lane:** manifest/CI
- **Dependencies:** P0-3 (schema draft); should accept clip rows from Phase 1
- **Done when:**
  - [ ] `asset_status.py` (name may be adjusted if a formal proposal lands, but one roster tool covers stills, clips and assets) reports status words in the `sheet_status.py` habit.
  - [ ] CI checks, on the default GPU-free PR gate, verify hash agreement, tier placement, unique ids, and that every `res://` path exists.
  - [ ] CI fails when a locked asset's manifest row, provenance row, and `game/art/ai-register.csv` row disagree.
- **Out of scope:** a GPU runner; a second registry.

### P2-7. Existing courtyard clip: private playback and packaging test

- **Reuse / new:** new, under `#98`
- **Parent:** `#98` (epic `#97`)
- **Lane:** Godot/import
- **Dependencies:** P0-4 (decision record); P0-5 (audit findings should inform packaging)
- **Done when:**
  - [ ] The existing VC16-2 `.ogv` (`game/art/concepts/romance/seraphine-sabine/courtyard-aftermath-vial-pilot.ogv`) plays in a simple viewer in-project, as a **draft-status** packaging test.
  - [ ] Draft status is kept. Model, licence and seed stay `unknown`.
  - [ ] The test does not present the clip as a shipping candidate.
- **Out of scope:** a new video generation pilot (that is `#99` / Phase 1); filling in unknown provenance (the owner left these unknown); preparing the clip to ship.

### P2-8. Packaged-build smoke in CI

- **Reuse / new:** reuse `#108`
- **Parent:** `#106`
- **Lane:** manifest/CI
- **Dependencies:** P0-5 (audit). Becomes the automated gate once a Linux export exists.
- **Done when:**
  - [ ] A Linux export exists or the issue records the blocker.
  - [ ] A packaged-build smoke runs in CI as `#108` specifies, and is the automated gate for "this package does not silently include excluded concept art, and it starts."
- **Out of scope:** non-Linux exports unless they come for free; changing export filters without owner approval (proposal is P0-5).

## 9. Phase 3 tickets — rigged idle

Guideline for both tickets (community practice, §4): the agent proposes the fix in plain language before editing, and explains any jargon.

### P3-1. Manual layer split of the first character

- **Reuse / new:** reuse `#103`
- **Parent:** `#101` (also unblocks `#100`)
- **Lane:** rig/Krita
- **Dependencies:** P2-1 (a sprite is in-engine); P0-1 (character pick). Decomposition-weight licence is verified in parallel, not as a blocker.
- **Owner-go:** required before pinning or downloading a decomposition weight. Not required for the manual Krita split.
- **Done when:**
  - [ ] The first character has a manual Krita layer split, kept as a layered source (`.kra` or equivalent), that can serve as the reference a later decomposition model is judged against.
  - [ ] The decomposition model's licence has been verified, or the issue records what is still outstanding. No pin without owner-go.
  - [ ] The plain-language proposal (guideline) is on the issue or the agent bus before the edit.
- **Out of scope:** waiting for a pinned decomposition weight before starting; splitting the whole roster; choosing Spine or Live2D (P3-2).

### P3-2. Godot `Skeleton2D` idle and expression overlays

- **Reuse / new:** reuse `#100`
- **Parent:** `#97` (approach) / `#101` (asset)
- **Lane:** rig/Krita; Godot/import
- **Dependencies:** P3-1
- **Done when:**
  - [ ] A `Skeleton2D` idle for the first character is in the project, built from the manual split.
  - [ ] Locked expression faces, if they exist for that character, are tried as swappable overlays (a multiplier, not a requirement to invent new faces).
  - [ ] The owner has chosen the approach from this result (`Skeleton2D` remains the first target; Spine only if it cannot hold hair and cloth, and only with a licence to ship; Live2D frames only if the owner picks them).
  - [ ] The plain-language proposal (guideline) is on the issue or the agent bus before the edit.
- **Out of scope:** whole-roster rigs; image-to-video idles; installing Spine or Live2D without owner-go.

## 10. Phase 4 tickets — scale or polish

Only what phases 1–3 prove. Do not start volume here to "get ahead."

### P4-1. More characters on the chosen rig

- **Reuse / new:** new
- **Parent:** `#100` / `#101`
- **Lane:** rig/Krita
- **Dependencies:** P3-2 (approach chosen)
- **Done when:** the owner has named which characters come next and each named character has a split and a rig following the chosen approach, imported for evaluation.
- **Out of scope:** the whole 36-character roster in one ticket.

### P4-2. Background variants and combat flipbook effects

- **Reuse / new:** new
- **Parent:** `#101`
- **Lane:** Godot/import
- **Dependencies:** evidence from phases 1–3 that the method is worth repeating
- **Done when:** the owner has named the first background variants and/or flipbook effects, and those named items are in-project for evaluation, with manifest and register rows.
- **Out of scope:** a full VFX catalogue.

### P4-3. Further presented clips

- **Reuse / new:** new
- **Parent:** `#97`
- **Lane:** video gen
- **Dependencies:** Phase 1 summary (P1-0); owner names the route going forward
- **Owner-go:** before any new weight, service, or volume.
- **Done when:** the owner has named the next presented moments and each named clip has gone through the same gates as Phase 1 (approved thresholds, deny-file guard, character-artist pre-check, owner watches every frame).
- **Out of scope:** clips for gameplay puppets or idles; a multi-model video service.

### P4-4. Editors and MCPs the owner approves

- **Reuse / new:** reuse `#102`
- **Parent:** `#101`
- **Lane:** owner; implementers only after approval
- **Dependencies:** none, but not a Phase 0–3 blocker
- **Owner-go:** required for every install.
- **Done when:**
  - [ ] The owner has approved a specific, short list (or has deferred the ticket).
  - [ ] Where both a headless CLI and an MCP server exist, the ticket prefers the CLI (guideline, §4), unless the owner picks the MCP.
  - [ ] Approved tools are installed only after that owner-go, and the choice is recorded on `#102`.
- **Out of scope:** a broad MCP install programme; installing tools to "be ready" before the owner names them.

## 11. Sprint 14 leftovers (non-blocking)

These close known ComfyUI stills leftovers. They may run in parallel with the phases above. They do not block Phase 0 or the video pilot. Prefer the usual stills lanes; do not treat them as video tickets. `regress.py` work that would collide with P0-2 should wait or be coordinated on the agent bus.

### S14-1. `character-2` `left_hand_on_thigh` — skip with a reason

- **Reuse / new:** new
- **Parent:** none required (stills leftover)
- **Lane:** stills
- **Done when:** the pose is skipped in the sheet with a written reason (hidden hand; no setting works), and `sheet_status.py` / regress reflect the skip.
- **Out of scope:** inventing a new setting to force the hand.

### S14-2. `ember-retort-still` seed `2026111142` dial

- **Reuse / new:** new
- **Parent:** none required
- **Lane:** stills
- **Done when:** the avoided dial on that seed is either fixed and re-checked, or formally documented as avoided with the reason, in the sheet notes and the relevant `docs/design/image_gen/` note.
- **Out of scope:** a full ember-sheet redo.

### S14-3. `character-3` eyes closed only on seed 23

- **Reuse / new:** new
- **Parent:** none required
- **Lane:** stills
- **Done when:** the seed-23 "eyes closed" case is fixed, skipped with a reason, or accepted by the owner in writing, and the review note is updated.
- **Out of scope:** changing other `character-3` seeds without a cause.

### S14-4. `DESATURATED` ratio 0.6 — validate or revise

- **Reuse / new:** new
- **Parent:** none required
- **Lane:** stills
- **Done when:** the 0.6 `DESATURATED` ratio is validated against a real fade, or a replacement is proposed for the owner, and the current unvalidated status is no longer silent.
- **Out of scope:** quietly changing the ratio in a hook without a recorded decision.

### S14-5. Full-roster final regress re-baseline (T71)

- **Reuse / new:** new
- **Parent:** none required
- **Lane:** stills
- **Done when:** a full-roster final regress has been re-baselined (Cursor T71 leftover) and the new baseline is recorded.
- **Out of scope:** using this ticket to land clip-regress features (S14-6).

### S14-6. Clip-ready `regress.py` refactor

- **Reuse / new:** new
- **Parent:** `#97`
- **Lane:** clip schema
- **Dependencies:** Phase 0 clip schema (P0-2) is approved. Not a blocker for the first dry-run if P0-2 already has a thin path.
- **Done when:** `pipeline/src/assets/images/regress.py` can plan and compare clip jobs in line with the approved schema, comparing the engine-loaded artifact, without breaking stills regress.
- **Out of scope:** starting this refactor before the schema is approved.

## 12. After issues are filed

1. Claude creates or updates the GitHub issues from §6–§11, reusing the numbers named above, and assigns them to the agent team by lane.
2. Each phase runs as a bus sprint with the usual working practice: path-scoped local commits, no push, only the owner merges and pushes. The four protected filter files and anything that screens content stay with Kimi and Mistral (`AGENTS.md` §1).
3. An owner-go is required on every weight, service, or install, including mid-phase additions.
4. This file is updated only when the owner changes a decision or a ticket's acceptance line needs a correction after a filing typo.

## 13. Pointers

- Draft (superseded): `docs/planning/roadmap-proposals/roadmap-draft.md`
- Proposals: `docs/planning/roadmap-proposals/`
- Short clips guide: `docs/design/guides/image_gen/short_ai_animations_guide.md`
- Asset creation guide: `docs/design/guides/image_gen/ai_game_asset_creation_guide.md`
- Still image pipeline guide: `docs/design/guides/image_gen/image_generation_and_hitl_art_pipeline_guide.md`
- AI game development guide: `docs/design/guides/ai_game_development_guide.md`
- Month-one roadmap (shipping policy in §1): `docs/moon/ROADMAP.md`
- Agent rules: `AGENTS.md`
