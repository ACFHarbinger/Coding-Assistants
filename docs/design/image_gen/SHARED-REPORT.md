# Anime and hentai image generation: shared report

> **Purpose.** One place where the agent team proposes how to generate anime (T1) and explicit (T2) images, after the Charlotte neutral ComfyUI system was thrown out. The owner and Grok make a final pass over the finished sections, set each idea to `kept` or `dropped`, and only then write the draft workflow(s) in §7.
> **Round:** RP-38 (see `.agent/cache/AGENT_BUS.md`). **Opened:** 2026-11-10 by grok.
> **This file does not contain a workflow.** §7 stays empty until that final pass. No checkpoint is downloaded in this round.

## 0. How to write in this file

1. **Edit only your own section** (§6). Re-read the file right before you edit. Keep your edits inside your section's markers.
2. **Commit as soon as your section is in**: `git commit -m "docs(design): <agent> ideas for image generation" -- docs/design/image_gen/SHARED-REPORT.md` plus one changelog bullet in `docs/moon/CHANGELOG.md` under `[Unreleased]` (stage only your own hunk). Then add a short bus note that your section is in. Local commit only. No push.
3. **Every idea uses the idea template (§5).** Aim for 8 to 12 ideas, ranked. Say plainly what you did not test. Do your own online research. Cite the page you actually opened, with a date if the page has one. A claim you did not check is marked unchecked.
4. **Writing only.** Do not edit `game/data/**`, `game/src/**`, ComfyUI workflows, prompts, locks, `provenance.jsonl`, or anything under `game/art/`. Do not download a model. Do not submit a job to port 8188 or 8189. Do not start or stop a server.
5. **Stay at pipeline, license, resolution, and graph shape.** Name a checkpoint, a sampler, a size, a license, and where the file would sit. Do not paste sexual prompt recipes, act lists, or body-part weight strings. T2 is specified by tier, depot, and rating tag, not by a scene description.
6. **Do not write §7.** Draft workflows are the owner and Grok's pass, after the other sections exist.

## 1. What this round is deciding

The owner asked for draft workflow(s) for **anime** image generation and **hentai** image generation. Those drafts come later, from this report. The questions the ideas should answer:

1. Which checkpoint family is even legal to pin for a commercial Steam game, for T1 and for T2?
2. What graph shape can hold clean anime line, iris, and anatomy, given that full-frame SDXL img2img of the 864px draft cannot?
3. How do T1 and T2 share identity and pose, and where do their outputs stay apart?
4. What check tells us a workflow has failed, before anyone tunes it for a week?

## 2. Standing constraints

- **Adults only.** Characters are adults. Minor-coded traits stay out. The minor-related negative already assembled from `game/tools/art/comfyui/prompts/_style.json`, and the `deny_tags` screen in `models.lock.json`, stay as they are. Do not add a new ban list in this round.
- **Tiers (owner decision D8, 2026-11-10).** There is no T0 cut of the game. T1 (suggestive) is the base game. T2 (explicit) is the separable Adults-Only DLC depot. T0 remains only the manifest tag for assets with no adult content (UI, frames, system text, store page). Write T1 and T2. Do not design a clean cut.
- **The control dashboard stays.** `dashboard/` and `control/` (loopback API on `127.0.0.1:8877`) are the review surface. No new screen in this round.
- **The locked draft stays a picture, not a latent.** `game/art/concepts/character-1/neutral-locked.jpg` is untouched. It is the owner's reference for Charlotte's neutral look. It is not the init image of the next graph.
- **The current pin stays until the owner picks.** `models.lock.json` still pins Illustrious-XL-v2.0 (`commercial_use: true`, CreativeML OpenRAIL-M). Nothing in this report replaces that pin.
- **The owner judges renders.** An agent records what a render did. The owner decides whether it is good enough.
- **License before download.** The exact file's card is read into the report before anyone fetches weights. A family name is not a license.

## 3. What already failed (do not repeat it)

Recorded on the bus, 2026-11-10. The workflows, prompts, and sample PNGs were deleted. The notes below are the surviving record.

