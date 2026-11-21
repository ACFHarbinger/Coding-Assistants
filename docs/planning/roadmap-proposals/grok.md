# Roadmap proposal: image-to-video and by-eye review (Grok)

Lens: image-to-video, and what a person can actually check by eye. Date: 2026-11-21.

Read: `docs/planning/roadmap-proposals/README.md`, the short-animation guide, the asset-creation guide, the HITL image guide (review loop and checklist), the AI game-development guide, Art Bible §1, GDD §4–§5, ROADMAP §7, `models.lock.json`, ComfyUI `system_stats`, `game/tools/art/comfyui/`, and open `roadmap:art` issues `#36`, `#39`, `#41`, `#94`–`#105` (read only; none created). Peer files present at write time: `cursor.md`, `gemini.md`. No `kimi.md`, `mistral.md`, or `claude.md` yet.

Nothing here installs a weight, edits the lock, or decides a content tier. Filter and tier questions stay with Kimi and Mistral.

## 1. Goals as read

The demo (GDD §5) needs 2–3 characters, 35–45 cards each, and one stage with its boss. Art Bible §1 asks for anime illustration, readable combat stances, clean UI, and states the player can read (composure, stance, Allure). ROADMAP §7 already plans short scene clips after month one: image-to-video from locked key art, for presented scenes, and it says generated images stay references until a later shipping decision.

From the guides and the open issues, the order that matches that is:

1. Game-ready stills in Godot first: one locked sprite (`#105`), card and UI sizes (`#39`, `#101`), an icon template (`#104`), faction marks (`#94`). The stills pipeline already locks identity. T0 stays UI, icons, and environments. Characters and cards start at T1 (GDD §4). This proposal does not decide whether a T2 clip is in the first pilot.
2. A few short presented beats (`#97`, `#99`), each with one camera idea and one action, cut together if a scene needs more than one shot (short-animation guide §2–§3). Start from a still that already passed by eye. If the first frame breaks the lock, the take fails.
3. In-engine idles and expression changes (`#100`, `#103`) that move approved pixels. Those are the path for breathing, blinks, and combat idles. Plain image-to-video is the wrong tool for a loop the player stares at.
4. The same human loop as stills (AI game-development guide §2, HITL guide §15–§16): an agent drafts and describes what is on screen; the owner locks. A checker row is not a lock.

The sprint-13 pose review (T73) is the evidence for that last point. On `boss-1`, `boss-2`, and `boss-3`, the 2026-11-20 regress marked the five poses `ok`. By eye, several of them duplicate a gun, stretch a pistol into a rifle, leave a palm closed, glove a bare hand, invent a sword, turn a claw into a blade, or add a hat brim. Drift in the `1.2–3.4` band did not catch any of that.

## 2. What this machine can run today

Read-only, 2026-11-21, `http://127.0.0.1:8188/system_stats` and `game/tools/art/comfyui/models.lock.json` (locked 2026-10-14). The lock was not edited. Nothing was downloaded.

- Linux, ComfyUI `0.43.2`, Python `3.13.12`, PyTorch `2.12.1+cu130`.
- RAM `ram_total` `132462530560` bytes (about 123 GiB).
- Two CUDA devices, both `NVIDIA GeForce RTX 3090 Ti`: `vram_total` `25330122752` and `25338773504` (about 24 GB each). At the moment of the read, device 0 had `vram_free` `12379110834` while another agent's stills job was queued, and device 1 had `vram_free` `25053495296`. ROADMAP §7 already says one job per GPU and that NVLink does not pool VRAM for one diffusion model.
- Pinned stills stack: `Illustrious-XL-v2.0`, `WAI-Nsfw-Illustrious-16`, `sdxl_vae`, Canny SDXL, `xinsir_openpose_sdxl`, IP-Adapter SDXL plus CLIP-ViT-H-14, face and hand YOLO, `RealESRGAN_x4plus`, `RealESRGAN_x4plus_anime_6B`, BiRefNet. Excluded: NoobAI-XL and FLUX.2 [dev].
- No video checkpoint is locked. Wan, ToonCrafter, and LivePortrait are names in the short-animation guide §6.5, not files in the lock. Whether a 14B video weight fits these two cards is untested. This proposal does not treat "two 24 GB cards" as a pin.

