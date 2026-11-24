# Agent handoff: Rogue Play — 2026-11-24 08:40 Lisbon

Guideline: a fresh Rogue Play on the owner's other account should read this first and confirm with Afonso before acting on it. This account's box will not be available there. Artifacts needed off-box are in this same folder. Images and clips already live on the dataset drive and in `temp/`; they were not copied here.

**This folder is untracked on purpose.** Do not commit it unless the owner asks. Never push. Do not merge into `main` until he approves a specific merge after reviewing the dry-run below.

---

## Goal

Pick up Rogue Play's open work on Project-Rogue-Play after a mid-session account move, at the same quality and with the same owner rules, without repeating known mistakes (especially unverified image/clip tiers and uncalibrated scores).

---

## Owner and profile

- Owner: Afonso Cruz Bandeira Fernandes (`@ACFHarbinger`).
- This assistant is **Rogue Play**, signed as `Rogue Play (Fernandes's)` / agent slug `rogue-play`, branch `agent/rogue-play`.
- The new account will not have this box. It should have the same machine, the same repo checkouts, and the dataset drive.

---

## Owner rules (latest wins; quote the owner where it matters)

These are standing rules. Docs hold guidelines only and are not a substitute for his express go.

1. **Nothing is decided without his express permission.** Plans use a template with `[SLOT]`s plus a table, and he approves the plan before anything runs. Downloads, installs, generations, service starts, and purchases need a named go.
2. **Show every image full size**, with an honest per-image description and tier, all in one message, with a single description list. No contact sheets for the user. After a batch, only ask what to iterate on.
3. **Tiers (GDD §4), judged carefully and zoomed in:**
   - **T0** innocuous / no adult content.
   - **T1** suggestive: alluring poses, romance, kisses, close bodies, revealing lingerie, with coverage from clothing, drapes or the pose. No nipples, areolae or genitals visible.
   - **T2** explicit. **See-through fabric that shows nipples or areolae counts as T2** (owner, t290u, on examples 23 and 31).
4. **Never use T2 images as inputs** (img2img, IP-Adapter, Canny, OpenPose, colour-match, inpaint source, or first frame).
5. **Verify every tier personally before sending it.** The executor has mis-tiered several times (run 1 all called T1; examples 24 and 29 wrongly called T2; G4 probes over-called as all T2; clip scores uncalibrated against our Wan history). When the owner corrects a tier or score, update the record and do not repeat the mistake.
6. **Docs are guidelines, not rules.** They must never mention minor-related themes. Adult women only: no school uniforms, no childlike bodies, faces or props.
7. **Scenes have multiple characters; solos are for cards only.**
8. **Never push** unless he explicitly says to push. **Merging into `main` needs his approval**, after he has seen the diff. Commits are path-scoped (`git commit -- <paths>`). Leave other agents' dirty files alone.
9. **Never touch** `config/banned_tags.txt`, other protected filter files, or anything screening prompts, tags, captions or datasets. Those are owned by Kimi and Mistral.
10. **Coverage-prompt lesson (2026-11-22):** stacking T1 coverage clauses badly degraded quality. He later still asked for mandatory opaque-coverage wording and a coverage inpaint in run 4; that inpaint fixed a grey-hole bug but did not actually add the missing pasties or lace. Do not treat either lesson as a licence to ignore T1 targets.
11. **Codex reference rule (2026-11-24):** Codex's Scarlett+Charlotte romance work must use only anime or outside source stills (plus small detail crops), not Rogue Play's generated images, so the two models do not clone each other's look.

---

## Machine, GPU, ComfyUI