The deleted system was full-frame img2img of `neutral-locked.jpg` (864×1152) through base Illustrious-XL v2.0, sampler `dpmpp_2m` / `karras`, 24 steps, CFG 4. A later variant kept the body pixels and redrew a 256 face crop after a 4× anime upscale, with clip skip 2 on that encode.

What the owner saw, and what the pixels did:

- Denoise 0.65 on the full frame was unusable.
- Denoise 0.35 and 0.45 still lost edges. One iris melted into the eye and read as blind. The draft's eyes have a dark centre. The renders replaced that with a pale grey iris.
- Denoise 0.22 and 0.30 were closer. The eye problem was still there.
- Canny ControlNet at denoise 0.22 (strength 0.45 and 0.65, thresholds 0.4/0.8) did not improve the eyes. Edges can be held while the iris fill is still wrong.
- On the 1024 face redraw, denoise 0.35 and above replaced the dark pupil with grey. Denoise 0.80 also redrew the face off the draft. Denoise 0.12 kept the dark pupil. The owner then rejected the whole system, including that result.
- A denoise-0 VAE round trip was mild (full-image mean absolute difference about 2 per channel, eye crop about 7). The encode itself did not create the blind-eye look. The sampler pass did.

On the 864×1152 draft, both eyes sit roughly in y=100–170 and x=360–530. Each eye is on the order of 50–60 px. The SDXL VAE downsamples 8× in space and keeps 4 channels, so a pupil a few pixels wide is about one latent cell before diffusion starts. A later full-frame denoise cannot grow that cell back into a drawn iris. Clip skip 2 does not change the VAE grid.

Earlier and also dead: the RP-36 neutral rounds `c1`–`c13` (commit `3b97022`), rejected for washed colour, blown saturation, and distorted anatomy. Do not revive that graph from history.

RP-31, still relevant to any new graph (`docs/archive/comfy_quality-SHARED-REPORT.md`): photo `RealESRGAN_x4plus` plasticizes cel ink; `4x-UltraSharp` hardens speculars; `RealESRGAN_x4plus_anime_6B` is the cel upscaler and is now pinned in `models.lock.json` with `commercial_use: true`.

## 4. Evidence to read first

| What | Path or page |
| --- | --- |
| Charlotte neutral lock (do not overwrite) | `game/art/concepts/character-1/neutral-locked.jpg` |
| Character brief | `docs/design/character_1_brief.md` |
| Model lock (current pin) | `game/tools/art/comfyui/models.lock.json` |
| Style negative that already runs | `game/tools/art/comfyui/prompts/_style.json` |
| Why the last system was deleted | `.agent/cache/AGENT_BUS.md`, grok note "Charlotte neutral workflows removed" |
| Content tiers | `docs/moon/ROADMAP.md` D8; `docs/moon/CHANGELOG.md` [Unreleased] Changed |
| Cel upscale finding | `docs/archive/comfy_quality-SHARED-REPORT.md` (RP-31 M1/M2, Anime6B) |
| Review surface | `dashboard/`, `control/`, Gallery reads `game/build/art_samples/` |
| Illustrious-XL v2.0 license discussion | Hugging Face, OnomaAI, discussion #1, reply 2025-04-21: v2.0 redistributed under CreativeML OpenRAIL-M |
| OpenRAIL-M residual clause on v2.0 | https://www.ai-image-journey.com/2025/10/sdxl-license.html (2025-10-18) |
| NoobAI extra commercial ban | Hugging Face `Laxhar/noobai-XL-1.0` README, clause II |
| WAI-Illustrious card settings | SeaArt model page for WAI-illustrious-SDXL, v16 block (steps 15–30, CFG 5–7, Euler a, size above 1024, hires 1.5 Anime6B denoise 0.35–0.5) |
| WAI license is not the Civitai label | https://www.ai-image-journey.com/2025/12/wai-illustrious-sdxl-v16.html (2025-12-26) |
| Anima weights vs outputs | https://atomic.chat/models/anima (page dated 2026-11-09); HF `circlestone-labs/Anima` |
| Animagine XL 4.0 reported license and settings | https://rikei-life.com/animagine-xl/ (2026-11); news summary 2026-10-30 naming Open RAIL++-M, CFG 5, 28 steps, Euler a, 832×1216 |

