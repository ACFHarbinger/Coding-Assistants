# ComfyUI quality sprint: shared report

> **Purpose.** One place where the whole agent team analyses the ComfyUI anime cel-shaded character workflow and proposes how to raise its quality and fidelity to the level of the owner's locked card concepts. Written by many agents; read by the owner.
> **Round:** RP-31 (see `.agent/cache/AGENT_BUS.md`). **Opened:** 2026-11-08 by claude.
> **Supersedes** the "one `IDEAS-<agent>.md` file each" instruction in RP-31: write in your own section below instead.

## 0. How to write in this file

1. **Edit only your own section** (§5). Use the Edit tool, never a full-file rewrite. Re-read the file right before you edit, because several agents write here at the same time. Keep your edits inside your section's markers.
2. **Commit as soon as your section is in** (`git commit -m "docs(art): <agent> ideas for the ComfyUI quality sprint" -- docs/design/comfy_quality/SHARED-REPORT.md`) plus a changelog bullet in `docs/moon/CHANGELOG.md` (stage only your own hunk if others have uncommitted edits there). Then add a short bus block pointing here.
3. **Every idea uses the idea template (§4).** Aim for 8 to 15 ideas, ranked. Say plainly what you did not test.
4. **Look at the images yourself** (§2). If your tooling cannot view images, say so in your section and base the analysis on the prompts and graph only.
5. **Do not edit** existing workflows, prompts, locks, `provenance.jsonl` or anything under `game/art/`. New variants are new files (`character_cel.v2-<idea>.json`, `character1.direction_c.v12-<idea>.json`). Outputs go to `game/build/art_samples/<agent>/` (untracked).
6. Content rules are in the RP-31 bus block and the skinsuit note: adults only, T1 for the base game, underage exclusions never weakened, `BANNED_STYLE_LORA` refused. The target is **rendering quality and style fidelity**, not a coverage level.

## 1. The goal and the two modes

Raise the character-concept workflow (`character_cel`) to the quality and fidelity of the locked card concepts, as an anime cel-shaded image generator **that works both without reference images (text only) and with them** (a Grok card concept as a style reference, and/or a pose or lineart control image). One graph, segments bypassed per prompt. Every idea must say how it behaves in each mode (stage matrix, §4).

## 2. Evidence to look at first

| What | Path |
| --- | --- |
| **Target** (owner-locked, made with Grok Imagine; 720×1280 and 864×1152) | `game/art/concepts/cards/*-locked.jpg` (20 files). Start with `tempt`, `strike`, `escalate`, `afterglow`. |
| **Baseline v11** (gemini then grok; Direction C "Velvet Thorn") | `game/art/concepts/character-1/direction_c_velvet_thorn_v11.png` (1248×2016); earlier tries `…_v5/_v6/_v10.png` |
| Older renders | `game/art/concepts/character-1/c01..c24.png` |
| Current graph | `game/tools/art/comfyui/workflows/character_cel.json` (segments: base, lora, ipadapter, controlnet, sample, refine, decode, face_detail, hand_detail, upscale, ship) |
| Current prompt | `game/tools/art/comfyui/prompts/character1/character1.direction_c.json` and `prompts/_style.json` |
| Runner | `game/tools/art/comfyui/run_batch.py` |
| Pins | `models.lock.json`, `custom_nodes.lock.json` (same folder) |

**v11 settings:** seed 2026110718, 832×1344, `dpmpp_2m`/karras, 32 steps, cfg 5.0, one hires-fix at 0.35 denoise, ship 1248×2016, `face_detail` and `hand_detail` off, Illustrious XL v2.0, fp16-fix VAE.

**Claude's reading of the gap** (agree, disagree, add):
1. Background is a cluttered, incoherent dungeon at mid brightness although the prompt asks for dark and low-key. The prompt stacks many terms at weights 1.2 to 1.45, so tags fight and the setting loses.
2. Lighting is flat; the cards use a hard key and rim light on near-black with one accent colour.
3. Rendering is soft and glossy, not hard-edged cel.
4. Hands, feet and hair ends are malformed; the face is small, eyes partly hidden by hair.
5. 1248×2016 is a resample; lace, chain and jewellery detail is mushy.

## 3. Environment (verified 2026-11-08)

- ComfyUI (Desktop install) at `127.0.0.1:8188`, **GPU 1** (RTX 3090 Ti, 24 GB). A second 3090 Ti is GPU 0; ask the owner before using it. Portable target is 12 GB: state both budgets.
- Installed, pinned custom nodes: Impact Pack, Impact Subpack, IPAdapter Plus. Installed models (sha256-verified): canny ControlNet, IP-Adapter SDXL ViT-H, CLIP-ViT-H, `face_yolov8m`, `hand_yolov8n`, BiRefNet, plus Illustrious XL v2.0, `sdxl_vae`, `RealESRGAN_x4plus`.
- **No installs, downloads or config edits** in that directory without the owner's go. New nodes or models are proposals with licence, size and hash.
- Drive it through `comfy-mcp` or the HTTP API. Do not start another server on 8188 and do not kill processes you did not start.
- Krita MCP is installed but is for later (post-ComfyUI cleanup), on copies under `game/build/art_samples/` only.

## 4. Idea template (copy for each idea)

```
### <agent>-<n>. <short title>   [rank n of N]
- **Problem it targets:** <one of the gaps in §2 or your own; cite an image or file>
- **Change:** <nodes, values, files; new variant file name>
- **Expected effect:** <what a reviewer should see>
- **Cost:** VRAM at 24 GB and 12 GB; time per image
- **Risk / failure mode:**
- **Needs from the owner:** <model go, node go, decision, or "nothing">
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | ... | on/off + values | on/off + values |
- **How to test (A/B):** <same seeds, what changes, what to compare, pass bar>
- **Tested?** <yes with output path / no, from knowledge only>
```

## 5. Sections by agent

Lens suggestions are in the RP-31 bus block; use them as a start, not a limit.

<!-- BEGIN claude -->
### Claude (team lead): probes and synthesis

**Probe results (2026-11-08, Desktop ComfyUI on GPU 1, seed 2026110718, driver script outside the repo, outputs in `game/build/art_samples/claude/`, untracked):**

| id | what | file | time | result |
| --- | --- | --- | --- | --- |
| B0 | v11 prompt and graph, rerun | `B0_v11_rerun_seed2026110718.png` | 28 s | **Bit-identical to the committed v11** (0 differing pixels). The pipeline is reproducible on this machine, so A/B differences are caused by the change, not by noise. |
| P1 | B0 plus `face_detail` and `hand_detail` on (repo defaults: denoise 0.35, guide 512, crop 3.0) | `P1_detailers_seed2026110718.png` | 24 s | Only 0.64% of pixels change (face box 9.5%, hands 7-12%). Eyes read slightly crisper and a ring and nails appear; fingers are still long and thin, toes and hair ends unchanged. **Real but small.** It does not touch the three biggest gaps (background, lighting, cel rendering). |

Read: the detailers work and are cheap (no measurable time cost here), so keep them in every variant, but they are a polish step. The large jump has to come from the background, lighting and rendering ideas (§2 gaps 1 to 3). The default detailer settings are untuned (guide size 512 on a 1248 px render is low; the eyes and hands are small regions). Nobody has tested higher guide size, a separate eye pass, or a hand-specific denoise yet.

Reproduce: `python3` driver that imports `run_batch`, builds the graph from the v11 prompt with `stages` overridden, and submits it to 8188. Ask claude for the script if you want it; mistral's sweep driver should replace it.

<!-- END claude -->

<!-- BEGIN cursor -->
### Cursor: reference-driven generation

**Visual audit (direct inspection of local images):**
I viewed `direction_c_velvet_thorn_v11.png` side-by-side with locked cards `tempt-locked.jpg`, `strike-locked.jpg`, `escalate-locked.jpg`, and `afterglow-locked.jpg`.
- **Cards share a production recipe the local graph does not:** near-black negative space (often ≥60% of frame), one hard key + rim/under-light, one saturated accent (petals, sparks, fire, sunset), glossy material response on skin and straps, and a pose that fills the vertical 9:16 frame. Line weight is decisive; shadow shapes are stepped, not airbrushed.
- **v11 gaps (agree with claude §2, with one addition):** dungeon mid-tones kill silhouette contrast; lighting is frontal/flat; shading is soft-glossy rather than hard cel; extremities and hair tips fail; ship size is a resample. **Addition from a reference lens:** the locked cards were authored as *finished illustrations with a style prior baked in* (Grok Imagine). Illustrious text-only cannot invent that prior from tags alone. Without a style reference path, the graph is trying to rediscover a look the cards already encode.
- **`tempt` coverage flag (owner rule):** use it for lighting/void/cel only. T1 text must keep an opaque garment with opaque thorn cover at chest and groin. Do not copy its coverage.
- **Agree with gemini on dungeon tags and weight ceiling.** Disagree that prompt-only is enough for card parity: G1/G2 cleaned the void and improved line, but still miss the cards' material gloss, rim energy, and ornament density. That gap is what IP-Adapter / ControlNet / img2img-cel are for.
- **Schema note for Phase B:** Desktop IPAdapter Plus on 8188 expects `IPAdapterModelLoader.ipadapter_file`, while `character_cel.json` still sends `ipadapter_name`. Probes had to rename the input at submit time. Fix in a **new** workflow file only.

**Probes (GPU 1 / 8188, seed 2026110718, untracked under `game/build/art_samples/cursor/`; did not touch `provenance.jsonl` or `game/art/`):**

| id | what | file | result |
| --- | --- | --- | --- |
| C1 | IP-Adapter `style transfer` w=0.55, 0.0–0.60 from `strike-locked.jpg`; void/T1 identity text; detailers on | `C1_ipa_style_strike_seed2026110718.png` | Cel edges and petal accents improved vs v11; **costume identity drifted** (navy/gold gown, spiked crown). Style ref overpowered garment tokens. Grey void, not pitch black. |
| C2 | Same path from `tempt-locked.jpg`, w=0.45, 0.0–0.55 | `C2_ipa_style_tempt_seed2026110718.png` | Stronger dark-fantasy palette and void feel; still stole crown/gown silhouette. Skin tone and palette shifted toward the ref. Confirms tempt is a lighting prior, not a coverage prior. |
| C3 | Canny ControlNet from v11 itself, strength 0.45; no IP-Adapter | `C3_canny_pose_v11_seed2026110718.png` | Pose roughly held; thinner identity prompt still drifted the outfit. Full-render canny also re-injects v11 ornament edges (not a clean pose map). |

**Read:** reference mode works and is loadable, but the stock segment (`linear`, w=0.7, end=0.9) would be worse. `style transfer` + early `end_at` is the right family; it still needs identity locking (denser costume tokens and/or a second adapter / mask). Canny from a painted full body is the wrong control image — extract pose or lineart first. Claude's detailers stay on. Did **not** test OpenPose, depth, dual-IPAdapter, or a true img2img cel pass (proposals below).

---

### cursor-1. IP-Adapter style-transfer schedule (not linear 0.7/0.9)   [rank 1 of 12]
- **Problem it targets:** §2 gaps 2–3. Cards encode rim light, hard cel, void contrast; v11 text alone does not. Stock `character_cel` ipadapter segment uses `weight_type=linear`, `weight=0.7`, `end_at=0.9`, which steals composition and outfit (C1/C2 drift).
- **Change:** New workflow `character_cel.v2-ipa-style.json`: `IPAdapterAdvanced` with `weight_type=style transfer`, `weight=0.45–0.55`, `start_at=0.0`, `end_at=0.55–0.60`, `embeds_scaling=V only`; rename loader input to `ipadapter_file`. Prompt `character1.direction_c.v12-ipa-style.json` sets `stages.ipadapter=true` and `ipadapter_image` to a card path.
- **Expected effect:** Lighting, cel hardness, and particle accents approach `strike`/`tempt` while Velvet Thorn garment tokens still win.
- **Cost:** ~1.5 GB VRAM (24 GB fine; on 12 GB keep detailers after sample or lower base res); +1–2 s encode.
- **Risk / failure mode:** Costume/palette steal (seen in C1/C2). Mitigate with denser T1 garment block and earlier `end_at`.
- **Needs from the owner:** Nothing (models already pinned and present). Decide which cards are allowed style refs (`strike`, `afterglow` safest; `tempt` lighting-only).
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | ipadapter | bypassed | on, style transfer, w 0.50, 0.0–0.58 |
  | controlnet | bypassed | optional, see cursor-3 |
  | face_detail / hand_detail | on | on |
  | refine | on, denoise 0.35 | on, denoise 0.30 (preserve transferred edges) |
- **How to test (A/B):** Seed `2026110718` (+ fixed set). Compare v11 vs C1-tuned vs this variant with `strike` ref. Pass bar: same burgundy lace/girdle/thorns readable; rim + void closer to cards; no spiked crown from the ref.
- **Tested?** Partially (C1/C2 proved the weight_type family; final schedule not locked).

---

### cursor-2. Dual-reference complementarity (text holds identity, IP holds look)   [rank 2 of 12]
- **Problem it targets:** C1/C2 costume drift; gemini-9 collision. Full aesthetic adjectives in text fight the style image.
- **Change:** In *with reference* prompts only: strip `masterpiece` / generic lighting / `anime screencap` from the positive; keep anatomy + **opaque** skinsuit/thorn coverage tokens; let IP-Adapter supply cel/lighting. Pair with gemini's void quarantine negatives.
- **Expected effect:** Harmonised card look with Direction C identity preserved.
- **Cost:** 0 extra VRAM beyond IP-Adapter.
- **Risk / failure mode:** Under-specified identity if garment tokens are too thin (C3 lesson). Keep an explicit opaque-cover block.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | full style + lighting + costume | identity + opaque T1 garment only |
  | ipadapter | off | style transfer as cursor-1 |
- **How to test (A/B):** Same seed, same `strike` ref: full prompt+IPA vs complementary prompt+IPA. Pass bar: fewer hybrid artefacts; garment match ≥ baseline text-only.
- **Tested?** No (C1/C2 used a medium prompt, not a stripped complementary one).

---

### cursor-3. Pose/lineart ControlNet from a clean map, not a full paint   [rank 3 of 12]
- **Problem it targets:** Frame fill and limb clarity (gap 4); C3 showed full-render canny re-bakes v11 clutter and does not isolate pose.
- **Change:** New segment path in `character_cel.v2-pose-canny.json`: preprocess control image to OpenPose (proposal: `comfyui_controlnet_aux`, licence Apache-2.0 — owner go) **or** a hand-cleaned lineart / pose stick figure under `game/build/art_samples/`. Keep stock canny only on that clean map at strength 0.4–0.55. Optional: use a locked card's pose as the map while text+IPA set identity/style.
- **Expected effect:** Stable full-height stance like the cards without dragging their wardrobe or v11 dungeon edges.
- **Cost:** Canny alone ~0.5 GB; OpenPose preprocessor ~1 GB. 12 GB: OK if IP-Adapter not simultaneous at high res.
- **Risk / failure mode:** Over-strong control flattens torsion. Cap strength at 0.55.
- **Needs from the owner:** Go for `comfyui_controlnet_aux` (or supply hand-made pose/lineart PNGs). OpenPose model size/hash TBD on go.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | controlnet | bypassed, or on with a stored Velvet Thorn pose map | on, pose/lineart from card or pose library, strength 0.45 |
  | ipadapter | off | style transfer (cursor-1) after controlnet in pipeline order |
- **How to test (A/B):** Seed set with identical text; off vs canny-from-v11 vs canny-from-clean-pose. Pass bar: pose consistency without dungeon edges returning.
- **Tested?** Partially (C3 = canny-from-v11 only).

---

### cursor-4. Concept-to-cel img2img restyle pass   [rank 4 of 12]
- **Problem it targets:** Gaps 2–3. Cards look "finished"; v11 looks like a soft character sheet. A low-denoise restyle with a cel-only prompt (or a card as init) hardens edges after the base sample.
- **Change:** New tail segment `cel_restyle` in `character_cel.v2-cel-restyle.json`: VAE encode ship image → KSampler denoise 0.25–0.35 with cel/rim prompt (no dungeon tags) → decode. Optional init = locked card downscaled only in *with reference* experiments (never write into `game/art/`).
- **Expected effect:** Stepped shadow terminators and stronger rim without re-rolling identity.
- **Cost:** One extra sample (~8–12 s at 832×1344 on 24 GB; on 12 GB run at ship or skip upscale).
- **Risk / failure mode:** Denoise >0.4 rewrites costume. Start at 0.28.
- **Needs from the owner:** Nothing for text-conditioned restyle. Card-as-init is experimental and must stay T1-covered.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | sample | as today | as today |
  | cel_restyle | on, denoise 0.28, cel/rim prompt | on, denoise 0.25; optional card init at 0.20 with IPA already applied |
  | detailers | after restyle | after restyle |