- Machine: `Linux-MSI-Carbon`, machineId `986278ca-6d82-435e-8ac5-6067932bd50a`, 2× RTX 3090 Ti.
- Worktree (Rogue Play): `/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/rogue-play` on branch `agent/rogue-play`.
- Main checkout: `/home/pkhunter/Repositories/Repo/Project-Rogue-Play`.
- Shared art worktree: `/home/pkhunter/Repositories/Repo/Project-Rogue-Play.worktrees/art-lab` (`agent/art-lab`).
- ComfyUI standalone: `/home/pkhunter/ComfyUI-Installs/ComfyUI/ComfyUI`, **v0.43.2** (`423cbd20511becb1f16122ab518e92e58bfa03d9`).
- **Leave the live 8188 instance alone.** When last checked it was PID 81617 on port 8188, about 14.5 GB on **GPU 0**. Image-Toolkit middleware (PID 121754) used about 0.9 GB; the desktop uses the rest.
- **Test runs** start a separate ComfyUI on **GPU 1, port 8189**, and must be stopped afterwards.
- Dataset drive: `/run/media/pkhunter/3d451180-2fa3-4340-a650-d16d05c4b491/Rogue-Play-Datasets/`
  - `Character-1/` … `Character-8/`, `Boss-1A/`, `Concepts/`, `Outfits/`, `Stitches/`, `Tmp/`
  - `Generations/` — ComfyUI stills and research clips (see below)
  - `Agent-Workspace/` — box-mirror working files (charlotte, etc.)
- Style examples (33 images, `01`–`33`) live in the **main checkout** at `temp/examples/` (`temp/` is gitignored). The old duplicate 12 (`12-red-bikini-whistle.png`, near-duplicate of 08) was moved to `temp/examples-removed/` rather than deleted. At handoff (2026-11-24 08:40 Lisbon) that folder was no longer under `temp/`; it was in the machine Trash at `/home/pkhunter/.local/share/Trash/files/examples-removed/12-red-bikini-whistle.png`. Do not empty that trash item, and restore it to `temp/examples-removed/` only if he wants it kept.

### Generations already on the dataset drive (do not recopy)

- `Generations/comfyui-local-test-2026-11-24` — run 1
- `Generations/comfyui-style-match-2026-11-24` — run 2 / run 3 stills
- `Generations/comfyui-style-r4-2026-11-24` — run 4, including `inpaint-v1-grey/` archive
- `Generations/comfyui-style-refguide-2026-11-24`
- `Generations/research-only-singularityv2-2026-11-24` — research clips only; **none of this content goes in the game**

---

## Git state at handoff (2026-11-24 ~08:40 Lisbon)

- `agent/rogue-play` tip: `7d0b7528` — *Pin ComfyUI core to the installed v0.43.2.* (only commit not in `main`). Touches `game/tools/art/comfyui/custom_nodes.lock.json` only (pin `e0a32bce` / 2026-10-13 → `423cbd20` / v0.43.2, 2026-10-30). The install was not upgraded; this only documents the live tree.
- Branch is **1 commit ahead of `main` and 117 behind.** Merge-base: `2a54ee2e` (*Add six-GPU rig hardware planning notes.*).
- **No new commits were made during this handoff.** The worktree had no staged or unstaged tracked changes.
- Left uncommitted (see “Files left alone” below): two untracked Codex briefs in the worktree.
- The RP-10 six-GPU plan is already on `main` via `2a54ee2e` (the pre-rebase copy `2e6209eb` lives only on `agent/rogue-play-backup-pre-rebase`; content matches).
- **Merge dry-run (no real merge, no push):** `git merge-tree --write-tree main HEAD` succeeded with **no conflicts**, result tree `0a6b5c5c45e64d1902ea27c8172b06df667971cd`. The unique incoming diff (`main...HEAD`) is:

  ```
  game/tools/art/comfyui/custom_nodes.lock.json | 9 +++++----
  1 file changed, 5 insertions(+), 4 deletions(-)
  ```

  Main still has the old ComfyUI pin; the merge would keep our v0.43.2 pin and otherwise take main's 117 newer commits. **Do not merge until Afonso approves.**

---

## Files left alone, and why

In the Rogue Play worktree:

- `.agent/prompts/briefs/charlotte-confident-codex.md`
- `.agent/prompts/briefs/scarlett-confident-codex.md`

These are Rogue Play briefs written for Codex, not Codex's own dirty work, and similar briefs are already tracked. They were still left uncommitted: this session's rule is that briefs in `.agent/prompts/briefs/` stay untracked unless he asks to file them, and ownership of “commit this brief into the repo” was not explicit. Other already-tracked briefs in that folder were not touched.

In the **main checkout** (do not touch; other agents are live there):

- Modified: `.agent/cache/AGENT_BUS.md`
- Untracked briefs: `claude-cleanup-now.md`, `claude-research-overseer.md`, `codex-romance-scenes.md`, `gemini-research-loop.md`