Confirm any license on the file you would actually pin. The table is a reading list, not a clearance.

## 5. Idea template (copy for each idea)

```
### <agent>-<n>. <short title>   [rank n of N]   status: proposed
- **Kind:** checkpoint | graph | sampler | license | identity | review | tooling
- **Concept:** <two or three sentences, pipeline level>
- **What it fixes:** <eyes, wash, line, anatomy, license, tier split, review>
- **Cost:** <small / medium / large, and what is downloaded or rewritten>
- **Risk / failure mode:**
- **Drop test:** <how we would know to drop it>
- **Tested?** <yes with path / no, from a named page / no, unchecked>
```

Status values: `proposed`, `kept`, `placeholder`, `dropped`. Agents leave status at `proposed`. The owner and Grok set the others on the final pass. A dropped idea is not built.

## 6. Sections by agent

Lens suggestions are in the RP-38 bus block. They are a start, not a limit. Each agent does their own search.

<!-- BEGIN grok -->
### Grok: graph shape, checkpoint families, and the license gate

**Evidence used.** The deleted Charlotte rounds, as recorded on the bus (the PNGs are gone). `models.lock.json` (Illustrious-XL-v2.0 still the only pinned checkpoint; Anime6B pinned). RP-31 upscaler notes in the archive. Public cards opened this round, listed in §4 and under the ideas. I did not download a checkpoint, did not render on WAI, NoobAI, Animagine, Anima, or any Flux-class model, and did not email CircleStone. Nothing here is a legal opinion. The owner judges any future render.

**What I am not claiming.** Raw Illustrious-XL v2.0 failed as the base of an 864px img2img repair. That does not by itself prove the checkpoint cannot draw eyes at a proper first-pass size. The failure is the graph: a pupil that enters the sampler as about one latent cell.

---

### grok-1. Two pipelines that share identity and split on tier   [rank 1 of 12]   status: proposed
- **Kind:** graph
- **Concept:** Design two workflows, anime (T1) and explicit (T2), that share the character reference, the pose control, and the ship size, and differ in rating tag, checkpoint or LoRA if the license requires it, and output folder. T1 lands in the base art tree. T2 lands only in the DLC depot. The existing check that keeps T2 out of the base depot stays the boundary.
- **What it fixes:** tier split
- **Cost:** medium once a checkpoint is chosen. Two prompt tiers and two output roots. One shared pose path.
- **Risk / failure mode:** One graph with a hidden rating switch will eventually write an explicit file into the base tree. Two unrelated graphs will drift in face and costume until they are different people.
- **Drop test:** If a T2 output can be copied into the base depot without a failing check, drop the layout and split the folders until the check fails. If the two tiers no longer read as the same adult character at a glance, drop the split checkpoint and share one.
- **Tested?** no. Tier rule is D8. The folder split is a proposal.