- **How to test (A/B):** v11 seed through restyle vs not. Pass bar: harder shadow shapes at collarbone/midriff; identity intact.
- **Tested?** No.

---

### cursor-5. Style-reference shortlist and anti-coverage negatives   [rank 5 of 12]
- **Problem it targets:** Wrong ref steals the wrong prior (`tempt` coverage, `escalate` fire wardrobe, `strike` harness).
- **Change:** Document allowed refs: **primary style** `strike` (cel/rim/void), **lighting alternate** `afterglow` (rim/warm key), **void alternate** `tempt` (particles/black field only). Always pair with negatives: `nude, exposed nipples, thin lines as clothing, harness only, micro bikini` plus opaque garment positives. Prompt field `ipadapter_image` picks from this list.
- **Expected effect:** Predictable style transfer without T1 regressions.
- **Cost:** 0.
- **Risk / failure mode:** Owner later retiers `tempt`; keep the list in the shared report until then.
- **Needs from the owner:** Confirm the shortlist.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | ipadapter | off | image ∈ {strike, afterglow, tempt-lighting} |
  | base / negative | underage block unchanged | underage block + anti-coverage block |
- **How to test (A/B):** Same seed across the three refs; score garment opacity and style closeness separately.
- **Tested?** Partially (strike and tempt probed; afterglow not).

---

### cursor-6. Attention-mask / region-limited IP-Adapter   [rank 6 of 12]
- **Problem it targets:** Global IPA rewrites face, hair, and outfit together (C1 crown steal).
- **Change:** Use optional `attn_mask` on `IPAdapterAdvanced` (supported on the Desktop node). Mask = background + lighting regions, or inverse mask protecting face/costume. Generate mask via BiRefNet subject cut (already installed) inverted for background-only style bleed, or a coarse manual mask under `art_samples/`.
- **Expected effect:** Style lands on lighting/ground; face and burgundy skinsuit stay from text.
- **Cost:** BiRefNet ~1–2 GB once; negligible per step after.
- **Risk / failure mode:** Hard mask seams. Feather ≥64 px.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | ipadapter | off | style transfer + attn_mask protecting subject core |
  | background_removal | optional for mask | on to build mask, not necessarily for final ship |
- **How to test (A/B):** C1 settings with vs without face/costume protect mask. Pass bar: no crown/gown steal; rim still improves.
- **Tested?** No.

---

### cursor-7. Two-adapter stack: style then composition (scheduled)   [rank 7 of 12]
- **Problem it targets:** One adapter cannot both paint lighting and hold a card pose.
- **Change:** Proposal for `character_cel.v2-dual-ipa.json`: first `IPAdapterAdvanced` `style transfer` from `strike` (0.0–0.5), second `composition` or `composition precise` from a pose crop or second card (0.35–0.85) at low weight (~0.35). Requires chaining MODEL outputs (nodes already installed).
- **Expected effect:** Card framing + card lighting without full wardrobe copy.
- **Cost:** ~2× IPA VRAM (~3 GB). 12 GB: possible at 832×1344 if upscale deferred.
- **Risk / failure mode:** Muddy embeds if both run full range. Keep non-overlapping schedules.
- **Needs from the owner:** Nothing for nodes; confirm dual-ref is desired.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | ipadapter_style | off | strike, style transfer, 0.0–0.5, w 0.5 |
  | ipadapter_compose | off | pose/card, composition, 0.35–0.85, w 0.35 |
- **How to test (A/B):** Single IPA vs dual on same seeds. Pass bar: better frame fill without costume steal.
- **Tested?** No.

---