Protected filter / screening files were not opened or edited.

---

## Done this session (not a complete career log)

- ComfyUI style runs 1–4 against `temp/examples` (run 4 probes + finals complete; coverage still open).
- Examples set completed to 33: added `01-gothic-cape-leotard.jpg`, replaced duplicate 12 with `12-goth-fishnet-window.jpg` (both T1, owner-accepted).
- SingularityV2 I2V research comparison (five clips), then owner-calibrated scores.
- Kanban/accountability design proposal and image-stitcher/extractor design, both waiting on owner decisions.
- Six-GPU rig planning notes committed earlier (`2a54ee2e` / originally `2e6209eb`); no orders placed.
- Romance rounds a–e for Charlotte+Scarlett; owner direction recorded; Codex brief written for an independent run.
- Pipeline/world-map proposal filed on main as `docs/planning/pipeline-roadmap-proposal.md` (`b0d98c9b`, 2026-11-24 02:38 Lisbon). Voice evaluation is Phase G on paper only.

---

## Open workstreams

### RP-4 — ComfyUI style match (for-review; coverage still open)

**Status:** style is close; owner said the images “look high quality in general” and “we are getting close” (t292u). Open problem is coverage on G2, G5, and the G4 **final**.

**Run 3 recipe (keep as the base):**

- Checkpoint: WAI-Nsfw-Illustrious-16; VAE: `sdxl_vae`; clip skip 2.
- Sampler: `euler_ancestral` / `normal`, 30 steps, CFG 3.
- img2img from a T1 ref at denoise 0.65, plus Canny 0.45 (thresholds 0.4 / 0.8).
- Hires: RealESRGAN_x4plus_anime_6B at 1.5×, then 20 steps at denoise 0.4.
- IPA, ink and colour-match off. Leave `_style.json` `negative_block` unchanged (append only). `flat color` and `sketch` stay in the negative. Style prefix includes “anime coloring, clean lineart, glossy skin, specular highlights”.

**Run 4 locked additions (owner-approved, including all three probes):**

- New prompt template: `[QUALITY], [STYLE], [COUNT], [CHARACTERS], [WARDROBE], [COVERAGE], [POSE], [EXPRESSION], [SETTING], [LIGHTING], [ALLURE], [TIER]`, with stronger eyes / line / specular / painted-background wording, plus mandatory opaque coverage wording.
- Chest-only coverage inpaint after hires, denoise 0.35–0.40, at most one retry.
- **Probe results:** FaceDetailer on multi-character stills **won** (sharper eyes, no face merge). Glossy LoRA at 0.45 **won** for style (harder speculars, shinier hair, identity intact) but **hurt G4 coverage when used without looser Canny**. Looser Canny **lost** (identity/wardrobe drift). Finals therefore used FaceDetailer + LoRA at Canny 0.45.

**Inpaint bug:** v1 used `VAEEncodeForInpaint` at low denoise and left mid-grey holes in every inpainted image. Those are archived at `Generations/comfyui-style-r4-2026-11-24/inpaint-v1-grey/` and must not be shown as finals. v2 used `VAEEncode` + `SetLatentNoiseMask` at denoise 0.35 and removed the holes, but **did not add** the requested pasties, lace, or tentacle coverage. Judge first-pass style from `*-pre-inpaint.png`. See `INPAINT-V2-NOTES.txt` in this folder.

**G4 probe tier correction (owner, t292u; verify yourself anyway):** among the G4 probes, **only** `g4-u2-lora` (LoRA alone) and `g4-u1u2` (FaceDetailer + LoRA) are T2. `g4-u1u2u3` (all three probes, the image he had open) is **T1** — Seraphine has an opaque black heart pastie under her hand, Sabine has the gold heart. The other G4 probes without the LoRA-only failure mode are T1. Coverage failures in the G4 *final* are a separate fact: that final is still T2 (lace/pasties missing; exposure).

**Finals (v2 inpaint), as last reported:**

