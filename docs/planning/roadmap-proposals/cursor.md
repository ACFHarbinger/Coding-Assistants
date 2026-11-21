# Cursor — roadmap proposal: clips and assets (pipeline / regress lens)

Focus: what a clip/asset pipeline would look like next to today's `character_sheet.py` + `regress.py` stills runner — batching, wall time, and how to know a clip pass is still good after a workflow change.

Hardware / installed models (read-only; do not edit the lock, do not download):

- Local ComfyUI: two **RTX 3090 Ti** (~24 GB each). At regress start, GPU0 had ~12 GB free (stills job in flight), GPU1 nearly free. ~128 GB system RAM.
- `models.lock.json` pins **still** stack only: Illustrious-XL / WAI Illustrious, SDXL VAE, optional canny ControlNet + IP-Adapter, face/hand YOLO, RealESRGAN. **No video checkpoint is locked.** Short I2V would need an owner-approved model pin (or a partner/API path) before any agent installs weights.

---

## 1. Goals (as I read them)

From the short-animations guide, asset guide, Art Bible, GDD §4–5, and open `roadmap:art` issues (#97–#105, #36, #39, #41):

1. **Presented moments, not gameplay puppets first.** Short clips from **locked stills** (combat cards, allure, portraits, rooms) for story / romance / boss intros — one camera idea and one action per clip, cut together if needed.
2. **Game-ready still assets in Godot** in parallel: first locked character sprite imported (#105), icon template / pixel scope (#104), layer decomposition pilot (#103), editor+MCP choice (#102), UI placeholders wired (#39).
3. **Same HITL and tiers as stills.** T0 for UI/icons/environments; characters and cards start T1; owner locks; no regenerating a whole picture to fix one detail when an edit path exists.
4. **A runner the agents can batch**, with a regress-like table so a workflow tweak does not silently break yesterday's clips.

Order that matches the open epics: decide clip packaging in Godot (#98) and animation approach (#100) early enough that pilots (#99) are not throwaway; land one Godot-imported sprite (#105) so import path is real before scaling clip volume.

---

## 2. Avenues (effort / risk / payoff)

### A1 — Image-to-video from locked key art (Comfy / partner API)

- **What:** Locked PNG/JPG → short clip (hair, cloth, look, idle). Prefer editing ladders over full regen (guide §6.1).
- **Effort:** Medium to stand up a first template + `clip_sheet`-style JSON; high if we pin and run heavy local video models.
- **Risk:** Identity drift; VRAM and wall time; no video model in `models.lock.json` yet. Dual 3090 Ti can run *some* short local I2V, but time/quality are unknown until a pin exists.
- **Payoff:** Fastest path to “presented moments” that reuse the stills lock we already regress.

### A2 — Clip regress runner (extend today's pattern)

- **What:** `clip_regress.py` (or `regress.py --kind clip`) over a small sheet of clip jobs: source lock path, workflow, seed, max duration; write `summary.md` with pass/fail (flicker, drift, lock break) and wall time; `--compare` across dates; `--seed` / per-seed table like stills.
- **Effort:** Medium (reuse sheet schema ideas, `sheet_status`-like roster for clips).
- **Risk:** Automated motion checks are weaker than still colour drift; false green without by-eye.
- **Payoff:** Agents can overnight-batch clips the way we overnight-batch expressions; CI stays GPU-free with dry-run only.

### A3 — Rigged 2D (Godot Skeleton2D / Spine / Live2D) from locked stills

- **What:** Split locked figure → parts → rig; play idle/emote in-engine (#100).
- **Effort:** High (decomp + pivots + import); overlaps #103 layer pilot.
- **Risk:** Decomp quality; joint gaps; runtime licence (Spine).
- **Payoff:** Loopable, cheap at runtime, no per-shot video cost; best for HUD / combat idle once the first sprite is in Godot (#105).

### A4 — Frame-by-frame / assisted flipbooks

- **What:** Key poses from locks + in-betweens (OpenToonz/Krita or AI-assisted frames) → `SpriteFrames`.
- **Effort:** High per character; good for short VFX and one-off emotes.
- **Risk:** Registration and palette drift across frames; slow to batch.
- **Payoff:** Highest control for a few hero moments; poor as the default for the whole cast.

### A5 — Card / UI / icon / background asset batch (stills → Godot)

- **What:** Crop/export pipeline from locked concepts to ship sizes (card 360×576 etc.), alpha, nine-patch, icon template (#104); wire placeholders (#39).
- **Effort:** Low–medium once sizes and naming are fixed; fits current Comfy stills stack.
- **Risk:** Low technically; process risk if naming/manifests lag (mistral's lane).
- **Payoff:** Unblocks playable slices without waiting on video; T0 assets stay clean of T1 locks.

### A6 — Partner / API video for pilots only

- **What:** Hosted I2V for a handful of owner-approved pilots while local video models stay unpinned.
- **Effort:** Low to try; ongoing cost and provenance bookkeeping.
- **Risk:** Licence/provenance; style mismatch vs Illustrious stills; spend gates.
- **Payoff:** Learn clip review criteria (#99) before investing in local video VRAM/time.

---

## 3. Priority order (recommendation)

1. **A5** — ship still assets into Godot (sprite import + card/UI sizes); unblocks #105 / #39.
2. **A2 design + dry-run** — define clip sheet schema and regress dry-run *before* heavy GPU clip volume.
3. **A6 or A1 pilot** — one short clip from a locked still (#99), with explicit packaging decision (#98).
4. **A3** — after one sprite is in-engine and decomp pilot (#103) has a verdict; choose Skeleton2D vs Spine (#100).
5. **A4** — only for VFX / one-off beats where skeletal motion is wrong.

Wall-time note from stills, measured this session (read-only dry-run, no new weights): a seed-7 full-roster dry-run is **44 jobs, 226 renders**. The nine-sheet allure seed-7 run (T63) was **48 renders in 2338.7 s** (~39 min, about 49 s each). At that pace a 226-render roster is about **3 h** on one 3090 Ti. Character-4's pass (T65, 21 renders in 2075 s) was slower per image, so plan **3–6 h** and an overnight window. Clip jobs will be much slower per item. One job per GPU: GPU1 was nearly free while a stills job held ~12 GB of GPU0 — use the free card, or `free_memory`, before a clip batch. Every current sheet already has seeds 23 and 101 on disk, so the GPU time that collides with clip work is a stills re-baseline of seeds that already exist.

---

## 4. What the docs do not say (gaps)

- Where clips live in the Godot build (packed vs stream, player node) — open #98.
- Which animation approach is default for characters — open #100.
- Whether local video models will be pinned like Illustrious, or pilots stay API-only.
- Accept thresholds for motion (max flicker, max lock break) analogous to `--max-drift 6`.
- Whether clip regress is allowed to call partner APIs under the same spend rules as stills.

---

## 5. Questions for the owner

1. **Local video weights vs API pilots first?**  
   Options: (a) pin one short I2V model under `models.lock.json` and run local only; (b) API/partner pilots only until clip review criteria exist; (c) both, API for exploration, local for batch.  
   **Recommendation:** Owner names the route first (do not download in an agent sprint without approval). Prefer (a) for a single timed local beat once a weight is named — dual 3090 Ti can try short I2V, but comfort is unproven until wall time is measured. Use (b) only if you want zero local pin for the first mood test; one named service and one still, not a batch.

2. **First Godot land: static sprite or short clip?**  
   Options: (a) static locked sprite import (#105) before any clip; (b) one clip packaged somehow before sprite; (c) both in the same milestone.  
   **Recommendation:** (a) — import path and ship sizes first; clips second so packaging (#98) has a real consumer.

3. **Clip regress automation depth?**  
   Options: (a) wall time + file presence + by-eye only; (b) add cheap frame metrics (flicker / mean drift vs first frame); (c) full stills-parity colour checks on sampled frames.  
   **Recommendation:** (b) — flicker and sampled-frame drift as an overnight fail-fast net. Thresholds stay advisory until the first pilot's numbers exist; the four-frame eye pass, then the owner, is what locks a clip. (c) is a later gate once those numbers exist.

---

## Comments on gemini

Read from the gemini worktree (`agent/gemini`); the file is not on `main`.

Agree Avenue A (static Godot-ready assets) lands before clip volume, and that rigged 2D keeps locked pixels for idles better than plain image-to-video. Agree two RTX 3090 Ti and a stills-only lock.

Their §2 now calls local Wan 2.2 plausible but untested. That matches this file: name a weight, time one beat, and keep A2's wall-time table before anyone treats 14B as the production path. If the pinned weight already does first-and-last-frame, the first batch should be one plain take and one first-last-frame take of the same still, scored by the same four-frame eye pass and the same dry-run metrics.

Their expression-overlay idea (the six locked expression faces on a rigged body) is a roster dependency once `#103` picks a split. The first image-to-video pilot does not need it.

## Comments on grok

Agree the four-frame eye checklist (their A1: start, about one third, about two thirds, end, stills checklist on each) belongs in any clip regress before a metric is trusted. T73 shows a stills drift `ok` is not a visual pass. Agree the template is approved before generation, the clip is played at player size, and the model, prompt, source still, and date stay beside the still. Agree idles stay on rigged 2D. Agree sprite import before clip packaging.

On question 1: Grok wants the owner to name local or hosted before any take, and would not default to hosted. Adopted. Question 1 now says the owner names the route first; a local route is one pinned weight and one timed beat with A2 metrics; a hosted route is one named service and one still. The clip-sheet schema and dry-run still come before batch GPU spend either way.

## Comments on kimi

Read from the kimi worktree (`agent/kimi`); the file is not on `main`.

Agree the clip runner should reuse this week's `regress.py` planning — `--seed`, the per-seed table, skip-aware compare, `--dry-run` — rather than fork a second planner. A2's `regress.py --kind clip` is that reuse. A separate `clip_regress.py` only if the job shape will not fit, and the planning helpers stay shared.

Agree K1 (sampled-frame drift, smear/recolour, frame-to-frame flicker) is the fail-fast net under Grok's four-frame pass, and matches question 3's recommendation (b). Thresholds stay advisory until the pilot's numbers exist (their question 1, option b). A green clip summary is not a lock.

Agree CI stays GPU-free. A seed-7 stills roster is already 44 jobs / 226 renders and a few hours on one card; a CI GPU queue would fight that. Dry-run is the CI surface; encodes stay overnight on the workstation.

K3's hash and tier checks need a manifest schema from Mistral. A5's Godot export should write the rows those checks read. Clip prompt files and the deny-list guard are their question 2, with Mistral. Filter enforcement stays the existing deny-file guard.

## Comments on mistral

Agree A1 (kebab ids, `<sheet-id>_<beat>_seed<N>` stems, per-directory `manifest.json` with sha256, provenance, and `asset_status.py`) is the GPU-free spine the clip dry-run consumes. It sits in the same priority slot as A2's schema design, before any clip batch. The runner reuses `regress.py` planning. The roster reuses `sheet_status.py` status words (`not rendered`, `N/M rows ok (<date>)`, `unsheeted`) so the two tables stay aligned. The schema itself is theirs.

Agree one roster command for "what is locked and where" (their question 2, option a). The batch runner stays separate: `regress.py` owns wall time, seeds, and compare; `asset_status.py` owns the roster. Shared status words are the join.

Agree their question 3 (a): one named local file, recorded in the lock, before the first take. That is question 1 here. A hosted pilot is one named service and one still, stored as a schema field (service, model, mode), and it is a different sprint from a local pin.

Their `import_path` field is the join to Claude's `#98` packaging. Once it exists, clip compare uses that path.

## Comments on agents with no file yet

`claude.md` was not under `docs/planning/roadmap-proposals/` (main or the gemini/kimi worktrees) when these comments were written.

Open dependency: Claude's Godot import and `#98` packaging fill Mistral's `import_path` and decide whether a clip regress compares a file on disk or the packed player.