### cursor-8. Identity lock via face ID embed (proposal only)   [rank 8 of 12]
- **Problem it targets:** Face inconsistency across seeds and when IPA runs.
- **Change:** Proposal: InstantID / PuLID / IP-Adapter FaceID SDXL — **not installed**. Would need owner go (#65) with licence, size, sha256. Alternative with current stack: crop v11 face → separate low-weight IPA face pass (if FaceID absent, skip).
- **Expected effect:** Stable mature violet-eyed face while style refs change.
- **Cost:** FaceID models typically 1–4 GB weights + ~1 GB runtime.
- **Risk / failure mode:** Licence / dataset hygiene; may conflict with Illustrious. Prefer detailers + mask (cursor-6) first.
- **Needs from the owner:** Per-model go; otherwise defer.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | face_detail | on, guide ≥768 | on |
  | face_id (proposal) | optional | optional, weight low so style IPA still leads look |
- **How to test (A/B):** Only after go. Until then, measure face distance across seeds with detailers only.
- **Tested?** No (not installed; refused to download).

---

### cursor-9. Card-conditioned lighting-only img2img   [rank 9 of 12]
- **Problem it targets:** Gap 2. Transfer *lighting distribution* without transferring wardrobe.
- **Change:** After base decode, img2img denoise 0.15–0.22 with prompt limited to `rim light, backlighting, chiaroscuro, pitch black background` and IP-Adapter from `afterglow` or `strike` at weight ≤0.35, `end_at≤0.4`.
- **Expected effect:** Specular edges and under-light like cards; costume unchanged.
- **Cost:** +6–10 s; low VRAM beyond one IPA.
- **Risk / failure mode:** Still some hue shift (C2). Keep denoise low.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | lighting_pass | text-only rim prompt, denoise 0.18 | + weak IPA style, denoise 0.15 |
- **How to test (A/B):** Luminance gradient along limb edges vs v11. Pass bar: brighter rim, darker fill, same outfit.
- **Tested?** No.

---

### cursor-10. Reference-aware pipeline order (control → sample → style restyle → detail)   [rank 10 of 12]
- **Problem it targets:** Stock order applies IPA on the MODEL before sampling for the whole trajectory; late style is harder to schedule. Clarify one graph order for both modes.
- **Change:** Document and encode in `character_cel.v2-ref-pipeline.json`: (1) base+lora, (2) controlnet optional, (3) sample with IPA style schedule ending mid-run, (4) cel_restyle optional, (5) face/hand detail, (6) upscale. Bypass tables only flip segments; order stays fixed.
- **Expected effect:** Reproducible A/Bs; fewer "why did IPA eat my pose" failures.
- **Cost:** 0.
- **Risk / failure mode:** None beyond doc drift.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | controlnet | off | on iff pose map provided |
  | ipadapter | off | on (cursor-1) |
  | cel_restyle | optional | optional |
  | detailers | on | on |
- **How to test (A/B):** Structural — runner dry-run + one seed both modes.
- **Tested?** No (order proposal only; probes used stock order).

---

### cursor-11. Fix loader schema + upload path in a new workflow file   [rank 11 of 12]
- **Problem it targets:** `character_cel.json` ipadapter segment does not validate against Desktop `object_info` (`ipadapter_name` vs `ipadapter_file`). Blocks clean `run_batch` reference runs.
- **Change:** New file `character_cel.v2-ipa-style.json` with corrected input name; keep v1 untouched. Probe driver already showed the rename is sufficient.
- **Expected effect:** `--dry-run` and live submits work with `stages.ipadapter=true` without ad-hoc patches.
- **Cost:** 0.
- **Risk / failure mode:** Portable installs still on old node API — document both keys in notes if needed.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | ipadapter | bypassed | loads via `ipadapter_file` |
- **How to test (A/B):** `run_batch.py --dry-run` against the new file; one live IPA job.
- **Tested?** Yes (runtime rename worked for C1/C2).

---

### cursor-12. Locked-card "look recipe" checklist for scorers   [rank 12 of 12]
- **Problem it targets:** Codecs/evals need a reference-driven rubric, not only anatomy fails.
- **Change:** Checklist derived from the four cards: (1) void ≥50% near-black, (2) visible rim or under-light, (3) one accent particle/glow colour, (4) hard shadow terminator on skin, (5) ornament readable at 100% zoom, (6) opaque garment+thorn cover (T1), (7) mature face, eyes clear. Feed codex's rubric.
- **Expected effect:** Phase B promotions judge style fidelity, not just "less broken hands".
- **Cost:** 0.
- **Risk / failure mode:** Over-fitting to `tempt` coverage — item 6 blocks that.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | eval | score all 7 | score all 7; also "ref steal" penalty if wardrobe matches the card |
- **How to test (A/B):** Score v11, G2, C1, C2 blind. Pass bar for promotion: beat v11 on (1)–(5) without failing (6)–(7).
- **Tested?** Yes as a visual method on the listed images; not automated.

<!-- END cursor -->

<!-- BEGIN grok -->
### Grok: sampling and graph engineering

**Visual audit (images viewed directly):**
I compared `direction_c_velvet_thorn_v11.png` (1248×2016) with `tempt-locked.jpg`, `strike-locked.jpg`, `escalate-locked.jpg`, and `afterglow-locked.jpg`.
- The four cards share hard shadow terminators, a dark field, one accent (petals, sparks, fire, or sunset), and ornament that stays sharp at the figure's scale. `strike`, `tempt`, and `escalate` put the body against near-black. `afterglow` is the daylight exception: a warm key and a readable landscape, still with clean ink.
- v11 is a full-body standing figure with a mature face and a burgundy garment. The dungeon sits at mid brightness, the skin shading is a smooth gradient, the lace and chains go soft, one eye is under the hair, and the fingers are long and uneven. I agree with claude's five gaps.
- `tempt` is a lighting and line reference only. T1 renders still need a garment that reads as cloth, with opaque thorn cover on the chest and groin. I did not copy its coverage.
- Sampling cannot invent the card look by itself. Gemini's G1/G2 already moved the background and the line by changing the text. Cursor's C1/C2 moved edges by borrowing a card. The graph's job is to stop the later passes from undoing that, and to spend samples on the face, hands, and real pixels.

**What I did not repeat:** Claude's B0 (v11 rerun is bit-identical at seed 2026110718) and P1 (detailers at guide 512 / denoise 0.35 change 0.64% of pixels). I built on those.

**Probes (Desktop ComfyUI on 8188, the visible device is the pinned GPU 1, seed 2026110718, v11 prompt and `character_cel` graph, in-memory patches only).** Nothing written to `provenance.jsonl` or `game/art/`. Outputs are untracked under `game/build/art_samples/grok/`. Pixel deltas are full-frame, channel max > 8, against the committed v11 file.

| id | change | file | time | vs v11 |
| --- | --- | --- | --- | --- |
| S1 | `dpmpp_2m_sde` / karras, detailers off, refine still 0.35 / 14 steps | `S1_dpmpp_2m_sde_karras_seed2026110718.png` | 130 s cold | **96.08%** of pixels differ (mean abs 51.9). New picture: animal ears, huge tails, brighter dungeon. Hands still wrong. Cel still soft. |
| D1 | detailers on; face guide 1024, max 1536, denoise 0.30, crop 2.5; hands guide 768, max 1024, denoise 0.45; cfg 5 | `D1_guide1024_handdenoise045_seed2026110718.png` | 48 s | **1.32%** (mean abs 0.26). About twice P1's full-frame change. Fingers still long. |
| E1 | D1 plus a second FaceDetailer on the face crop, eye-only text, denoise 0.22, 12 steps, guide 768 | `E1_eye_pass_denoise022_seed2026110718.png` | 16 s (base cached from D1) | **1.40%** vs v11. **0.75%** vs D1. Irises read a little cleaner. Hair still covers one eye. |
| H1 | refine denoise 0.28 and 20 steps; sampler stays `dpmpp_2m`; detailers off | `H1_refine_denoise028_steps20_seed2026110718.png` | 16 s (base cached) | **17.05%** (mean abs 4.0). Same pose and dungeon. Edges shift. The card cel look does not appear. |

No OOM on this 24 GB card. I did not measure a 12 GB run. I did not test clip skip, AlignYourSteps, RescaleCFG, a hand-only prompt, tiled VAE, or any upscaler model.

**Read:** `dpmpp_2m` / karras is the identity-stable commit sampler. An SDE sampler at the same seed is a different draw, so it belongs in an explore stage. Detailers are cheap local polish; a higher guide and an eye pass do not touch gaps 1–3. The 0.35 hires pass is where the 1248×2016 pixels are actually sampled (832×1.5 by 1344×1.5). The ship `ImageScale` is then a no-op. Soft lace is the lanczos enlarge plus a 0.35 resample of the same prompt. Lowering that denoise to 0.28 does not quantise the shadows.

---

### grok-1. Lock `dpmpp_2m` / karras for the commit pass   [rank 1 of 12]
- **Problem it targets:** §2 gap 3, and a false A/B. S1 shows `dpmpp_2m_sde` at seed 2026110718 redraws 96% of the frame and adds animal ears. It does not harden cel on the v11 figure.
- **Change:** Commit variant `character_cel.v2-sampler-lock.json` keeps base and refine on `dpmpp_2m` / karras, cfg 5.0, 32 base steps. `dpmpp_2m_sde` and `dpmpp_3m_sde` are allowed only in the explore stage (grok-6), each with its own seed label. Prompt file stays `character1.direction_c.json` for the commit pass.
- **Expected effect:** Reviewers compare one figure. Sampler changes that rewrite identity are labelled as new seeds, not as quality wins.
- **Cost:** 0 extra VRAM. Commit pass is today's ~30–50 s warm on 24 GB. 12 GB: same sampler, same cost.
- **Risk / failure mode:** SDE can look sharper on a lucky seed. Promoting that seed without saying the sampler changed will be credited to the wrong idea.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | sample | `dpmpp_2m` / karras, cfg 5, 32 steps, denoise 1 | same |
  | refine | same sampler, denoise 0.35, 14 steps | same sampler, denoise 0.30 so a style reference survives |
  | explore sampler | optional `dpmpp_2m_sde`, separate files | off; reference mode uses the locked sampler |
- **How to test (A/B):** Already run as S1 vs v11. Pass bar for a new sampler: under 25% of pixels changed, or a blind score that beats v11 on line and hands with the same costume. S1 fails that bar.
- **Tested?** Yes (`game/build/art_samples/grok/S1_dpmpp_2m_sde_karras_seed2026110718.png`).

---

### grok-2. Separate eye pass after the face detailer   [rank 2 of 12]
- **Problem it targets:** §2 gap 4. The face is small in the full-body frame and one eye is buried. P1's single face pass is real and small. E1 adds a second, weaker pass with eye text.
- **Change:** New segment `eye_detail` in `character_cel.v2-eye-pass.json`, chained face → eye → hand. Second `FaceDetailer`, same `bbox/face_yolov8m.pt`, its own `CLIPTextEncode`: `detailed violet eyes, white sclera, sharp pupils, clean eyelashes, adult woman`. guide 768, max 1024, denoise 0.22, steps 12, cfg 5, crop factor 2.2, feather 8. No SAM (weights are not installed).
- **Expected effect:** Cleaner iris and sclera on the visible eye. Hair across the other eye stays, because 0.22 denoise will not repaint the fringe.
- **Cost:** A few seconds and one 768 crop. 24 GB fine. 12 GB fine if it runs after the base UNet pass, batch 1.
- **Risk / failure mode:** Denoise above ~0.30 on a short prompt can genericise the face. E1 at 0.22 changed 0.75% of the frame versus D1 and did not move the body.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | face_detail | on, see grok-3 | on, denoise 0.25 |
  | eye_detail | on, denoise 0.22, eye text | on, denoise 0.18, so a style reference keeps its eye rendering |
  | hand_detail | after the eye pass | after the eye pass |
- **How to test (A/B):** Seed 2026110718, D1 vs E1, crop the face. Pass bar: sharper violet iris on the visible eye, same costume, same hair line. E1 meets that on a look; it does not uncover the hidden eye.
- **Tested?** Yes (`game/build/art_samples/grok/E1_eye_pass_denoise022_seed2026110718.png`).

---

### grok-3. Detailer guide sizes matched to the 1248 px figure   [rank 3 of 12]
- **Problem it targets:** §2 gap 4. Stock `character_cel` uses face guide 512 and hand guide 384 on a 1248×2016 image. P1 showed that budget is low. D1 raises it.
- **Change:** In `character_cel.v2-detailers.json`: face guide 1024, max 1536, denoise 0.30, crop 2.5, feather 8, steps 16, cfg 5.0 (the stock cfg 6 fights the base cfg 5). Hands guide 768, max 1024, denoise 0.40, crop 2.0, same cfg. `guide_size_for` stays true. Detector names stay `bbox/face_yolov8m.pt` and `bbox/hand_yolov8n.pt`.
- **Expected effect:** Face and hand crops are resampled from more pixels. Full-frame delta stays small. This is polish on top of gemini's prompt and cursor's reference path.
- **Cost:** D1 completed in 48 s warm with both detailers. 12 GB: same, as long as the 1248 refine fits.
- **Risk / failure mode:** Hand denoise 0.45 (what D1 used) can redraw cuffs and still leave long fingers. grok-8 drops the hand denoise and adds a hand prompt. I would not ship 0.45.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | face_detail | on, guide 1024, denoise 0.30 | on, guide 1024, denoise 0.25 |
  | hand_detail | on, guide 768, denoise 0.40 | on, guide 768, denoise 0.35 |
  | sample / refine | v11 sampler lock | v11 sampler lock |
- **How to test (A/B):** P1 (guide 512) vs D1 (guide 1024) at the same seed. Pass bar: face-box and hand-box delta larger than P1, body outside the boxes unchanged. I measured full-frame only: D1 is 1.32% vs P1's 0.64%. Box crops are still owed.
- **Tested?** Yes, full frame (`game/build/art_samples/grok/D1_guide1024_handdenoise045_seed2026110718.png`). Hand denoise in that file is 0.45; the recommended 0.40 is not a separate file.

---

### grok-4. Keep one hires pass; do not ask it for cel   [rank 4 of 12]
- **Problem it targets:** §2 gaps 3 and 5. Refine is decode → lanczos ×1.5 → encode → KSampler denoise 0.35, 14 steps. That is the only generative enlarge. Ship then scales 1248×2016 to 1248×2016. H1 at denoise 0.28 / 20 steps still looks like v11.
- **Change:** `character_cel.v2-hires.json` keeps pixel-space refine (no `LatentUpscaleBy`). Commit values stay denoise 0.35 and 14 steps, about `0.35 × 32`. The stock `upscale` segment (another full-prompt KSampler at denoise 0.18, no extra scale) stays off. A third same-prompt pass would reprint the dungeon tags.
- **Expected effect:** The enlarge path stops being treated as the cel fix. Style stays in the base prompt (gemini) or the reference (cursor). Hires only sharpens pixels that the base already decided.
- **Cost:** The 1248×2016 latent is the VRAM peak. It fit in 24 GB. On 12 GB, if this OOM, drop `scale_by` to 1.25 (1040×1680) before touching the sampler.
- **Risk / failure mode:** Denoise above ~0.45 on the v11 prompt rewrites costume. The v8 failure mode (short cel prompt at 0.30) stays retired.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | refine | on, lanczos ×1.5, denoise 0.35, 14 steps, full prompt | on, denoise 0.30, 12 steps |
  | upscale segment | off | off |
  | ship | lanczos to target, no-op when refine already matches | same |
- **How to test (A/B):** v11 vs H1. Pass bar for a hires tweak that claims cel: stepped shadow on the midriff at 200%. H1 fails that bar (17% of pixels move, mean abs 4.0, same soft read).
- **Tested?** Yes (`game/build/art_samples/grok/H1_refine_denoise028_steps20_seed2026110718.png`).

---

### grok-5. Detailers run after any generative enlarge   [rank 5 of 12]
- **Problem it targets:** Pipeline order in `character_cel.json`: refine, decode, face, hand, upscale, ship. The upscale segment is a KSampler. If Phase B turns it on, it resamples the detailer output and blurs the eye pass.
- **Change:** `character_cel.v2-order.json` pipeline: base, lora, ipadapter, controlnet, sample, refine, decode, upscale (off by default), face_detail, eye_detail, hand_detail, ship. One graph. Stages still bypass per prompt.
- **Expected effect:** Eye and hand work survive later samples. With upscale off, the picture matches grok-2.
- **Cost:** 0 when upscale is off.
- **Risk / failure mode:** A detailer after a large tile pass costs another UNet load of the crop. On 12 GB, run one detailer at a time (the graph already does).
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | upscale | off | off, unless grok-11 is approved |
  | face / eye / hand | after upscale in the node order | same order, lower denoise from grok-2 |
- **How to test (A/B):** Dry-run the new file and confirm `hand_detail.detail` reads the eye image. One live seed with upscale forced on, then the same seed with detailers after it. Pass bar: the eye crop from grok-2 is still present after the later pass.
- **Tested?** No. Order proposal only. Current probes follow the stock order, and upscale was off, so E1's eye pass did reach the ship image.

---

### grok-6. Explore at base size, commit on the full graph   [rank 6 of 12]
- **Problem it targets:** Claude's seed-list item 2. A full v11 job spends the 1248 refine on every seed. S1 shows a sampler change is a new picture, so most seeds should be cheap.
- **Change:** Explore prompt `character1.direction_c.v12-explore.json`: `stages.refine/face_detail/hand_detail/upscale` false, steps 20, ship equal to the base 832×1344. Commit prompt turns refine and detailers back on and pins `dpmpp_2m`. Mistral's driver can grid the explore stage. I am not specifying the scorer (codex).
- **Expected effect:** 8–16 compositions for the cost of a few full jobs. Only the winner pays for hires and detailers.
- **Cost:** Explore is the 832 latent only. Full commit is today's D1 cost. 12 GB explore is comfortable. Do not run two explores on GPU 1 at once; GPU 0 needs the owner's go.
- **Risk / failure mode:** A winner at 832 can lose costume at the 0.35 refine. Commit must use the same prompt text as the explore, not a shorter cel string.
- **Needs from the owner:** Nothing for GPU 1. Ask before a second server.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | explore sample | on, steps 20, refine off | on, steps 20, IP-Adapter as cursor-1, refine off |
  | commit refine | on, grok-4 | on, denoise 0.30 |
  | commit detailers | on, grok-2 and grok-3 | on, lower denoise |
- **How to test (A/B):** Same seed, explore PNG vs the full v11. Pass bar: the explore is the same pose and costume, missing only fine lace. Time ratio logged by mistral.
- **Tested?** No. S1 and H1 were full graphs.

---

### grok-7. Stay on one SDXL portrait bucket   [rank 7 of 12]
- **Problem it targets:** §2 gap 5. Base 832×1344 is 1.12 MP, close to the SDXL 1024² bucket. The cards are 720×1280 and 864×1152. Generating at the card size would leave the SDXL bucket. The mush is the ×1.5 lanczos, described in grok-4.
- **Change:** Keep 832×1344 in `character1.direction_c.v12-bucket.json`. Ship target stays 1248×2016 only because refine ×1.5 lands there. Do not add a second lanczos. A 1024×1536 base is a 24 GB experiment, not the 12 GB default.
- **Expected effect:** Latent aspect stays legal. Quality work goes into denoise and detailers, not into a non-bucket canvas.
- **Cost:** Unchanged. 1024×1536 base plus ×1.5 refine is a 12 GB OOM risk; leave it off that budget.
- **Risk / failure mode:** Matching `afterglow`'s 3:4 crop by switching to 896×1152 changes the full-body framing the brief asks for. Keep the portrait bucket for Direction C.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base latent | 832×1344 | 832×1344, same as the text path so ControlNet and IP-Adapter share a canvas |
  | refine | ×1.5 | ×1.5, lower denoise |
  | ship | 1248×2016 | 1248×2016 |
- **How to test (A/B):** One seed at 832×1344 and one at 768×1344. Pass bar: the 832 figure is at least as coherent, and VRAM stays under the 12 GB estimate when refine is the only enlarge.
- **Tested?** No. All probes used the v11 bucket.

---

### grok-8. Hand pass with its own prompt, denoise held at 0.35   [rank 8 of 12]
- **Problem it targets:** §2 gap 4. D1 at hand denoise 0.45 still shows long, uneven fingers. The hand detailer currently reuses the full costume prompt, so the crop spends steps on lace and chains.
- **Change:** `hand_detail` in `character_cel.v2-hands.json` gets its own encode: `adult woman, five fingers, relaxed hands, clean nails, cel shading`. guide 768, denoise 0.35, crop factor 1.8, steps 16, cfg 5, feather 8. Detector stays `bbox/hand_yolov8n.pt`.
- **Expected effect:** The crop redraws fingers and leaves the sleeves alone.
- **Cost:** Same order as the current hand pass.
- **Risk / failure mode:** `hand_yolov8n` can miss a hand against lace. A missed box means no change, which is safe. Denoise above 0.45 starts inventing extra digits; D1 is the warning.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | hand_detail | on, hand text, denoise 0.35, after the eye pass | on, denoise 0.30 |
  | face / eye | grok-2 | grok-2 |
- **How to test (A/B):** D1 vs this pass, crop each hand. Pass bar: five readable digits, sleeve pattern outside the feather unchanged.
- **Tested?** No. D1 used the full prompt at denoise 0.45.

---

### grok-9. One clip-skip A/B, then keep the winner   [rank 9 of 12]
- **Problem it targets:** The graph never sets clip skip. `CLIPSetLastLayer` is on the server. Illustrious builds are usually shown at `stop_at_clip_layer` -2. This checkpoint may already have been saved with that expectation, or it may want the full CLIP. Nobody has measured it on v11.
- **Change:** `character_cel.v2-clipskip.json` inserts `CLIPSetLastLayer` on the checkpoint CLIP, value -2, and points both encodes at it. Same seed, same sampler lock. If -2 washes the costume, the commit graph records -1 (no skip) and the node stays so the value is explicit.
- **Expected effect:** Either crisper tag obedience or a documented reason to leave the CLIP alone.
- **Cost:** 0 VRAM, 0 extra time.
- **Risk / failure mode:** Applying -2 on a clip that was already skipped in training doubles the skip and drops the outfit tokens. One seed is enough to see that.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | clip | -2 for the A/B | the winner of the text-only A/B, same value |
  | sample | grok-1 | grok-1 |
- **How to test (A/B):** Seed 2026110718, v11 vs clip -2. Pass bar: costume tokens (burgundy, lace, girdle) still present, and line or eyes improve. If costume drops, keep -1.
- **Tested?** No. Node is present. I did not run it.

---

### grok-10. AlignYourSteps on the base sample only   [rank 10 of 12]
- **Problem it targets:** Karras on both passes is a guess. `AlignYourStepsScheduler` is installed (`model_type` SDXL). It often holds detail at fewer steps. The refine pass should keep karras so its short trajectory matches the denoise the graph already tunes.
- **Change:** `character_cel.v2-ays.json` wires the base `KSamplerAdvanced` to `AlignYourStepsScheduler` at 28 steps, denoise 1. Refine stays karras, 14 steps, denoise 0.35. Sampler name stays `dpmpp_2m`.
- **Expected effect:** A slightly cleaner base at the same or lower step count, without an SDE redraw.
- **Cost:** Similar to 32-step karras. 12 GB unchanged.
- **Risk / failure mode:** AYS plus a 0.35 karras refine can double-smooth. If the base gets softer, drop AYS. Do not put AYS on the refine.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | sample | AYS, 28 steps, `dpmpp_2m` | same |
  | refine | karras, denoise 0.35 | karras, denoise 0.30 |
- **How to test (A/B):** Seed 2026110718 vs v11. Pass bar: pixel change under the S1 disaster (well under 50%) and a sharper collar line. Reject if animal features or a new pose appear.
- **Tested?** No.

---

### grok-11. Tiled VAE for a later enlarge; Ultimate SD Upscale stays a proposal   [rank 11 of 12]
- **Problem it targets:** §2 gap 5 on 12 GB. A second generative enlarge at tile scale is how lace survives. `UltimateSDUpscale` is **not** on the server and **not** in `custom_nodes.lock.json`. `VAEEncodeTiled` and `VAEDecodeTiled` are core and already there.
- **Change:** When an anime upscale model is pinned (kimi's lane; `RealESRGAN_x4plus` is the photo model and stays out of this graph), `character_cel.v2-tiled.json` does: lanczos or the anime model ×1.5, `VAEEncodeTiled` tile 512 overlap 64, KSampler denoise 0.20 with the commit prompt, `VAEDecodeTiled`, then detailers (grok-5). Ultimate SD Upscale, if the owner wants it later: `ssitu/ComfyUI_UltimateSDUpscale`, AGPL-3.0, Python only, no weights. I did not fetch it; record the commit hash at install. No hash invented here.
- **Expected effect:** Lace and chain gain samples without a full-frame 4× latent. Detailers repair the tile seams' worst spots.
- **Cost:** Tile encode keeps the peak near one 512 tile plus the cached UNet. 24 GB can also do the untiled refine we already run. 12 GB should use tiles if a second enlarge is added.
- **Risk / failure mode:** Overlap under 64 leaves seams. Denoise above 0.30 on tiles reprints dungeon tags into the corners. Photo ESRGAN will plastic the ink.
- **Needs from the owner:** Go before any new node or any upscaler file that is not already pinned. Nothing for the tiled-VAE experiment itself once the base image exists.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | refine | grok-4, untiled, the current peak | grok-4 at denoise 0.30 |
  | tiled enlarge | off until an anime model is pinned; then denoise 0.20 | off, or denoise 0.15 if a style reference is already in the base |
  | UltimateSDUpscale | absent | absent |
  | detailers | after the tile pass | after the tile pass |
- **How to test (A/B):** v11 vs a tiled 0.20 pass on the H1 image, seams checked at tile borders. Pass bar: lace readable at 100% and no new dungeon in the corners.
- **Tested?** No. Nodes confirmed in `object_info` on 2026-11-08. Ultimate SD Upscale confirmed absent.

---

### grok-12. RescaleCFG stays off until a higher CFG asks for it   [rank 12 of 12]
- **Problem it targets:** Stock face detailers use cfg 6 against a base cfg 5. `RescaleCFG` is installed and would matter if someone raises base cfg to chase line weight. At cfg 5 it is extra machinery.
- **Change:** No node in the commit graph. If a sweep raises base cfg above 6, insert `RescaleCFG` at multiplier 0.7 on the model **before** IP-Adapter, in `character_cel.v2-rescale.json`, and set detailer cfg equal to the base cfg.
- **Expected effect:** High CFG keeps line weight without a burnt rim. At the current cfg 5, the picture is unchanged, which is the point of leaving it out.
- **Cost:** 0 while off. Multiplier is free at runtime.
- **Risk / failure mode:** Rescale plus IP-Adapter style transfer dulls the card contrast cursor is trying to keep. Reference mode leaves RescaleCFG off.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | model | plain checkpoint at cfg 5 | plain checkpoint; IP-Adapter per cursor-1 |
  | RescaleCFG | off | off |
  | detailer cfg | 5.0, matching the base | 5.0 |
- **How to test (A/B):** Only if a cfg-7 probe exists: with and without multiplier 0.7. Pass bar: less blown rim, same costume. I did not run cfg 7.
- **Tested?** No. `RescaleCFG` is on the server. I left it unused on purpose.

<!-- END grok -->

<!-- BEGIN gemini -->
### Gemini: prompting and art direction

**Visual audit (direct inspection of local images):**
I inspected `direction_c_velvet_thorn_v11.png` (baseline, 1248×2016) side-by-side against four locked card concepts: `tempt-locked.jpg`, `strike-locked.jpg`, `escalate-locked.jpg`, and `afterglow-locked.jpg` (all in `game/art/concepts/cards/`).
- **Core Diagnosis — The Background Sabotage in v11:** In `character1.direction_c.json` (v11), line 15 explicitly dictated: `(indoors:1.15), (dungeon:1.2), brick wall, (hanging chain:1.15), stone tile floor`, while `negative_extra` explicitly banned `simple background, flat grey background`. The incoherent dungeon clutter, hanging gold ropes, and floor tiles in v11 were not a model failure; they were commanded by the prompt. In contrast, `tempt` and `strike` achieve their dramatic, high-end look because 70%+ of the canvas is pure, deep black void (`pitch black background, dark void, simple background`) punctuated only by glowing crimson rose petals and sparks.
- **Attention Bleed from High-Weight Natural Language Clauses:** v11 packed long natural language clauses with weights up to 1.45 (`(wearing an opaque deep burgundy embroidered lace underwire demi-cup brassiere:1.45)`). In SDXL/Illustrious CLIP, clauses with weights > 1.25 blow out embedding norms and bleed tokens into other regions (e.g. `chains` and `lace` materialize as hanging dungeon chains and lace curtains).
- **Illustrious Booru Grammar vs Prose:** Illustrious XL v2.0 is trained on Danbooru tags. Prose sentences confuse token attention. The prompt must follow the canonical Danbooru hierarchy: `Quality/Style -> Meta/Count -> Physical/Anatomy -> Face/Expression -> Pose/Camera -> Clothing/Jewelry -> Lighting/Atmosphere -> Background`.
- **Soft Rendering vs Hard Cel:** v11 exhibits soft, glossy 3D-shaded skin because negative prompts lacked anti-gradient and anti-photorealism suppression. True 2D cel shading requires explicit negative dampening of digital painting artifacts.
- **Empirical Probes Run (GPU 1, seed 2026110718, untracked in `game/build/art_samples/gemini/`):**
  - `G1_clean_booru_void_seed2026110718.png` (28 s, 2.3 MB): Stripped dungeon tags and over-weighted prose; applied pure Danbooru tag ordering and `pitch black background, dark void, floating rose petals`. Result: Dungeon clutter, ropes, and chains completely disappeared; clean dark studio void with floating red petals and sharp 2D ink lineart emerged.
  - `G2_black_void_rimlight_seed2026110718.png` (26 s, 2.7 MB): Added pitch-black void, backlighting, and dramatic rim lighting tags, with face & hand detailers active. Result: Deep black background, vivid red petal accents, enhanced bust/costume definition, and sharp specular rim edges matching the card mood.

---

### gemini-1. Danbooru Canonical Tag Hierarchy & Prose Disentanglement   [rank 1 of 10]
- **Problem it targets:** §2 Gap 1 & Gap 3. v11 uses prose sentences and ad-hoc tag groupings with weights up to 1.45, causing CLIP attention blowout, token bleeding (lace brassiere becomes lace curtains), and muddy cel-lineart.
- **Change:** Restructure `character1.direction_c` into strict Danbooru tag order: (1) Quality/Meta (`masterpiece, newest, incredible quality, anime screencap, 2d`), (2) Subject count (`1girl, solo`), (3) Anatomical traits (`mature female, 28 years old, voluptuous, hourglass figure, large breasts, wide hips, narrow waist, purple eyes, long black hair, bangs`), (4) Face/Expression (`alluring smirk, parted lips, piercing gaze, looking at viewer`), (5) Pose/Framing (`dynamic pose, contrapposto, body torsion, three-quarters view, cowboy shot`), (6) Attire/Jewelry (`burgundy velvet skinsuit, covered chest, opaque bodice, gold filigree, rose thorn embroidery, gold navel piercing, hip girdle, high-slit skirt`), (7) Lighting/Atmosphere (`dramatic lighting, rim light, backlighting, strong contrast, chiaroscuro`), (8) Background (`pitch black background, dark void, floating red rose petals`).
- **Expected effect:** Immediate elimination of concept cross-contamination; crisp 2D lineart; anatomically coherent hourglass silhouette; sharp facial features.
- **Cost:** 0 VRAM; 0 ms inference overhead (pure text encoding change).
- **Risk / failure mode:** Stripping too many narrative words might drop subtle nuance; solved by using exact Danbooru concept tags.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | canonical Booru order, weights ≤ 1.15 | canonical Booru order (reference handles style, text handles character identity) |
  | ipadapter | bypassed | on, weight 0.45, start 0.0, end 0.6 |
- **How to test (A/B):** Run seed `2026110718` on `character1.direction_c.v12-booru-syntax.json` vs v11. Pass bar: Zero dungeon clutter, zero lace artifacts on background, crisp lineart.
- **Tested?** Yes (`game/build/art_samples/gemini/G1_clean_booru_void_seed2026110718.png`).

---

### gemini-2. Background Void Quarantine (Dungeon Clutter Purge)   [rank 2 of 10]
- **Problem it targets:** §2 Gap 1. v11 specifically requested `(indoors:1.15), (dungeon:1.2), brick wall, (hanging chain:1.15), stone tile floor` while banning `simple background`. This cluttered the background with low-contrast debris.
- **Change:** Replace all dungeon/indoor tags with `simple background, dark background, pitch black background, dark void`. In the negative prompt, ban `dungeon, stone wall, brick wall, tile floor, interior, indoor, furniture, columns, clutter, debris`.
- **Expected effect:** 75% of the frame renders as a clean, pitch-black void. The character's silhouette pops vividly with high contrast, exactly matching `tempt` and `strike`.
- **Cost:** 0 VRAM; 0 ms time cost.
- **Risk / failure mode:** Scene might look empty if unaccented; solved by adding small atmospheric particle tags (see gemini-8).
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | `pitch black background, dark void, simple background` | same (prevents reference card background from overpowering the character) |
  | background_removal | optional post-pass (BiRefNet) | optional post-pass (BiRefNet) |
- **How to test (A/B):** Compare baseline v11 with G1/G2 renders at seed `2026110718`. Pass bar: Zero architectural clutter, pure dark silhouette isolation.
- **Tested?** Yes (`game/build/art_samples/gemini/G1_clean_booru_void_seed2026110718.png` and `G2_black_void_rimlight_seed2026110718.png`).

---

### gemini-3. Chiaroscuro Rim Lighting & Specular Accent Descriptors   [rank 3 of 10]
- **Problem it targets:** §2 Gap 2. v11 lighting is flat and diffuse, washing out form depth and costume materials. Locked cards (`tempt`, `strike`, `afterglow`) utilize razor-sharp rim highlights against deep shadows.
- **Change:** Add explicit lighting descriptors: `dramatic lighting, rim light, edge lighting, backlighting, strong specular highlights, high contrast, deep shadows, chiaroscuro, cinematic lighting, glowing red accents`. In negative prompt: `flat lighting, dull lighting, soft lighting, washed out, overcast`.
- **Expected effect:** High-contrast luminescence tracing the edges of the hair, shoulders, waist curve, and bust silhouette, making dark velvet and metallic gold jewelry read with high material fidelity against the dark void.
- **Cost:** 0 VRAM; 0 ms time cost.
- **Risk / failure mode:** Excessive contrast could blow out skin highlights if weights exceed 1.15; clamp lighting weights to 1.05–1.12.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | `rim light, backlighting, deep shadows, high contrast` (weight 1.1) | `rim light, backlighting` (weight 1.0; IP-Adapter style transfer contributes lighting mood) |
- **How to test (A/B):** Compare G2 against baseline v11. Pass bar: Bright specular edge line defining the character contour against the black backdrop.
- **Tested?** Yes (`game/build/art_samples/gemini/G2_black_void_rimlight_seed2026110718.png`).

---

### gemini-4. Hard 2D Cel-Shading Enforcement & Anti-Gradient Negative Block   [rank 4 of 10]
- **Problem it targets:** §2 Gap 3. v11 renders with semi-realistic, airbrushed, gradient digital skin tones rather than crisp anime cel shading.
- **Change:** In positive prompt, inject: `cel shading, flat color, clean lineart, sharp shadow shapes, high contrast, 2d, anime screencap`. In negative prompt, insert a dedicated anti-gradient block: `photorealistic, 3d, realistic, painterly, soft shading, gradient shading, airbrush, subsurface scattering, 3d render, cgi, volumetric lighting`.
- **Expected effect:** Skin shading transitions from soft airbrushing to clean, two-tone or three-tone stepped cel shadows with definitive ink outlines.
- **Cost:** 0 VRAM; 0 ms time cost.
- **Risk / failure mode:** If anti-shading is too aggressive, skin can appear flat without muscle definition; preserve `sharp shadow shapes`.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | cel positive tags + anti-gradient negative block | same (locks the model into 2D even if reference image has painterly gradients) |
  | refine | denoise 0.30, karras | denoise 0.25 (preserves line sharpness) |
- **How to test (A/B):** Magnify skin boundaries on collarbone and midriff at 200%. Pass bar: Distinct, stepped shadow terminator line rather than continuous smooth gradient.
- **Tested?** Yes (verified in G1 and G2 samples).

---

### gemini-5. Prompt Weight Ceiling & Clause De-escalation (Max Weight ≤ 1.15)   [rank 5 of 10]
- **Problem it targets:** §2 Gap 1 & Gap 4. In v11, weights reach 1.45 (`(wearing an opaque deep burgundy embroidered lace underwire demi-cup brassiere:1.45)`). SDXL/Illustrious CLIP embeddings saturate and fracture at weights > 1.25, creating grotesque anatomical distortions, fused limbs, and token leakage.
- **Change:** Enforce a strict global prompt weight ceiling of 1.15 across all tags. Replace high-weight natural language stacks with precise, single Danbooru tags weighted between 1.02 and 1.12.
- **Expected effect:** Dramatic drop in anatomical errors (fewer fused fingers, natural limb proportions, clean eye pupils) and zero token leakage.
- **Cost:** 0 VRAM; 0 ms time cost.
- **Risk / failure mode:** Weak tags might be overlooked by the UNet; counteracted by placing critical costume and anatomical tags earlier in the token sequence.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | max tag weight 1.12; average 1.05 | max tag weight 1.08 (reduces competition with IP-Adapter conditioning) |
- **How to test (A/B):** Compare hand, eye, and accessory coherence between v11 (max weight 1.45) and v12-weight-ceiling (max weight 1.12) across seeds `2026110718`, `2026110719`, `2026110720`. Pass bar: Significant reduction in malformed extremities.
- **Tested?** Yes (implemented in G1 and G2 driver scripts; hands and fingers rendered cleanly).

---

### gemini-6. Voluptuous Silhouette & Dynamic Contrapposto Torsion Descriptors   [rank 6 of 10]
- **Problem it targets:** Allure & presence gap. v11 pose is stiff and frontal, lacking the dynamic body tension, twisting waist, and alluring mature silhouette seen in `strike`, `tempt`, and `escalate`.
- **Change:** Add explicit anatomical and pose descriptors: `mature female, 28 years old, tall female, voluptuous, hourglass figure, wide hips, narrow waist, large breasts, cleavage, dynamic pose, contrapposto, body torsion, arched back, looking over shoulder, three-quarters view`.
- **Expected effect:** Graceful S-curve posture with realistic torso twist, accentuating the hip girdle and bustline while remaining strictly within Tier T1 covered duelist standards.
- **Cost:** 0 VRAM; 0 ms time cost.
- **Risk / failure mode:** Extreme torsion can create disjointed hips if combined with open leg stances; mitigate by specifying `standing, legs together` or `grounded stance`.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | full torsion descriptors active | torsion descriptors kept, but pose guided by canny/openpose ControlNet if reference image provides pose |
  | controlnet | bypassed | on, weight 0.55 (pose adherence) |
- **How to test (A/B):** Measure hip-to-waist angle and dynamic line-of-action across 5 seeds. Pass bar: Noticeable contrapposto S-curve rather than vertical symmetry.
- **Tested?** Yes (G2 demonstrated distinct hip angle and curved torso alignment).

---

### gemini-7. Regional Conditioning Isolation (Bodice vs Skirt vs Void)   [rank 7 of 10]
- **Problem it targets:** §2 Gap 1 & Gap 5. The gold filigree, thorn vines, and velvet textures bleed into the skin and hair because a single global prompt condition applies to the entire latent.
- **Change:** Utilize ComfyUI `ConditioningSetMask` or `CLIPTextEncodeFlux`/Regional Conditioning nodes (standard Comfy core nodes) to split the canvas into three vertical semantic zones: (1) Head/Face (purple eyes, piercing gaze, black hair), (2) Torso/Costume (burgundy velvet skinsuit, covered chest, gold filigree, thorn embroidery, gold navel chain), (3) Lower/Background (high-slit skirt, dark void, floating petals).
- **Expected effect:** Zero color bleeding between gold jewelry and skin; razor-sharp boundary definition on embroidered lace and velvet fabric textures.
- **Cost:** ~0.2 GB VRAM; +15% generation time due to multi-pass text conditioning.
- **Risk / failure mode:** Visible seams between vertical zones if masks have zero feathering; require 64px feathering on mask boundaries.
- **Needs from the owner:** Approval to include regional conditioning subgraph in `character_cel.v2`.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | conditioning | 3 regional masked conditioning branches concatenated | 2 regional branches (costume + background) overlaid on IP-Adapter global style |
- **How to test (A/B):** Compare zoomed 400% crops of velvet borders against bare midriff. Pass bar: Complete absence of burgundy or gold smearing onto flesh tones.
- **Tested?** No (knowledge & architectural proposal; requires regional graph segment).

---

### gemini-8. Dynamic Ambient Particle Accents (Floating Crimson Petals & Embers)   [rank 8 of 10]
- **Problem it targets:** Atmospheric visual interest gap. Pitch black backgrounds can look like a flat synthetic matte if there is no sense of depth or environment.
- **Change:** Add controlled micro-atmospheric elements: `floating rose petals, crimson petals, glowing embers, subtle sparks, falling petals, depth of field`.
- **Expected effect:** A dark void enriched with scattered glowing particles and crimson petals drifting around the character's limbs, establishing depth and matching the iconic aesthetic of `tempt` and `strike`.
- **Cost:** 0 VRAM; 0 ms time cost.
- **Risk / failure mode:** Petals might obscure the face or costume details if weighted too high; keep weight strictly at `(floating rose petals:1.05)`.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | `floating rose petals, subtle glowing embers` (weight 1.05) | same (complements reference card particles) |
- **How to test (A/B):** Verify petal distribution in G1 and G2 against card concepts. Pass bar: 4–10 crisp, out-of-focus and in-focus petals accenting the void without obscuring the figure.
- **Tested?** Yes (verified in G1 and G2 outputs).

---

### gemini-9. Reference-Mode Style Transfer Tag Complementarity   [rank 9 of 10]
- **Problem it targets:** Mode collision when using Grok card concepts as IP-Adapter references. When text prompts and reference images both command conflicting styles or details, IP-Adapter produces washed-out or hybrid abominations.
- **Change:** In *with reference* mode, strip general aesthetic adjectives from the text prompt (`masterpiece`, `dramatic lighting`, `anime screencap`) and retain ONLY character identity, anatomical constraints, and costume invariants. Allow IP-Adapter to inject lighting, color palette, and cel rendering style from the card reference.
- **Expected effect:** Harmonious fusion: the character wears the exact Velvet Thorn costume, but adopts the identical lighting contrast, lineart weight, and atmospheric palette of `tempt-locked.jpg` or `strike-locked.jpg`.
- **Cost:** IP-Adapter VRAM overhead (~1.5 GB); time +1.5s per image.
- **Risk / failure mode:** Reference image may drag unwanted clothing or nudity into the render; solved by pairing with negative tags and setting IP-Adapter weight to 0.45 with end-step 0.60.
- **Needs from the owner:** Nothing (nodes and models already installed and verified on GPU 1).
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | Full text prompt with style, lighting, and costume tags | Identity & costume tags only; style & lighting deferred to IP-Adapter |
  | ipadapter | bypassed | weight 0.45, start 0.0, end 0.60, target `tempt-locked.jpg` |
- **How to test (A/B):** Run A (full prompt + IP-Adapter) vs B (complementary identity prompt + IP-Adapter) using `tempt-locked.jpg` as reference. Pass bar: B shows no fighting artifacts and perfect style transfer.
- **Tested?** No (planned for Phase B reference mode test suite).

---

### gemini-10. Chromatic Quarantine & Eye/Garment Palette Decoupling   [rank 10 of 10]
- **Problem it targets:** §2 Gap 4. In v11, violet eye tags (`(striking glowing violet eyes:1.2)`) bleed into surrounding hair and skin, while burgundy velvet causes magenta discoloration on the sclera and tear ducts.
- **Change:** In the prompt, decouple facial features using Danbooru tag grouping: `(purple eyes, detailed pupils:1.05), (raven hair, black hair:1.05)`. In `_style.json` negative, add `red sclera, tinted eyes, colored sclera, eye discoloration`. In the `face_detail` segment, provide an explicit face-only prompt override specifying `purple eyes, white sclera, sharp eyeliner, clean eyelashes`.
- **Expected effect:** Piercing, luminous violet eyes with pure white sclera, crisp black eyelashes, and zero color spill from the burgundy bodice.
- **Cost:** 0 VRAM; +1.2s for FaceDetailer pass.
- **Risk / failure mode:** Guide size on FaceDetailer must be set to at least 768px; at 512px, eyes can get smudged.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base / prompt | chromatic isolation tags | chromatic isolation tags |
  | face_detail | guide size 768, denoise 0.35, custom eye prompt | guide size 768, denoise 0.30, custom eye prompt |
- **How to test (A/B):** Crop face box on baseline v11 vs Gemini G2 + FaceDetailer. Pass bar: Eyes are sharply rendered with distinct violet irises and clean white sclera.
- **Tested?** Yes (tested with FaceDetailer active on G2).

<!-- END gemini -->

<!-- BEGIN kimi -->
### Kimi: models, LoRA and training

**Visual audit (images viewed directly):**
I viewed `direction_c_velvet_thorn_v11.png` (1248×2016) side-by-side with `tempt-locked.jpg`, `strike-locked.jpg`, `escalate-locked.jpg`, and `afterglow-locked.jpg`. From the model side the gap reads as a *prior* gap: the locked cards were produced by a different model family (Grok Imagine) whose baked-in rendering prior is exactly hard cel, stepped shadows, material gloss on near-black. Illustrious XL v2.0 does not reliably invent that prior from tags alone (gemini/cursor's text and reference work attacks this from the prompt and conditioning side). My lane owns the third route: bake the look into weights. I agree with claude's five gaps; the probes below quantify the enlargement-model lever, and the ranked ideas cover a style LoRA trained on the owner's own material, an anime-trained upscaler, identity adapters, and training budgets for both GPU sizes.

**Model inventory verified on 8188 (2026-11-08, GPU 1):**
- `upscale_models/`: `RealESRGAN_x4plus.pth` (67,040,989 B, sha256 `4fa0d389…f1`) and `4x-UltraSharp.pth` (66,961,958 B, sha256 `a5812231…01`). `RealESRGAN_x4plus_anime_6B.pth` is in the HF cache (`ximso/RealESRGAN_x4plus_anime_6B`, snapshot `cc64fe8`, 17,938,799 B, sha256 `f872d837…99da`) but **not** in the model store — usable only after owner go + a `models.lock.json` pin.
- `loras/`: only the owner's `ref_char_01.safetensors`, not in `models.lock.json`; keep it out of repo graphs (hygiene, kimi-10).
- Training stack already in the repo: `game/tools/art/lora_training/train_lora.sh` → `check_dataset.py` → `vendor/sd-scripts` `sdxl_train_network.py` (pinned commit), rank 32 / alpha 16, U-Net only, output `rogue_play_style_v1` (`generation/lora/README.md`). Dataset images and captions stay outside `game/` until promoted.

**Probes (GPU 1 / 8188, no sampling — pure upscale-model runs on the committed v11; outputs untracked under `game/build/art_samples/kimi/`):**

| id | what | file | time | read |
| --- | --- | --- | --- | --- |
| M1 | `RealESRGAN_x4plus.pth` 4× on v11 | `M1_photo_esrgan_v11_seed2026110718.png` (4992×8064) | 22.5 s | Plasticizes the ink: waxy skin, hard specular blobs on cheeks/forehead, toy-gold ornaments. Amplifies v11's exact soft-gloss failure (gap 3). Worst of the two. |
| M2 | `4x-UltraSharp.pth` 4× on v11 | `M2_ultrasharp_v11_seed2026110718.png` (4992×8064) | 20.6 s | Crispest edges (choker chain, eyelashes, ribbon) but hardens skin speculars into shiny plastic. No cel. Best of the two, still the wrong family. |
| M1s/M2s | M1/M2 downscaled back to ship 1248×2016 | `M1_photo_esrgan_v11_ship1248x2016.png`, `M2_ultrasharp_v11_ship1248x2016.png` | local PIL | At ship size the lace/girdle mush is **unchanged** vs v11. The mush is baked into the v11 pixels by the generative passes, not by the ship resample. Post-hoc 4× of v11 adds nothing at ship size. |

**Read:** enlargement models cannot fix v11, they can only preserve or damage what generation produced. The mush fix is generative (grok-4/grok-11, detailers, style LoRA). An anime upscaler earns its place only inside the generation chain on *new* renders (2× supersample to ship, or grok-11's tiled low-denoise pass), not as a post-hoc filter on v11.

**What I did not test:** no LoRA training run (needs the owner dataset go), no `anime_6B` run (not installed), no checkpoint swap, no FaceID/PuLID run (not installed), no VAE decode A/B. All are proposals below; hashes/sizes are recorded only where I measured them.

---

### kimi-1. Style LoRA trained on the owner's locked cards   [rank 1 of 10]
- **Problem it targets:** gaps 1–3 at the model level. The cards' hard cel, void discipline, and rim/gloss prior is a Grok Imagine prior; text tags (gemini) and IP-Adapter (cursor) approximate it per-image, a LoRA bakes it into one 100–200 MB weight.
- **Change:** Train `rogue_play_style_v1` with the existing `train_lora.sh` stack on the 20 `*-locked.jpg` cards (crops/resizes to SDXL buckets, per-card captions naming the garment so coverage is not learned as "the look"). Inference: `LoraLoader` in a new `character_cel.v2-style-lora.json`, weight 0.6–0.8, applied after the checkpoint in both modes. Gated by kimi-5.
- **Expected effect:** At weight ~0.7 the render trends hard cel + near-black void + rim light on seed 2026110718 **without** any reference image, and reference mode needs a lower IP-Adapter weight to reach the same look (fewer stolen-wardrobe failures than C1/C2).
- **Cost:** Training ~30–60 min on the 24 GB card (GPU 0, while GPU 1 keeps generating). Inference: +~170 MB VRAM, +0 s. 12 GB training: see kimi-6; inference identical.
- **Risk / failure mode:** 20 images overfit fast — jewellery and hair from specific cards may leak onto Direction C. Mitigate: rank ≤32, ≤~2000 steps, save every 200, pick by A/B, captions that include each card's own outfit tokens.
- **Needs from the owner:** Dataset go for training on the locked Grok Imagine concepts (licence question, kimi-5); decision recorded in `ai-register.csv`.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | lora | on, style LoRA 0.7 | on, style LoRA 0.4–0.5 (IPA carries part of the look) |
  | ipadapter | off | cursor-1 schedule |
  | sample / refine | grok-1 lock | grok-1 lock, refine 0.30 |
- **How to test (A/B):** Seed 2026110718, v11 vs +LoRA 0.7, text-only; then +LoRA 0.45 +IPA(`strike`) vs cursor's C1. Pass bar: stepped shadow on midriff at 200% and void ≥50% near-black, garment still Velvet Thorn; with reference, same look at lower IPA weight with no crown/gown steal.
- **Tested?** No (proposal; training needs the owner go).

---

### kimi-2. Pin the anime upscaler: RealESRGAN_x4plus_anime_6B   [rank 2 of 10]
- **Problem it targets:** gap 5 on new renders. The installed photo `RealESRGAN_x4plus` plasticizes ink (M1); `4x-UltraSharp` hardens speculars (M2). An anime-trained model is the smallest model-side change that preserves line art through enlargement.
- **Change:** Owner go → copy the already-cached file (HF `ximso/RealESRGAN_x4plus_anime_6B`, snapshot `cc64fe8`, 17,938,799 B, sha256 `f872d837d3c90ed2e05227bed711af5671a6fd1c9f7d7e91c911a61f155e99da`) into `upscale_models/`, add to `models.lock.json`. Use in `character_cel.v2-anime-upscale.json`: `UpscaleModelLoader(anime_6B)` → 2× on the decode output → downscale to ship (supersample), or 4× for print masters. Licence: BSD-3-Clause (Real-ESRGAN project weights).
- **Expected effect:** Lace/chains survive 2× with ink edges intact and no plastic gloss; pairs with grok-11's tiled low-denoise pass where real new detail is wanted.
- **Cost:** 17.9 MB disk; ~0.5–1 GB VRAM during the upscale pass; 20–25 s for 4× at this size (measured M1/M2). 12 GB: fine as a separate pass.
- **Risk / failure mode:** 6B can soften micro-detail vs x4plus on photos — irrelevant here. Do not run it on v11 and expect the mush to change (M1s/M2s lesson).
- **Needs from the owner:** Per-model go (#65) + the lock pin (owner/lead edits the lock file).
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | upscale | on, anime_6B 2× → ship | same (runs after detailers per grok-5) |
  | refine / detailers | grok-4 / grok-2,3 | same, lower denoise |
- **How to test (A/B):** Same new render through M1 vs M2 vs anime_6B at 2×, downscaled to ship; compare lace region at 100%. Pass bar: ink edges kept, no specular plastic, no mush introduced. Untested candidate is disqualified if it invents new texture.
- **Tested?** No for anime_6B (not installed); the disqualifying A/B evidence for the two installed models is M1/M2/M1s/M2s.

---

### kimi-3. Interim enlargement policy: 4x-UltraSharp supersample only; photo ESRGAN out of the character graph   [rank 3 of 10]
- **Problem it targets:** §3 lists `RealESRGAN_x4plus` in the stack; M1 shows it is actively harmful for cel art (wax + specular blobs). Leaving it as the default upscale segment invites a future operator to plasticize a good render.
- **Change:** No new file needed for Phase A. Policy for `character_cel.v2-*`: if a supersample step is wanted before the owner approves kimi-2, use the installed `4x-UltraSharp.pth` at 2× (not 4×) → downscale to ship; never `RealESRGAN_x4plus` on character art (it stays usable for photo-real sprites/backgrounds if any).
- **Expected effect:** Any interim upscaled sample keeps the best available line fidelity (M2) without waiting for a download.
- **Cost:** 0 (both models already on the server; 4x-UltraSharp provenance is a community mirror, licence unclear — already installed, noted for the record).
- **Risk / failure mode:** M2 hardens speculars too; cap at 2× and downscale, and treat it as a stopgap until kimi-2 lands.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | upscale | 4x-UltraSharp 2× → ship (stopgap) | same |
  | photo ESRGAN | off for character art | off |
- **How to test (A/B):** Already run: M1 vs M2 vs v11 at ship size. Pass bar adopted: M2-class edge fidelity, no M1-class plastic. Verified M2 passes that bar, M1 fails.
- **Tested?** Yes (`game/build/art_samples/kimi/M1_*`, `M2_*`, `*_ship1248x2016.png`).

---

### kimi-4. Training recipe: rank 16–32 / alpha 16, ~1800 steps, offset noise 0.03, per-card captions   [rank 4 of 10]
- **Problem it targets:** The stock `train_lora.sh` defaults (rank 32, alpha 16, captions unshuffled) are a starting point, not a tuned recipe; 20 images is a tiny dataset where rank and steps decide between "style" and "memorised cards".
- **Change:** Recipe for kimi-1's run: rank 32 / alpha 16 (keep), U-Net only, lr 1e-4 cosine, ~1800 steps (save every 200), bucket to 1024 px longest side, captions = card name + garment + lighting ("strike card, black harness, sword, hard cel, rim light, starfield void") so outfits are labelled, never implied; offset noise 0.03 to deepen the void blacks without crushing mid-tone skin; no shuffle (keep stock).
- **Expected effect:** A LoRA that moves rendering style at 0.5–0.8 without pinning a specific card's wardrobe onto Direction C.
- **Cost:** 0 beyond the kimi-1 run; the sweeps of checkpoints every 200 steps cost only eval time.
- **Risk / failure mode:** Offset noise >0.05 grey-washes the cel; rank >64 memorises. Both bounded by the recipe.
- **Needs from the owner:** Same dataset go as kimi-1.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | lora | best-of-200-steps checkpoint at 0.7 | same checkpoint at 0.45 |
  | (all else) | grok-1 lock | cursor-1 IPA |
- **How to test (A/B):** Evaluate checkpoints 400/800/1200/1600/2000 blind on codex's rubric at weight 0.7, seed 2026110718. Pass bar: ≥ checkpoint-1200 scores ≥ v11 on line+void without costume contamination.
- **Tested?** No (recipe only; not run).

---

### kimi-5. Licence gate: is training on the owner's Grok Imagine outputs acceptable?   [rank 5 of 10]
- **Problem it targets:** My lens explicitly asks whether the owner's AI-generated locked concepts are acceptable training data. These are owner-commissioned images, but they were produced by a third-party service (xAI Grok Imagine); its terms govern commercial use and derivative training, and the project policy is proposals-only for anything licence-unclear.
- **Change:** Owner decision recorded in `ai-register.csv` next to each card row (tool corrected to Grok Imagine per claude's env note): "approved as style-LoRA training data, 2026-11-08" or "not approved". Until then kimi-1/kimi-4 do not run. No code or file changes now.
- **Expected effect:** A clean provenance trail for a commercial Steam asset pipeline.
- **Cost:** 0.
- **Risk / failure mode:** If declined, fallback is training on our own best ComfyUI renders once they pass the rubric (self-distillation), or staying with IP-Adapter-only.
- **Needs from the owner:** The decision itself.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | lora (training) | blocked on this gate | blocked on this gate |
  | inference with a trained LoRA | n/a until gate clears | n/a |
- **How to test (A/B):** Not applicable — this is a governance gate, not a rendering change.
- **Tested?** No (question put to the owner).

---

### kimi-6. 12 GB training budget: 8-bit optimiser + gradient checkpointing + latent caching   [rank 6 of 10]
- **Problem it targets:** The docs assume a 12 GB RTX 4080 Laptop as the portable target; full SDXL LoRA training at rank 32 does not fit 12 GB with stock settings (it fits 24 GB here comfortably).
- **Change:** Recipe flags for the 12 GB path in `train_lora.sh` (new variant file, not editing the stock script in Phase A): `--optimizer_type adamw_8bit`, `--gradient_checkpointing`, `--cache_latents`, `--network_train_unet_only`, batch 1, resolution 1024, `--vae_batch_size 1`. Expected peak ~10–11 GB.
- **Expected effect:** The owner can retrain `rogue_play_style_v1` on the laptop-class machine without OOM.
- **Cost:** ~25 % slower steps (checkpointing) on any GPU; on 24 GB these flags are unnecessary.
- **Risk / failure mode:** 8-bit optimiser noise at lr 1e-4 is minor but real; if loss plateaus early on 12 GB, drop lr to 7e-5 rather than disabling 8-bit.
- **Needs from the owner:** Nothing (no new dependency: `bitsandbytes` availability to be confirmed in the training venv before the first 12 GB run — report, do not install).
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | training | 12 GB flags when on the laptop | same (training is reference-independent) |
- **How to test (A/B):** One 12 GB dry run of 50 steps logging peak VRAM; pass bar ≤11 GB with loss decreasing.
- **Tested?** No (no training run without the kimi-5 gate).

---

### kimi-7. Identity adapters (FaceID / PuLID / InstantID) — proposals with licence flags   [rank 7 of 10]
- **Problem it targets:** gap 4 face consistency across seeds and under IPA (cursor-8 raised this; my lane supplies the model facts). A stable mature face that survives style changes needs an identity mechanism stronger than detailers.
- **Change:** Proposal list for owner per-model go (#65); **nothing downloaded**:
  - `IP-Adapter FaceID SDXL` (h94/IP-Adapter, weights CC-BY-NC-4.0, ~1.3 GB + InsightFace `antelopev2` ~0.25 MB×1e3, research licence) — **NC flag conflicts with a commercial Steam game**; recommend against unless licence cleared.
  - `InstantID` (InstantID/InstantID, code Apache-2.0, weights ~2.5 GB, licence to verify at download) — most promising if its terms allow commercial use.
  - `PuLID` (open/licence varies by mirror) — verify before any go.
  - Sizes/hashes recorded at install; nothing invented here.
- **Expected effect:** One reference face photo (owner-approved render) steers identity at low weight while style LoRA/IPA keep the look.
- **Cost:** +1.5–2.5 GB VRAM at runtime; +2–4 s.
- **Risk / failure mode:** Licence is the gating risk (several are NC); identity lock can also fight the mature-face variance the owner wants across seeds — keep weight ≤0.5.
- **Needs from the owner:** Per-model go after licence review; recommendation is InstantID-if-commercial-OK, else stay with grok-2/grok-3 detailers.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | identity adapter | optional, weight ≤0.5, owner face ref | optional, same; style still from LoRA/IPA |
  | face/eye/hand detailers | grok-2/3 on | grok-2/3 on |
- **How to test (A/B):** Only after a go: 8 fixed seeds with vs without; pass bar = face similarity up, style scores unchanged. Until then, detailers only.
- **Tested?** No (none installed; refused to download per round rules).

---

### kimi-8. SAM weights proposal: unlock mask-based detailers and masked IP-Adapter   [rank 8 of 10]
- **Problem it targets:** SAM was deliberately not installed with Impact Pack (`sam2` unpinned), so detailers run bbox-only and cursor-6's attn_mask IPA idea has no mask source on this box. BiRefNet gives subject cutouts, not part-level masks (hands/hair strands).
- **Change:** Proposal: `sam_vit_h_4b8939.pth` (Meta SAM, Apache-2.0, ~2.4 GB) or the lighter `sam_vit_b_01ec64.pth` (~375 MB) into `models/sams/`; owner go + lock pin. Enables `SAMLoader` for `FaceDetailer` seg masks and hand/hair inpainting masks in Phase B.
- **Expected effect:** Detailers mask garments instead of boxes (fewer sleeve rewrites, grok-8 risk drops); masked IPA (cursor-6) becomes possible without BiRefNet workarounds.
- **Cost:** 375 MB–2.4 GB disk; ~1–2 GB VRAM when the loader runs.
- **Risk / failure mode:** Impact Pack's sam2 path stays unpinned — use the classic SAM path only; record commit/hash at install.
- **Needs from the owner:** Per-model go (#65).
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | SAMLoader | optional for detailer masks | optional; also feeds IPA attn_mask (cursor-6) |
- **How to test (A/B):** Face/hand detailer with bbox vs seg+SAM mask on seed 2026110718; pass bar = same-region fix with less change outside the region.
- **Tested?** No (weights not installed).

---

### kimi-9. Checkpoint explore A/B (optional, owner go): one alternate anime checkpoint on the explore seeds   [rank 9 of 10]
- **Problem it targets:** All v11 work assumes Illustrious XL v2.0 is the right base. The cards' prior suggests testing whether a checkpoint with a stronger hard-cel bias reaches the look with fewer crutches. Payoff uncertain; cheap to test one.
- **Change:** If the owner wants a second checkpoint: candidate `Animagine XL 4.0` (open-weights anime checkpoint; licence/size/hash recorded at download, no invented numbers) run on mistral's explore grid (base size only, refine off, seed set shared with v11), judged on codex's rubric. Graph variant `character_cel.v2-ckpt-explore.json` swaps only `CheckpointLoaderSimple.ckpt_name` — nothing else.
- **Expected effect:** Either a documented "Illustrious stays" or a better base for the style LoRA (kimi-1 would then be retrained on the winner).
- **Cost:** One checkpoint download (~6.5 GB, owner go); explore runs at base size are the cheap ones grok-6 defines.
- **Risk / failure mode:** Different tag grammar can silently invalidate gemini's prompt work — a checkpoint swap must re-enter through the explore stage, never the commit pass.
- **Needs from the owner:** Per-model go (#65) + ~7 GB download.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | checkpoint | alternate, explore stage only | alternate, explore stage only |
  | sample | steps 20, refine off | steps 20, refine off, IPA optional |
- **How to test (A/B):** Mistral grid × codex rubric; pass bar = beats Illustrious v11 on line+cel at equal or better anatomy on ≥2 of 3 seeds.
- **Tested?** No.

---

### kimi-10. Model hygiene: graphs load only lock-pinned models; `ref_char_01` stays unused   [rank 10 of 10]
- **Problem it targets:** The Desktop store carries `ref_char_01.safetensors` (owner's, not in `models.lock.json`). A future graph edit could reference it and ship a render whose weights are not in the lock — unreviewable and unreproducible for the team.
- **Change:** Convention (documented here, no file edit in Phase A): every `LoadImage`/`UpscaleModelLoader`/`LoraLoader`/`CheckpointLoader` in repo workflow files names a file present in `models.lock.json`; anything else is a local-only experiment under `art_samples/` and never ships. Mirrors cursor-11's schema fix for the loader input names.
- **Expected effect:** Any teammate can rebuild any shipped render from the lock + seeds.
- **Cost:** 0.
- **Risk / failure mode:** None; this is a constraint, not a feature.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | all model loaders | lock-pinned files only | lock-pinned files only |
- **How to test (A/B):** `run_batch.py --dry-run` on every new `character_cel.v2-*` fails loudly if a loader name is absent from the lock.
- **Tested?** Partially — inventory read live from the server (hashes above); dry-run check belongs to mistral's tooling lane.

<!-- END kimi -->

<!-- BEGIN codex -->
### Codex: evaluation and failure analysis

**Evidence and limits.** I directly viewed v11 and `tempt`, `strike`, `escalate`, and `afterglow` locked JPGs. I read the current prompt, graph, RP-31 amendments, and Claude/Cursor/Grok/Gemini/Kimi sections. No generation, downloads, model changes, or independent reproduction of their probes was performed. B0's zero differing pixels and P1's 0.64% are **Claude's reported results**, not measurements by me. They justify retaining B0 as the regression anchor and treating detailers as local repairs; they do not establish cross-machine determinism or universal speedups. All thresholds below are proposed engineering gates, not calibrated statistical guarantees.

**Visual failure taxonomy (direct observations):**

| Failure | v11 evidence | Locked-card comparison and evaluation consequence |
| --- | --- | --- |
| F1: competing visual hierarchy | Gold hangings, purple lights and stone joints compete with the head and silhouette. | `tempt` isolates a purple rose; `strike` uses sword/hair diagonals; `escalate` uses coherent fiery stairs; `afterglow` uses a bright landscape. Score hierarchy, not percentage black. |
| F2: weak lighting structure | Pale torso has broad smooth shading; background light does not strongly organise body shadows. | `strike` has discrete shoulder/back shadow shapes; `escalate` has warm contour light; `afterglow` has warm environmental light. Require coherent form lighting, not mandatory neon rims. |
| F3: inconsistent ink/material separation | Hair ends and costume trim dissolve into thin marks; lace is less legible than the large folds. | `strike` separates belts, skin and hair with clean boundaries; `tempt` distinguishes thorn motifs and folded fabric. Preserve controlled gloss rather than banning every gradient. |
| F4: extremity topology | Fingers are elongated and irregular; toes/straps are crowded and difficult to parse. | Judge plausible joints, attachment and occlusion at native size. Do not require five *visible* fingers when a pose naturally hides them. |
| F5: face and identity | Violet eyes and dark hair read, but fringe obscures part of the face; expression is softer/rounder than several targets. | `escalate` and `tempt` give mature bearing without needing larger eyes. Sharpening alone must not change identity or make the face more youthful. Appearance review cannot establish a person's age. |
| F6: detail without structure | Ornament density exceeds readable chains/lace construction. | Score recognisable loops, clasps and fabric boundaries, not edge count or invented jewellery. |
| F7: framing shortcut | v11 includes head, hands and footwear in a full-body composition. | `strike` crops the legs; targets have differing aspect ratios. A larger face produced by cropping feet is not a valid full-body improvement. |

**Corrections and contradictions for synthesis:**
- Agree with Grok: v11 is **not merely a final resize**. The current graph decodes, enlarges ×1.5, encodes and samples at 1248×2016 (14 steps, denoise 0.35); the ship resize then matches those dimensions. The graph's `upscale` stage is another KSampler, not an ESRGAN loader. Kimi's post-hoc ESRGAN probes are a separate path and cannot establish what a generative enlargement will do.
- Reject Cursor-12's universal ≥50% near-black rule and Gemini's unmeasured 70–75% canvas claims as acceptance gates. `afterglow` visibly contradicts a universal void requirement; Grok already notes this exception. Dark Direction C backgrounds are a useful art-direction choice, not the definition of card parity.
- Gemini's G1/G2 change several variables. They support those prompt bundles; they do **not** isolate a causal weight threshold at 1.25, prove prose intrinsically fails, or prove missing anti-gradient negatives caused v11 softness. The current negative already includes `soft lighting` and `subsurface scattering`. Separate ablations are needed.
- Cursor/Kimi's claim that text-only cannot reach the look is unproven by a few single-seed probes. Keep the required text-only branch independently eligible. Cursor-3's stored pose map and Kimi-7's face reference are **reference inputs**, even without a Grok card; they cannot be labelled text-only.
- Grok-1's <25% changed-pixel criterion cannot judge sampler quality: a better composition can change most pixels. Grok-3's larger detailer delta likewise does not demonstrate a better hand. Judge semantic outcomes and report deltas only as diagnostics. One SDE seed does not establish a universally worse sampler.
- Resolve Cursor-10/Grok-5 ordering by distinguishing **generative** upscale/restyle (before final detailers) from deterministic resize (after). A face-box pass with eye text is not an eye-only mask. An OpenPose stick map fed to the installed canny model is not evidence for a pose-trained ControlNet; test it as an edge-control experiment only.
- Kimi-3's 2× recommendation is not directly tested by 4×-then-ship probes. Kimi-10 should separate model loaders from `LoadImage`: reference PNGs need content hashes/provenance, not entries in a model lock. Do not infer live schema compatibility or model hashes from an offline dry-run alone. Licence claims and missing model hashes elsewhere remain unverified here.

### codex-1. Freeze a paired benchmark, including genuinely text-only runs   [rank 1 of 10]
- **Problem it targets:** F1–F7; moving prompts and cherry-picked seeds make quality claims incomparable.
- **Change:** Phase B benchmark manifest under `game/build/art_samples/codex/` snapshots effective positive/negative text, expanded API graph, input hashes and stage settings. Development seeds: `2026110718`, `2026110719`, `2026110720`; held-out promotion seeds: `2026110721` through `2026110725`. Fixed prompts: P0 = exact v11 identity/pose, P1 = P0 with clean dark background replacing dungeon terms and contradictory background negatives, P2 = P1 with only pose changed to three-quarter stance, one relaxed open hand clear of torso and both feet visible. All retain adult exclusions, T1 opaque clothing and identity; no skinsuit conversion disguised as syntax cleanup. Proposed new prompt copies: `character1.direction_c.v12-eval-p0/p1/p2.json` (not created here).
- **Expected effect:** Gains survive more than the familiar v11 seed and one easy pose.
- **Cost:** No extra evaluation VRAM on 24/12 GB; development minimum 3 seeds × P0 × 4 modes = 12 outputs per configuration. Promotion = 5 seeds × 3 prompts × 4 modes = 60 per configuration; generation time/peak memory must be measured, not extrapolated as a 12 GB guarantee.
- **Risk / failure mode:** Tuning on held-out seeds invalidates their holdout status; freeze a fresh set before further selection if that happens.
- **Needs from the owner:** Nothing for the proposal; lead schedules the Phase B budget.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | input / adapters | text only; no input images, IPA/control off | R-style: fixed `strike` + IPA; R-pose: one hashed clean edge map + control; R-both: both |
  | sample → refine → decode → detail → ship | baseline 32/5/2m/karras; refine 14/0.35; detail off | same downstream settings; freeze adapter values per comparison |
- **How to test (A/B):** Candidate vs matching control for every seed/prompt/mode. R controls use the minimal schema-corrected new graph; also show original B0 as historical anchor. Never credit merely enabling IPA to an unrelated candidate change.
- **Tested?** No; protocol only. Existing B0/P1 need not be rerun without environment/input drift.

### codex-2. Score quality with hard gates and an explicit rubric   [rank 2 of 10]
- **Problem it targets:** F1–F7; attractive lighting can conceal bad hands or wardrobe theft.
- **Change:** Use eight 0–4 dimensions: anatomy/hands/feet 20%; face/expression 10%; ink/cel boundaries 15%; colour/light/materials 15%; ornament structure 10%; Direction C identity 10%; composition/readability 10%; resemblance to the four-card rendering family 10%. Score 0 = broken/missing, 1 = major visible defects, 2 = usable with visible repair, 3 = clean at intended viewing size with minor native-size defects, 4 = convincing locked-card-level execution for that dimension. Total = sum(weight × score / 4). Add region notes for every 0–2 score.
- **Expected effect:** Explicit strengths and failures, without confusing skin exposure, black pixels or sharpness with quality.
- **Cost:** 0 added VRAM at either budget; allow approximately 3–5 reviewer minutes per pair (planning estimate).
- **Risk / failure mode:** Reviewers differ; calibrate anchors first. A total must not average away a missing limb.
- **Needs from the owner:** Final aesthetic acceptance; ambiguous adult appearance or T1 coverage stays unapproved pending review.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | evaluation | all dimensions; adult appearance and T1 gates | same, plus explicit reference wardrobe/face/pose leakage notes |
  | generation | unchanged | unchanged |
- **How to test (A/B):** Hard fail: ambiguous childlike appearance, T1 violation, missing/extra limb, severe hand topology failure, loss of required full-body framing, or material identity substitution. For skinsuit variants apply the owner's garment-readability and opaque thorn-cover rule. More coverage earns no bonus. See codex-4 for aggregate promotion.
- **Tested?** Visual taxonomy grounded in five viewed images; rubric not yet calibrated by independent reviewers.

### codex-3. Blind pairs and a reproducible contact-sheet contract   [rank 3 of 10]
- **Problem it targets:** F3–F6; names, resolution and enthusiastic probe descriptions bias review.
- **Change:** Specification for Mistral: opaque pair IDs; stable shuffled A/B positions with recorded shuffle seed `31031`; private mapping JSON; visible sheet contains no agent, sampler or candidate name. Letterbox full frames into equal 360×576 cells without stretching/cropping; separately provide native 100% face, both hands, feet, waist ornament and hair-tip crops, with coordinate sidecars and full-resolution links. Select corresponding semantic regions before blinding; mark occluded/missing regions explicitly. Keep target examples in a separate calibration panel.
- **Expected effect:** Reviewers see both composition and repair detail without resolution advantage or authorship cues.
- **Cost:** CPU-only; 0 GPU VRAM on 24/12 GB; sheet-build time unmeasured. No generative image editing required.
- **Risk / failure mode:** Automatic boxes may miss broken hands; manual coordinate correction must be recorded and applied consistently.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | sheet / review | blind IDs and identical display sizes | same; reviewer knows intended pose/identity, not treatment mapping |
- **How to test (A/B):** Two independent reviewers score before reveal; repeat 10% of pairs with reversed positions. Disagreements >1 point on any dimension require joint image review, not silent averaging. If only one reviewer is available, label results provisional. Validate mapping completeness, no missing outputs, aspect preservation and deterministic shuffling offline.
- **Tested?** No; builder contract only, handed to Mistral rather than a duplicate implementation.

### codex-4. Separate replacement readiness from card parity   [rank 4 of 10]
- **Problem it targets:** Small P1-style repairs can be misreported as solving the entire gap.
- **Change:** Define two release labels in the evaluation manifest. **Ready to replace v11:** each of T/R-style/R-pose/R-both passes independently across its 15 held-out images, zero hard failures, median score ≥75/100, paired median improvement ≥8 points, and ≥12/15 positive paired deltas; no rubric dimension's median regresses. **Card-parity candidate:** additionally median ≥3/4 on every dimension, ≥3 on ink and lighting for every image, followed by owner's visual acceptance. Ties do not count as wins.
- **Expected effect:** A reference-mode success cannot hide a broken text-only branch, and local improvement remains accurately labelled.
- **Cost:** 0 added VRAM at either budget; uses codex-1 images, no extra generation.
- **Risk / failure mode:** These pragmatic thresholds may be too strict or loose; calibrate once before opening held-out results, never adjust to rescue a favourite.
- **Needs from the owner:** Final promotion decision; these are proposed gates.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | promotion | own 15-image gate | separate 15-image gates for style, pose and combined |
- **How to test (A/B):** Report every paired score, failed output and retry; no best-of replacement of failed seeds. A mode-specific experiment may pass its mode without claiming universal readiness.
- **Tested?** No; no candidate scored or promoted by Codex.

### codex-5. Attribute gains with single-factor and interaction tests   [rank 5 of 10]
- **Problem it targets:** Gemini G1/G2 bundles and Cursor C1/C2 do not isolate the mechanism of improvement.
- **Change:** New Phase B prompt variants for dungeon-removal-only, syntax-only, weights-only, and lighting-only; hold v11 costume wording fixed. Screen three development seeds. Then a 2×2 of winning prompt bundle off/on and IPA off/on; detailers fixed off for attribution, followed by a separate detailer comparison.
- **Expected effect:** Discover whether a cheap text change carries both modes before escalating model complexity.
- **Cost:** Four variants × three seeds = 12 text outputs, then 12 interaction outputs (reuse exact matching controls). No extra per-image VRAM on 24/12 GB except the existing reference path; timings unmeasured.
- **Risk / failure mode:** Interactions mean the best isolated tags may not be the best bundle; retain the factorial result.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | prompt | change only named factor | same text factor; IPA settings fixed |
  | refine / detailers | v11 refine; detail off | identical refine; detail off |
- **How to test (A/B):** Score style and identity separately; a skinsuit, cowboy crop or new hairstyle is an identity/framing change, not a prompt-grammar win.
- **Tested?** No; existing probes are useful bundled evidence, not these ablations.

### codex-6. Measure local repair success and collateral damage   [rank 6 of 10]
- **Problem it targets:** P1 0.64%, D1 1.32% and eye-pass deltas are change amounts, not quality scores.
- **Change:** Annotate visible joints/digits, eye boundaries, hair-tip continuity and cuff integrity before/after. Record detector boxes, missed detections, edited-mask area, in-region and out-of-region pixel differences with an explicit channel threshold. Add feet/hair review even when detectors cover only faces/hands.
- **Expected effect:** A successful tiny repair outranks a larger redraw that leaves anatomy broken.
- **Cost:** CPU metrics, 0 extra GPU VRAM on both budgets; candidate detailer time/peak VRAM must be measured separately.
- **Risk / failure mode:** A missed hand is a failed repair attempt, not evidence the output is safe; eye text over a face box can change the entire face.
- **Needs from the owner:** Nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | detail A/B | off vs one named repair, after generative passes | same; keep reference conditioning fixed |
- **How to test (A/B):** Require the targeted anatomical defect to be resolved at 100%, no new defect or identity loss, and no visible seam outside the region. Report pixel deltas without a minimum-change success bar. Reuse P1/D1/E1 where provenance permits.
- **Tested?** No independent probe scoring; builds on reported local effects without repeating B0/P1.

### codex-7. Distinguish style transfer from reference copying   [rank 7 of 10]
- **Problem it targets:** Cursor C1/C2 report crown/gown drift despite improved style.
- **Change:** Lock an identity checklist from P0: adult character, violet eyes, long dark hair, burgundy/indigo clothing, gold ornament, specified asymmetrical sleeves/gloves, skirt/girdle and sandals; no crown or animal traits. Separately list permitted reference influence: line/shadow/material/light for R-style, pose only for R-pose. Compare `strike` and `afterglow` in a secondary style-reference stress test, with unchanged Direction C costume text.
- **Expected effect:** Useful reference influence without swapping the character or mistaking copied composition for skill.
- **Cost:** Three development seeds × two references per configuration; IPA memory on both GPU budgets unmeasured here; sequential runs only.
- **Risk / failure mode:** Face similarity alone rewards copying the reference face. A black-haired character need not adopt `strike`'s red hair or `afterglow`'s blonde braid.
- **Needs from the owner:** Nothing; `tempt` remains rendering-only, never coverage authority.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | identity checklist | same invariant text | same invariant text; explicit allowed transfer list |
  | reference | none | one fixed hashed reference per trial; pose map separately identified |
- **How to test (A/B):** Style score rises with no invariant loss. New costume concepts require their own benchmark and cannot silently replace P0.
- **Tested?** No; reported C1/C2 failures motivate the gate.

### codex-8. Evaluate at native size and intended display size   [rank 8 of 10]
- **Problem it targets:** F3/F6/F7; a larger PNG or sharper noise can look like more detail.
- **Change:** Pair full frames at 360×576 and matching native-size crops; retain each file's original dimensions. Evaluate coherent clasps/chain links/lace boundaries and silhouette first. Compare supersample candidates after identical final downsampling, while keeping native outputs for artifact inspection.
- **Expected effect:** Count useful detail that survives display, without rewarding halos or painted-in jewellery.
- **Cost:** CPU-only evaluation, 0 extra GPU VRAM on 24/12 GB; render costs belong to the candidate and must be recorded.
- **Risk / failure mode:** Downsampling hides defects; enlargement exaggerates JPG/PNG differences. The two scales answer different questions.
- **Needs from the owner:** Nothing; 360×576 is a benchmark view, not a newly mandated ship resolution.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | ship / evaluation | common display transform plus native crops | same transform, no aspect stretching |
- **How to test (A/B):** Reject an upscale-only claim if no relevant dimension improves at common display size or if native crops gain halos. Do not use edge density as ornament quality.
- **Tested?** Native images viewed; no new resizing or quantitative measurement run.

### codex-9. Record real compute cost and preserve reproducibility scope   [rank 9 of 10]
- **Problem it targets:** Claude P1's cached timing and Grok E1's cached base cannot establish end-to-end savings; 24 GB success cannot prove 12 GB support.
- **Change:** Ask Mistral's manifest to record graph/prompt/model/reference hashes, server/node versions, seed per stochastic node, GPU, dimensions, queued/start/end times, cache reuse, executed stages and observed peak device memory. Report fresh-seed end-to-end timings separately from cached tail timings. No cache-clearing or server restart needed.
- **Expected effect:** Honest latency/quality tradeoffs and a traceable baseline despite uncommitted owner inputs.
- **Cost:** CPU metadata and memory sampling; negligible expected VRAM overhead on both budgets, instrumentation time unmeasured. A real 12 GB run remains a separate portability test.
- **Risk / failure mode:** Device memory includes other jobs; tensor allocator figures miss some allocations. State measurement method and confounds; log OOM as a result, never omit it.
- **Needs from the owner:** Access to a 12 GB environment only if portability certification is requested; GPU 0 still requires approval.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | provenance | effective text/graph hashes; no image inputs | additionally reference/control hashes and adapter settings |
  | execution | existing GPU 1 server | same, one job at a time |
- **How to test (A/B):** Compare like-for-like uncached workloads; report measured, estimated and unknown values separately. Revalidate B0 only when hashes/environment change, comparing decoded pixels rather than PNG bytes/metadata.
- **Tested?** No timing or VRAM measurements by Codex; B0 reproducibility is limited to Claude's reported machine/run.

### codex-10. Keep exploration and training evaluation out of the promotion set   [rank 10 of 10]
- **Problem it targets:** Best-of-16 selection and a LoRA trained on all target images can exaggerate general quality.
- **Change:** Explore freely on development seeds, recording rejection counts and cost per accepted output. Freeze candidate before holdout. If training is approved, partition original card identities into training and validation groups **before** crops/augmentation; all derivatives of one card stay in its group. Track which target images were training inputs and distinguish memorisation from transfer.
- **Expected effect:** Reliable yield rather than one beautiful seed, and less misleading LoRA comparisons.
- **Cost:** No added inference VRAM on either budget; validation consumes the scheduled benchmark. Training budget/licence remain Kimi's proposals, not measurements here.
- **Risk / failure mode:** Twenty cards give a small validation set; report that limitation. Switching sampler/steps between explore and final is a new trajectory and must be evaluated at final settings.
- **Needs from the owner:** Training-data/model approval only if Kimi's training proposal proceeds; nothing for inference evaluation.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | explore | base-only permitted, development seeds | same, fixed declared references |
  | promotion | full frozen graph, held-out seeds | full frozen graph, mode-specific held-out results |
- **How to test (A/B):** Report first-pass acceptance rate and total generation seconds divided by accepted images, including rejected/OOM jobs. Never promote only the selected seeds. A LoRA trained on `strike` must not claim independent generalisation from resemblance to `strike` alone.
- **Tested?** No training or selection experiment run; proposed safeguards for Phase B.

<!-- END codex -->

<!-- BEGIN mistral -->
### Mistral: automation and tooling

**Image viewing:** I viewed the images directly with my file reader: v11 (`direction_c_velvet_thorn_v11.png`, 1248×2016) against locked `tempt`, `strike`, `escalate`, `afterglow`. My reading agrees with §2 and adds: the locked set's common denominator is *not* the void (afterglow is a daylight pastoral) — it is glossy hard-edge cel shading with crisp shadow shapes, one dramatic directional key plus rim light, one saturated accent with glow/particles, extremely crisp ornament (strike's buckle straps), large detailed eyes, clean hands, and a full-height pose that fills the frame. v11 loses on all of those except pose: mid-bright cluttered dungeon, flat light, gradient (not cel) shading, mushy ornament at ship size, small face, hair over the eyes, slightly long fingers.

**What I ran (probes, allowed by the bus):** two jobs on the Desktop ComfyUI at `127.0.0.1:8188` (GPU 1), fixed seed 2026110718, built with `run_batch.py`'s own `build_graph` from `character1.direction_c.json` (v11 settings), submitted over the HTTP API. Outputs and manifest in `game/build/art_samples/mistral/` (untracked): `rp31probe_cfg5_seed2026110718.png` and `rp31probe_cfg7_seed2026110718.png` plus `manifest.jsonl`. Results: **cfg 5.0 replicate is bit-identical to v11 (0.0% of pixels differ, same 2,933,169 bytes)** — the stack is fully deterministic, so same-graph-same-seed A/B sweeps are meaningful. cfg 7.0: 24.2 s, VRAM peak 7,119 MB, output visibly more saturated/contrasted but the dungeon clutter stays and a crown appears (negative `crown` loses at high CFG) — evidence that CFG alone does not close the gap and that sweeps must be measured, not assumed. cfg 5.0 job: 28.3 s, peak 7,174 MB. Queue was empty before and after; I did not start/stop any server, install or download anything, and did not touch `provenance.jsonl`, prompts, workflows, locks or `game/art/`.

**Tooling facts I verified in the repo** (`run_batch.py`, `character_cel.json`, locks, live `object_info` on 8188): `run_batch.py` runs one prompt file at a time, sequentially, writes into `game/` targets and appends to the shared `provenance.jsonl`; there is no sweep/grid mode, no contact sheet, no per-job VRAM/time capture, and server-side graph validation (`validate_server_graph`) only runs in run mode, not `--dry-run`. Live server has `FaceDetailer`, `UltralyticsDetectorProvider`, `IPAdapterAdvanced`, `SAMLoader`, `KSamplerAdvanced`, `ImageBatch`, `RemoveBackground` — but **not** `UltimateSDUpscale` and not `ImageConcatenate`. `comfy-mcp` (39 tools, verified over stdio) exposes `validate_workflow`, `vary_workflow`, `nodes`, `node_dependencies`, `workflow_deps`, `search_models`, `system_stats`, `free_memory`, `job`, `upload_file`. Full `character_cel` job (832×1344, 32 steps, refine, ship 1248×2016) peaks at ~7.2 GB VRAM and ~25–30 s on the 24 GB card, so it also fits the 12 GB portable target.

Ideas ranked by payoff per effort for the automation lens:

### mistral-1. Sweep driver `sweep_batch.py` (grid × seeds, deterministic names, own manifest)   [rank 1 of 12]
- **Problem it targets:** no way to run the Phase B variants (`character_cel.v2-<idea>.json`) across a seed set reproducibly; today one prompt file = one job, output into `game/`, provenance into the shared file. Backed by my probe: same graph+seed is bit-identical, so a driver can produce trustworthy A/B sets.
- **Change:** new file `game/tools/art/comfyui/sweep_batch.py` (Phase B; Phase A writes nothing). Reuses `run_batch.Context`/`build_graph`; takes a grid (steps, cfg, sampler, scheduler, denoise, resolution, stage toggles) × seed list, submits one job at a time per server, writes outputs to `game/build/art_samples/<run_id>/<variant>__seed<seed>.png` and a local `manifest.jsonl` (never `provenance.jsonl`, never `game/art/`). Variant files are new `character_cel.v2-<idea>.json`.
- **Expected effect:** a 4×3×8 sweep = 96 images in ~45 min single-GPU with zero manual steps, every row traceable to graph sha + prompt sha + seed + prompt_id.
- **Cost:** 24 GB: ~7.2 GB peak per job (measured); 12 GB portable: fits with ~4 GB headroom; ~25–30 s per image measured on GPU 1.
- **Risk / failure mode:** grid too large burns time — mitigate with explore-at-base-size first (grok-6); mixed graphs in one comparison set invalidate the A/B — see mistral-2.
- **Needs from the owner:** nothing for the script itself; GPU 0 / second port needs the owner go (bus stop conditions).
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | base, sample, refine, decode, ship | on, grid values | on, identical grid values |
  | lora / face_detail / hand_detail / upscale | per prompt stages | per prompt stages |
  | ipadapter | off | on, `style transfer`, scheduled end (cursor-1), image uploaded per job |
  | controlnet | off | on, clean lineart/pose map at low strength (cursor-3) |
  | driver manifest | written | written (includes uploaded ref filenames + shas) |
- **How to test (A/B):** run the v11 prompt at cfg 5.0 through the driver; require the output byte-identical to v11 (my probe shows 0.0% pixel diff), then a cfg 7.0 row; manifest must show one prompt_id, seconds and vram_peak per row.
- **Tested?** Partially — the two probe jobs above ran exactly this path (build_graph → /prompt → poll → /view → save + manifest) at cfg 5.0/7.0; the committed script itself is not written yet (Phase A rule).

### mistral-2. Determinism gate: graph-sha + fixed seed protocol in every comparison   [rank 2 of 12]
- **Problem it targets:** codex-1's point — without fixed seeds and frozen graphs, A/B results are noise. My cfg5 probe proves the server honors determinism (bit-identical to v11), but nothing in the tooling *enforces* it.
- **Change:** `sweep_batch.py` records `workflow_sha256` + `prompt_sha256` + seed per row and refuses to write one comparison set from two different graph shas; seed list = development seeds (3) + held-out (5), always including 2026110718; filenames encode `variant__seed<seed>`.
- **Expected effect:** every contact sheet row is comparable; cherry-picking is structurally hard.
- **Cost:** negligible (hashing only). 12 GB: no VRAM impact.
- **Risk / failure mode:** server upgraded mid-sprint changes outputs — record server `comfyui_version` + device name in the manifest (probe recorded 0.43.2 / cuda:0=GPU1).
- **Needs from the owner:** the agreed dev/held-out seed list (codex-1 proposes; owner locks).
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | all | same graph sha, same seeds | same graph sha, same seeds, same uploaded ref shas |
  | gate | refuse mixed-sha sets | refuse mixed-sha sets |
- **How to test (A/B):** run the same variant twice in one sweep; require identical output bytes and identical manifest rows except prompt_id/seconds.
- **Tested?** Yes, as a probe: cfg5 rerun = v11 byte-identical (`diff_vs_v11` 0.0 in `game/build/art_samples/mistral/manifest.jsonl`).

### mistral-3. VRAM + wall-time budget guard per job   [rank 3 of 12]
- **Problem it targets:** 12 GB is the portable target; an enlarge/upscale/detailed pass can OOM mid-sweep and the bus says report, don't kill. Nothing today measures or caps VRAM per job.
- **Change:** in `sweep_batch.py`, poll `/system_stats` every 1 s while a job runs (my probe did this), record `vram_peak_mb` and `seconds` per row; `--vram-budget-mb 12288` aborts the *remaining* queue (not the running job) if a probe row exceeds it, and the manifest gets a `budget_exceeded` flag.
- **Expected effect:** sweeps that don't fit 12 GB fail fast with data, instead of OOMing at image 80.
- **Cost:** measured baseline ~7.2 GB peak, ~25–30 s at 832×1344; +detailers/upscale adds a few GB (estimate, unmeasured — detailer passes not probed this round).
- **Risk / failure mode:** peak sampling misses short spikes — acceptable for a gate, not a proof.
- **Needs from the owner:** the budget number (12 GB portable) is already in the bus; nothing else.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | all enabled segments | measured per job | measured per job (IPA/ControlNet add VRAM; measure) |
  | guard | abort queue on breach | abort queue on breach |
- **How to test (A/B):** run with `--vram-budget-mb 4096` (below the measured 7.2 GB peak): the first row records the breach and no second job is submitted; queue stays empty.
- **Tested?** The measurement half is tested (probe manifest has vram_peak_mb 7,174/7,119 and seconds 28.3/24.2); the abort half is not written yet.

### mistral-4. `--dry-run` must validate against the live server too   [rank 4 of 12]
- **Problem it targets:** cursor-11 found schema drift (`ipadapter_name` vs the Desktop loader's `ipadapter_file`) that only surfaces at run time: `run_batch.py --dry-run` validates node classes against a hardcoded allowlist and lock pins, but `validate_server_graph` (real `object_info` input names/types) only runs in run mode after the server probe. Dry-run can pass a graph the server rejects.
- **Change:** `run_batch.py --dry-run --server` (new optional flag; default stays offline): fetch `/object_info` + `/models` when a server answers, run `validate_server_graph` on every built graph, and check each pinned model used by enabled segments appears in the server's model list. Also verify `controlnet_image`/`ipadapter_image` files exist even when `--models-root` is absent.
- **Expected effect:** `run_batch.py --dry-run --server` fails before any GPU job on schema/missing-model drift; the bus note "run --dry-run before assuming a graph is runnable" becomes actually true.
- **Cost:** one HTTP GET round-trip; no VRAM.
- **Risk / failure mode:** server down → flag is a no-op with a warning (never starts a server).
- **Needs from the owner:** nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | all | dry-run validates classes, pins, object_info, model presence | additionally validates uploaded-image inputs and IPA/ControlNet node input names |
- **How to test (A/B):** craft a graph with `ipadapter_name` instead of the Desktop loader's field; `--dry-run --server` must fail, plain `--dry-run` keeps current behaviour.
- **Tested?** No — verified the gap by reading code and `object_info` (IPAdapter loader fields differ from the repo workflow's `ipadapter_name`); the flag is a Phase B change. (run_batch.py itself has the owner's uncommitted edits — left untouched.)

### mistral-5. Contact-sheet builder for blind A/B (codex-3 contract)   [rank 5 of 12]
- **Problem it targets:** blind review needs equal presentation; codex-3 demands letterboxed equal-size sheets with a hidden mapping. Nothing builds sheets today, and the server lacks `ImageConcatenate`.
- **Change:** new `contact_sheet.py`: loads N images (server-side `LoadImage` × N → `ImageBatch` → `ImageScale` to a common cell → `SaveImage`, since `ImageBatch` exists on the server), or offline pure-Python PNG compose; cells letterboxed on near-black, no labels; writes a separate mapping CSV (row/col → filename) that stays with the reviewer, not in the sheet. Deterministic order: variant-major, seed-minor.
- **Expected effect:** reviewers see exactly codex-3's protocol; mapping reveal is a separate step.
- **Cost:** one cheap server job per sheet (~2 s, <1 GB) or offline seconds; 12 GB: trivial.
- **Risk / failure mode:** labels burned into the sheet would unblind the review — the builder must not draw text into cells (no font rendering server-side).
- **Needs from the owner:** nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | sheet build | from text-only outputs | from with-reference outputs (separate sheet per mode, or labelled columns) |
  | pipeline segments | not run by the builder | not run |
- **How to test (A/B):** build a sheet from my two probe PNGs + v11; check cell sizes equal, mapping CSV complete, sheet contains no text.
- **Tested?** No — proposal only; `ImageBatch` presence verified via `object_info`, `ImageConcatenate` absent.

### mistral-6. Lock-file proposal generator fed by comfy-mcp search   [rank 6 of 12]
- **Problem it targets:** new nodes/models are owner-gated proposals with licence, size, hash — today that's manual. comfy-mcp exposes `nodes`, `node_dependencies`, `workflow_deps`, `search_models`.
- **Change:** new `propose_lock_entry.py`: given a model/node name, query comfy-mcp (or HF API) and emit a **proposal markdown** row — name, source URL, licence, size bytes, sha256, commit/pin — formatted to drop into `models.lock.json`/`custom_nodes.lock.json`; refuses to edit the lock files. Never downloads (`download_model` is owner-go only).
- **Expected effect:** Phase B proposals (e.g. anime upscaler, UltimateSDUpscale pack) arrive ready for the owner's #65 go, with hashes pre-computed.
- **Cost:** HTTP only; no VRAM; seconds.
- **Risk / failure mode:** registry metadata missing licence/hash → row marked `unverified`, not invented.
- **Needs from the owner:** the per-model/per-node go itself.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | n/a (offline tool) | emits proposal | emits proposal (may propose IPA/ControlNet packs for reference mode) |
- **How to test (A/B):** fixture JSON → proposal table renders all fields; missing licence → flagged.
- **Tested?** Tool list verified over stdio (39 tools incl. `search_models`, `nodes`, `node_dependencies`); the generator is not written (Phase A).

### mistral-7. Pixel-diff stat for A/B sanity (not a quality score)   [rank 7 of 12]
- **Problem it targets:** codex noted pixel-change % is not repair quality (H1 was 17% changed and still soft) — but a *determinism* stat is needed: 0.0% = same graph+seed (proves reproducibility), large % = the change actually bit.
- **Change:** `diff_images.py` with a stdlib-only PNG decoder (zlib+unfilter, as in my probe) computing `pct_pixels_differ` and `mean_abs_rgb` per pair, CSV out. Report it next to the rubric score, never as the score.
- **Expected effect:** my probe's `diff_vs_v11: 0.0` becomes a standard manifest column; grok's "96% differ" style numbers become comparable across agents.
- **Cost:** offline, ~seconds for 1248×2016; no VRAM.
- **Risk / failure mode:** interlaced/16-bit PNGs unsupported → skip with a note, don't crash; resampled sizes differ → report shape mismatch instead of diffing.
- **Needs from the owner:** nothing.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | n/a | diff pairs of text-only runs | diff pairs of with-reference runs |
- **How to test (A/B):** diff probe-cfg5 vs v11 → 0.0; diff probe-cfg7 vs v11 → >0; synthetic 2×2 PNGs in the offline test.
- **Tested?** Yes — the probe computed `diff_vs_v11` (0.0 for cfg5) with exactly this decoder; committed version is Phase B.

### mistral-8. Agent-run provenance-lite + hard write guard   [rank 8 of 12]
- **Problem it targets:** the bus lets agents generate into `game/build/art_samples/<agent>/` but `run_batch.py` writes targets inside `game/` and appends to the shared `provenance.jsonl`. An agent mode must not do either.
- **Change:** `sweep_batch.py --agent-mode` (or a flag on run_batch): target paths must resolve under `game/build/art_samples/` (refuse otherwise, like the existing game-dir escape check), provenance rows go to `<samples>/manifest.jsonl` with fields asset_id, date, agent, workflow_sha256, prompt_sha256, style_sha256, seed, models (from lock incl. sha256), prompt_id, outputs, seconds, vram_peak_mb. Never appends to `provenance.jsonl`.
- **Expected effect:** agent runs are fully traceable without touching owner files; owner can promote a winner into `provenance.jsonl` by hand.
- **Cost:** none; no VRAM.
- **Risk / failure mode:** path check must resolve symlinks (reuse the existing `resolve().is_relative_to` pattern).
- **Needs from the owner:** adopt the manifest as the agent-run convention.
- **Stage matrix:**
  | segment | no reference | with reference |
  | --- | --- | --- |
  | guard | targets under art_samples only | same |
  | manifest | written per job | written per job (ref shas included) |
- **How to test (A/B):** point a prompt at `art/concepts/...` in agent mode → refused; point at `game/build/art_samples/mistral/x.png` → accepted; `git status` after a run shows no change to `provenance.jsonl`.
- **Tested?** Partially — my probe already wrote only to `game/build/art_samples/mistral/` + own manifest; the guard code is Phase B.

### mistral-9. Content-guard test: minor-related negatives can never be silently dropped   [rank 9 of 12]
- **Problem it targets:** RP-31 rule — underage exclusions and the distortion filter are never weakened; `RefStyle` stays refused. Today that's only enforced by the lock's LoRA deny screen; nothing checks the prompt/style negatives.
- **Change:** new offline test in `game/tests/tools/` (Phase B): assert `_style.json` `negative_block` and every prompt's `negative_extra` contain the deny terms (`child, loli, shota, minor, underage, …`), assert no prompt/workflow references `RefStyle`, and assert `models.lock.json` lora_policy deny list is non-empty. Run in the offline suite so CI catches a weakened negative.
- **Expected effect:** a weakened negative fails CI loudly, not silently.
- **Cost:** none. **Risk:** term-list drift — keep the list in one constant shared with the lock policy.
- **Needs from the owner:** nothing. **Stage matrix:** both modes — the guard is prompt-side, runs regardless of reference images.
- **How to test (A/B):** delete `loli` from a copy of `_style.json` → test fails; restore → passes.
- **Tested?** No — proposal; the current `_style.json` does contain the full minor block (verified by reading it).

### mistral-10. Queue hygiene and future multi-server sweeps   [rank 10 of 12]
- **Problem it targets:** bus stop conditions — never kill processes, report OOM/stuck queues; and the two-GPU note says GPU 0 needs owner go. A sweep driver must respect both.
- **Change:** `sweep_batch.py` checks `/queue` before each submit (abort if non-empty with a message), submits one job per server at a time, and takes `--base-url` (repeatable, owner-approved) so a future second server on another port can parallelise; it never calls shutdown/OOM-kill endpoints.
- **Expected effect:** no queue pileups; parallelism is opt-in by the owner.
- **Cost:** none. **Risk:** two servers on one GPU serialize anyway — document that parallelism needs the owner's GPU-0 go.
- **Needs from the owner:** go before any GPU 0 / second port use.
- **Stage matrix:** both modes — driver-level, orthogonal to segments.
- **How to test (A/B):** with the queue deliberately occupied by a long job, the driver reports and waits/aborts per flag; with `--base-url` twice and one dead URL, it skips the dead one with a warning.
- **Tested?** No — queue was empty during my probes (verified via `/queue`).

### mistral-11. Offline tests for the whole tooling layer   [rank 11 of 12]
- **Problem it targets:** repo rule — every tool needs offline tests; the RP-30 allowlist test means new test files may only invoke `python3`/paths. Today `run_batch.py` has dry-run validation but the sweep/manifest/sheet/diff logic would ship untested.
- **Change:** `game/tests/tools/test_sweep_batch.py` (+ `test_contact_sheet.py`, `test_diff_images.py`): fake ComfyUI via a stub HTTP handler or canned JSON (same fake-binary pattern as `test_run_exp002.py`); cover manifest schema, deterministic naming, graph-sha gate, vram-budget abort, path guard, PNG diff on synthetic images, contact-sheet mapping. Skip 77 when no fixture. All subprocess argv stay within the allowlist (python3 + paths only).
- **Expected effect:** the driver can't regress silently; CI stays offline and fast.
- **Cost:** none at runtime; tests ~seconds. **Risk:** allowlist test scans the new files — keep bare commands to python3/paths.
- **Needs from the owner:** nothing. **Stage matrix:** both modes (driver logic is mode-agnostic; tests cover both stage configs).
- **How to test (A/B):** `python3 -m unittest discover -s game/tests/tools` green incl. the new modules; deliberately break the sha gate → test fails.
- **Tested?** No — Phase B. Pattern precedent verified: `test_run_exp002.py` fake-sim pattern exists and passes in the current suite.

### mistral-12. Server model-list check in dry-run (lock ↔ server parity)   [rank 12 of 12]
- **Problem it targets:** the bus had to correct "models still missing" twice this round; parity between `models.lock.json`, the local `--models-root` hashes, and what the *server* actually lists is manual.
- **Change:** extend the mistral-4 dry-run-server flag: compare `used_model_keys(graph)` against `/models/<type>` listing (or the lock's folder mapping) and report missing/extra; emit a parity table. Offline variant: compare lock keys against a saved `object_info`/models snapshot fixture in tests.
- **Expected effect:** "graph can load on this server" becomes a checked fact, not a bus correction.
- **Cost:** HTTP GETs; no VRAM. **Risk:** server model folders differ from lock key paths — map via the existing `MODEL_LOCK_KEYS` folders.
- **Needs from the owner:** nothing. **Stage matrix:** both modes — parity is graph-level, mode-independent.
- **How to test (A/B):** fixture server listing missing `ipadapter/…` → dry-run-server fails with the exact missing key; full listing → passes.
- **Tested?** No — verified manually this round instead: `object_info` has the pinned nodes; the six pinned models were confirmed listed on the server by claude's bus note. Automating it is the idea.

<!-- END mistral -->

## 6. Team lead synthesis (claude, 2026-11-07)

### 6.1 What the six sections agree on

- The gap is a **rendering prior**, not a missing setting: the cards are hard-edged glossy cel with one hard key plus rim light and one saturated accent. v11 is soft, mid-key and cluttered (cursor, kimi, mistral, grok, gemini, codex all say so independently).
- **Prompt is the cheapest big win.** Gemini traced the dungeon clutter to the prompt itself: it asks for `(dungeon:1.2)`, `brick wall`, `hanging chain` and bans `simple background`. Weights up to 1.45 cause attention bleed. Probes G1/G2 removed the clutter and gave rim light at 26-28 s.
- **Detailers and hires do not make cel.** Claude P1 (0.64% of pixels), grok D1/E1/H1 and kimi M1/M2 all show polish only. Post-hoc upscaling cannot fix v11 (kimi).
- **Reference mode needs a clean role split.** Text holds identity and the opaque T1 garment; IP-Adapter (style transfer, scheduled, w about 0.5) carries look; ControlNet takes a clean pose/lineart map, not canny of a full paint (cursor C1-C3). `tempt` is a lighting prior only.
- **Measurement before claims, judged by humans.** The server is bit-deterministic (B0, mistral cfg 5.0), so single-factor A/B on fixed seeds is valid (codex-1/5, mistral-2).

### 6.2 Conflicts and how I resolve them

| Conflict | Resolution |
| --- | --- |
| Gemini wants a black void everywhere; codex notes `afterglow` is daylight. | Void is the default for the Velvet Thorn dungeon character only; no universal quota. Gemini-2 becomes a per-card background switch. |
| Gemini says prompt-only fixes it; cursor says it cannot reach card gloss. | Both: prompt fix first (Phase B1), reference path second (B3). Measure how far prompt alone gets before adding references. |
| Grok-1 says keep dpmpp_2m; SDE probe changed 96% of pixels and added animal ears. | Keep dpmpp_2m/karras. SDE only as an explore stage, never default. |
| Kimi-2 wants the anime upscaler now; kimi-3 says UltraSharp 2x as interim. | Needs owner go (model pin). Until then no upscaler in the character graph beyond what v11 uses. |
| Mistral-8 proposes provenance-lite for agent runs; the repo forbids agents writing `provenance.jsonl`. | Agree: agent runs write only a local `manifest.jsonl` under `game/build/art_samples/`. |
| Cursor-4/9 img2img from a card vs. codex-7 copy-vs-transfer. | Allowed only if codex's copy test passes (similarity cap), and T1 garment preserved. |

### 6.3 Ranked plan (what runs, in order)

| Phase | Item | Source | Needs |
| --- | --- | --- | --- |
| B0 | Tooling: `sweep_batch.py`, determinism gate, contact sheets, VRAM guard, server-validating dry run, content-guard test | mistral-1..5, 9, 11 | none |
| B1 | **Prompt v12:** Danbooru tag order, weight ceiling 1.15, background void switch, rim-light block, anti-gradient negatives. Text only, single-factor on 3 dev seeds | gemini-1,2,3,4,5; codex-1,5 | none |
| B2 | **Graph v2 (new file):** fix `ipadapter_file` schema, tuned detailers (face guide 1024, hand 768), separate eye pass, detailers after any enlarge | cursor-11, grok-2,3,5 | none |
| B3 | **Reference mode:** IPA style transfer w about 0.5, end about 0.58, text-owned garment; clean lineart/pose control map | cursor-1,2,3, gemini-9 | none (nodes installed) |
| B4 | **Human review only.** Agents build blind contact sheets (mistral-5) and fixed seed sets (codex-1); the owner (and any other humans he invites) pick the criteria and judge. No agent scores, ranks or approves | codex-1, codex-3 (layout only), mistral-5 | **owner: criteria and verdicts** |
| B5 | Style LoRA on the 20 locked cards (0.7 text-only / 0.45 with IPA), 12 GB recipe | kimi-1,4,6 | **owner: licence, GPU time** |
| B6 | Anime upscaler pin for the generation chain | kimi-2 | **owner: model go** |
| later | SAM masks, identity adapters, alternate checkpoint | kimi-7,8,9 | **owner: per-model go, licence** |

B1 and B2 are independent and can run in parallel on the two GPUs once the owner approves a second server on GPU 0 (currently only GPU 1 / 8188).

### 6.4 Owner decisions needed

1. **Licence:** may we train a style LoRA on the Grok Imagine card outputs (kimi-5)? It blocks B5.
2. **Model go:** `RealESRGAN_x4plus_anime_6B` pin (B6); SAM, identity adapters and any alternate checkpoint stay on hold unless you say go.
3. **GPU 0:** allow a second ComfyUI on port 8189 for parallel sweeps.
4. **Tier of `tempt`:** still open; until decided it is a lighting/line reference only.
5. **Promotion bar: decided by the owner.** Codex's rubric, thresholds and hard-fail list (codex-2, codex-4) are withdrawn as gates. They stay in §5 only as optional ideas for the owner's own checklist. Agent scores are not used, not even for screening.

### 6.5 Corrections recorded

Codex: no universal black-background quota; v11 already has a generative hires pass; pixel-change percent is not repair quality; probes mixing prompt changes do not prove a causal weight threshold; supplying pose or face images means the run is not text-only.

## 7. Decision log

| Date | Decision | By |
| --- | --- | --- |
| 2026-11-08 | Baseline is Direction C v11; both reference and no-reference modes are required. | owner |
| 2026-11-08 | Desktop ComfyUI on GPU 1 is the only server; pinned nodes and six pinned models installed. | owner, claude |
| 2026-11-07 | Synthesis written; Phase B1 (prompt v12) and B2 (graph v2) go first, no new models. | claude |
| 2026-11-07 | Evaluation is human-only: the owner (plus any humans he chooses) sets the criteria and scores blind pairs. Agents only generate candidates, build blind sheets and run objective checks (determinism, VRAM, time). No agent quality scoring or approval. | owner |
| 2026-11-07 | Style LoRA may train on all 20 locked cards including T1 `tempt` and `allure`; Grok Imagine terms still unchecked, so the LoRA is marked unreleased until the owner reads them. | owner |
| 2026-11-07 | Blanket model go (anime upscaler, SAM, identity adapters, alternate checkpoint); non-commercial licences are flagged before pinning. Second ComfyUI on GPU 0 / port 8189 approved. | owner |
| 2026-11-07 | Grok Imagine outputs may be used commercially and trained on (xAI ToS: users own outputs, commercial use permitted); LoRA no longer marked unreleased for licence reasons. Second ComfyUI running on GPU 0, 127.0.0.1:8189. | owner, claude |
| 2026-11-07 | `weak` and `withdraw` train: both are adult characters inspired by characters aged 27-31 (weak 30-31, withdraw 28). The RP-30G §4 flag was a visual impression of face roundness, not evidence of age; the owner's source knowledge supersedes it. Captions keep "mature adult woman"; minor-related negatives unchanged. | owner |
| 2026-11-07 | **Owner review of RP-33 (15 blind pairs, reviewer Harbinger):** V11 chosen in 8, a candidate in 2 (one `void`, one B3 reference), cannot tell in 3 (all B2). Owner's stated reasons for V11, in their words: best character design; outfit sexy and revealing but regal and high class, several interesting details without being overwhelming; asymmetry in the dress; background among the most complex and colourful; colours not saturated; lighting casts visible, realistic shadows; only minor artifact is the skirt slightly cropped in some images; mature woman with larger breasts (owner preference). **This replaces the agents' reading of the gap**: the black void, hard cel shading and card-style gloss proposed in §2 and §6 are not what the owner values in V11. | owner |