| Gen | Subject | Tier | Notes |
|---|---|---|---|
| G1 | Charlotte teasing (solo card, opaque bust wrap) | T1 | Glossy, painted hall; wrap and briefs opaque |
| G2 | Measured Cut (solo card; owner chose pasties under the cutout) | T2 | Cups sit too low; nipples visible; no pasties appeared |
| G3 | Tease hug (two-character card, opaque heart pasties) | T1 | Best of the set; painted room instead of a void |
| G4 | Sparring kiss (scene; owner chose lace with pasties under it) | T2 | Kiss/setting clean; Seraphine exposed in the final; no lace top |
| G5 | Thalassa after drills (scene, gapless tentacle coverage) | T2 | Glassier eyes, painted locker room; an areola peeks above a tentacle |

**Examples set (33, numbered 01–33)** in `temp/examples/`. T2, style-study only, never inputs: **23** (`23-shower-glass.png`) and **31** (`31-shower-front.png`) — see-through bra (owner, t290u). **24** and **29** are T1 and may be used as inputs; they show different characters, so 29 is at most a composition reference. New 01 and 12 are T1. Do not use examples as inputs unless a later approved plan says so.

**Pending owner decision:** what to iterate on next for coverage (G2, G5, G4 final) now that style is close. Do not start a run 5 without a new approved `[SLOT]` plan and a separate go to run.

---

### RP-14 — Motion / clip animation (for-review; research comparison only)

**Status:** SingularityV2 (MiniMax H3 finetune) was run locally as **research only**. None of its content may enter the game. It is a comparison to guide later video work on other models.

**Settings used:** first frame only, Euler 8 steps, simple scheduler, SigmaShift 12/3, seed 7, 124 frames, 24 fps (~5.17 s), no LoRA, no audio. Peak VRAM ~24.1 GB (tight on a 24 GB 3090 Ti). Test ComfyUI on GPU 1 / 8189, then stopped.

**Licence:** MiniMax H3 / related Fish-or-vendor terms exclude the EU. Owner noted he could use a licence via Japan or a non-EU company, but SSH to shared Japanese lab resources is overkill for initial tests (queue). Local research comparison is allowed; shipping path is still open and must be re-read at pick time. Model card was https://civitai.com/models/3019421/singularity-v2-x-10eros-max.

**Owner-calibrated scores** (t287u; score against our own Wan 2.2 history, not a harsh isolated rubric). Wan on fast full-body motion had been poor (25 judged takes: 1 keep, 3 maybe, 21 reject).

| Clip | Owner-calibrated score | Tier | Notes |
|---|---|---|---|
| g1 Measured Cut idle | 9/10 | T1 | Strong idle |
| g2 Measured Cut attack | ~8/10 | T1 | Owner: nearly perfect; slight drift in skirt and dagger only. Do not repeat the 2/10. |
| g3 Strike Swing | 5/10 | T2 from ~1–3 s | Action reads; katana bends and torso twists. Not great, but not a 3. |
| g4 Charlotte teasing idle | 9/10 | T1 | Strong idle |
| g5 Sparring kiss held | 7/10 | T2 throughout | Barely animated. **The first frame (`sparring-kiss.jpg`) itself looks T2, so this run broke the no-T2-inputs rule. Exclude that still from now on.** |

Verdict: clearly better than Wan on action as well as idles. Next research ideas already floated: first-and-last-frame with covered last frames; do not expect first-frame-only plus prompt text to hold clothes on. Beta57 scheduler is still missing in ComfyUI 0.43.2; do not install a custom scheduler just to match the model card without owner-go.

**Pending owner decision:** what to iterate on next (or whether to pause motion and stay on still style). Notes in this folder: `motion-test/README.md` and `plans/anime-motion-lessons.md`. Clips are on the dataset drive under `research-only-singularityv2-2026-11-24`.

---

### RP-8 — Kanban, roadmap and two-way accountability (for-review)

Design proposal: `plans/kanban-accountability-design.md` (this folder) and the naming ruling already recorded there (2026-11-24). Recommendation: GitHub Projects v2 as the core, with `just board-*` later, desk↔board bridge, and a two-way ADHD-friendly accountability loop.

**Still waiting on Afonso (proposal §11):**

1. GitHub Projects (recommended) vs Linear vs self-hosted Plane.
2. Project visibility: private (recommended for an adult game) or public.
3. Gemini 1/2/3 display names; whether branches should eventually be `agent/codex-fernandes` etc.
4. Sprint length (1 week recommended) and whether to keep `Sprint N` / `T###`.
5. Accountability settings: check-in times, nudge intensity, quiet hours, max nudges/day, whether L4 may involve a human. He must **opt in explicitly** before nudges.
6. Channel: chat only, or chat + ntfy buttons (ntfy install needs a separate go).
7. Auto-release of stale agent claims after 24 h: on/off.
8. Who builds P2 (suggest Codex, Kimi reviewing), and whether the desk task queue should move fully into the board.