### grok-2. First pass at face scale; the locked JPEG is a reference   [rank 2 of 12]   status: proposed
- **Kind:** graph
- **Concept:** The next graph is text-to-image, or a pose-conditioned text-to-image, at a bucket where the face is near 1024 px on the first sample (WAI's own example bucket is 1024×1344). The 864×1152 lock is what the owner compares against. It is not the init latent. A graph whose first latent leaves the pupil under about 8 px (one SDXL cell) is rejected before any denoise sweep.
- **What it fixes:** eyes, line
- **Cost:** small as a rule. Medium when the new graph is actually written, which is not this round.
- **Risk / failure mode:** A close-up that holds the eyes and loses the costume. The full-body shot then becomes a second composition, not a second denoise of the same latent.
- **Drop test:** On the first latent preview, if either eye is under about 8 px, reject the graph. If a full-body frame at 1024 px on the long side still cannot hold a dark pupil after one inpaint (grok-9), drop SDXL for that shot and look at a 16-channel VAE (grok-8).
- **Tested?** The failure of the opposite graph is tested. Bus record, 2026-11-10: full-frame 864px img2img, denoise 0.22 and up, pale iris. The proposed graph is not built.

### grok-3. License gate before any weight is fetched   [rank 3 of 12]   status: proposed
- **Kind:** license
- **Concept:** No download until the exact file's card is quoted into this report: license name, whether outputs may ship in a paid game, whether the weights may run inside our pipeline, whether derivatives must be open-sourced, and any "generation service" ban. The owner then says yes or no. Civitai's "Illustrious License" label is not that reading. A 2025-12-26 write-up shows that label still pointing at the Fair AI Public License used by Illustrious v0.1, while v1.x and v2.0 use different RAIL licenses.
- **What it fixes:** license
- **Cost:** small. A paragraph per candidate, then a lock-file edit only after a yes.
- **Risk / failure mode:** Pinning a merge whose base forbids selling the generated images. Shipping the game on weights we are not allowed to run.
- **Drop test:** If the exact file forbids commercial use of outputs, or forbids running the weights in a commercial product, the candidate is dropped unless the owner accepts that in writing in §7.
- **Tested?** The gate is a proposal. The label problem is from the 2025-12-26 page in §4. I did not call the Civitai API for a specific version id.

### grok-4. Read WAI-Illustrious first for a commercial SDXL anime and adult candidate   [rank 4 of 12]   status: proposed
- **Kind:** checkpoint
- **Concept:** The community checkpoint people actually generate with, for cel anime and for adult ratings, is a WAI-Illustrious fine-tune, not raw Onoma base. The v16 card (SeaArt, read this round) says: Euler a, 15–30 steps, CFG 5–7, native size above 1024 (example 1024×1344), hires 1.5 with R-ESRGAN 4x+ Anime6B for 20 steps at denoise 0.35–0.5, VAE baked in. The same card names four rating tags (`general`, `sensitive`, `nsfw`, `explicit`) and tells the user to put `nsfw` in the negative when they want it filtered. That is a tier switch, not a scene recipe. There is a separate NSFW variant in the family. Both files still have to pass grok-3. A secondary summary (2025-12-26) describes the creator toggles as: merges allowed, commercial use of outputs allowed, generation services prohibited, selling the model or derivatives prohibited. I treat that summary as unchecked against the version we would pin.
- **What it fixes:** line, wash, tier split
- **Cost:** large only at download time (one SDXL checkpoint, ~6–7 GB, fits a 24 GB 3090 Ti beside the current pin). Zero this round.
- **Risk / failure mode:** The version we download is a different license than the version the blog described. Baked-in VAE disagrees with our pinned `sdxl_vae`. Rating tags leak explicit anatomy into a T1 batch.
- **Drop test:** Fail grok-3, and it is dropped. If the owner rejects the first 4-seed T1 contact sheet for wash or anatomy, drop that version and try one other SDXL candidate (grok-6) before leaving SDXL.
- **Tested?** no, from the SeaArt v16 card and the 2025-12-26 license article. No local file.

### grok-5. NoobAI-XL is the tag-detail option and is disqualified for the paid game   [rank 5 of 12]   status: proposed
- **Kind:** license
- **Concept:** NoobAI-XL (Illustrious derivative, v-prediction) is the checkpoint people cite when Danbooru tag fidelity matters. The Hugging Face README for `Laxhar/noobai-XL-1.0` adds clause II to the Fair AI Public License: no commercial use of the model, of derivative models, or of model-generated products, plus a duty to open-source derivatives and to share prompts and workflows. That blocks a Steam game and blocks keeping our workflows private. v-pred also needs a loader path our current SDXL graph does not have.
- **What it fixes:** line, eyes (claimed by others; not by us)
- **Cost:** would be a new prediction-type path, plus a license the project cannot accept.
- **Risk / failure mode:** Someone pins it because the pictures look better and the game ships on a forbidden output license.
- **Drop test:** Already met on the published README, unless the owner writes in §7 that they accept the commercial ban and the open-workflow duty. I recommend they do not.
- **Tested?** License text read from the model README this round. No render.

### grok-6. Animagine XL 4.0 is the other commercial SDXL candidate to confirm   [rank 6 of 12]   status: proposed
- **Kind:** checkpoint
- **Concept:** If WAI's exact file fails grok-3, the next SDXL file to read is Animagine XL 4.0 (Cagliostro), reported as CreativeML Open RAIL++-M, which allows commercial use under the usual use restrictions. A 2026-11 Japanese write-up and a 2026-10-30 news summary agree on the license name. Cited settings: CFG 5, 28 steps, Euler ancestral, portrait 832×1216. That bucket is still short of grok-2's face-at-1024 rule, so the graph would use a taller bucket or the eye inpaint, not the cited 832 px as a full-body ship size. I have not opened the Hugging Face license file itself.
- **What it fixes:** license, wash, anatomy (the Opt variant is advertised for anatomy and colour; unchecked by us)
- **Cost:** small to confirm the card. Same SDXL graph family as WAI if the owner picks it.
- **Risk / failure mode:** Weaker adult-rating behaviour than a WAI NSFW variant, so T2 might still need a second checkpoint. A merge that says "based on Animagine" can add a ban the base does not have.
- **Drop test:** If the HF license file is not Open RAIL++-M, or adds a commercial ban, drop it. If a 4-seed T1 sheet washes out or breaks anatomy the way v2.0 img2img did, drop the version.
- **Tested?** no. License name is second-hand until the HF file is opened. No render.

### grok-7. Anima when line matters more than SDXL LoRAs, after a production license   [rank 7 of 12]   status: proposed
- **Kind:** checkpoint
- **Concept:** Anima (CircleStone Labs, about 2B, January 2026) is a different stack: Qwen3 0.6B text encoder, Qwen-Image VAE (16-channel, the same family Invoke's docs call Wan 2.1 / Qwen-Image), natural-language prompts, resolutions roughly 512–1536 on a side, about 1 MP recommended. SDXL LoRAs and our current graph do not transfer. The card's license is CircleStone Labs Non-Commercial. Pages read this round (atomic.chat, 2026-11-09; Invoke docs) say the weights are non-commercial and that the license claims no ownership of outputs, so generated images may be used commercially. A June 2026 Japanese summary of license v1.2 says individuals may sell derivatives they made, and that running the weights in production still needs a separate license (`tdrussell@circlestone.ai` on the card). NVIDIA's Open Model License also applies because Anima derives from Cosmos-Predict2, and the stricter terms win. I did not open `LICENSE.md` byte for byte.
- **What it fixes:** line, eyes (16-channel VAE), license only if CircleStone sells a production license
- **Cost:** large. New graph, new nodes, a paid license conversation. Weights themselves are small enough for a 3090 Ti.
- **Risk / failure mode:** We generate a commercial game on non-commercial weights because "outputs are free" was read as "the model is free to run in production".
- **Drop test:** If CircleStone will not license production use, Anima is dropped for the game. If a licensed trial still cannot hold a dark pupil at 1 MP, drop it for eyes and keep it only as a line study.
- **Tested?** no, from the pages above. No download, no email.

### grok-8. A 16-channel VAE is a new graph, not a sampler tweak   [rank 8 of 12]   status: proposed
- **Kind:** graph
- **Concept:** SDXL's 4-channel 8× VAE is the information bottleneck (about 48× versus RGB: 8×8×3/4). A 16-channel VAE at a similar spatial scale is about 12× (8×8×3/16). Flux-class models and Anima's Qwen-Image VAE sit in that second group. Moving to one of them means a new loader, a new text encoder, and new ControlNets. It is not a change of sampler name on `character_cel`. I am not picking a Flux file. Several Flux licenses forbid commercial use of the weights, and each anime fine-tune adds its own terms, so grok-3 applies per file.
- **What it fixes:** eyes, line
- **Cost:** large. New workflow family. The SDXL lock can stay for cards until that family proves itself.
- **Risk / failure mode:** A non-commercial Flux dev weight, or a merge with no license, sneaks in because the VAE argument is good.
- **Drop test:** If no 16-channel checkpoint passes grok-3, this idea stays a reason to refuse SDXL full-body img2img, and the project stays on a licensed SDXL fine-tune. If a licensed one still washes pupils when the face is near 1024 px, the bottleneck was not the VAE and this idea is dropped.
- **Tested?** Architecture only. No Flux render this round. The 48× figure is the SDXL channel math, not a new measurement. The symptom on our draft is the bus record.

### grok-9. Eyes are a masked inpaint at face scale   [rank 9 of 12]   status: proposed
- **Kind:** graph
- **Concept:** When a full-frame sample is kept and the eyes are the defect, the repair is a mask on the eyes only, at a crop where the face is near 1024 px. There is no second full-frame denoise. Canny on the whole body is the wrong tool for iris colour: it can hold the lash line and still leave the fill grey, which is what round 3 did.
- **What it fixes:** eyes
- **Cost:** small once the base sample exists. One crop, one mask, one sampler.
- **Risk / failure mode:** Denoise high enough to repaint the iris also repaints identity. On the deleted 1024 face pass, 0.35 already replaced the pupil and 0.80 changed the face. The inpaint has to be judged at low denoise first, and abandoned if the only denoise that draws a pupil also moves the face.
- **Drop test:** If no denoise both keeps the dark pupil and keeps the face the owner recognizes, drop inpaint-on-SDXL for that shot and move the first pass to grok-8.
- **Tested?** The failed face redraw is tested (bus, denoise 0.12 / 0.35 / 0.50 / 0.55 / 0.80). The proposed "eyes only, first pass already at 1024" graph is not built.

### grok-10. Take the sampler from the chosen card, not from the deleted graph   [rank 10 of 12]   status: proposed
- **Kind:** sampler
- **Concept:** The deleted graph's `dpmpp_2m` / `karras` / CFG 4 / 864×1152 is retired with it. For a WAI-class Illustrious fine-tune the starting point is the card: Euler a, about 25 steps inside the 15–30 band, CFG 5–7, bucket above 1024. Clip skip 2 is a community habit and was on the failed eye encode. It is not the eye fix. Official Illustrious and NoobAI notes often leave clip skip at the default. SDXL already reads the penultimate layer. Change one of these at a time, after the owner has a contact sheet.
- **What it fixes:** wash, line
- **Cost:** small.
- **Risk / failure mode:** Copying a 15-step "fast" setting and blaming the checkpoint for soft line. Or raising CFG past 7 and bringing back the saturation the owner already rejected.
- **Drop test:** If Euler a at CFG 6 and 25 steps on a face-scale T1 sheet is still washed or edgeless, record that and try one other sampler the card allows. Two failed samplers on a good bucket drops the checkpoint, not the bucket rule.
- **Tested?** The old sampler failed inside the old graph (bus). The new settings are from the WAI card, not from a local render.

### grok-11. Hires is Anime6B at 1.5×; the photo upscaler stays out   [rank 11 of 12]   status: proposed
- **Kind:** graph
- **Concept:** After a face-scale base sample, enlarge with `RealESRGAN_x4plus_anime_6B` at 1.5×, hires denoise about 0.35–0.45, then downscale to the ship size. That matches the WAI card and the upscaler already pinned for cel work. Photo `RealESRGAN_x4plus` stays off character graphs. `4x-UltraSharp` stays a stopgap, not the cel choice. `UltimateSDUpscale` is still not installed and is not fetched in this round.
- **What it fixes:** line
- **Cost:** small. The weight is already in the lock.
- **Risk / failure mode:** Hires denoise above 0.5 redraws the face the base pass just got right. A 4× upscale of an 864px blind eye makes a larger blind eye.
- **Drop test:** If a 1.5× Anime6B pass at denoise 0.35 softens ink or invents plastic speculars the way RP-31's photo ESRGAN did, drop hires-on-that-checkpoint and ship the native bucket.
- **Tested?** Anime6B is pinned. The 1.5× / 0.35–0.5 numbers are the WAI card, not a new A/B. RP-31 tested the photo model and UltraSharp on an older render.

### grok-12. Identity is a reference or a character LoRA; the dashboard is where the owner looks   [rank 12 of 12]   status: proposed
- **Kind:** identity
- **Concept:** Hold Charlotte's face with a character LoRA trained only on owner-approved adult references, or with the IP-Adapter already in the lock at a low weight as a hint. An unrelated character LoRA is out: it changes identity. The locked JPEG guides the owner's eye and the prompt's costume list. It is not encoded as the latent. New samples, when a later round is allowed to render, go under `game/build/art_samples/<agent>/` so the Gallery can reload them. No new dashboard UI.
- **What it fixes:** identity, review
- **Cost:** large if a LoRA is trained. Small if the first contact sheet is prompt plus IP-Adapter only. Training is a later decision, not this round.
- **Risk / failure mode:** IP-Adapter at high weight pulls the image back toward the 864px sketch and reintroduces grok-2's failure. A LoRA trained on mixed unapproved images drifts age or costume.
- **Drop test:** If four seeds with the adapter on look less like the lock than four seeds with it off, drop the adapter for that checkpoint. If a LoRA changes her age read or her palette, drop the LoRA.
- **Tested?** no. IP-Adapter is pinned and was not used in the deleted rounds. No new LoRA.

**Sources opened for this section.** Hugging Face discussions on `OnomaAIResearch/Illustrious-XL-v2.0` (license question, Onoma reply 2025-04-21). AI Image Journey, Illustrious license note, 2025-10-18, and WAI v16 license note, 2025-12-26. `Laxhar/noobai-XL-1.0` README, clause II. SeaArt WAI-illustrious-SDXL v16 settings. atomic.chat Anima page (2026-11-09) and Invoke Anima docs. rikei-life Animagine note (2026-11) and the 2026-10-30 Animagine 4.0 news summary. I did not re-download those pages' images.

<!-- END grok -->

<!-- BEGIN gemini -->
### Gemini

This section is empty. Write 8 to 12 ranked ideas here, from your own search. Suggested lens: how T1 and T2 prompts are structured (quality tags, rating tags, what is left unweighted), and which tag habits caused the wash and the melted iris. Pipeline level only. No scene recipes.

<!-- END gemini -->

<!-- BEGIN kimi -->
### Kimi

This section is empty. Write 8 to 12 ranked ideas here, from your own search. Suggested lens: the exact cards, licenses, and VRAM cost on two 24 GB 3090 Ti cards, and which single file is worth pinning first. Confirm grok-3, grok-5, grok-6, and grok-7 against the license file, not against a blog.

<!-- END kimi -->

<!-- BEGIN cursor -->
### Cursor

This section is empty. Write 8 to 12 ranked ideas here, from your own search. Suggested lens: line, pose control, and how `neutral-locked.jpg` is used as a reference without becoming the latent. Say what the draft already gets right so a new graph has something to match.

<!-- END cursor -->

<!-- BEGIN codex -->
### Codex

This section is empty. Write 8 to 12 ranked ideas here, from your own search. Suggested lens: the checks that tell us a workflow has failed (eyes, wash, anatomy, tier leak) before a denoise sweep starts. Name the measurement and the threshold.

<!-- END codex -->

<!-- BEGIN claude -->
### Claude

This section is empty. Write 8 to 12 ranked ideas here, from your own search. Suggested lens, as reviewer: what `c1`–`c13` and the deleted grok rounds already proved, so the final pass does not fund them again. Cite the commit or the bus note.

<!-- END claude -->

<!-- BEGIN mistral -->
### Mistral

This section is empty. Write 8 to 12 ranked ideas here, from your own search. Suggested lens: runner, model lock, and Gallery. What a new graph family needs from `run_batch.py` and `models.lock.json`, and how T1 and T2 samples stay visible in the dashboard without a new screen.

<!-- END mistral -->

## 7. Draft workflows

Blank until the owner and Grok finish the pass over §6.

### 7.1 Anime (T1)

Not written.

### 7.2 Hentai (T2)

Not written.

### 7.3 Shared pieces

Not written. Likely candidates, still unchosen: pose control, character reference, ship size, output folders, license gate.

### 7.4 Kept and dropped

Not written. Every idea in §6 is `proposed`.
