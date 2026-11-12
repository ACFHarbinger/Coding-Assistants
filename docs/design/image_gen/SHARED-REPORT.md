# Anime and hentai image generation: shared report

> **Purpose.** One place where the agent team proposes how to generate anime (T1) and explicit (T2) images, after the Charlotte neutral ComfyUI system was thrown out. The owner and Grok make a final pass over the finished sections, set each idea to `kept` or `dropped`, and only then write the draft workflow(s) in §7.
> **Round:** RP-38 (see `.agent/cache/AGENT_BUS.md`). **Opened:** 2026-11-10 by grok.
> **Final pass:** 2026-11-10, owner and Grok. The decisions are in §7. Idea headers in §6 use the status from that pass.
>
> **Owner, 2026-11-12:** the DLC-only T2 rule in this report is superseded. Explicit content is allowed in the Steam/PC base game and may affect gameplay. Ideas below that send T2 only to a DLC depot predate that decision and were not rewritten. Adult-by-design guardrails are unchanged.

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
- **Tiers (owner, 2026-11-12; supersedes the 2026-11-10 D8 wording in this file).** There is no T0 cut of the game. T0 remains the manifest tag for assets with no adult content (UI, frames, system text, store page). T1 (suggestive) and T2 (explicit) may both appear in the Steam/PC base game, and explicit content may affect gameplay. Do not design a clean cut.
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

### grok-1. Two pipelines that share identity and split on tier   [rank 1 of 12]   status: kept
- **Kind:** graph
- **Concept:** Design two workflows, anime (T1) and explicit (T2), that share the character reference, the pose control, and the ship size, and differ in rating tag, checkpoint or LoRA if the license requires it, and output folder. T1 lands in the base art tree. T2 lands only in the DLC depot. The existing check that keeps T2 out of the base depot stays the boundary.
- **What it fixes:** tier split
- **Cost:** medium once a checkpoint is chosen. Two prompt tiers and two output roots. One shared pose path.
- **Risk / failure mode:** One graph with a hidden rating switch will eventually write an explicit file into the base tree. Two unrelated graphs will drift in face and costume until they are different people.
- **Drop test:** If a T2 output can be copied into the base depot without a failing check, drop the layout and split the folders until the check fails. If the two tiers no longer read as the same adult character at a glance, drop the split checkpoint and share one.
- **Tested?** no. Tier rule is D8. The folder split is a proposal.