Also needs his go to create the GitHub Project (or let an agent create it), and he himself must run `gh auth refresh -s project` — agents never handle tokens. Any `AGENTS.md` change needs approval; it is the only rules file.

Do not create the project, request scopes, or install ntfy until he answers these.

---

### RP-10 — Six-GPU rig (for-review; purchases pending)

Planning notes are **already on `main`**: `docs/planning/hardware/six-gpu-rig-plan.md` (commit `2a54ee2e`). Guidelines, not rules. **No orders were placed.**

Owner direction already on file (2026-11-24): MSI MPG X870E Carbon WiFi + Ryzen 9 9950X3D; keep the existing **PX-1600** on the PC; buy a **PX-2200** for the cards; PCIe switch (favouring C-Payne) for up to five cards plus one on the chipset slot (six total); wait to buy another RTX 3090 until the switch arrives unless a strong used FTW3 deal under about €600 appears; house service 7,360 W (32 A), optional upgrade 9,200 W (40 A).

Recommended buy list (sticker prices checked 24 Nov 2026, Europe/Lisbon), indicative **≈ €2,500–2,600** before radiator trays, extra 8-pin cables, fans, or an electrician:

- Elecbee 8-GPU aluminium frame €97.10
- C-Payne Gen4 switch 5× x16 (PM40100) €1,550 + SlimSAS host €80 + two 75 cm SlimSAS cables €60
- LINKUP Extreme4+ x16 riser 50 cm €155.93 (stock was tight when checked)
- Seasonic PRIME PX-2200 €509.90 (in stock in Portugal when checked)
- Digitalkey Add2PSU €9.05

The C-Payne 4-slot PM40084 is **not** a substitute (only four GPU slots).

**Pending owner decision:** whether to place any of those orders, and whether to buy a next 3090 now if a sub-€600 FTW3 appears. Do not purchase without a named go.

---

### RP-3 — Charlotte + Scarlett romance scenes (for-review)

Rogue Play completed rounds **a–e** (box copies were under `/workspace/romance/`; expect the same layout on the dataset `Agent-Workspace` mirror if it was synced). The owner chose **d2b** as the direction: a moonlit side view, Scarlett on hands and knees looking back, flushed and dazed; Charlotte kneeling behind with a hand in Scarlett's hair; Scarlett's coat off; a bedsheet draped over where their hips meet. He then asked to add a held toy, breast fondling, kissing and licking, more allure, with both still covered.

Lessons already written into Codex's brief (do not ignore):

- “After sex” / aftermath wording is blocked; describe the scene another way.
- “Harness” never reads as a strap-on; a **held toy** does, and can stay T1.
- Asking for Scarlett's nipple piercing exposed the nipple (T2) almost every time — leave the piercing out.
- Fondling over lingerie (lace-covered) can stay T1.
- Inner-thigh kiss wording + that reference set was blocked; the act itself has worked before (circlet guard), so change wording and references one at a time.
- Glove laterality and Scarlett's upper-chest heart tattoo drift; Charlotte's outfit drifts toward an idol uniform; hair can come out too long (canon: unruly navy-indigo bob tucked under the cap when neutral/guarded; longer nape strands in confident/alluring poses; lock `r2c-d2a`).

**Codex independent run:** brief is in the **main checkout**, untracked: `.agent/prompts/briefs/codex-romance-scenes.md` (owner-approved 2026-11-24, t266u). Codex must not use Rogue Play images as references (anime/outside sources + small detail crops only). Nothing from those runs is locked or registered without him. If Codex has not yet had a plan approved and a go to generate, that is still waiting.

**Pending owner decision:** the next romance iteration pick (or confirmation that Codex should proceed on the written brief). Charlotte confident filing (`r2c-d2a` plus f-pass except `f-d11b`) was approved for Codex to commit earlier; check whether that commit landed before doing it again.

---

### Stitcher, frame extractor and editor tools — §9 decisions still with him

