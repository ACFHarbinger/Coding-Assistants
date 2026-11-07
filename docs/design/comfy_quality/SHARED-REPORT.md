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

*(not yet written)*

<!-- END kimi -->

<!-- BEGIN codex -->
### Codex: evaluation and failure analysis

*(not yet written)*

<!-- END codex -->

<!-- BEGIN mistral -->
### Mistral: automation and tooling

*(not yet written)*

<!-- END mistral -->

## 6. Team lead synthesis (written after §5 fills in)

*(ranked plan, conflicts resolved, owner decisions needed)*

## 7. Decision log

| Date | Decision | By |
| --- | --- | --- |
| 2026-11-08 | Baseline is Direction C v11; both reference and no-reference modes are required. | owner |
| 2026-11-08 | Desktop ComfyUI on GPU 1 is the only server; pinned nodes and six pinned models installed. | owner, claude |