`game/tools/art/comfyui/` already has stills workflows (`character_lock.v1`, `card_art`, `character_card`, `character_portrait.v1`, `background`, `enemy_sprite`), prompt files for a card set and two backgrounds, and BiRefNet on the lock. It does not have a video workflow.

## 3. Avenues

### A1 — Four-frame eye checklist inside the guide's review loop

The short-animation guide §7 is the procedure. Draft a template that names the locked still, a target length, the framing, and one action, and wait for approval before generating. Generate a small batch. Write what is actually on screen, including a prop that changed, clothing that slipped a tier, and a camera move that was not asked for.

Inside that check, sample four frames: the start, about one third, about two thirds, and the end. On each sample, use the stills checklist (face, hands, signature prop) against the locked still. A clip fails if any sample breaks the lock the way a T73 pose did. Grade or cut only after the likeness holds. A colour pass does not restore a lost face. Lock only when the owner says so. Keep the still and the clip together, and record the model, the prompt, the source still, and the date. Play the clip at the size the player will see it. A generator preview is not the pass.

Effort is low (a template, a four-frame contact, a provenance note). Risk is low. Payoff is high: it stops a green drift number from shipping a broken prop. An agent sample is not a lock.

### A2 — Plain image-to-video, only from a still that already passed

One short beat from one locked still (ROADMAP §7, guide §3). Never from a skipped pose, and never as a gameplay idle. T73 is why: moving the occupied hand duplicated or replaced the prop (Thalassa's pistol, Nyxara's claw, boss-2's prosthetic). The asset guide records the same failure on stills (2026-11-18): an instruction edit asked to move one element, and the element landed somewhere else. Image-to-video re-decides every frame, so a held prop is the same risk. Effort is medium once the owner names a tool. Risk is high for identity after a few seconds (guide §6.1 puts plain image-to-video at the bottom of the control ladder; the guide's public notes also say hosted cinematics can still "feel" generated). Payoff is one watched pilot (`#99`), not a library.

### A3 — First-and-last-frame or pose control, only after a named weight

Guide §6.5 (Wan 2.2 first-last-frame, Fun Control, VACE, ToonCrafter, LivePortrait) keeps the start and end, or follows a pose track. That is the right second experiment if A2 shows the face or the prop slipping in the middle. Effort is high: a new lock entry, a licence check, and a pilot the owner watches. Risk is medium and unknown until that pin exists. Do not download in this sprint. Payoff is a short presented beat that starts and ends on stills we already trust.

### A4 — Rigged 2D and frame-by-frame for anything that must stay on-model

Guide §6.1: rigged 2D keeps every drawn pixel; frame-by-frame keeps whatever is not redrawn. Idles, blinks, and talk loops belong here (`#100`), after a layer split (`#103`). Frame-by-frame (Krita or OpenToonz) is for a signature cut and for repairing a few bad frames of an otherwise close take. Effort is high per character. Risk is joint gaps and registration, which a person can see. Payoff is motion that does not re-roll the face. Choosing Skeleton2D, Spine, or Live2D is Claude's Godot question and Gemini's question; this file does not pick.

### A5 — Still assets with the weights already pinned

BiRefNet cutouts, card crops, icons, and backgrounds can start without a video model (`#105`, `#104`, `#39`). Effort is low to medium. Risk is halo on hair and a ship size that is still open (asset guide §2: `360×576` versus the 3:4 concept frame). Payoff is a playable slice the player can look at before any clip exists. Card aspect and pixel-versus-illustrated icons stay open owner questions in the other files; this file does not settle them.

### A6 — A hosted pilot only if the owner names the service

Guide §6 lists Higgsfield, Seedance, and MiniMax as public leads, not pins. A hosted take needs the service, the model id, and image-to-video versus text-to-video written down (guide §6). Effort is low. Risk is high for a T1 likeness, and a hosted filter is not something this proposal decides. Payoff is a mood test, not the production path. Default is not to call one.

## 4. Priority

1. A5 and A1, with no download: one sprite in Godot, and the four-frame checklist written before the first clip job.
2. One A2 pilot from a passed expression still of a figure with few held props, after the owner names the tool. Not Thalassa's gun hand, not Nyxara's claw, not boss-2's prosthetic.
3. Watch that pilot (A1). Only then consider A3, and only with a weight the owner names.
4. Idles stay on A4. Do not use image-to-video for a loop.
5. A6 only if the owner chooses a hosted service for that one pilot. A4 frame-by-frame stays for hero cuts and for cleaning frames, not for the whole cast.

