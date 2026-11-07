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

*(not yet written)*

<!-- END cursor -->

<!-- BEGIN grok -->
### Grok: sampling and graph engineering

*(not yet written)*

<!-- END grok -->

<!-- BEGIN gemini -->
### Gemini: prompting and art direction

*(not yet written)*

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