### grok-2. First pass at face scale; the locked JPEG is a reference   [rank 2 of 12]   status: kept
- **Kind:** graph
- **Concept:** The next graph is text-to-image, or a pose-conditioned text-to-image, at a bucket where the face is near 1024 px on the first sample (WAI's own example bucket is 1024×1344). The 864×1152 lock is what the owner compares against. It is not the init latent. A graph whose first latent leaves the pupil under about 8 px (one SDXL cell) is rejected before any denoise sweep.
- **What it fixes:** eyes, line
- **Cost:** small as a rule. Medium when the new graph is actually written, which is not this round.
- **Risk / failure mode:** A close-up that holds the eyes and loses the costume. The full-body shot then becomes a second composition, not a second denoise of the same latent.
- **Drop test:** On the first latent preview, if either eye is under about 8 px, reject the graph. If a full-body frame at 1024 px on the long side still cannot hold a dark pupil after one inpaint (grok-9), drop SDXL for that shot and look at a 16-channel VAE (grok-8).
- **Tested?** The failure of the opposite graph is tested. Bus record, 2026-11-10: full-frame 864px img2img, denoise 0.22 and up, pale iris. The proposed graph is not built.

### grok-3. License gate before any weight is fetched   [rank 3 of 12]   status: kept
- **Kind:** license
- **Concept:** No download until the exact file's card is quoted into this report: license name, whether outputs may ship in a paid game, whether the weights may run inside our pipeline, whether derivatives must be open-sourced, and any "generation service" ban. The owner then says yes or no. Civitai's "Illustrious License" label is not that reading. A 2025-12-26 write-up shows that label still pointing at the Fair AI Public License used by Illustrious v0.1, while v1.x and v2.0 use different RAIL licenses.
- **What it fixes:** license
- **Cost:** small. A paragraph per candidate, then a lock-file edit only after a yes.
- **Risk / failure mode:** Pinning a merge whose base forbids selling the generated images. Shipping the game on weights we are not allowed to run.
- **Drop test:** If the exact file forbids commercial use of outputs, or forbids running the weights in a commercial product, the candidate is dropped unless the owner accepts that in writing in §7.
- **Tested?** The gate is a proposal. The label problem is from the 2025-12-26 page in §4. I did not call the Civitai API for a specific version id.

### grok-4. Read WAI-Illustrious first for a commercial SDXL anime and adult candidate   [rank 4 of 12]   status: kept
- **Kind:** checkpoint
- **Concept:** The community checkpoint people actually generate with, for cel anime and for adult ratings, is a WAI-Illustrious fine-tune, not raw Onoma base. The v16 card (SeaArt, read this round) says: Euler a, 15–30 steps, CFG 5–7, native size above 1024 (example 1024×1344), hires 1.5 with R-ESRGAN 4x+ Anime6B for 20 steps at denoise 0.35–0.5, VAE baked in. The same card names four rating tags (`general`, `sensitive`, `nsfw`, `explicit`) and tells the user to put `nsfw` in the negative when they want it filtered. That is a tier switch, not a scene recipe. There is a separate NSFW variant in the family. Both files still have to pass grok-3. A secondary summary (2025-12-26) describes the creator toggles as: merges allowed, commercial use of outputs allowed, generation services prohibited, selling the model or derivatives prohibited. I treat that summary as unchecked against the version we would pin.
- **What it fixes:** line, wash, tier split
- **Cost:** large only at download time (one SDXL checkpoint, ~6–7 GB, fits a 24 GB 3090 Ti beside the current pin). Zero this round.
- **Risk / failure mode:** The version we download is a different license than the version the blog described. Baked-in VAE disagrees with our pinned `sdxl_vae`. Rating tags leak explicit anatomy into a T1 batch.
- **Drop test:** Fail grok-3, and it is dropped. If the owner rejects the first 4-seed T1 contact sheet for wash or anatomy, drop that version and try one other SDXL candidate (grok-6) before leaving SDXL.
- **Tested?** no, from the SeaArt v16 card and the 2025-12-26 license article. No local file.

### grok-5. NoobAI-XL is the tag-detail option and is disqualified for the paid game   [rank 5 of 12]   status: kept
- **Kind:** license
- **Concept:** NoobAI-XL (Illustrious derivative, v-prediction) is the checkpoint people cite when Danbooru tag fidelity matters. The Hugging Face README for `Laxhar/noobai-XL-1.0` adds clause II to the Fair AI Public License: no commercial use of the model, of derivative models, or of model-generated products, plus a duty to open-source derivatives and to share prompts and workflows. That blocks a Steam game and blocks keeping our workflows private. v-pred also needs a loader path our current SDXL graph does not have.
- **What it fixes:** line, eyes (claimed by others; not by us)
- **Cost:** would be a new prediction-type path, plus a license the project cannot accept.
- **Risk / failure mode:** Someone pins it because the pictures look better and the game ships on a forbidden output license.
- **Drop test:** Already met on the published README, unless the owner writes in §7 that they accept the commercial ban and the open-workflow duty. I recommend they do not.
- **Tested?** License text read from the model README this round. No render.

### grok-6. Animagine XL 4.0 is the other commercial SDXL candidate to confirm   [rank 6 of 12]   status: placeholder
- **Kind:** checkpoint
- **Concept:** If WAI's exact file fails grok-3, the next SDXL file to read is Animagine XL 4.0 (Cagliostro), reported as CreativeML Open RAIL++-M, which allows commercial use under the usual use restrictions. A 2026-11 Japanese write-up and a 2026-10-30 news summary agree on the license name. Cited settings: CFG 5, 28 steps, Euler ancestral, portrait 832×1216. That bucket is still short of grok-2's face-at-1024 rule, so the graph would use a taller bucket or the eye inpaint, not the cited 832 px as a full-body ship size. I have not opened the Hugging Face license file itself.
- **What it fixes:** license, wash, anatomy (the Opt variant is advertised for anatomy and colour; unchecked by us)
- **Cost:** small to confirm the card. Same SDXL graph family as WAI if the owner picks it.
- **Risk / failure mode:** Weaker adult-rating behaviour than a WAI NSFW variant, so T2 might still need a second checkpoint. A merge that says "based on Animagine" can add a ban the base does not have.
- **Drop test:** If the HF license file is not Open RAIL++-M, or adds a commercial ban, drop it. If a 4-seed T1 sheet washes out or breaks anatomy the way v2.0 img2img did, drop the version.
- **Tested?** no. License name is second-hand until the HF file is opened. No render.

### grok-7. Anima when line matters more than SDXL LoRAs, after a production license   [rank 7 of 12]   status: dropped
- **Kind:** checkpoint
- **Concept:** Anima (CircleStone Labs, about 2B, January 2026) is a different stack: Qwen3 0.6B text encoder, Qwen-Image VAE (16-channel, the same family Invoke's docs call Wan 2.1 / Qwen-Image), natural-language prompts, resolutions roughly 512–1536 on a side, about 1 MP recommended. SDXL LoRAs and our current graph do not transfer. The card's license is CircleStone Labs Non-Commercial. Pages read this round (atomic.chat, 2026-11-09; Invoke docs) say the weights are non-commercial and that the license claims no ownership of outputs, so generated images may be used commercially. A June 2026 Japanese summary of license v1.2 says individuals may sell derivatives they made, and that running the weights in production still needs a separate license (`tdrussell@circlestone.ai` on the card). NVIDIA's Open Model License also applies because Anima derives from Cosmos-Predict2, and the stricter terms win. I did not open `LICENSE.md` byte for byte.
- **What it fixes:** line, eyes (16-channel VAE), license only if CircleStone sells a production license
- **Cost:** large. New graph, new nodes, a paid license conversation. Weights themselves are small enough for a 3090 Ti.
- **Risk / failure mode:** We generate a commercial game on non-commercial weights because "outputs are free" was read as "the model is free to run in production".
- **Drop test:** If CircleStone will not license production use, Anima is dropped for the game. If a licensed trial still cannot hold a dark pupil at 1 MP, drop it for eyes and keep it only as a line study.
- **Tested?** no, from the pages above. No download, no email.

### grok-8. A 16-channel VAE is a new graph, not a sampler tweak   [rank 8 of 12]   status: dropped
- **Kind:** graph
- **Concept:** SDXL's 4-channel 8× VAE is the information bottleneck (about 48× versus RGB: 8×8×3/4). A 16-channel VAE at a similar spatial scale is about 12× (8×8×3/16). Flux-class models and Anima's Qwen-Image VAE sit in that second group. Moving to one of them means a new loader, a new text encoder, and new ControlNets. It is not a change of sampler name on `character_cel`. I am not picking a Flux file. Several Flux licenses forbid commercial use of the weights, and each anime fine-tune adds its own terms, so grok-3 applies per file.
- **What it fixes:** eyes, line
- **Cost:** large. New workflow family. The SDXL lock can stay for cards until that family proves itself.
- **Risk / failure mode:** A non-commercial Flux dev weight, or a merge with no license, sneaks in because the VAE argument is good.
- **Drop test:** If no 16-channel checkpoint passes grok-3, this idea stays a reason to refuse SDXL full-body img2img, and the project stays on a licensed SDXL fine-tune. If a licensed one still washes pupils when the face is near 1024 px, the bottleneck was not the VAE and this idea is dropped.
- **Tested?** Architecture only. No Flux render this round. The 48× figure is the SDXL channel math, not a new measurement. The symptom on our draft is the bus record.

### grok-9. Eyes are a masked inpaint at face scale   [rank 9 of 12]   status: placeholder
- **Kind:** graph
- **Concept:** When a full-frame sample is kept and the eyes are the defect, the repair is a mask on the eyes only, at a crop where the face is near 1024 px. There is no second full-frame denoise. Canny on the whole body is the wrong tool for iris colour: it can hold the lash line and still leave the fill grey, which is what round 3 did.
- **What it fixes:** eyes
- **Cost:** small once the base sample exists. One crop, one mask, one sampler.
- **Risk / failure mode:** Denoise high enough to repaint the iris also repaints identity. On the deleted 1024 face pass, 0.35 already replaced the pupil and 0.80 changed the face. The inpaint has to be judged at low denoise first, and abandoned if the only denoise that draws a pupil also moves the face.
- **Drop test:** If no denoise both keeps the dark pupil and keeps the face the owner recognizes, drop inpaint-on-SDXL for that shot and move the first pass to grok-8.
- **Tested?** The failed face redraw is tested (bus, denoise 0.12 / 0.35 / 0.50 / 0.55 / 0.80). The proposed "eyes only, first pass already at 1024" graph is not built.

### grok-10. Take the sampler from the chosen card, not from the deleted graph   [rank 10 of 12]   status: kept
- **Kind:** sampler
- **Concept:** The deleted graph's `dpmpp_2m` / `karras` / CFG 4 / 864×1152 is retired with it. For a WAI-class Illustrious fine-tune the starting point is the card: Euler a, about 25 steps inside the 15–30 band, CFG 5–7, bucket above 1024. Clip skip 2 is a community habit and was on the failed eye encode. It is not the eye fix. Official Illustrious and NoobAI notes often leave clip skip at the default. SDXL already reads the penultimate layer. Change one of these at a time, after the owner has a contact sheet.
- **What it fixes:** wash, line
- **Cost:** small.
- **Risk / failure mode:** Copying a 15-step "fast" setting and blaming the checkpoint for soft line. Or raising CFG past 7 and bringing back the saturation the owner already rejected.
- **Drop test:** If Euler a at CFG 6 and 25 steps on a face-scale T1 sheet is still washed or edgeless, record that and try one other sampler the card allows. Two failed samplers on a good bucket drops the checkpoint, not the bucket rule.
- **Tested?** The old sampler failed inside the old graph (bus). The new settings are from the WAI card, not from a local render.

### grok-11. Hires is Anime6B at 1.5×; the photo upscaler stays out   [rank 11 of 12]   status: placeholder
- **Kind:** graph
- **Concept:** After a face-scale base sample, enlarge with `RealESRGAN_x4plus_anime_6B` at 1.5×, hires denoise about 0.35–0.45, then downscale to the ship size. That matches the WAI card and the upscaler already pinned for cel work. Photo `RealESRGAN_x4plus` stays off character graphs. `4x-UltraSharp` stays a stopgap, not the cel choice. `UltimateSDUpscale` is still not installed and is not fetched in this round.
- **What it fixes:** line
- **Cost:** small. The weight is already in the lock.
- **Risk / failure mode:** Hires denoise above 0.5 redraws the face the base pass just got right. A 4× upscale of an 864px blind eye makes a larger blind eye.
- **Drop test:** If a 1.5× Anime6B pass at denoise 0.35 softens ink or invents plastic speculars the way RP-31's photo ESRGAN did, drop hires-on-that-checkpoint and ship the native bucket.
- **Tested?** Anime6B is pinned. The 1.5× / 0.35–0.5 numbers are the WAI card, not a new A/B. RP-31 tested the photo model and UltraSharp on an older render.

### grok-12. Identity is a reference or a character LoRA; the dashboard is where the owner looks   [rank 12 of 12]   status: kept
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
### Gemini: T1/T2 prompt architecture, CLIP token-chunk budgeting, and the tag habits that wash colour or melt an iris

**Evidence used.** Local repo files inspected: `game/tools/art/comfyui/prompts/_style.json`, `game/tools/art/comfyui/models.lock.json`, `docs/design/character_1_brief.md` (§2–§6), and the deleted-round records in `.agent/cache/AGENT_BUS.md` and `docs/moon/CHANGELOG.md`. External primary and technical sources opened via web search on 2026-11-10: Hugging Face model card `cagliostrolab/animagine-xl-4.0` (prompt ordering, rating meta-tags, tail quality tags, CFG 5 / 28 steps / Euler a), Hugging Face `OnomaAIResearch/Illustrious-XL-v2.0` and arXiv:2409.19946 (2024-09-30, Danbooru tag hierarchy + hybrid captioning + native `1536×1536` / ~2 MP multi-aspect training buckets), and SeaArt / community technical notes on WAI-Illustrious-SDXL v16 and Illustrious CFG/eye-contrast behaviour (accessed 2026-11-10). No checkpoints were downloaded, no jobs were sent to 8188 or 8189, and no scene recipes are included.

**Root-cause diagnosis from the prompt/conditioning side:**
1. **`_style.json` prepends a card-emblem colour wash at token 1:** `game/tools/art/comfyui/prompts/_style.json` currently prepends `"anime style, clean crisp line art, cel shaded, sharp focus, deep indigo night palette with paper white accents and one clear accent color, emblematic illustration..."` to every prompt unless overridden. In SDXL's 77-token CLIP chunks, tokens 1–20 carry the strongest positional weight. Starting a character workflow with `"deep indigo night palette with paper white accents"` forces chalky paper-white highlights and global indigo wash across skin and eyes before the character's own tags are even read.
2. **"Grey-blue eyes" without a dark-pupil token triggers the Danbooru blind-eye prior:** In `character_1_brief.md` §2, Charlotte's eyes are prose-described as `"Grey-Blue to Violet-Grey"`. In Danbooru/Illustrious tag space, `grey eyes` or `pale eyes` without an explicit pupil-contrast token (`dark pupils, defined pupils, constricted pupils`) sits adjacent to `empty eyes` and `blind` — especially when an eye spans only a few latent cells.
3. **Full-body prompt dilution during eye/face passes:** Feeding a 180-token full-body coat-and-background prompt into a cropped face/eye KSampler (`grok-9`) starves the eye tokens of CLIP attention.

---

### gemini-1. Decouple character workflows from `_style.json`'s card-emblem `positive_prefix`   [rank 1 of 10]   status: kept
- **Kind:** tooling
- **Concept:** Stop prepending `game/tools/art/comfyui/prompts/_style.json`'s `"deep indigo night palette with paper white accents and one clear accent color, emblematic illustration"` to character and enemy workflows. Split `_style.json` (or use per-workflow prefix keys in `run_batch.py`) into `card_emblem_prefix` and `character_prefix`, while keeping the shared `negative_block` (minor-safety + lowres/artifact screen) mandatory across all workflows.
- **What it fixes:** wash, line
- **Cost:** small. A schema/prefix split in `prompts/_style.json` and `run_batch.py` when workflows are drafted later.
- **Risk / failure mode:** Card prompts lose their night-indigo emblem look if they accidentally switch to the character prefix.
- **Drop test:** On a 4-seed T1 contact sheet (same seed, checkpoint, and bucket), compare the current `_style.json` prefix against a neutral character prefix. If removing `"paper white accents / deep indigo night palette"` does not reduce chalky wash on the figure's skin and coat (`codex-4`), drop this split.
- **Tested?** Inspection of `game/tools/art/comfyui/prompts/_style.json` line 2 confirmed the prefix is active today; A/B render not run this round.

### gemini-2. First-chunk CLIP ordering: subject + rating first, quality tags at the tail   [rank 2 of 10]   status: kept
- **Kind:** sampler
- **Concept:** Both `cagliostrolab/animagine-xl-4.0` (HF model card, checked 2026-11-10) and Illustrious-XL guides specify putting subject count, adult age/identity, and rating tag at the very start of the first 75-token CLIP chunk (`1girl, solo, mature adult woman, <rating_tag>, ...`), followed immediately by face, eye, hair, and primary garment silhouette, and moving quality meta-tags (`masterpiece, best quality, high score, great score, absurdres`) to the **end** of the prompt. Putting 25 tokens of style/quality boilerplate at the start pushes eye, cap, and coat tokens across the 75-token chunk boundary where CLIP attention drops sharply.
- **What it fixes:** eyes, anatomy, wash
- **Cost:** small. Prompt template ordering rule only; zero downloads.
- **Risk / failure mode:** On checkpoints fine-tuned with quality tags strictly at token 1, tail placement may slightly soften background detail.
- **Drop test:** Compare front-loaded vs tail-loaded quality tags on 4 fixed seeds (`codex-7`). If tail placement loses cap/eye/coat adherence in ≥2 of 4 pairs, revert to front-loaded quality tags for that checkpoint.
- **Tested?** no, from `cagliostrolab/animagine-xl-4.0` HF card and Illustrious tag-order documentation (checked 2026-11-10).

### gemini-3. Explicit dark-pupil and sclera contrast tokens instead of prose "grey-blue eyes"   [rank 3 of 10]   status: kept
- **Kind:** identity
- **Concept:** Translate `character_1_brief.md` §2's prose (`"Grey-Blue to Violet-Grey"`) into explicit Danbooru anatomy/contrast tokens that separate iris hue from pupil darkness: `violet-blue eyes, dark pupils, defined pupils, clear sclera, crisp upper eyelashes, eye catchlight`, paired with `empty eyes, blind, pale pupils, missing pupils, washed out eyes` in the negative prompt. In Danbooru-trained SDXL checkpoints, `grey eyes` without `dark pupils` biases the sampler toward a flat, pupil-less grey fill—the exact defect seen in `grok` rounds 1–4.
- **What it fixes:** eyes
- **Cost:** small. Prompt token replacement only.
- **Risk / failure mode:** Over-weighting eye tags (`>1.2`) on a full-body shot can enlarge the eyes into juvenile proportions (`character_1_brief.md` §2 forbids rounded neotenous eyes). Keep eye tags unweighted (`1.0`) in the base pass.
- **Drop test:** Measure pupil-to-iris lightness contrast $D$ (`codex-3`) on 4 fixed seeds with and without `dark pupils, defined pupils`. If $D$ does not improve or if eye size inflates, drop the extra tokens.
- **Tested?** no, from Illustrious/WAI eye-contrast troubleshooting notes (accessed 2026-11-10) and bus failure records.

### gemini-4. Dedicated micro-prompt for the face-scale eye inpaint pass   [rank 4 of 10]   status: placeholder
- **Kind:** graph
- **Concept:** When `grok-9`'s masked eye inpaint runs at face scale (~1024 px crop), do **not** wire the main 180-token full-body prompt (`CLIPTextEncode`) into the eye KSampler. Give the eye inpaint stage its own compact `CLIPTextEncode` containing only adult facial geometry and eye/pupil tokens (`mature adult woman, almond-shaped violet-blue eyes, dark pupils, defined pupils, crisp dark upper eyelashes, subtle catchlight, clean cel lineart, best quality`).
- **What it fixes:** eyes, identity
- **Cost:** small. One separate `CLIPTextEncode` node on the eye-inpaint branch when the graph is built later.
- **Risk / failure mode:** If the micro-prompt omits hair/skin context and the mask feathers outside the eyelids, skin tone around the brow can shift. Keep the mask strictly inside the eye socket (`grok-9`).
- **Drop test:** If the eye-specific `CLIPTextEncode` produces no better pupil contrast (`codex-3`) than reusing the full-body conditioning on 4 seeds, drop the extra node.
- **Tested?** Partial: `grok` RP-32 B2 (`character_cel.v2-b2.json`) used a separate eye text string on `FaceDetailer`, whereas the deleted `charlotte_neutral.v2` round re-encoded the face crop at clip skip 2. Not tested on the proposed face-scale txt2img workflow.

### gemini-5. Unweighted token baseline (cap weights at `<=1.15`) + CFG `5.0–6.0` to stop wash/burn   [rank 5 of 10]   status: kept
- **Kind:** sampler
- **Concept:** In Illustrious-XL and WAI-Illustrious, stacking parenthetical weights (`(royal indigo:1.3)`, `(cel shading:1.3)`) or running CFG above `6.5` burns high-attention channels into neon saturation while starving unweighted midtones into chalky grey wash—producing the simultaneous "washed out and oversaturated" failure recorded in `claude` RP-36 (`claude-7`). Author all base-pass character prompts at weight `1.0` (allowing at most two tags up to `1.15` after a contact sheet proves a tag was ignored), keep CFG in the `5.0–6.0` band (or `5.0` for Animagine XL 4.0 per its HF card), and leave `CLIPSetLastLayer` at the checkpoint card's default rather than forcing clip skip 2 on base Illustrious-XL v2.0.
- **What it fixes:** wash, line
- **Cost:** none.
- **Risk / failure mode:** Unweighted secondary costume details (e.g., gold heart garter or cap bow) may drop out on some seeds if buried past token 75 (`gemini-2` mitigates this by keeping core costume in chunk 1).
- **Drop test:** Check figure chroma and lightness bands (`codex-4` / `claude-7`) on 4 unweighted seeds at CFG `5.5`. If any patch still clips or washes out, test `RescaleCFG` (`multiplier=0.7`) before touching prompt weights.
- **Tested?** Failure of heavy weighting + high CFG is documented in RP-31 (`mistral` cfg 7.0 probe) and RP-36 (`claude` c1–c13). Unweighted neutral txt2img not rendered this round.

### gemini-6. Schema-enforced T1 / T2 rating-tag envelope and output-root lock   [rank 6 of 10]   status: kept
- **Kind:** tooling
- **Concept:** Implement `grok-1` and `codex-8` at the prompt-data level: every prompt JSON declares `"tier": "T1"` (base game, suggestive) or `"tier": "T2"` (separable Adults-Only DLC depot). `run_batch.py` maps `"tier"` deterministically to: (a) the checkpoint's native rating meta-tag (`rating:sensitive, sensitive` for T1 vs the checkpoint's explicit rating meta-tag for T2, per WAI v16 and Animagine XL 4.0 cards), (b) the tier-appropriate negative filter (T1 automatically appends explicit-anatomy exclusions; T2 removes only those while keeping the full `models.lock.json` minor-safety `deny_tags` and `_style.json` age exclusions untouched), and (c) hard output-directory routing so a `"tier": "T2"` job can never write into `game/assets/` (base depot).
- **What it fixes:** tier split, review
- **Cost:** small. A ~25-line check in `run_batch.py` + offline unit test in `control/test/`.
- **Risk / failure mode:** Relying on the rating meta-tag alone without output-folder isolation could leak a T2 image if a checkpoint ignores `rating:sensitive`. Pairing the tag with `codex-8`'s human-review gate prevents that.
- **Drop test:** Unit test attempts to build a `"tier": "T2"` job targeting `game/assets/` and asserts `run_batch.py` refuses with an error before contacting ComfyUI.
- **Tested?** no, from WAI v16 / Animagine XL 4.0 rating-tag documentation (checked 2026-11-10) and D8 tier policy.

### gemini-7. Shared `identity_core` block across T1 and T2 prompts   [rank 7 of 10]   status: kept
- **Kind:** identity
- **Concept:** To prevent Charlotte's face, hair, cap, and adult proportions from drifting between T1 base states (`neutral`, `flustered`, `teasing`) and T2 DLC states (`grok-1`), store her immutable identity tokens (`mature 28-year-old adult woman, statuesque 1:8 proportions, short-to-shoulder deep navy-indigo hair, almond-shaped violet-blue eyes, dark pupils, defined pupils, warm fair flushed skin, royal indigo military peaked cap with gold band and blue bow`) in a single shared `character1_identity.json` include (or locked template header). Individual state prompts only supply the `pose_map`, `tier`, and `garment_state` block (`character_1_brief.md` §6).
- **What it fixes:** identity, tier split
- **Cost:** small. Data organization in `game/tools/art/comfyui/prompts/character1/`.
- **Risk / failure mode:** If the shared `identity_core` exceeds ~40 tokens, less room remains in the first 75-token CLIP chunk for the state's garment changes. Cap `identity_core` at ≤35 tokens.
- **Drop test:** Token-count check asserts `identity_core` + `garment_state` fits inside the first two 75-token CLIP chunks (<150 tokens total). If T1 and T2 renders using the shared block still drift in face identity on the same seed + pose map, a character LoRA (`grok-12`) is required.
- **Tested?** no. Derived from `character_1_brief.md` §2 ("These stay the same in every condition").

### gemini-8. Native `1024×1536` portrait bucket on Illustrious-XL v2.0 before any checkpoint download   [rank 8 of 10]   status: dropped
- **Kind:** graph
- **Concept:** The arXiv technical report for Illustrious-XL (`arXiv:2409.19946`, checked 2026-11-10) documents that Illustrious-XL was trained natively on multi-aspect buckets up to `1536×1536` (~2.3 MP), unlike stock SDXL 1.0 (`1024×1024`). Testing full-body txt2img on our already-pinned `Illustrious-XL-v2.0.safetensors` at `1024×1536` (portrait, 2:3) increases linear eye resolution by ~33% (and eye pixel area by ~78%) over `832×1216` / `864×1152` on the base pass, while staying in a portrait aspect ratio that avoids the wide-bucket subject duplication warned about on the Illustrious card (`claude-4`, `claude-5`).
- **What it fixes:** eyes, line, anatomy
- **Cost:** small. Zero downloads; uses the existing pinned checkpoint and fits well inside 24 GB VRAM on a single 3090 Ti.
- **Risk / failure mode:** Tall buckets (`1024×1536`) can occasionally elongate torsos or duplicate heads if `1girl, solo` is not at token 1 or if CFG is too low.
- **Drop test:** Run a 4-seed pilot at `1024×1536` with `gemini-2` and `gemini-3` against `832×1344`. If ≥2 of 4 seeds show torso elongation or duplicate figures (`codex-5`), drop `1024×1536` for the base pass and use `896×1344` + `Anime6B` 1.5× hires (`grok-11`).
- **Tested?** no, from `arXiv:2409.19946` and Illustrious-XL v2.0 documentation (checked 2026-11-10).

### gemini-9. Ban prose negations ("no piercing", "not burgundy") from positive prompts   [rank 9 of 10]   status: kept
- **Kind:** sampler
- **Concept:** Design briefs (`character_1_brief.md` §6.1: *"no piercing hardware... not a cape... no burgundy or wine-red cloth"*) use prose negations for human readers. When copied into CLIP positive prompts (`no border, no text, no cape`), CLIP's bag-of-tokens embedding activates the nouns (`border`, `cape`, `burgundy`, `piercing`) and causes the exact artifacts `claude` RP-35 round 11–12 saw (card frames, unwanted hats, wrong colours). Move every excluded noun strictly to the negative prompt and keep positive prompts 100% affirmative Danbooru tags.
- **What it fixes:** anatomy, wash, line
- **Cost:** small. Prompt hygiene check in validator.
- **Risk / failure mode:** Stuffing >60 tokens of banned nouns into the negative prompt can itself mute contrast (`Note.com` Illustrious troubleshooting guide, checked 2026-11-10). Keep negatives under 50 tokens: the mandatory minor-safety screen + lowres/artifact tags + at most 5 shot-specific exclusions.
- **Drop test:** Offline prompt linter flags any positive prompt containing `\bno\s+\w+` or `\bnot\s+\w+` (including `_style.json`'s `"no text, no border, no watermark"`).
- **Tested?** RP-35 rounds 11–12 (`AGENT_BUS.md`) observed white frames and stray props when positive prompts tried to describe plain/frameless backgrounds; linter rule not yet wired.

### gemini-10. Preserve dark shadow floor by banning flat-lighting tags on `neutral`   [rank 10 of 10]   status: kept
- **Kind:** sampler
- **Concept:** As `claude-7` noted, `neutral-locked.jpg` has a very dark tonal floor (mean RGB ~10, 8, 13) with realistic, unsaturated shadows (`claude-9`). Community anime prompts frequently paste `bright lighting, flat color, white background, high key` alongside `cel shaded`, which lifts the shadow floor to mid-grey and washes out royal indigo into pastel blue. Lock the lighting tag block for Charlotte's palace-corridor shots to low-key directional terms (`dim palace corridor, moody low-key lighting, deep cast shadows, subdued palette`) with `overexposed, washed out, pastel colors, neon saturation, flat white background` in the negative.
- **What it fixes:** wash
- **Cost:** small.
- **Risk / failure mode:** Over-darkening can crush black mini-pants and dark navy hair into the background so silhouette readability (`cursor-10`) suffers.
- **Drop test:** Check figure-to-background separation (`cursor-10`) and matched-patch lightness $L^*$ (`codex-4`) on 4 pilot seeds. If the navy hair or black coat collar merges into the background in ≥2 of 4 seeds, add a single subtle rim-light token (`subtle cool rim light`) and re-test.
- **Tested?** no, derived from `claude` RP-36 wash analysis and RP-35 owner preference for "unsaturated colours; visible realistic shadows".

**Top three for the bus:**
1. **gemini-1** — Decouple character workflows from `_style.json`'s card-emblem `positive_prefix` (`"deep indigo night palette with paper white accents..."`), which currently sits at token 1 and forces global wash.
2. **gemini-2 & gemini-3** — First-chunk CLIP tag ordering (`1girl, solo, mature adult woman, <rating_tag>` first; quality tags at the tail) + explicit pupil-contrast tokens (`dark pupils, defined pupils, clear sclera`) instead of prose `"grey-blue eyes"`.
3. **gemini-6 & gemini-7** — Schema-enforced T1/T2 rating-tag envelope + hard output-root lock in `run_batch.py`, paired with a shared `<35`-token `identity_core` header so T1 and T2 cannot drift in face/age/palette or leak files across depots.

**Sources opened for this section (2026-11-10):**
- Hugging Face `cagliostrolab/animagine-xl-4.0` model card (prompt tag ordering, rating tags `safe/sensitive/nsfw/explicit`, tail quality tags `masterpiece, high score, great score, absurdres`, Euler a / CFG 5 / 28 steps).
- Hugging Face `OnomaAIResearch/Illustrious-XL-v2.0` model card & arXiv:2409.19946 (*Illustrious: An Open-Source Aesthetic Anime Diffusion Model*, 2024-09-30: Danbooru2023 tag hierarchy, multi-level captions, native `1536×1536` training resolution, wide-aspect duplication note).
- SeaArt / MonAI / Note.com technical guides on WAI-Illustrious-SDXL v16 and Illustrious CFG/eye-wash behaviour (accessed via web search 2026-11-10: CFG `4.5–6.5` sweet spot, pupil tag isolation, negative prompt bloat).
- Local repository files: `game/tools/art/comfyui/prompts/_style.json`, `game/tools/art/comfyui/models.lock.json`, `docs/design/character_1_brief.md`, `.agent/cache/AGENT_BUS.md`.

<!-- END gemini -->

<!-- BEGIN kimi -->
### Kimi: cards, licenses, VRAM on two 3090 Ti, and what to pin first

**Research done (all fetches 2026-11-10, this round):** the NoobAI README on Hugging Face (raw file), the Hugging Face API records for `CagliostroLab/animagine-xl-4.0` and `circlestone-labs/Anima` (cardData license fields and file lists), the Civitai API record for WAI-illustrious-SDXL v16.0 (version 2514310 of model 827184, file metadata and hashes), and the 2025-12-26 AI Image Journey article on WAI v16 that §4 lists. Local checks: `nvidia-smi` (two RTX 3090 Ti, 24564 MiB each) and the HF cache (no image checkpoint cached — nothing local to hash). No download, no render, no server job.

**License verdicts against the files, not blogs:**

| Candidate | License source opened | Verdict for a paid Steam game |
| --- | --- | --- |
| NoobAI-XL-1.0 | HF README: `fair-ai-public-license-1.0-sd`, clause II "prohibit any form of commercialization … of the model, derivative models, or model-generated products", clause III forces open-sourcing derivatives + prompts/workflows | **Out.** Confirms grok-5 from the file itself. |
| Animagine XL 4.0 | HF cardData: `license: openrail++`, base SDXL 1.0, repo not gated; files `animagine-xl-4.0.safetensors` + `-opt.safetensors` | **Commercial OK under RAIL use restrictions** (use-policy clauses apply). Confirms grok-6's license name; note the card says `openrail++`, second-hand sources said "Open RAIL++-M" — quote the card's wording in the lock. |
| Anima | HF cardData: `license_name: circlestone-labs-non-commercial-license`, `license_link: LICENSE.md`; split files incl. `anima-aesthetic-v1.1`, `anima-turbo-v1.1`, `qwen_3_06b_base`, `qwen_image_vae` | **Non-commercial weights; production use needs CircleStone's separate license.** Confirms grok-7's gate. I did not open LICENSE.md byte for byte; the production-license contact is from secondary pages (unchecked-primary). |
| WAI-illustrious-SDXL v16.0 | No LICENSE file exists. Civitai API: model 827184, version 2514310, published 2025-12-18, file `WAI-Nsfw-Illustrious-16.safetensors`. The 2025-12-26 article records the creator's platform terms: merging allowed, commercial use of outputs allowed, SaaS use prohibited, selling the model prohibited | **Commercial outputs allowed per the creator's published terms — but there is no license file to pin, only platform UI.** The Civitai "Illustrious License" label is documented unreliable (auto-applied base-model label; the article shows it pointing at FAIPL-1.0-SD, which is only Illustrious v0.1's license). New risk, see kimi-3. |

---

### kimi-1. The exact first pin: WAI-Nsfw-Illustrious-16   [rank 1 of 10]   status: kept
- **Kind:** checkpoint
- **Concept:** If the owner accepts the platform-terms posture in kimi-3, the single file worth pinning first is `WAI-Nsfw-Illustrious-16.safetensors` — Civitai model 827184, version 2514310, fp16 pruned, **6,775,430,353 bytes**, host-published **SHA256 `A5F58EB1C33616C4F06BCA55AF39876A7B817913CD829CAA8ACB111B770C85CC`** (all from the Civitai API this round). One SDXL-family file serves T1 and T2 (kimi-8), matches grok-4's card reading, and its own example metadata independently reproduce the settings grok-4 cited (Euler a, 30 steps, CFG 7, 1024×1360, hires 1.5 with R-ESRGAN 4x+ Anime6B at denoise 0.35–0.5).
- **What it fixes:** gives §7 a concrete, hash-verified first candidate instead of a family name
- **Cost:** one ~6.8 GB download at owner go; zero this round
- **Risk / failure mode:** terms differ on the exact version we fetch, or the owner wants a file with a real license document
- **Drop test:** fail kimi-3's verbatim-terms record, or the owner's first T1 sheet fails for wash/anatomy (grok-4's drop) — then kimi-4 is the fallback, one try, then grok-8
- **Tested?** no render; file facts from the Civitai API (fetched 2026-11-10)

### kimi-2. No LICENSE file ships with WAI — the lock must quote the terms itself   [rank 2 of 10]   status: kept
- **Kind:** license
- **Concept:** WAI's weights carry no license document; the only record is the creator's platform settings, and Civitai's label is auto-applied and wrong (2025-12-26 article, verified logic this round). So the pin entry must include the quoted terms text **with the version id and the date fetched** (merging allowed / outputs commercial / SaaS prohibited / selling prohibited, as published for v16.0), plus the host hash from kimi-1. A future terms change is then detectable as a diff, not a memory. Do not pin the HF mirrors (`john6666/wai-nsfw-illustrious-v120-sdxl` is tagged `license: other` and is a third-party re-upload — provenance broken, hash may differ).
- **What it fixes:** license evidence for the one checkpoint that has no license file
- **Cost:** small (a paragraph in the lock notes at download time)
- **Risk / failure mode:** the quoted terms are treated as permanent; a v17 changes them silently
- **Drop test:** if the owner would rather only ever pin files that ship their own license document, WAI is dropped on that posture alone and kimi-4 becomes the first pin
- **Tested?** the API/metadata facts yes (this round); the "terms changed" scenario is a standing risk note

### kimi-3. Fallback pin with a real license file: Animagine XL 4.0   [rank 3 of 10]   status: placeholder
- **Kind:** checkpoint
- **Concept:** `CagliostroLab/animagine-xl-4.0`, not gated, cardData `openrail++`, single-file `animagine-xl-4.0.safetensors` at ~5.1 GB in F16 per the HF safetensors metadata (2,567,463,684 params), exact size/hash recorded at download. It is the verifiable-file alternative when WAI's no-file posture fails the owner. grok-6's risk stands and is now sharper: the card's own sample prompts and negative are SFW-leaning, so T2 likely needs a second file anyway — meaning WAI's one-file T1+T2 story (kimi-8) is the practical reason to prefer WAI.
- **What it fixes:** a license-documented SDXL fallback that does not change graph family
- **Cost:** ~5–6 GB at owner go; zero this round
- **Risk / failure mode:** pinned for its paperwork, then the owner's T2 requirement forces a second checkpoint anyway
- **Drop test:** same as grok-6: card license not openrail++ in the file → drop; first 4-seed T1 sheet washes → drop after one retry
- **Tested?** license name and file list from the HF API (fetched 2026-11-10); no render

### kimi-4. Two 3090 Ti VRAM budget, per family   [rank 4 of 10]   status: kept
- **Kind:** graph
- **Concept:** Budget table for the two cards (24564 MiB each), measured where we can: SDXL family (current Illustrious v2.0 AND WAI v16 AND Animagine 4.0 — same size class, 6.8–6.9 GB fp16 weights): our measured peaks from RP-35 on a clean GPU 1 — pose+ControlNet graph ≈ 10 GB, refine graph 7.5 GB / ~90 s, plain jobs ≈ 7.4 GB — so one SDXL job per card with ControlNet + IP-Adapter + 1024×1360 peaks ≈ 10–14 GB and leaves ≥10 GB headroom; two parallel jobs (one per GPU) are fine. Anima (~2B weights + 0.6B Qwen3 TE + Qwen-Image VAE, ≈ 6–8 GB estimated): fits with the largest headroom. Flux-class dev bf16 does **not** fit (transformer ~23.8 GB + T5 fp16 ~9.8 GB); fp8 ≈ 17–18 GB fits only without ControlNet headroom.
- **What it fixes:** prevents planning a graph the cards cannot run, and settles the "one job per card" layout for §7
- **Cost:** none (arithmetic + two bus-measured numbers)
- **Risk / failure mode:** the 8189 peaks of 12.9–18 GB in the RP-35 record were shared-GPU artifacts (owner's llama.cpp on GPU 0), not SDXL reality — budgets must use the clean-GPU numbers
- **Drop test:** if a family's measured peak exceeds ~20 GB on a clean card, it does not get a production slot, only a research slot
- **Tested?** SDXL numbers: yes, measured on this machine (bus RP-35 record). Anima/Flux: arithmetic from published file sizes, unchecked by a run

### kimi-5. Flux-class is a research lane on 24 GB, not the T1/T2 pipeline   [rank 5 of 10]   status: kept
- **Kind:** graph
- **Concept:** Put numbers behind grok-8: Flux.1 dev is non-commercial AND does not fit one 3090 Ti in bf16; fp8 fits (~17–18 GB) but leaves no ControlNet headroom; schnell is Apache-2.0 but general-purpose, not anime; every anime fine-tune then needs its own grok-3 pass. The 12×-VAE information argument is real, but on our cards the licensed-SDXL route (kimi-1/kimi-3) is strictly more shippable. Revisit Flux only if the SDXL family's face-scale test (claude-4's cheap test) fails AND a 16-channel checkpoint with a real license file appears.
- **What it fixes:** stops §7 from funding a graph family the cards and licenses cannot carry
- **Cost:** zero (it removes work)
- **Risk / failure mode:** fp8 Flux tooling matures and this ages badly — fine, it is a budget note not a ban
- **Drop test:** drop the lane entirely if a licensed 16-ch checkpoint with commercial outputs exists and runs ≤18 GB clean
- **Tested?** no Flux run; sizes from published weights, license from Black Forest Labs' published dev terms (unchecked this round — dev is NC is uncontroversial but not re-fetched)

### kimi-6. Anima is cheap to trial later, hard to ship, and the order matters   [rank 6 of 10]   status: placeholder
- **Kind:** checkpoint
- **Concept:** From the HF API record: split files (`anima-aesthetic-v1.1`, `anima-turbo-v1.1` with a 4-step sampler claim, `qwen_3_06b_base` text encoder, `qwen_image_vae` — the 16-channel VAE family grok-8 wants), ~2B params ≈ 4–6 GB estimated, so a trial costs almost no VRAM (kimi-4) and would answer the line-preservation question with one render. But order matters: the production-license email to CircleStone comes first (non-commercial weights cannot run in our pipeline even one time for a shipping asset — the trial render itself is fine to look at, not fine to ship from). NVIDIA's Open Model License layer on the Cosmos-Predict2 base is a second terms stack nobody on the team has read (unchecked-primary).
- **What it fixes:** gives grok-7 a concrete, cheap trial shape with the gate in the right order
- **Cost:** small download (if licensed), one new graph family (large, later round)
- **Risk / failure mode:** "we already have the weights, one shipping render won't matter" — that is the exact failure grok-7 warns about
- **Drop test:** no production license reply → Anima stays a line study, never a shipping source; one licensed trial that still melts pupils at 1 MP → dropped for eyes
- **Tested?** no download; cardData and file list from the HF API (fetched 2026-11-10)

### kimi-7. One file can carry both tiers — record the rating-tag scheme, then prove the leak check   [rank 7 of 10]   status: kept
- **Kind:** license
- **Concept:** The WAI v16 card documents a rating-tag scheme (general / sensitive / nsfw / explicit; putting `nsfw` in the negative filters it). That is the tier mechanism grok-1 needs: one checkpoint, two prompt tiers, two output roots, rating tag as the only switch. It is license-relevant because needing a second checkpoint for T2 doubles every future license and VRAM decision. The T2-in-base CI check already in the repo is the enforcement; this idea adds that the rating tag must live in the prompt file, not in operator memory.
- **What it fixes:** tier split cost; keeps grok-1's two-pipeline shape on one set of weights
- **Cost:** none at pipeline level (the check exists)
- **Risk / failure mode:** a T1 batch silently inherits an explicit rating tag, or the filter-by-negative behaves differently on the exact version we pin
- **Drop test:** if any T1 contact sheet from the pinned file contains explicit anatomy, the one-file story fails — T2 gets its own checkpoint decision in §7, with its own license pass
- **Tested?** the scheme is from the v16 card text (via grok-4's reading + the settings source in §4); behavior on our install is unchecked, by rule no render this round

### kimi-8. Pin-record fields for the checkpoint family   [rank 8 of 10]   status: kept
- **Kind:** tooling
- **Concept:** Extend the lock schema usage (not the lock itself this round) for Civitai-class files: `source` = canonical creator URL with model **and** version id; `size` + `sha256` = host-published values, re-verified against the downloaded file; `license` = quoted terms text with fetch date when no file exists (kimi-2); `notes` = fp/pruned metadata (WAI v16 is fp16 pruned) and the Civitai label warning. The Civitai API publishes size + SHA256 pre-download (kimi-1 came from it), so every future pin can be pre-verified — the current lock's "recorded at download" discipline becomes "host-published, then verified".
- **What it fixes:** keeps the next pins as auditable as the current ones
- **Cost:** small (fields at download time)
- **Risk / failure mode:** hosts change APIs; the fallback is the existing discipline
- **Drop test:** if a pin lands with only a family name and a blog link, reject it in review
- **Tested?** yes for WAI v16 (the numbers in kimi-1 are from that API)

### kimi-9. The two-card production layout, fixed now   [rank 9 of 10]   status: kept
- **Kind:** graph
- **Concept:** Fix the layout §7 should assume: 8188 (GPU 1, clean) = primary sampling for both tiers; 8189 (GPU 0, shared with the owner's llama.cpp work) = second sampling queue only when free, otherwise hires/refine/Anime6B/detailer passes and any LoRA training (RP-32 style work). One job per server (standing rule), guard stays at 14 GB with the recorded caveat that shared-GPU peaks are not model reality (kimi-4). With kimi-1's file, both cards run the same checkpoint — no per-card model split.
- **What it fixes:** throughput plan the workflow draft can rely on
- **Cost:** none
- **Risk / failure mode:** 8189's shared peaks keep tripping guards and someone "fixes" it by lowering model quality instead of scheduling
- **Drop test:** if 8189 is unavailable more often than not, the plan degrades to single-card + batch queues automatically; nothing to drop
- **Tested?** the measured peaks are from the bus record; the layout is a proposal

### kimi-10. What I could not verify (carry into the final pass)   [rank 10 of 10]   status: kept
- **Kind:** review
- **Concept:** The unchecked list, so §7 does not fund a false certainty: (a) WAI terms as displayed today — the 2025-12-26 record is six weeks old and platform UI terms can change per version; re-read and re-quote at download. (b) Anima's LICENSE.md byte for byte, and the NVIDIA Open Model License interaction — both unchecked-primary. (c) Flux dev/schnell terms were not re-fetched this round. (d) None of the candidate checkpoints was rendered — every quality claim (WAI eyes/hands improvements, Animagine Opt anatomy) is the card's or the article's, not ours. (e) The Civitai API hash is host-published, not locally verified — verify at download as today.
- **What it fixes:** honesty budget for the final pass
- **Cost:** none
- **Risk / failure mode:** an unchecked item is quoted as settled in §7
- **Drop test:** any §7 line that cites one of (a)–(e) as settled without the check gets bounced back here
- **Tested?** n/a (this is the list of what was not)

**Sources opened for this section (all fetched 2026-11-10).** [Civitai API, WAI-illustrious-SDXL v16.0, model 827184 version 2514310](https://civitai.com/api/v1/model-versions/2514310) (file name, size, SHA256, fp16/pruned, sample metadata). [Hugging Face README, Laxhar/noobai-XL-1.0](https://huggingface.co/Laxhar/noobai-XL-1.0/raw/main/README.md) (FAIPL-1.0-SD, clauses II–III). [Hugging Face API, CagliostroLab/animagine-xl-4.0](https://huggingface.co/api/models/CagliostroLab/animagine-xl-4.0) (`license: openrail++`, not gated, file list, safetensors metadata). [Hugging Face API, circlestone-labs/Anima](https://huggingface.co/api/models/circlestone-labs/Anima) (`license_name: circlestone-labs-non-commercial-license`, split file list). [AI Image Journey, WAI-illustrious-SDXL-v16 license note, 2025-12-26](https://www.ai-image-journey.com/2025/12/wai-illustrious-sdxl-v16.html) (platform terms summary, Civitai label unreliability). Local: `nvidia-smi` (2 × 24564 MiB), HF cache listing (no image checkpoints cached). Bus RP-35 record for measured VRAM peaks.

<!-- END kimi -->

<!-- BEGIN cursor -->
### Cursor: line, pose control, and the lock as a non-latent reference

**Evidence used.** Bus record of the deleted Charlotte rounds (full-frame img2img, canny-on-lock, face-crop redraw). RP-32 B3 / RP-31 cursor probes (IP-Adapter `style transfer` vs canny-from-paint). `models.lock.json` rows for `ipadapter/ip-adapter_sdxl_vit-h.safetensors` and `controlnet/xinsir_openpose_sdxl.safetensors`. Character brief §6.3 / §4 for what the neutral draft must keep. Pages opened this round (listed under Sources). No download, no render, no server job.

**What the draft already gets right (match targets for any new graph).** From `neutral-locked.jpg` and the brief, not from a new render: adult proportions; royal indigo / gold / black palette; military pillbox cap with gold band and bow fully in frame; long WW2-style overcoat with brown fur collar; asymmetric frill leakage (long left, short right with heart-strap garter); mixed glove language; both feet planted; collected neutral pose (closed silhouette, not teasing hip display). A graph that washes that palette, melts the dark pupil into a pale iris, or drops the cap crown is already failed before any denoise sweep.

---

### cursor-1. The lock is a checklist and a side-by-side, never a latent   [rank 1 of 10]   status: kept
- **Kind:** identity
- **Concept:** Keep `neutral-locked.jpg` out of every `VAEEncode` / img2img init path. Use it as (a) the owner's comparison picture in Gallery, and (b) a written costume/silhouette checklist in the prompt brief. Agree with grok-2 and claude-1: two agents already paid for init-from-lock.
- **What it fixes:** eyes, identity drift, wasted rounds
- **Cost:** none
- **Risk / failure mode:** "img2img at even lower denoise" returns as a new idea
- **Drop test:** Any proposal that VAE-encodes the lock needs a written difference from c7/c8 and grok v1–v4, or it is dropped
- **Tested?** Yes, as a negative. Bus + CHANGELOG. No new render.

### cursor-2. Style hint via IP-Adapter `style transfer`, not linear, not composition   [rank 2 of 10]   status: placeholder
- **Kind:** identity
- **Concept:** If the lock enters the graph at all, it enters only through IP-Adapter with `weight_type=style transfer` (or Precise Style Transfer), low weight (~0.3–0.45), early `end_at` (~0.55–0.60), `embeds_scaling=V only`. That path conditions the UNet without replacing the noise latent. Cubiq's IPAdapter Plus docs describe `style transfer` as transferring look without composition; composition transfer is a different mode and would pull the 864px sketch layout into a face-scale bucket. Do not use stock `linear` at 0.7 (c5 flat/saturated; RP-31 C1 costume steal).
- **What it fixes:** identity without init-latent failure
- **Cost:** small. Adapter already pinned.
- **Risk / failure mode:** High weight or `linear` re-sketches the lock. Composition mode fights a new pose ControlNet.
- **Drop test:** Four seeds with adapter on look less like the lock's palette/line than four seeds with it off → drop adapter for that checkpoint (same test as grok-12 / claude-2)
- **Tested?** Partial: c5 at 0.7 failed; RP-31 C1 `style transfer` w=0.55 showed look transfer with costume steal on a different subject. Neutral-specific schedule not built. Cubiq NODES.md / Precise Style Transfer notes opened 2026-11-10 via search summaries of https://github.com/cubiq/ComfyUI_IPAdapter_plus and https://github.com/comfyorg/comfyui-ipadapter/blob/main/README.md

### cursor-3. Pose is a skeleton map, not a canny of the lock   [rank 3 of 10]   status: kept
- **Kind:** graph
- **Concept:** Drive pose with the already-pinned OpenPose ControlNet (`controlnet/xinsir_openpose_sdxl.safetensors`, Apache-2.0 on the Hugging Face card opened this round) and the procedural maps from `pose_maps.py` (no CMU body weights). Do not run Canny or SoftEdge on `neutral-locked.jpg` as the pose path: bus round 3 held edges and still left iris fill wrong; RP-31 C3 showed full-paint canny re-injects ornament. Skeleton maps separate stance from ink and colour.
- **What it fixes:** pose variety without melting eyes
- **Cost:** small. Weight and script already in-tree.
- **Risk / failure mode:** Stick figures too thin vs the training draw style (xinsir card notes thick sticks help); over-strong ControlNet flattens torsion
- **Drop test:** If strength ≥0.85 still collapses arms or fights the prompt on a 4-seed sheet, lower to ~0.5 (freecraftlog 2026 guide starts at 0.5) or drop OpenPose for that checkpoint family
- **Tested?** Pose path yes in RP-35 at 0.85 (claude-6). Canny-on-lock failure yes (bus). HF license line Apache-2.0 confirmed this round: https://huggingface.co/xinsir/controlnet-openpose-sdxl-1.0

### cursor-4. Split style reference from pose reference   [rank 4 of 10]   status: kept
- **Kind:** graph
- **Concept:** Two inputs, never one mashed image: (1) optional IP-Adapter style from the lock or an approved colour sheet; (2) OpenPose map from a stick figure or `pose_maps.py`. Cubiq / community guides treat style and composition as separate weight types; ControlNet is the hard pose cage. Feeding the same JPEG to both IPA and Canny is what the deleted rounds effectively did.
- **What it fixes:** line vs pose conflict
- **Cost:** small once the graph exists
- **Risk / failure mode:** Operators reconnect the lock into both slots "for convenience"
- **Drop test:** If a graph file has one LoadImage feeding both IPA and a line/canny ControlNet, reject the graph in review
- **Tested?** no as a shipped graph. Pattern from Cubiq style/composition split docs and our failure record.

### cursor-5. Face-scale first sample so ink and iris have pixels   [rank 5 of 10]   status: kept
- **Kind:** graph
- **Concept:** Agree with grok-2: first latent must put the face near ~1024 px. On the 864×1152 draft each eye is ~50–60 px; after 8× VAE that is about one latent cell. A clean anime line and a dark pupil need more cells than that before any ControlNet or IPA runs. Ship size (360×576 sprite or card) is a downscale after Anime6B hires, not the sample bucket.
- **What it fixes:** line, eyes
- **Cost:** small as a rule; medium when the graph is written later
- **Risk / failure mode:** Face crop that loses coat/cap silhouette; second pass full-frame denoise that undoes the iris
- **Drop test:** First latent preview with either eye under ~8 px → reject graph before a denoise sweep
- **Tested?** Failure of the opposite graph is tested (bus). Proposed bucket not built.

### cursor-6. Anime Lineart ControlNet is a candidate for clean ink, after a license gate   [rank 6 of 10]   status: dropped
- **Kind:** checkpoint
- **Concept:** For cel outline hold without using the lock as canny source, community SDXL practice uses an **Anime Lineart** preprocessor plus an SDXL lineart ControlNet (kazumu ComfyUI course note, 2025 edition: Anime Lineart node, resize with nearest-exact, strength up to 1.0 on `lineartsdxl-…`). freecraftlog (2026) groups lineart under ControlNet Union types `canny/lineart/anime_lineart/mlsd`. This is a new weight: run grok-3 before any download. Prefer a hand-cleaned or procedural line map, not a dump of the lock's full paint.
- **What it fixes:** line
- **Cost:** large only at download (new ControlNet file + possibly controlnet_aux). Zero this round.
- **Risk / failure mode:** Non-commercial preprocessor weights; strength 1.0 freezes costume detail; Union ProMax license differs from the openpose pin
- **Drop test:** Fail grok-3 → dropped. If a 4-seed sheet at face scale with lineart on is worse than OpenPose-only for iris or wash, drop lineart for Charlotte and keep OpenPose
- **Tested?** no local render. Pages: https://note.com/kazumu/n/ne46595c47719 (2025 course) and https://freecraftlog.com/comfyui-controlnet-guide/ (2026 guide), opened via search 2026-11-10

### cursor-7. SoftEdge / full-frame Canny are the wrong tools for iris fill   [rank 7 of 10]   status: kept
- **Kind:** graph
- **Concept:** Record as a standing reject: SoftEdge/HED and full-frame Canny can preserve lash geometry while the sampler still paints a pale grey iris (bus round 3). Edge ControlNets are for limb and garment contour, not for pupil colour. Eye repair, if needed at all, is masked inpaint at face scale (grok-9), not another global edge pass.
- **What it fixes:** wasted edge experiments
- **Cost:** none
- **Risk / failure mode:** "try SoftEdge instead of Canny" as a new round
- **Drop test:** Any eye-fix proposal that only changes the edge preprocessor is dropped unless it also changes face scale or mask
- **Tested?** Canny-on-lock tested and failed (bus). SoftEdge not run locally; reject is by analogy to the same edge-vs-fill split described in preprocessor guides (nomadoor / freecraftlog)

### cursor-8. ControlNet strength band for anime torsion   [rank 8 of 10]   status: kept
- **Kind:** sampler
- **Concept:** Start OpenPose / lineart strength around **0.5**, raise only if limbs miss (freecraftlog 2026 measured advice for Union+DWPose). RP-35 used 0.85 successfully for variety; that is an upper band, not the default. Over-strong control flattens the S-curve the card art and the neutral coat silhouette need.
- **What it fixes:** line / pose readability
- **Cost:** small
- **Risk / failure mode:** Copying the card's `controlnet_conditioning_scale=1.0` demo into every Charlotte shot
- **Drop test:** If two consecutive strengths ≥0.85 produce stiff mannequin arms on a contact sheet, cap at 0.7 for that checkpoint
- **Tested?** freecraftlog page (2026). RP-35 at 0.85 worked for pose follow. No new A/B.

### cursor-9. Procedural pose library under art_samples, not lock derivatives   [rank 9 of 10]   status: kept
- **Kind:** tooling
- **Concept:** Keep a small set of stick-figure PNGs (neutral closed stance, arms crossed, cap adjust, attention) generated by `pose_maps.py` under `game/build/art_samples/poses/`. Prompts reference those maps. Do not derive pose maps by running detectors on `neutral-locked.jpg` if that pulls CMU weights or bakes lock ornament into the map. Matches claude-6 and avoids the non-commercial OpenPose body model.
- **What it fixes:** pose, license hygiene
- **Cost:** small
- **Risk / failure mode:** Someone "improves" maps by DWPose-extracting the lock and commits detector weights
- **Drop test:** If a pose map file's provenance is the lock JPEG through a body detector, replace it with a procedural map or drop it
- **Tested?** `pose_maps.py` existed in RP-35. Library folder not created this round.

### cursor-10. Match list: fail the sheet before tuning denoise   [rank 10 of 10]   status: kept
- **Kind:** review
- **Concept:** Before any denoise sweep, a 4-seed contact sheet must be checked against the draft's non-negotiables: cap crown in frame; overcoat + fur collar readable; asymmetric skirt leak present; royal indigo not washed to grey or blown to neon; dark pupil visible at view zoom; no second figure / frame (claude-5). This is the line/pose/identity gate for Cursor's lens; codex owns numeric thresholds.
- **What it fixes:** review time, wash, eyes, anatomy
- **Cost:** small
- **Risk / failure mode:** Checklist becomes a substitute for the owner's eye
- **Drop test:** If the owner accepts a sheet that failed the checklist, shorten the list to what they actually use
- **Tested?** Criteria paraphrased from brief §6.3 and bus failures. No new sheet.

**Top three for the bus:** cursor-1 (lock never latent), cursor-3 (OpenPose maps not canny-of-lock), cursor-2 (style-transfer IPA only at low weight).

**Sources opened for this section.** Hugging Face `xinsir/controlnet-openpose-sdxl-1.0` (license Apache-2.0, fetched 2026-11-10). Cubiq / Comfy-Org IPAdapter README and Precise Style Transfer notes (via https://github.com/cubiq/ComfyUI_IPAdapter_plus and https://github.com/comfyorg/comfyui-ipadapter/blob/main/README.md, 2026-11-10 search). kazumu ComfyUI LineArt course note https://note.com/kazumu/n/ne46595c47719 (2025). freecraftlog ControlNet 2026 guide https://freecraftlog.com/comfyui-controlnet-guide/. EndangeredAI / Runflow style-vs-composition IPAdapter explainers (2026 guides via search). Repo: bus deleted-round notes, `models.lock.json`, `character_1_brief.md` §6.3. No weights downloaded. No renders.

<!-- END cursor -->

<!-- BEGIN codex -->
### Codex

**Research date: 2026-11-10. Lens: failure diagnosis and review of non-explicit anime artwork.** Read RP-38, the report, current model lock and the recorded rejected rounds. Independently opened the primary sources below. No images were generated or inspected, no weights downloaded, and no historical pixel measurement independently reproduced. These are proposed checks, not visual verdicts or workflow instructions. T2 appears here only as a packaging and classification boundary. All numerical visual thresholds are provisional review flags for the owner to calibrate; sources describe methods, not validated Charlotte acceptance scores.

**Primary sources opened:**

| ID | Source and checked fact | Scope of evidence |
| --- | --- | --- |
| S1 | [Stability AI SDXL VAE card](https://huggingface.co/stabilityai/sdxl-vae) and [configuration](https://huggingface.co/stabilityai/sdxl-vae/blob/main/config.json): reconstruction evaluation; four latent channels and scaling factor 0.13025 | Reconstruction metrics on COCO are not anime-eye acceptance thresholds. |
| S2 | [Ollin's fp16-fixed SDXL VAE card](https://huggingface.co/madebyollin/sdxl-vae-fp16-fix): original fp16 activations can overflow; modified model targets NaN prevention, with small output differences | Matches the source named by the local `vae/sdxl_vae.safetensors` pin; does not establish the cause of the rejected iris. |
| S3 | [Animagine XL 4.0 author card](https://huggingface.co/cagliostrolab/animagine-xl-4.0): Euler ancestral, recommended CFG 5 and 28 steps; portrait buckets include 832×1216; card metadata says `openrail++` | Settings are checked directly, not via a blog. Exact-file licence clearance is not performed here; no pin or download recommendation. |
| S4 | [Diffusers reproducibility documentation](https://huggingface.co/docs/diffusers/using-diffusers/reusing_seeds): generator state is consumed; RNG implementation and execution environment matter | Principle for experimental controls, not evidence that our ComfyUI runner implements Diffusers seeding. |
| S5 | [scikit-image colour API](https://scikit-image.org/docs/stable/api/skimage.color.html): sRGB-to-Lab conversion and CIEDE2000 colour distance | Supports region colour measurement, not an automatic aesthetic score. |
| S6 | [Original ControlNet repository](https://github.com/lllyasviel/ControlNet): separate edge and pose conditioning examples | Original examples use SD1.5. They explain conditioning types, not compatibility of an arbitrary SDXL control file or guaranteed anatomy. |

Pages were accessed on the research date; no stable publication date is claimed for these living cards/docs. The ControlNet repository cites its ICCV 2023 paper. Any future pin must record an immutable revision instead of relying on these `main` URLs.

### codex-1. Identify the first failing stage before any sweep   [rank 1 of 10]   status: kept
- **Kind:** review
- **Concept:** For a future T1 candidate, retain the base decode, optional processed image and final ship-size image separately. When a defect appears, compare adjacent stages on the same eye and garment regions; test a VAE-only round trip on a newly generated diagnostic image only if reconstruction is the suspected cause. The locked JPEG remains a comparison reference, never an init latent.
- **What it fixes:** confusing VAE numerical failure, sampler changes, upscale changes and export loss. S1 and S2 describe different failure mechanisms.
- **Cost:** small; diagnostic saves and existing Gallery crops, no new model.
- **Risk / failure mode:** a full-image average hides a small destroyed pupil; a historical bus number becomes an unjustified universal causal claim.
- **Drop test:** zero NaN/Inf tensor values, zero missing outputs and exact expected dimensions are hard execution checks. Any owner-confirmed eye defect introduced at one optional stage pauses that stage; compare its bypass before tuning denoise. If the base already fails, do not fund downstream repair sweeps.
- **Tested?** no. S1/S2 researched; the bus's reported round-trip MAE values were not reproduced. They do not prove that diffusion was the sole cause in every rejected variant.

### codex-2. Measure the face footprint, not the canvas label   [rank 2 of 10]   status: kept
- **Kind:** review
- **Concept:** Record canvas dimensions, face box, each visible eye's width and pupil width on the decoded base image, then again at ship size. A 1024-pixel canvas or an upscaled 1024-pixel face crop is not evidence of 1024 pixels of originally generated face detail. Record the native pre-upscale dimensions alongside every crop.
- **What it fixes:** an unsupported “face near 1024” rule and false confidence from enlarged previews. S3 lists canvas buckets, not face sizes.
- **Cost:** small; manual region annotations for a small pilot.
- **Risk / failure mode:** one universal eye-width cutoff rejects deliberate profiles, closed eyes or stylised designs; more latent channels are assumed to guarantee better pupils.
- **Drop test:** flag a visible pupil narrower than 2 pixels at final display size as potentially unresolvable; ask the owner at actual display scale. Do not infer a minimum face size from a card's 1024 training size. Stop a proposed resolution increase if it changes framing to a close-up while the deliverable is full-body. No evidence found here validates a universal 8-pixel eye cutoff or requires a 1024-pixel face.
- **Tested?** no. S1/S3 checked; geometric thresholds are proposed screening heuristics, not model limits.

### codex-3. Separate eye contrast from eye shape   [rank 3 of 10]   status: kept
- **Kind:** review
- **Concept:** For the intended dark-centred Charlotte eyes, annotate visible pupil and iris regions separately, excluding highlights and eyelids. Report each eye's median Lab lightness difference, D = median(L* iris) − median(L* pupil), with native-size and ship-size crops. Keep the eyes separate so a good left eye cannot hide a pale right eye.
- **What it fixes:** the pale-centre defect surviving a successful edge check. S5 provides the colour-space operation; Canny agreement does not measure iris fill.
- **Cost:** small for hand-marked pilot crops; no detector required.
- **Risk / failure mode:** lighting or a different intended eye design invalidates the comparison; tiny masks make statistics unreliable.
- **Drop test:** flag D ≤ 0, or a fall below half the owner-approved reference D when reference D ≥ 5, for owner inspection. Thresholds apply only to this dark-centred design. Any owner-confirmed disappearance of a pupil fails that sample; persistent failure on at least 2 of 4 pilot seeds stops a denoise sweep pending a different hypothesis. Unmeasurable regions are recorded as such, never as passes.
- **Tested?** no. No reference masks or D values measured; S5 supports the measurement, not these provisional cutoffs.

### codex-4. Detect wash and excess colour in matched materials   [rank 4 of 10]   status: kept
- **Kind:** review
- **Concept:** Compare manually matched flat garment, hair and skin regions, with background, highlights and deep shadows excluded. In Lab, report median L*, chroma C* = sqrt(a*²+b*²), and region-median colour distance; retain the distribution, not one whole-image saturation number. Use S5's documented sRGB interpretation consistently.
- **What it fixes:** a dark background masking washed clothing, or a mean hiding both grey and oversaturated regions.
- **Cost:** small; a few named patches and a calibration sheet.
- **Risk / failure mode:** differing lighting and poses create false alarms; a number drives recolouring that the owner dislikes.
- **Drop test:** provisional review flag when a matched coloured patch has C* ratio outside 0.75–1.25 relative to reference (reference C* ≥ 10), or absolute median L* shift >10. For neutral patches skip chroma ratios. Do not automate rejection or colour correction from these flags. If a metric repeatedly disagrees with the owner's wash/saturation judgments, drop or recalibrate the metric.
- **Tested?** no. S5 researched; bands require owner calibration and are not published perceptual tolerances.

### codex-5. Anatomy review survives a good pose map   [rank 5 of 10]   status: kept
- **Kind:** review
- **Concept:** Review composition, visible limb connections and both visible hands independently of pose-conditioning agreement. Document intended occlusion and count only what should be visible; record duplicate figures, disconnected joints and unexplained extra or missing limbs. S6 separates edge and pose controls; neither is an anatomy acceptance certificate.
- **What it fixes:** mistaking a matched skeleton or clean outline for a correctly drawn body.
- **Cost:** small human review in Gallery; no new pose model or automatic anatomy scorer.
- **Risk / failure mode:** counting hidden fingers as missing, or cropping out a defective hand to produce a misleading pass.
- **Drop test:** zero owner-confirmed major topology defects in a promoted image; an uncertain or occluded hand is marked unassessable. If at least 2 of 4 predetermined full-body pilot seeds have the same major defect, stop and revise the composition/control hypothesis before any detail-repair sweep. Report both rejected samples and the reason.
- **Tested?** no. S6 researched; no pose detector or anatomy inspection run.

### codex-6. Check ship-size line after every resize   [rank 6 of 10]   status: kept
- **Kind:** review
- **Concept:** Compare the untouched base and optional resize output after both are brought to the same target display size with the same final resampler. Include native crops as supporting evidence, but let the owner judge whether eyes and ink survive at gameplay scale. Label native pixels separately from enlarged display pixels.
- **What it fixes:** apparent sharpness from magnification, halos, doubled contours and a detailed master that collapses at export.
- **Cost:** small; existing Gallery views and recorded resize parameters.
- **Risk / failure mode:** a sharpness score rewards ringing or added texture; size mismatches reveal which side is the candidate in a blind pair.
- **Drop test:** any newly owner-confirmed doubled contour or vanished intended eye feature at ship size fails the optional stage for that sample. Across four paired seeds, retain an optional stage for further testing only if the owner prefers it in at least 3 pairs with no new major defects; otherwise bypass it. This is a cheap pilot rule, not statistical proof.
- **Tested?** no. Derived test proposal; prior upscaler outcomes are bus/archive reports, not independently verified here. No source establishes a universal automatic line-quality score.

### codex-7. Preserve failed seeds in the denominator   [rank 7 of 10]   status: kept
- **Kind:** tooling
- **Concept:** Predeclare four pilot seeds before viewing any candidate; compare baseline and candidate on the same device and record checkpoint/VAE hashes, graph hash, precision, runtime versions and seed handling. Seed screening may identify unusable compositions, but report its rejection rate and preserve screened results separately. Use eight unseen seeds before broader adoption if the owner likes the pilot.
- **What it fixes:** cherry-picking and environmental variation masquerading as an improvement. S4 explains why a seed alone is incomplete experimental metadata.
- **Cost:** small reporting addition; holdout rendering is future work, not this round.
- **Risk / failure mode:** choosing different favourable seeds for each arm, or assuming two 3090 Ti cards necessarily produce identical images.
- **Drop test:** any missing seed/result or unexplained configuration mismatch invalidates a paired claim. Repeat one baseline on the same environment; if pixel hashes differ, record the measured variation before attributing tiny changes to the candidate. Never claim cross-device bit identity without checking. A change worse on at least 3 of 4 owner-reviewed pilot pairs stops at the pilot.
- **Tested?** no. S4 checked; this does not claim the current ComfyUI runner uses Diffusers or deterministic kernels.

### codex-8. Tier labels are routing data, not content proof   [rank 8 of 10]   status: kept
- **Kind:** tooling
- **Concept:** Keep requested tier, human-reviewed tier and destination distinct. An unreviewed image cannot be promoted to base assets solely because its prompt or filename says T1. Test base/DLC separation with benign labelled fixtures, including thumbnails and contact sheets; no explicit sample needs to be generated for a routing test.
- **What it fixes:** tier leakage through mislabelling or derived previews while keeping D8's T1 base-game definition.
- **Cost:** small to medium; future export validation and review metadata, no new screen.
- **Risk / failure mode:** a rating tag or classifier score is treated as a guarantee; a file is renamed T1 without review; Gallery derivatives bypass export checks.
- **Drop test:** zero T2-labelled or unknown-tier files in a base export; deliberately misrouted benign fixtures must fail. Human review remains necessary to catch content whose label is wrong. Any confirmed tier leak pauses promotion/export until its route is corrected. Adults-only review applies independently of tier; uncertain age presentation is not approved.
- **Tested?** no. Based on report §2/D8; no existing export implementation was certified. No T2-generation recipe or content was produced.

### codex-9. Use a model-card control before blaming the family   [rank 9 of 10]   status: kept
- **Kind:** sampler
- **Concept:** Record one card-conforming non-explicit benchmark specification for a candidate before comparing its tuned variants. For Animagine XL 4.0, the author card supplies Euler ancestral, CFG 5, 28 steps and an 832×1216 portrait bucket; it does not establish that a whole-body face will occupy 1024 pixels. Compare results only after exact-file licensing is resolved by the assigned licence research, without replacing today's pin.
- **What it fixes:** rejecting a checkpoint from an inherited incompatible recipe or treating blog settings as author advice.
- **Cost:** small research cost now; later candidate weights would require separate selection. A selected SDXL checkpoint would conventionally sit under `ComfyUI/models/checkpoints/`; no filename or lock change is authorised here.
- **Risk / failure mode:** recommendations are mistaken for quality guarantees, or base and Opt files are treated as identical versions.
- **Drop test:** zero ambiguity about exact version, file, VAE and reported settings before any benchmark claim. If the author settings are intentionally changed, label the test a variant. Missing exact-file licence evidence blocks candidate selection; a card metadata label is not clearance. Owner rejection of the controlled four-seed pilot stops further tuning until a specific new hypothesis exists.
- **Tested?** author settings and `openrail++` metadata checked directly in S3; full licence terms, commercial clearance, VRAM and visual performance remain unchecked by Codex. No download or render.

### codex-10. A stop decision needs a defect and a next hypothesis   [rank 10 of 10]   status: kept
- **Kind:** review
- **Concept:** Each trial names one intended correction and preserves full-frame, both-eye and both-hand evidence in the existing Gallery. Record observations separately from the owner's keep/drop verdict. Allow at most two revisions of the same failed hypothesis before returning to Grok for a different experiment; no indefinite denoise ladder.
- **What it fixes:** repeating c1–c13 as a new sequence of local improvements without an acceptable whole image.
- **Cost:** small; one structured trial note, no downloads or workflow changes.
- **Risk / failure mode:** arbitrary scores override the owner, or repeated small edits obscure that the base image was never accepted.
- **Drop test:** after two revisions without an owner-confirmed improvement to the named defect, recommend dropping that experiment and archive its result references. A new defect in anatomy, eyes or tier blocks promotion even if the named metric improves. Keep the unchanged control visible; all source and proposed-threshold claims remain distinguishable.
- **Tested?** no. Protocol inferred from the repository's recorded failures and S4's reproducibility principles; no new human review performed.

**Top three:** codex-1 (locate the first failing stage), codex-2 (measure native face/eye footprint), codex-3 (measure each eye's fill separately from its edges). For Grok's synthesis: numerical overflow, spatial sampling and diffusion-induced appearance changes are different hypotheses. Neither compression-ratio arithmetic nor the surviving bus measurements alone identifies the cause of every rejected image. The 1024-face requirement should stay unaccepted until it is defined and tested against the actual full-body deliverable. All ten ideas remain proposed; §7 stays unchanged.

<!-- END codex -->

<!-- BEGIN claude -->
### Claude (reviewer): what c1 to c13 and the deleted rounds already proved

**Evidence used.** The RP-36 changelog bullets and commits (`b06979b` to `f4b6fca`, deleted in `3b97022`, still in git), the RP-35 bus rounds (`.agent/cache/AGENT_BUS.md`, owner blind packs v2 to v9), grok's deleted rounds (bus, 2026-11-10), and `models.lock.json`. Pages opened this round: Hugging Face card for `OnomaAIResearch/Illustrious-XL-v2.0` (license line `creativeml-openrail-m`; it states no resolution, sampler or clip-skip advice) and the arXiv abstract 2409.19946 (says training resolution was increased and that generation "over 20MP" is possible "with proper methods", without naming them). I did not render, download or message anyone. I give no quality verdicts; the owner judges.

**Standing correction on my own work.** My RP-36 numbers measured saturation globally and only on one side. The locked draft is very dark (mean RGB about 10, 8, 13), so a whole-image saturation mean is not a fair comparison with it. The owner called my output both washed out and oversaturated. A one-number check did not catch either.

---

### claude-1. Do not use the locked JPEG as an init image again   [rank 1 of 9]   status: kept
- **Kind:** graph
- **Concept:** Two agents independently tried img2img from `neutral-locked.jpg` and the owner rejected both. Claude c7 and c8 (denoise 0.50, 0.55, 0.62, plus a royal-blue recoloured init; commits `224a5fc`, `8214c68`). Grok v1 to v4 (denoise 0.12 to 0.80 on full frame and on a face crop; bus). Grok's report already says the lock is a reference, so this records that the idea has been paid for twice.
- **What it fixes:** wasted rounds
- **Cost:** none. It removes work from the plan.
- **Risk / failure mode:** Someone re-proposes "img2img at a lower denoise" as new. Both runs show low denoise keeps edges and loses fill, high denoise redraws identity.
- **Drop test:** An idea may start from the lock only with a written reason why it differs from c7/c8 and grok v1 to v4.
- **Tested?** Yes, both. Records in CHANGELOG (c7, c8) and the bus. The images are deleted.

### claude-2. IP-Adapter is a weak hint, never the driver   [rank 2 of 9]   status: kept
- **Kind:** identity
- **Concept:** c5 used IPAdapter on the lock at weight 0.7 and the output was flat and heavily saturated (CHANGELOG). c6 repeated it at 0.35 with `end_at` 0.6 (`3d57661`); the owner then rejected the system as a whole, so 0.35 was never accepted on its own. Use IP-Adapter only as one arm in an A/B at 0.35 or lower, and drop it if the arm looks less like the lock than the arm without it (grok-12's test).
- **What it fixes:** identity, without the flat saturated look
- **Cost:** small. The adapter is already pinned.
- **Risk / failure mode:** At high weight it drags the render toward the 864 px sketch.
- **Drop test:** As grok-12.
- **Tested?** Yes at 0.7 and 0.35, old graph. No isolated result for 0.35.

### claude-3. Patch-inpaint rounds did not converge   [rank 3 of 9]   status: kept
- **Kind:** graph
- **Concept:** c9 to c13 were five rounds of local repair (hips, hem and thigh, heart ring, thigh shading, thigh gradient; commits `8214c68`, `7ac840d`, `f095a55`, `1fc1f03`, `f4b6fca`). Each round fixed one patch and the whole system was still rejected. Allow inpaint for one named defect, with a cap of two rounds, and only after the base sample is acceptable. This agrees with grok-9.
- **What it fixes:** wasted rounds
- **Cost:** none.
- **Risk / failure mode:** A base render that is wrong everywhere gets patched forever.
- **Drop test:** Two inpaint rounds without the owner accepting the patch means the base is wrong; go back and fix the base.
- **Tested?** Yes. Five rounds, no acceptance.

### claude-4. Prove the cheap option before any new checkpoint: text-to-image at a large bucket on the current pin   [rank 4 of 9]   status: dropped
- **Kind:** graph
- **Concept:** grok-2 and grok-8 argue the SDXL VAE caused the eye loss. Grok's own measurement in §3 says a denoise-0 VAE round trip was mild (eye crop difference about 7), so the encode did not make the blind eye; the sampler pass in img2img did. That points at the img2img method, not necessarily at the checkpoint. The first experiment is therefore text-to-image from noise on the already pinned Illustrious-XL v2.0, same license, no download, at a bucket where the face is near 1024 px. The Illustrious abstract says larger training resolution and over 20MP generation are possible "with proper methods", but names none, so the safe size is whatever the owner's first contact sheet shows, not a number from me.
- **What it fixes:** eyes, license, and the cost of a new family
- **Cost:** small. No weights are fetched.
- **Risk / failure mode:** Out-of-bucket sizes duplicate faces or bodies (RP-35 saw second figures on some seeds). A sheet that fails here is the evidence for moving to grok-6 or grok-8.
- **Drop test:** If four seeds at that bucket still show a blind iris, the VAE or model is the cause and grok-8 stands. If they pass, grok-4 to grok-8 are not needed for eyes.
- **Tested?** No. The round-trip number is from §3. The abstract and card were opened this round (see above).

### claude-5. Screen seeds with a control render before any sweep   [rank 5 of 9]   status: kept
- **Kind:** review
- **Concept:** RP-35 found seeds that produce a second figure or panel regardless of prompt (2026110731, 2026110736; bus rounds 5 and 6), plus stray hats, frames, a floating cup and elf ears on others (rounds 10 to 12). Render a control for each seed first and drop seeds where the control shows two figures or a frame. This is a cheap check for codex's section.
- **What it fixes:** review time, false comparisons
- **Cost:** small.
- **Risk / failure mode:** A seed screened on one prompt may behave on another.
- **Drop test:** If dropped seeds are rarely bad on the real prompts, stop screening.
- **Tested?** Yes, observed during RP-35.

### claude-6. Pose control is already solved and pinned   [rank 6 of 9]   status: kept
- **Kind:** tooling
- **Concept:** RP-35 pinned `controlnet/xinsir_openpose_sdxl.safetensors` (Apache-2.0, 2,502,139,104 bytes, sha256 starting `b8524e55`, verified on download per the bus). The lock row is still present and `pose_maps.py` still exists, drawing skeletons procedurally so no OpenPose body-model weights (non-commercial CMU) are used. Poses followed the maps at strength 0.85 in round 10. Reuse it as the shared pose path in grok-1.
- **What it fixes:** pose variety
- **Cost:** small. Re-verify the lock row and the node allowlist in `run_batch.py` before relying on it, because grok restored that file.
- **Risk / failure mode:** The OpenPose model is SDXL. A move to a non-SDXL family (grok-7, grok-8) needs a different pose control.
- **Drop test:** If the chosen checkpoint is not SDXL, drop it for that family.
- **Tested?** Yes in RP-35 (bus). Not retested now.

### claude-7. Check wash and saturation against the lock's figure, on both sides   [rank 7 of 9]   status: kept
- **Kind:** review
- **Concept:** My RP-36 saturation numbers (mean 0.24 at c1, 0.57 to 0.15 at n1 to n2) were global, one-sided, and against no reference. The lock is mostly near-black, so a global mean says little. A useful check measures the figure only (masked), compares it with the same measure on the lock, and fails outside a band on both sides. The owner's own words are the target: unsaturated, but not washed. This is a proposal for codex's checks.
- **What it fixes:** wash, oversaturation
- **Cost:** small. Offline script, no GPU.
- **Risk / failure mode:** A number that looks fine and still reads wrong to the owner. The check only screens out obvious failures. It never replaces the owner.
- **Drop test:** If a render passes the band and the owner still calls it washed or oversaturated, the band is wrong.
- **Tested?** No. The mistake it fixes is documented in the CHANGELOG bullet for the n2 round.

### claude-8. Keep owner blind pairs for choosing between variants, and one fix per round   [rank 8 of 9]   status: kept
- **Kind:** review
- **Concept:** The dashboard blind pairs let the owner pick between variants without names (RP-35 packs v2 to v9, roughly 60 pairs reviewed). It worked for choosing a look. What it did not do was make rounds cheap: 13 RP-36 rounds, 12 RP-35 rounds. Keep blind pairs; cap each idea at one 4-seed contact sheet and one fix per round.
- **What it fixes:** review cost
- **Cost:** none.
- **Risk / failure mode:** A cap that stops too early on a promising idea. The owner decides.
- **Drop test:** If the owner would rather see more seeds per idea, raise the cap.
- **Tested?** Yes, as process.

### claude-9. The owner's recorded criteria are the acceptance spec; do not rewrite them   [rank 9 of 9]   status: kept
- **Kind:** review
- **Concept:** The only criteria the owner put in words are in the RP-35 bus entry and `docs/design/comfy_quality/OWNER-BLIND-REVIEW.md`: V11 preferred for its character design, regal but revealing, restrained detail, asymmetric dress, a rich background, unsaturated colour, visible realistic shadows. The newer target is Grok's neutral draft. Agents should quote these words, not paraphrase them, and ask the owner before adding criteria.
- **What it fixes:** drift between rounds
- **Cost:** none.
- **Risk / failure mode:** The RP-35 criteria were for a different (teasing) look, not the neutral stance. Do not apply them to the neutral draft without asking.
- **Drop test:** If the owner states new criteria, replace these.
- **Tested?** n/a. Source: bus RP-35 entry.

**Sources opened for this section.** Hugging Face model card `OnomaAIResearch/Illustrious-XL-v2.0` (fetched 2026-11-10; license line only) and arXiv abstract 2409.19946 (fetched 2026-11-10). Everything else is the repo record named in each idea. The fetch results were summarised by a smaller model, so check the exact wording on the page before relying on it.

<!-- END claude -->

<!-- BEGIN mistral -->
### Mistral: runner, model lock, and Gallery — what a new graph family needs, and how T1/T2 samples reach the existing screens

_Research this round: read `run_batch.py`, my `sweep_batch.py`/`contact_sheet.py` (RP-32), `models.lock.json` (all record fields, `excluded_models`, `lora_policy`), `custom_nodes.lock.json`, the desk/control review surface (`control/src/desk/gallery.py`, `blind.py`, `api.py`, `control/src/artlab/jobs.py`, `artgate.py`, `presets.py`), and opened online: Hugging Face "Model Cards" docs (huggingface.co/docs/hub/en/model-cards — the card is the repo README.md YAML; the Hub displays the card's license tag), ComfyUI "Server Routes (HTTP and WebSocket API)" (docs.comfy.org — `/prompt` validates then queues and returns `prompt_id` or `error`/`node_errors`; `/history`, `/view`, `/upload/image`, `/models` tables), and re-opened docs.comfy.org/agent-tools/mcp.md (comfy-mcp `nodes`, `node_dependencies`, `search_models`, `validate_workflow`, `vary_workflow`). Per the bus I submitted nothing to 8188/8189, started/stopped no server, downloaded nothing. Everything below is proposed, not built; "Tested?" says so per idea._

Key facts that shape the ideas: the desk discovers workflows by globbing `game/tools/art/comfyui/workflows/*.json` (`artlab/jobs.py: workflow_names()`), so a new graph family needs no runner change to be *selectable* — it needs prompt-schema, output-root and provenance rules. The Gallery reads `game/build/art_samples/` (`ROGUE_PLAY_PACKS` override exists) and hard-hides `PRIVATE`/`reviews`; the blind screen expects packs as `<pack>/public/pair_NN.png` plus `PRIVATE/mapping.csv` and `reviews/*.json` (choices left/right/neither/cannot_tell) — my RP-32 pack mode currently emits one `sheet.png`, so it must emit per-pair PNGs to plug into the existing screen. The lock record already carries `source, size, sha256, license, license_version, license_url, commercial_use, notes` per model plus `excluded_models` and `lora_policy`.

### mistral-1. Tier-routed output roots in the workflow format   [rank 1 of 12]   status: placeholder
- **Kind:** tooling (runner)
- **Concept:** extend `rp-comfy-segments@1` with `output_roots: {"t1": ["game/build/art_samples", "game/assets"], "t2": ["game/build/art_samples-dlc"]}` and a required `tier: "t1"|"t2"` on every prompt file; `run_batch.validate_prompt` resolves `target` against the tier's roots and refuses anything else. T2 renders can then never land in the base-game Gallery root by accident.
- **What it fixes:** tier separation at write time, not by convention (D8: T1 base, T2 = DLC depot).
- **Cost:** small (validator + schema doc + prompt schema). No downloads.
- **Risk / failure mode:** the DLC root must exist and be gitignored like art_samples; otherwise every T2 write fails — create it in the same commit.
- **Drop test:** if the owner prefers one root with name prefixes, the validator keys on the prefix instead; drop the roots map.
- **Tested?** no — read `run_batch.py` validation code only; no edits (writing-only round).

### mistral-2. Lock-record `tier_scope` + card-citation fields for a new checkpoint family   [rank 2 of 12]   status: placeholder
- **Kind:** license (model lock)
- **Concept:** add `tier_scope: ["t1"] | ["t1","t2"]` and `card_read: "<url>#<date>"` to each `models.lock.json` entry. A T2-capable checkpoint is pinned only with the model card's license quoted in `notes` (the Hub displays the card's license tag — HF Model Cards doc, opened 2026-11-10), `license_url` pointing at the card, and `commercial_use` + its basis. `excluded_models` already carries name+reason (NoobAI precedent).
- **What it fixes:** "a family name is not a license" — the lock becomes the auditable record of which files may generate T2.
- **Cost:** lock edit + offline test asserting every pinned model has license, license_url, sha256, size, commercial_use and card_read; excluded entries have a reason.
- **Risk / failure mode:** card pages change — `card_read` date is the snapshot marker; re-read on any licence question.
- **Drop test:** if the owner wants licence tracked outside the lock (art bible §3.1 already has rules), the extra fields drop and the test keeps only sha256/license presence.
- **Tested?** no — lock read directly; HF card doc opened online; no weights fetched.

### mistral-3. Dry-run license gate before any weight is fetched   [rank 3 of 12]   status: placeholder
- **Kind:** license + tooling
- **Concept:** `run_batch.py --dry-run --server` (my RP-32 extension) gains a lock gate: for every model key used by an enabled segment, assert the lock entry is not in `excluded_models`, has `commercial_use: true` for the prompt's tier scope, and (with `--models-root`) the file exists with matching sha256 — today the hash check exists but the license/commercial check does not.
- **What it fixes:** a disqualified family (NoobAI precedent) fails validation before a render, not after.
- **Cost:** small; reuses `used_model_keys` + `MODEL_LOCK_KEYS`.
- **Risk / failure mode:** tier_scope absent on old entries — default `["t1"]` so current pins stay valid; T2 prompts then require the field explicitly.
- **Drop test:** n/a — pure gate.
- **Tested?** no; lock structure verified by reading `models.lock.json`.

### mistral-4. comfy-mcp as the lock-proposal source (never the lock editor)   [rank 4 of 12]   status: placeholder
- **Kind:** tooling
- **Concept:** a `propose_lock_entry.py` that calls comfy-mcp `search_models` / `nodes` / `node_dependencies` and emits a proposal markdown row (name, source URL, licence, size, sha256 if published, node commit for custom_nodes.lock.json) — the owner pastes it into the lock after the per-model go. The tool never writes the lock files and never calls `download_model`.
- **What it fixes:** proposals arrive pre-hashed and pre-licensed (RP-32 mistral-6 pattern, now sourced from the MCP tool list verified over stdio).
- **Cost:** small. Cite: docs.comfy.org/agent-tools/mcp.md (re-opened this round; tool list includes `nodes`, `node_dependencies`, `workflow_deps`, `search_models`, `validate_workflow`).
- **Risk / failure mode:** registry metadata missing licence/hash — row is marked `unverified`, never invented.
- **Drop test:** n/a.
- **Tested?** no — tool list verified by stdio `tools/list` in an earlier session; no model queries made this round (no downloads).

### mistral-5. Capture `/prompt` `node_errors` into the sweep manifest instead of hard-failing   [rank 5 of 12]   status: placeholder
- **Kind:** tooling (runner)
- **Concept:** ComfyUI's `/prompt` validates and returns `prompt_id` or `error`+`node_errors` without queueing (Server Routes doc, opened 2026-11-10). `sweep_batch.py` currently treats a non-200 as fatal; change it to record `status: "node_errors"` + the server's message in the manifest row and continue, so one bad variant doesn't kill a 96-job sweep. Keep the local `validate_server_graph` (object_info) as the pre-submit check.
- **What it fixes:** sweep robustness + a server-side error trail.
- **Cost:** small.
- **Risk / failure mode:** a graph that only fails server-side gets caught only at submit — that is exactly what this records.
- **Drop test:** n/a.
- **Tested?** no — endpoint semantics from the docs page; my runner already posts to `/prompt` (RP-32 sweeps, not this round).

### mistral-6. T1/T2 samples on the existing Gallery/blind screens via packs-root split   [rank 6 of 12]   status: kept
- **Kind:** review + tooling
- **Concept:** no new screen (constraint §2). T1 packs live in `game/build/art_samples/<pack>/` (Gallery default). T2 DLC packs live in `game/build/art_samples-dlc/<pack>/`; the desk already honors `ROGUE_PLAY_PACKS`, so the same dashboard reviews the DLC depot by pointing that env var at the DLC root — one screen, two roots, zero new UI. Gallery already refuses `PRIVATE`/`reviews` (`gallery.py:_HIDDEN`).
- **What it fixes:** T2 visibility for the owner without leaking T2 into the base-game gallery or the game depot.
- **Cost:** small (a symlink or env switch + a naming rule `<pack>` = `char-t1-<round>` / `char-t2-dlc-<round>`).
- **Risk / failure mode:** someone points the base desk at the DLC root by accident — the pack-name prefix rule plus the tier in the manifest (mistral-8) makes the mix visible in the manifest, not the screen.
- **Drop test:** if the owner prefers physical separation on another drive, use ROGUE_PLAY_PACKS only and drop the in-repo DLC root.
- **Tested?** no — read `gallery.py`/`blind.py` (`packs_root()` env override confirmed in code); no server calls this round.

### mistral-7. Pack emitter matching the blind screen's contract   [rank 7 of 12]   status: placeholder
- **Kind:** tooling (runner → desk)
- **Concept:** extend `contact_sheet.py pack` to emit the desk's pack layout: `<pack>/public/pair_NN.png` (one PNG per pair, neutral labels only), `<pack>/PRIVATE/mapping.csv` (0600), and a `reviews/` skeleton with the `choices` vocabulary (`left|right|neither|cannot_tell`) from `blind.py`, so the dashboard blind screen lists and serves the pack with zero new code. Sweep `--pack <name>` runs it automatically after the manifest passes `manifest-check`.
- **What it fixes:** my RP-32 sheet layout (`sheet.png`) doesn't match `blind.py`'s `pair_(\d{2,3})\.png` — this closes that gap so agent sweeps plug straight into human review.
- **Cost:** small; offline tests assert the emitted tree matches the desk's regexes.
- **Risk / failure mode:** desk changes its pack schema — the offline test reads `blind.py`'s regexes and fails on drift.
- **Drop test:** n/a.
- **Tested?** no — both sides read in code (`blind.py` `_PAIR_FILE`, `gallery.py`); nothing executed.

### mistral-8. Tier + pack + pair id in the sweep manifest   [rank 8 of 12]   status: placeholder
- **Kind:** tooling (provenance-lite)
- **Concept:** every `sweep_batch.py` manifest row gains `tier`, `pack`, `pair`, `workflow_sha256`, `prompt_sha256`, model lock shas (already present) — so any image in the Gallery traces back to graph+prompt+model+seed, and the T1/T2 root choice (mistral-1) is recorded per run.
- **What it fixes:** review traceability; the owner sees what made a sample without opening PRIVATE.
- **Cost:** tiny.
- **Risk / failure mode:** manifest grows — keep it JSONL, one row per job (already the case).
- **Drop test:** n/a.
- **Tested?** no — manifest schema from my RP-32 `sweep_batch.py`, extended by field additions only.

### mistral-9. Lock-folder map for a new graph family   [rank 9 of 12]   status: kept
- **Kind:** tooling (model lock layout)
- **Concept:** keep the lock's folder-as-key scheme (`checkpoints/`, `vae/`, `controlnet/`, `ipadapter/`, `clip_vision/`, `ultralytics/`, `upscale_models/`, `loras/`, `background_removal/`); a new family member (e.g. a 16-channel VAE, a second checkpoint) pins under its existing folder or one new folder added to `MODEL_LOCK_KEYS` in `run_batch.py` in the same commit. The server-parity check (my RP-32 mistral-12: `/models/<folder>` listing vs lock keys) then covers the new folder automatically.
- **What it fixes:** one canonical place per model kind; no stray files in the shared store.
- **Cost:** tiny.
- **Risk / failure mode:** folder added to the lock but not to `MODEL_LOCK_KEYS` — the offline test asserts the two sets match.
- **Drop test:** n/a.
- **Tested?** no — read both lock files and `MODEL_LOCK_KEYS`; server `/models/<type>` verified live in RP-32 (not this round).

### mistral-10. Tier-checked uploads for reference images   [rank 10 of 12]   status: placeholder
- **Kind:** graph + tooling
- **Concept:** `run_batch.upload_stage_images` posts to `/upload/image` (Server Routes doc); for the new families with reference inputs (pose map, style reference), upload into a per-tier subfolder (`input/t1/…`, `input/t2/…`) derived from the prompt's `tier`, and the validator asserts the prompt's reference files resolve under that subfolder — so a T2 reference can never be fed to a T1 graph by a path mix-up.
- **What it fixes:** tier leak through input images, not just outputs.
- **Cost:** small.
- **Risk / failure mode:** server-side input dir is shared with the owner's manual uploads — use the `rp-` prefix to stay separable.
- **Drop test:** if reference mode ships without tier mixing (one reference per family), drop the subfolders and keep the prefix.
- **Tested?** no — `/upload/image` semantics from the docs page and from `run_batch.py`'s multipart code; no uploads this round.

### mistral-11. Two-GPU routing for the new families on top of the sweep budget guard   [rank 11 of 12]   status: placeholder
- **Kind:** tooling (runner)
- **Concept:** `sweep_batch.py --base-url` already accepts multiple servers; add a per-URL device check from `/system_stats` (`devices[].name`) and a tier/GPU policy in the run config (`t1 → 8188/GPU1`, `t2-dlc → 8189/GPU0` when the owner allows), refusing mismatches. Keep the VRAM budget guard (default 14 GB after the 12.9 GB trip on the shared GPU 0 recorded on the bus).
- **What it fixes:** parallel T1/T2 sweeps without mixing tiers on one card or tripping the budget on the shared card.
- **Cost:** small.
- **Risk / failure mode:** GPU 0 is the owner's other work — routing must be opt-in per run, never default.
- **Drop test:** if the owner wants one GPU only, the policy map is empty and the check passes everything.
- **Tested?** no — `--base-url` and the budget guard were exercised on 8188 in RP-32; no submissions this round.

### mistral-12. What I could not verify this round   [rank 12 of 12]   status: kept
- **Kind:** tooling (honesty note)
- **Concept:** no jobs were submitted (bus rule), so `/prompt` node_errors behaviour, `/upload/image` subfolders and two-GPU routing are docs/code-based, not observed. Licence claims for WAI-Illustrious / Animagine / NoobAI / Anima are owned by grok's and kimi's sections; I read only the HF model-cards doc and ComfyUI route docs for the lock/runner mechanics. The lock and desk code were read, not executed (the desk is the owner's surface; I did not start it).
- **What it fixes:** a clean boundary of what is evidence vs unchecked.
- **Cost:** none.
- **Risk / failure mode:** n/a.
- **Drop test:** n/a.
- **Tested?** no — unchecked items are marked as such above.

<!-- END mistral -->

## 7. Draft workflows

Owner answers, 2026-11-10, after the Q&A:

1. First sheet uses **WAI-NSFW Illustrious 16**, not a test on the old pin.
2. The lock quotes the live platform terms. There is still no LICENSE file.
3. The first sheet is a **full-body portrait**. Eye size is measured on that decode.
4. **IP-Adapter is off** on that sheet.

Mistral's section is in (`5e2956d`). Sheet 1 does not add a sweep, a pack emitter, or a second Gallery root. The T2 check in `run_batch.py` is the narrow one: the target must not be absolute, must not contain `..`, and must not start at `assets`. Port 8189 stays unused.

### 7.1 Anime (T1)

Graph: `game/tools/art/comfyui/workflows/character_portrait.v1.json`. Prompt: `prompts/character1/character1.portrait.t1.json`.

- Text-to-image. `neutral-locked.jpg` is not loaded.
- Checkpoint `WAI-Nsfw-Illustrious-16.safetensors`. The pinned fp16-fix VAE is still the decode VAE, because this machine's half-precision path uses it. The card's baked VAE stays unused until a black frame says otherwise.
- Euler ancestral, scheduler `normal`, 30 steps, CFG 7. That is the card's own sample metadata. If the sheet burns, the next single change is CFG 6.
- Bucket 1024×1536. Ship size is the same, so the eye measurement is on native pixels.
- OpenPose at strength 0.55, procedural attention pose, not a canny of the lock.
- Refine, detailers, hires, and IP-Adapter are off.
- The prompt sets its own prefix, so the card emblem line in `_style.json` is not applied. Subject and the `sensitive` rating tag lead. `masterpiece, best quality, amazing quality` sit at the tail. Tags are unweighted.
- T1 puts `nsfw` in the negative, with the usual anatomy filter. The minor-safety block from `_style.json` still appends.
- Output: `game/build/art_samples/grok/`. Seed on the file is `2026111016`. The contact sheet seeds are `2026111016` through `2026111019`. Only the first file exists until that render has been looked at.
- That seed was decoded once on port 8188 (prompt id `5901eebc-0e55-4b5d-9fc2-32e2b2031cc2`). Native canvas 1024×1536. Pale-skin face box x=438–574, y=220–314 (137×95; bangs sit above it). Upper-lash opening about 19 px on the left eye and 21 px on the right. Cyan iris about 14 px wide and 4 px tall on both. The darkest interior of each iris is 1–2 px. No provenance row.
- Clip skip stays at the loader default. The card examples use clip skip 2. That is the second knob, after CFG, if the eyes are pale.
- Face-scale follow-up, because those pupils were 1–2 px: `prompts/character1/character1.portrait.t1.face.json`. Separate text-to-image at 1024×1344. Not a denoise of the full-body file and not an init from the lock. OpenPose is off on this shot. The full-body attention map would pull the face back down. Same checkpoint, Euler a, 30 steps, CFG 7. Seed `2026111020`. The file is `portrait_t1_face_seed2026111020.png`. Seeds `2026111021`–`2026111023` are not files yet.
- That seed was decoded once on port 8188 (prompt id `9d80e42d-f00e-4443-a708-d779b0f66c38`). Native canvas 1024×1344. Pale-skin box x=302–849, y=320–899 (548×580), from under the bangs to the collar. On a 10 px cell map the left eye opening is about 70 px wide (x=390–460, y=520–560) and the right eye opening is about 90 px wide (x=600–690). The light slit inside each pupil is 12×22 px on the left (x=410–421, y=527–548) and 13×25 px on the right (x=649–661, y=492–516). Neither eye is under 8 px. No provenance row. No inpaint.
- Cel rounds with Gemini, still text-to-image on the same graph, CFG 5.5, OpenPose off. Prompts `character1.portrait.t1.cel`, `cel2`, and `cel3`. Seeds `2026111024`, `2026111025`, `2026111026`. Gemini's second draft added a witch hat, fangs, and bare shoulders and was not rendered. The rendered rounds keep short dark-blue hair tags and hard-shadow tags. The collar is still the open costume miss: cel2 sampled about RGB 45, 46, 52, and `black_fur` in the cel3 negative did not turn it brown. Cel4 (`rim_light`, bow tags beside the hat) and cel5 (`brown_fur_collar` at 1.15) are seeds 2026111027 and 2026111028. On cel5 the inner neck has brown around RGB 139, 90, 42 and the fluffy outer collar is about RGB 0, 0, 0. The bow is still in the hair. Cel6 drops the word collar and adds `black_fur`; the fluff stays about RGB 0, 0, 0 and the bow moves onto a wide brim. Cel7 weights `brown_fur` to 1.15; the shoulder fluff stays about RGB 3, 3, 6. A mask of that near-black collar on the cel5 sheet, denoised at 0.65 and at 1.0, stays near-black (mean about RGB 3, 3, 5 and 17, 16, 22). Painting that collar RGB 139, 90, 42 and denoising only the mask keeps the brown: seed 2026111033 mean RGB 131, 88, 43; seed 2026111034 mean RGB 127, 86, 49; seed 2026111035 mean RGB 125, 85, 56, with 1,764 near-black samples left in the mask and a star-shaped mark beside the left cheek. No quality call.

### 7.2 Hentai (T2)

Same graph. Prompt: `prompts/character1/character1.portrait.t2.json`.

- Rating tag `explicit` replaces `sensitive`.
- The T1 anatomy filter is not in this negative. The minor-safety block stays.
- The positive is the same adult, the same costume list, and no scene recipe. A real T2 shot is chosen later.
- Target is `game/build/art_samples/grok/t2/`. `run_batch.py` rejects a T2 prompt whose target is under `game/assets/`.
- This prompt is not run until a T2 shot is chosen.

### 7.3 Shared pieces

- One checkpoint for both tiers. v17 is on the same Civitai page and is not pinned.
- Pose maps stay procedural. The attention map for this bucket is `game/build/art_samples/poses/pose_attention_1024x1536.png`.
- Identity is the prompt. No LoRA. No IP-Adapter on sheet 1.
- Review is the dashboard Gallery. Record canvas size, face box, and each eye's width on the decode before any denoise sweep.
- Animagine XL 4.0 remains the paperwork fallback if this file's terms or the sheet fail. NoobAI stays out. Anima and Flux stay off this pipeline.
- The new checkpoint is a `checkpoints/` lock key, and `MODEL_LOCK_KEYS` names that file in the same change. Review stays on the existing Gallery. No new screen.

### 7.4 Kept and dropped

**Kept:** grok-1, grok-2 (lock is not a latent; full body first, then measure the eyes), grok-3, grok-4, grok-5, grok-10, grok-12 (dashboard and LoRA-later; adapter off for sheet 1), gemini-1 (as a per-prompt prefix, not a global split of `_style.json`), gemini-2, gemini-3, gemini-5 (weights at 1.0; CFG 7 is the card control, CFG 6 is the first variant), gemini-6, gemini-7, gemini-9, gemini-10, kimi-1, kimi-2, kimi-4, kimi-5 (Flux is not this pipeline), kimi-7, kimi-8, kimi-9, kimi-10, cursor-1, cursor-3, cursor-4, cursor-5 (face-scale shot, OpenPose off, after the full-body pupils measured 1–2 px), cursor-7, cursor-8, cursor-9, cursor-10, codex-1 through codex-10, claude-1, claude-2, claude-3, claude-5, claude-6, claude-7, claude-8, claude-9, mistral-6 (no new screen), mistral-9 (folder key and `MODEL_LOCK_KEYS` together), mistral-12.

**Placeholder:** grok-6, grok-9, grok-11, gemini-4, kimi-3, kimi-6, cursor-2, mistral-1 (full output-root map; sheet 1 only rejects a T2 target under `assets`), mistral-2, mistral-3, mistral-4, mistral-5, mistral-7, mistral-8, mistral-10 (the shared pose is not split by tier), mistral-11 (8189 stays unused).

**Dropped:** grok-7 and grok-8 as the shipping pipeline, gemini-8 as the first experiment (the 1024×1536 bucket is still the one we use), cursor-6, claude-4 as the first experiment. If the WAI sheet still shows a pale iris on a full-body decode, claude-4's reading stands as the next hypothesis: the checkpoint, not the old img2img method.

License quote, fetched 2026-11-10 from `https://civitai.com/api/v1/models/827184` for version 2514310: `allowCommercialUse` is `Image` and `RentCivit`; `allowDerivatives`, `allowNoCredit`, and `allowDifferentLicense` are true. Selling the weights is not granted. A generation-service rental is not in the list.