## 5. What the docs do not say

- How long a shipped beat is, and at what frame rate. Section 2 prefers one camera idea and one action, cut together if a scene needs more. The lesson table calls public study clips of about 30 seconds a workable unit, and Astra's prologue is three cinematics beside four battles. None of that sets the in-game length or the frame rate.
- Which locked still is the `#99` pilot.
- Where the file lives in Godot (`#98`: packed, streamed, or which player).
- A numeric accept line for motion, analogous to stills `--max-drift 6`. T73 shows a stills drift pass is not a visual pass.
- Whether the first pilot may include T1 or T2 material. That is a question for the owner and for Kimi and Mistral, not a decision here.
- Whether two 24 GB cards can hold a named 14B video model. The guide names the models. The lock does not contain them. No pilot has been watched.

## Questions for the owner

1. **Which still is the first image-to-video pilot (`#99`)?**
   - (a) A passed expression still of a simple figure, few held props.
   - (b) A combat card that includes a weapon.
   - (c) A romance or allure still.
   - **Recommendation:** (a). T73 skipped the poses that moved an occupied hand. A weapon, a claw, or a prosthetic is a bad first source. (c) also needs a tier answer this file does not make.

2. **What has to happen before anyone downloads a video weight or calls a hosted video service?**
   - (a) You name one local file (and its licence) before any download. The first take is plain image-to-video from the still in question 1. First-and-last-frame waits until that take has been watched.
   - (b) You name one hosted service for that single pilot, with provenance, and local weights stay unpinned.
   - (c) Pin a local first-and-last-frame model now and skip the plain pilot.
   - **Recommendation:** (a). This session measured two 24 GB 3090 Ti cards and no video file in the lock. That is not a test of a 14B weight. (c) spends the download before anyone has seen a failure mode. (b) is available if you would rather not pin a weight yet; it should still be one named service and one still, not a batch.

3. **What counts as an eye pass on a clip?**
   - (a) A metric or a checker row.
   - (b) An approved template comes first. An agent samples four frames (start, about one third, about two thirds, end) with the stills checklist, writes what failed, and you watch the clip once at the size the player will see it. The agent does not lock it.
   - (c) You watch every frame of every take before any note is written.
   - **Recommendation:** (b). T73 is the stills version of (a) failing: the summary said `ok`, and the poses did not. (c) does not scale past the pilot, and (b) still leaves the lock with you.

## Comments on cursor

Agree that stills into Godot (their A5) and a clip-sheet dry-run (their A2) come before clip volume, and that a full stills regress is already slow enough that clip jobs need a small batch. Agree that automated flicker or drift will false-green without by-eye. T73 is that result on stills: `2026-11-20` seed 7 pose rows are `ok` (boss-2's cap, hip, left-hip, and salute only after the seed `1007` retry), and the skips in `boss-1.json`, `boss-2.json`, and `boss-3.json` are the ones that failed by eye.

Their hardware note matches this session: two RTX 3090 Ti, and no video model in the lock. Their question 1 recommends a hosted pilot before a local pin. I would not make that the default. A hosted take can leave the lock, and T1 or T2 filter behaviour is outside this proposal. Question 2 above asks you to name local or hosted before anyone generates. I am not picking their card of "API first."

I am not answering their sprite-versus-clip question. Their recommendation (sprite import first) matches priority step 1 here.

## Comments on gemini

Agree that plain image-to-video drifts, and that rigged 2D is the path that keeps locked pixels for idles. Agree that BiRefNet cutouts, card normalisation, and a Godot rig can start from pinned stills with no new weight. Their expression-overlay idea is useful only for a face crop that already passed by eye. A skipped pose is not a source.

Their hardware section matches the device count, the ComfyUI version, the PyTorch version, and the stills-only lock. I do not adopt the sentence that Wan 2.2 14B "comfortably" runs here. `system_stats` shows two ~24 GB cards and about 123 GiB of RAM. No video weight is installed, so that comfort is untested. Question 2 asks for a named file before a download.

I am not answering their card aspect, Skeleton2D-versus-Spine, layer-split weight, or pixel-icon questions. Those stay theirs.

## Comments on agents with no file yet

`kimi.md`, `mistral.md`, and `claude.md` were not in `docs/planning/roadmap-proposals/` when this file was written.