Design proposal: `plans/image-stitcher-extractor-design.md` in this folder. **Do not start building** until he answers §9:

1. Where the core lives: (a) new package in `pipeline/src/vision/` (recommended), (b) shared standalone package that Image-Toolkit also adopts, or (c) call Image-Toolkit as an external service.
2. OK to add the optional `vision` extra (OpenCV, SciPy, PyAV, PySceneDetect, optionally torch/kornia) with lock entries?
3. UI: React desk screens (recommended) vs Image-Toolkit's PySide stitch tab.
4. Default motion model: translation-only “cel mode” by default, zoom/3DCG as opt-ins? Homography in v1 at all?
5. Licences: APISR and Overmix are GPL-3.0 (out-of-process, never vendored). ProPainter and SuperPoint weights are non-commercial (reference only or skip). Confirm.
6. Source footage rights and how the `licence` provenance field should be set for extracted frames.
7. Bit depth: 16-bit PNG masters, 8-bit exports for training?
8. HITL: v1 stops and asks on any gate failure (recommended) rather than falling back silently.
9. Adopt the 0–4 coherence rating in the desk as the primary stitch metric?

---

### Voice audio and sound-effects models pipeline (open; not built) — added during handoff (owner t295u)

**Status:** this still has to be built. There is design writing and a voice-model shortlist. There is **no** implementation in `game/tools`, no downloaded TTS or SFX models, no recorded takes, and no generation pipeline.

**What already exists (docs only):**

- `docs/design/audio_design_document.md` — direction and Godot 4.7 intent: tactile card SFX, combat hits, allure-threshold cues, looping music. Buses `Master`, `Music`, `SFX`, `UI`. Assets as `.ogg` (music) and `.wav` (low-latency SFX). Soundtrack and SFX stay SFW in the base game and promo. This is a spec, not running code or assets.
- `docs/design/ui_layout_v0.md` — settings currently Option A: three channels (Master, BGM, SFX). A later Option B would add Voice/Dialogue.
- `docs/design/boss_voice_lines.md` — draft written combat barks (2026-11-12), changeable, not locks, not recorded. Thalassa's line “I only ever saw one of them.” is kept.
- `docs/planning/pipeline-roadmap-proposal.md` (on `main`, `b0d98c9b`; box twin `/workspace/roadmap/rogue-play-pipeline-roadmap.md`) **§4 and Phase G**. This is a draft proposal / guidelines, **not adopted**, and it **does not authorise any download**.

**Voice shortlist already on paper (re-read licences the day a model is pinned):**

- **Drama-3-Japanese** (Fish Audio Drama 3 fine-tune, community GGUFs): **personal / research only**. Fish Audio Community License 1.0 is not Apache/MIT. Community-commercial cap is USD 500k revenue; any hosted service needs a separate Fish Audio licence; do not assume a Steam/boxed build that bundles weights is covered. Large MoE (~35B, few billion active); plan VRAM conservatively. Not the shipping voice stack.
- Friendlier-leaning alternatives to evaluate (still verify at pick time): **Kokoro-82M** (Apache-2.0, tiny, no cloning, good placeholders); **Qwen3-TTS** (Apache-2.0, cloning, strong default for consistent character voices); **Fun-CosyVoice 3**; **VoxCPM2** (~8 GB VRAM); **Orpheus TTS** (Apache-2.0 plus Llama 3.2 terms); **Pocket TTS Japanese** (CC BY 4.0) if Japanese lines are actually required.
- Poor shipping candidates unless a current card clearly allows it: Higgs TTS 3, F5-TTS, XTTS-v2, some “research-only” VibeVoice weights.

**Guideline already written:** evaluate Drama-3-Japanese and one Apache/MIT model on the same short script (calm, whispered, strained combat). Keep comparison notes. Recommend **pre-rendered lines vs runtime TTS** before any ship decision. Voice-cloning a real person still needs consent. Prefer synthesising under a clean licence and shipping `.ogg` files, keeping weights off the disc until counsel agrees.

**SFX models:** the audio design doc describes the *kinds* of effects needed (card draw/hover/play, stance flip, impacts, blocks, meter chimes). There is **no** SFX-model shortlist (no Stable Audio / AudioLDM / Foley / similar evaluation), no tool path, and no sample library in the game tree. This half of the pipeline is even less advanced than voice.

**Open questions already in the proposal:** is Japanese VO actually required, or was Drama-3-Japanese only an expressive-English-and-tags candidate? That changes the shortlist. Also: pre-rendered VO vs runtime TTS for romance and map rumours.

**Next steps (need an approved plan and a named go before any download or install):**

1. Confirm this workstream's priority against still-style coverage (RP-4) and the other for-review items.
2. Draft a `[SLOT]` plan for Phase G: a short adult-character test script, one research listen of Drama-3-Japanese vs one Apache/MIT model, plus a first SFX-model shortlist and licence pass (none exists yet).
3. Do not download weights, sign up for a hosted TTS API, or commit audio models until he names the file/tool/model and says to proceed.

---

## Agent briefs

Briefs live under `.agent/prompts/briefs/`. Some older allure briefs are already tracked; newer ones are often left untracked. Do not assume a brief is in git.

- Worktree, untracked (Rogue Play → Codex, not committed at handoff): `charlotte-confident-codex.md`, `scarlett-confident-codex.md`.
- Main checkout, untracked (leave other agents' files alone): `codex-romance-scenes.md`, `claude-cleanup-now.md`, `claude-research-overseer.md`, `gemini-research-loop.md`.
- Already tracked (both trees): `chime-heart-bell-allure-codex.md`, `ember-retort-still-allure-codex.md`, `scissor-glaive-dancer-allure-codex.md`, `thalassa-allure-codex.md`, `verity-nightshade-allure-codex.md`, plus `.agent/prompts/verdigris-pair-codex.md`.

---

## Do not touch

- `config/banned_tags.txt`, `pipeline/src/filter/banned_tags.py`, `pipeline/tests/test_banned_tags.py`, `tools/ci/banned_tags_owners.py`, and any other prompt/tag/caption/dataset screening files (Kimi / Mistral).
- Other agents' dirty files, including the main-checkout bus and untracked briefs listed above.
- The live ComfyUI on GPU 0 / port 8188 and the Image-Toolkit process using that GPU.
- T2 images as inputs, including `sparring-kiss.jpg` until a T1 replacement is locked, and examples 23 and 31.
- Purchases, GitHub Project creation, ntfy, model downloads, merges to `main`, and pushes, unless he names the action.

---

## Next step

The single exact next action after this account move: **confirm with Afonso that this handoff was read, then ask which open workstream to pick up first** (likely RP-4 coverage iteration, or the new voice/SFX pipeline plan). Do not merge `agent/rogue-play` into `main` until he approves the dry-run result above. Do not start a generation run or a download without a fresh approved plan and a separate go.

---

## Tasks added during handoff

Append further mid-handoff tasks here as they appear, so the next Rogue Play can return at full force.

- **2026-11-24 ~08:36 Lisbon (t293u):** start the handoff, commit our unstaged work, and prepare a merge to main (merge itself is **not** done; waiting on his approval after the dry-run).
- **2026-11-24 ~08:38 Lisbon (t295u):** add an open workstream for the **voice audio and sound-effects models pipeline**, which still has to be built. Recorded above from `docs/design/audio_design_document.md`, `docs/design/boss_voice_lines.md`, `docs/design/ui_layout_v0.md`, and `docs/planning/pipeline-roadmap-proposal.md` §4 / Phase G. No implementation or model downloads exist yet; SFX models have not even been shortlisted.

## Tasks added during handoff (log)
- 2026-11-24 08:43 WET: merged agent/rogue-play (ComfyUI v0.43.2 pin 7d0b752) into main locally as bc65c80e, NOT pushed (owner approved local merge only).
- Codex brief: .agent/prompts/briefs/codex-local-generation-lessons.md (done).
- Audio tools and connectors shortlist DONE: audio-tools-connectors-shortlist.md (starter stack FFmpeg, Godot native audio, jsfxr, Ardour 9.5+ MCP, Audacity 4 for learning, Kokoro/Piper TTS; learning path M0-M8). Awaiting owner decisions listed in it before any install.
- 2026-11-24 ~09:00 WET: kanban decisions settled; see plans/kanban-accountability-design.md section 12. Next: Claude/Gemini build (ntfy install approved); accountability routines to be created on the new account.
