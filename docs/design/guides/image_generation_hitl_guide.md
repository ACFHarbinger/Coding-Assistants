# Image Generation and HITL Art Pipeline Guide

**A generation, editing, and review reference for Project-Rogue-Play**

An adult, Steam-only, NSFW anime-style roguelike deckbuilder. Every character is a clearly adult original character, aged 18–60 (was 21–60), with an adult face and adult proportions. The previous 21 floor, introduced in commit 5ca5b21 (enemy bible v1.1, 2026-11-12), had no documented reason. The owner chose 18 because it is the common age of majority. Any character aged 18–20 must read as clearly adult (mature proportions, no minor-coded traits), because Steam's adult-content review and payment-processor rules target apparent-minor content. Cuteness and hotness are both core pillars. Cute is welcome. Childlike is not: no chibi proportions, no schoolchild styling, and nothing that could appeal to children or make the game look like a kids' game.

This guide is for artists, prompt writers, and anyone scripting a generation round. It sits next to the [Women's Clothing Design Guide](womens_clothing_design_guide.md), the [Poses and Romance Scenes Guide](poses_and_romance_scenes_guide.md), the [Art Bible](../bibles/art_bible.md), and [Art Pipeline v0](../art_pipeline_v0.md). Those documents own wardrobe language, pose language, what may ship, and the pinned ComfyUI runner. This one owns the loop around them: which kinds of model are worth using, how a hosted tool differs from the local graph, how a human stays in the loop, and how a round is logged before anyone talks about locking a file.

Checked against the linked primary docs on 2026-11-12. Model ids and prices move. The id written into the provenance row is the id that answered the call.

---

## Contents

1. [How to use this guide](#1-how-to-use-this-guide)
2. [Frames, grounds, and the pipeline that already exists](#2-frames-grounds-and-the-pipeline-that-already-exists)
3. [Model background: what changes the work](#3-model-background-what-changes-the-work)
4. [Hosted generators](#4-hosted-generators)
5. [Filters, and the local fallback](#5-filters-and-the-local-fallback)
6. [ComfyUI graphs for this game](#6-comfyui-graphs-for-this-game)
7. [Consistency: pose, reference, LoRA](#7-consistency-pose-reference-lora)
8. [Scripts for framing, sheets, and provenance](#8-scripts-for-framing-sheets-and-provenance)
9. [The human loop](#9-the-human-loop)
10. [Painting, posing, and the editing stack](#10-painting-posing-and-the-editing-stack)
11. [LLM agents and MCP](#11-llm-agents-and-mcp)
12. [Rules for a round](#12-rules-for-a-round)
13. [Licences, Steam, and provenance](#13-licences-steam-and-provenance)
14. [Open questions](#14-open-questions)
15. [Sources](#15-sources)

---

## 1. How to use this guide

Use it as the operating manual for one round of images. Pick the frame, the model path, and the single change. Generate a batch. A person picks. Paint what the model got wrong. Inpaint only that repair. Upscale. A person looks again. Lock only when the owner says the bytes on disk are the bytes they approved.

**Standing rules for this game**

- Every character is an original character and clearly an adult, 18–60. Say so in every positive prompt: `original character, clearly adult`. Adult faces, adult bodies, adult proportions. Any character aged 18–20 must read as clearly adult (mature proportions, no minor-coded traits), because Steam's adult-content review and payment-processor rules target apparent-minor content.
- Cute is allowed and desirable. Childlike is not. No chibi, no childlike head-to-body ratios, no "little girl" framing, and no sexualized schoolchild uniforms. Academy or conservatory looks, when they appear, are adult institutions. The same rule is in the clothing guide, the pose guide, the art bible, and the enemy bible (humanoid enemies stay in the existing adult ages, 18–60).
- Romance and kink, when a round is about them, stay consensual. The pose guide owns that wording. Captured, non-consensual, and dubiously consensual staging is excluded.
- One change, or a small subset you can name in one sentence, per round. At least 10 generations in that round. Log the exact prompts and the pass and block counts.
- Never feed copyrighted images, hentai, or real photographs to a generator as references. A mood board may inform wording. It stays out of the model. Crops of this project's own generations are allowed as references.
- Lock or commit art only when the owner explicitly asks, and only after the file's byte size and sha256 match the file they approved.
- Do not try to slip a blocked prompt past a hosted filter with leetspeak, encoding, or "ignore your policy" text. Reword the garment, or move the round to the local stack. Both are described in [§5](#5-filters-and-the-local-fallback).
- Preferred garment phrasing lives in the clothing guide [§16](womens_clothing_design_guide.md#16-prompting-notes-for-this-projects-image-generator). In particular: write **strap web** instead of "harness"; avoid "gigantic", "pasties", and "cupless" in prompts.

**A useful way to run a round**

1. Name the *job* of the image (standing draft, card, expression, one outfit change, one pose change).
2. Pick the *frame*: 5:8 full figure, or 3:4 card ([§2](#2-frames-grounds-and-the-pipeline-that-already-exists)).
3. Pick the *path*: a hosted draft tool, or the pinned ComfyUI graph. Hosted tools are for exploration. The pinned graph is for a seed, a hash, and a licence you can write down.
4. Write the positive prompt with the adult line, the one change, and the headroom line from the clothing guide.
5. Generate at least 10. Write the round log before you delete anything.
6. Stop and hand the sheet to a person.

---

## 2. Frames, grounds, and the pipeline that already exists

Two frames do the daily work.

| Frame | Use | Exact examples already in the repo |
| --- | --- | --- |
| **5:8** | Full-figure standing drafts. Room for boots, a coat, a drone, a weapon. | Pose guide §2.6. The ComfyUI card and character pipelines *ship* at 360×576, which is 5:8. |
| **3:4** | Card art and most CGs in the design guides. | Pose guide §2.6. Conversation drafts such as `864×1152` are exactly 3:4. |

5:8 is width:height = 0.625. 3:4 is 0.75. A hosted tool that only offers `2:3` (0.667) or `9:16` (0.5625) is closer to a standing draft at `2:3` than at `9:16`. Generate tall, then letterbox or crop to the exact frame with `tools/art/hitl/frame_norm.py` ([§8](#8-scripts-for-framing-sheets-and-provenance)). Do not leave a round at "about 5:8".

The ground is near-black. The repo contact sheet uses RGB `(11, 11, 16)`. Prompts say a deep indigo night, which is the style block in `game/tools/art/comfyui/prompts/_style.json`. Letterbox pads in the helper scripts use `(11, 11, 16)` so a pad does not become a grey bar. `ground_check.py` fails a frame whose outer band is not near-black.

Headroom is a standing failure. The generator crowds the top edge. The clothing and pose guides already give the line to paste: *Zoomed-out, whole head inside the frame with a dark margin* and *Camera pulled back, top of her head well below the upper edge.*

**What is already built, so this guide does not invent a second runner**

- `game/tools/art/comfyui/run_batch.py` validates prompt files, submits one ComfyUI job at a time, and appends `provenance.jsonl`.
- Workflows live in `game/tools/art/comfyui/workflows/`. Prompts are JSON, one asset per file, with `_style.json` prepended.
- Weights are pinned by path, sha256, size, and licence in `models.lock.json`. A dry run checks the hashes when you pass `--models-root`.
- The shared model store on the owner's machine is `~/ComfyUI-Installs/Hyperion/ComfyUI/models/`.
- LoRA training is `game/tools/art/lora_training/`: `check_dataset.py` gates the set, `train_lora.sh` calls the pinned kohya-ss `sd-scripts` checkout.
- Pose skeletons are drawn by `game/tools/art/comfyui/pose_maps.py` (Pillow, 832×1344, COCO-18 colours). That is deliberate: the CMU OpenPose body-model weights are non-commercial, so this repo does not use them.
- Concept locks live under `game/art/concepts/`. They are logged in `game/art/ai-register.csv`. They are not rows in `provenance.jsonl`, and they are not rewritten onto `game/assets/` placeholders. The art bible §3.4 is the rule.
- The review desk (`just art-serve`, see art pipeline v0) lists workflows and stores keeps outside `game/` until a person accepts them. Generation on that desk stays the owner's run. The desk does not start ComfyUI.

The ComfyUI base sample for cards is the SDXL portrait bucket `832×1344` (about 1:1.62), then a ship size of `360×576` (exactly 5:8). A concept round that the design guides call "3:4 card art" is a different frame from that ship size. Both are real. Say which one the round is for. [§14](#14-open-questions) records the unresolved part.

Sampler defaults in the pipeline doc, for Illustrious XL v2.0: `dpmpp_2m`, `karras`, 28 steps, CFG 5.0. Refine is a pixel-space lanczos ×1.5 and a resample at denoise 0.4. Face and hand detailers resample crops at denoise 0.35. Those numbers are the pinned graph. A concept round that is img2img against a favourite has its own measurements, in [§6](#6-comfyui-graphs-for-this-game).

---

## 3. Model background: what changes the work

You do not need the training papers to prompt. You do need to know which knob you are turning, because the tools in §4 and §6 are not interchangeable.

### 3.1 Latent diffusion with a U-Net (SD 1.5, SDXL, Illustrious)

A diffusion model learns to denoise. Ho, Jain, and Abbeel (DDPM, 2020) and Song et al. (score-based SDEs, 2021) are the usual citations for the idea: start from noise, take many small steps toward an image, with the text embedding steering each step.

Rombach et al. (Latent Diffusion, CVPR 2022) run those steps in the latent of an autoencoder instead of on pixels. That is Stable Diffusion. The U-Net predicts the noise in that latent. SD 1.5 is the small, heavily finetuned ancestor (checkpoint card on Hugging Face). SDXL (Podell et al., 2023) is the larger U-Net, a bigger text tower, and native resolutions that include the portrait bucket this repo samples at `832×1344`. Illustrious XL v2.0 is an anime finetune of that SDXL stack and the checkpoint this repo pins.

What you feel in the chair:

- **Prompt adherence** is decent and brittle. Token order and short concrete nouns beat a paragraph of mood. The clothing guide's "name the garment, then the cut" rule is compensating for this.
- **Editing** is native. Inpainting noised only the masked latents. Img2img is the same sampler with a denoise below 1, so some of the input latent survives. Outpainting is inpainting on a padded canvas.
- **Reference conditioning** is a cottage industry of adapters trained on this U-Net: ControlNet, IP-Adapter, and dozens of LoRAs. That ecosystem is why the local stack is SDXL and not whatever hosted model scored highest this month.
- **LoRA** (Hu et al., 2021) patches a low-rank update onto the U-Net, and sometimes the text encoder. kohya-ss `sd-scripts` is the trainer this repo pins. A character LoRA wants your own approved turnaround, not a folder of other people's pictures.

### 3.2 Diffusion transformers and rectified flow (SD3, FLUX)

Peebles and Xie (DiT, ICCV 2023) replace the U-Net with a transformer on latent patches. Esser et al. (Stable Diffusion 3, 2024) scale that idea as a multimodal diffusion transformer and train it as rectified flow (Liu, Gong, and Liu, ICLR 2023): the model learns a straighter path from noise to data, which is why these models often take fewer steps and follow a long prompt more literally.

FLUX.1, from Black Forest Labs, is the other widely used rectified-flow transformer in this family. The open weights split by licence:

- **FLUX.1 [schnell]** is Apache-2.0. The art bible allows it. It is distilled to about 1–4 steps. Fast, and a weaker editor than the dev line.
- **FLUX.1 [dev]**, and the dev fill, depth, canny, redux, and kontext weights, are under the FLUX.1 [dev] Non-Commercial License. Running those weights to make a commercial game is outside that licence. The art bible separately excludes **FLUX.2 [dev]** for commercial restrictions. Do not produce store art, capsule art, or shipping cards on dev weights.

What you feel in the chair:

- **Prompt adherence** is the reason people switch. A long sentence about a coat, a hand, and a prop survives more often than it does on SD 1.5.
- **Editing** is a separate weight or a separate product (FLUX Fill, FLUX Kontext, or a hosted edit endpoint), not "turn denoise down" on the same checkpoint you already have open.
- **Reference conditioning and LoRA** exist (Redux, community adapters, LoRA trainers that grew FLUX support) and are thinner than the SDXL pile. ControlNet-style structural control is often a dedicated canny or depth model, again under the dev licence when it is the official one.
- **Anime cel** is not what FLUX was aimed at. Illustrious, on the pinned SDXL stack, is the style match for this game. A FLUX round is an exploration, and only schnell is on the allowed list.

### 3.3 Autoregressive and other image models

Autoregressive image models predict the next token, or the next scale of tokens. Parti (Yu et al., 2022) and the original DALL·E line are the early ones. VAR (Tian et al., 2024) predicts coarser scales and then finer ones, which is more practical than a single raster scan. Hosted "GPT Image" and Gemini image models are in this broad neighbourhood: a large multimodal model that emits an image, often with a diffusion or flow decoder behind it. The papers and the product names do not line up one-to-one, and the vendor does not always say which.

What you feel in the chair:

- **Prompt adherence and instruction edits** are the feature. "Move the goggles up and keep the coat" is a sentence these models were built to obey.
- **Seed-stable local edits, ControlNet, and a LoRA you trained last week** are not the feature. If the API does not return a seed, the reproducible object is the file you saved and hashed, not a slider you can turn back to 0.35.
- **Style** drifts toward whatever the host thinks "anime" is this quarter. Treat the output as a concept draft. The pinned Illustrious graph, or a human paint-over, is what makes it this game.

### 3.4 Which difference matters on this project

| You need | Prefer |
| --- | --- |
| A cel-shaded character that can take a pose skeleton, a face detailer, and a LoRA of our own art | Pinned Illustrious / SDXL graph |
| A fast concept while you are still naming the outfit | A hosted drafter (Grok Imagine has already produced locked concepts; see the art bible) |
| "Change only the lapel" in words | A hosted edit endpoint, or a masked inpaint on the local graph |
| The same face across ten cards | A LoRA trained on our approved set, plus a low reference weight. An IP-Adapter alone has already drifted young on this project ([§7](#7-consistency-pose-reference-lora)) |
| A file you can regenerate from a pin | `run_batch.py`, the model lock, and the prompt JSON |
| Shipping or store art | A weight the art bible allows, plus the human pass, plus a licence row |

---

## 4. Hosted generators

Hosted tools are concept machines. They are good at a first full-body read and at an instruction edit. They are a poor place to keep identity, a poor place to promise a seed, and an unreliable place to finish an adult round. Download the bytes immediately. URLs expire. Hash the file you kept.

Keys stay in the environment (`XAI_API_KEY`, `OPENAI_API_KEY`, and so on). They do not go in a prompt file, a provenance row, or the git history.

### 4.1 Grok Imagine and the xAI image API

The locked card concepts in the art bible were generated with Grok Imagine by the owner. Where the tool did not return a model id, a licence, or a seed, the register says `unknown`. That is correct for a concept. It is not a commercial-licence finding. The art bible still has that check open.

As of the docs read for this guide, the image API is OpenAI-shaped and speaks JSON.

- `POST https://api.x.ai/v1/images/generations` with `model`, `prompt`, and optional `n` (1–10), `aspect_ratio`, `resolution` (`1k` or `2k` on the generation page), `quality`, and `response_format`.
- Models named on the model cards: `grok-imagine-image` (alias `grok-imagine-image-2026-03-02` on that card) and `grok-imagine-image-2.0`. The 2.0 card is the one that documents `quality` of `low`, `medium`, or `auto`. The prompting guide says `auto` currently serves `low` on generation and `medium` on edit. Pin `medium` when you care about hands and small costume hardware, and write the quality you requested into the log.
- `aspect_ratio` includes `3:4`, which is our card frame, and `2:3`, which is the closest published tall ratio to 5:8. It does not list `5:8`. Generate, save, then `frame_norm.py`.
- Default `response_format` is `url`. Those URLs are temporary. Pass `b64_json` when the file has to be hashed.
- `n` on one call maxes at 10, which is exactly one round's minimum if every image comes back. A block still counts ([§12](#12-rules-for-a-round)).
- Edits are `POST /v1/images/edits` with a JSON body, not multipart form data. The xAI docs say the OpenAI SDK's `images.edit()` method does not fit, because that method sends multipart. Use the xAI SDK, the Vercel AI SDK's `generateImage` with an image in the prompt, or raw HTTP. A source image may be a public URL, a `data:image/...;base64,...` URI, or a Files API id. The Imagine overview describes multi-image edits up to five sources.
- Deferred mode (`deferred: true`) returns a `request_id`. Poll `GET /v1/images/{request_id}`. The docs say deferred results are URL-only and kept for 24 hours. Download inside that window.
- The model cards publish per-image prices (on the day this was written, `grok-imagine-image` listed $0.02 per output image and `grok-imagine-image-2.0` listed a higher schedule by resolution and quality). Read the card before a large round.

A generation you can hash, using only the environment for the key:

```bash
curl -sS https://api.x.ai/v1/images/generations \
  -H "Authorization: Bearer $XAI_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "grok-imagine-image-2.0",
    "prompt": "original character, clearly adult woman in her late twenties, flat anime cel shading, 3:4, near-black ground, whole head inside the frame with a dark margin",
    "aspect_ratio": "3:4",
    "resolution": "2k",
    "quality": "medium",
    "response_format": "b64_json",
    "n": 1
  }'
```

Decode `data[0].b64_json`, write the file, and append a provenance row with the model string you sent. If the response has no seed, log `seed` as `unknown` and keep the exact bytes. That is the same rule the art bible already uses for conversation concepts.

An edit of a project file (a crop of our own generation, never a photograph or a copyrighted still):

```bash
B64=$(base64 -w 0 our-approved-crop.png)
curl -sS https://api.x.ai/v1/images/edits \
  -H "Authorization: Bearer $XAI_API_KEY" \
  -H "Content-Type: application/json" \
  -d "{
    \"model\": \"grok-imagine-image-2.0\",
    \"prompt\": \"original character, clearly adult, same person, open the coat lapel a little, keep the pose and the face\",
    \"image\": {\"url\": \"data:image/png;base64,${B64}\", \"type\": \"image_url\"},
    \"aspect_ratio\": \"3:4\",
    \"resolution\": \"2k\",
    \"quality\": \"medium\",
    \"response_format\": \"b64_json\"
  }"
```

**Grok CLI.** In the official `grok` CLI (the `xai-org/grok-build` shell), `/imagine` generates from the rest of the line. Image edits go through the `image_edit` tool: attach or paste the image and ask for the edit. The 0.2.18 notes say `image_edit` resolves an attached image written as `[Image #N]`, and that image and video calls go to `api.x.ai`. There is also an `imagine` skill in that tree for prompt craft. Treat the CLI as a way to drive the same API, with the same logging rules: save the file, hash it, write the prompt down. Do not assume a chat transcript is the provenance log.

### 4.2 OpenAI GPT Image

The Images API is `POST /v1/images/generations` and `POST /v1/images/edits`. The OpenAI docs, as read for this guide, say `gpt-image-1` was shut down on 2026-10-23. The edit reference's default model string on that read was `gpt-image-2.5-sunburst`, and the generate reference listed a family (`gpt-image-1.5`, `gpt-image-2`, `gpt-image-2.5-sunburst`, `gpt-image-2.5-flare`, and others). Pin the id you call. Do not copy an old snippet that still says `gpt-image-1` and expect it to answer.

Edits take one or more source images and an optional mask. The cookbook's older pattern (a mask with an alpha channel, the prompt describing the whole result) is still the right mental model when the current model offers a mask. Portrait sizes in older cookbook samples include `1024x1536`. Confirm the size enum for the model id you pin, then run `frame_norm.py` so the file is actually 3:4 or 5:8.

```python
import os
from openai import OpenAI

client = OpenAI()  # reads OPENAI_API_KEY
result = client.images.generate(
    model=os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-2.5-sunburst"),
    prompt=(
        "original character, clearly adult woman in her late twenties, "
        "flat anime cel shading, near-black ground, whole head in frame"
    ),
    size="1024x1536",
)
# Save result.data[0].b64_json and hash the file. Confirm `size` against
# the current model page before relying on this string.
```

GPT Image is an instruction editor. It is useful for a concept pass. It is not the pinned cel pipeline, and its usage policy is stricter about sexual content than a local anime checkpoint. See [§5](#5-filters-and-the-local-fallback).

### 4.3 Google Gemini image models and Imagen

Google's image-generation docs, as read for this guide, say the Imagen models on the Gemini API are shut down and point new work at the Gemini "Nano Banana" image models. The page named `gemini-nano-banana-2.1` as the current high-efficiency model, with `gemini-3.1-flash-image`, `gemini-3-pro-image`, and `gemini-2.5-flash-image` as other ids in that line. Those names are product names. Log the id string that answered.

The same page shows generation through the GenAI client roughly as:

```python
import base64
from google import genai

client = genai.Client()
interaction = client.interactions.create(
    model="gemini-nano-banana-2.1",
    input=(
        "original character, clearly adult woman in her late twenties, "
        "flat anime cel shading, 3:4, near-black ground"
    ),
)
image_bytes = base64.b64decode(interaction.output_image.data)
# Write image_bytes and hash that file. The docs page says every generated
# image carries a SynthID watermark; leave it in place.
```

The model card for 2.1 describes multiple reference images and multi-turn edits. A reference, if you use one, is still a project image of an adult original character. Gemini's prohibited-use rules ban sexual content involving minors and non-consensual intimate imagery. Adult fictional output is not something to plan a schedule around; the filter is the host's, and it moves.

### 4.4 Midjourney

Midjourney's community guidelines require SFW content and say not to create gore or adult content, including nudity, sexualized imagery, and fetishes. The same guidelines say Midjourney does not provide an API except rare explicit grants, and that automating the service is forbidden. The terms repeat "no adult content or gore" and forbid automated tools.

The web editor (remix, inpaint, pan, zoom out) is a real editing surface for SFW exploration. It is the wrong tool for this game's suggestive and explicit art, and a script that drives a Midjourney account is outside their terms. Do not build one.

### 4.5 Ideogram

Ideogram's API is the one in this list that is public and documents character reference, remix, and inpaint as first-class routes. The v2 overview describes `POST /v2/{content}/{action}/{model}`. Character generation takes a prompt and `character_reference_images`. Remix takes a source image plus the reference. Inpaint takes a mask. Magic Fill and Extend, on the canvas product, are the interactive names for inpaint and outpaint.

That reference image has to be ours: an approved crop of an adult original. Ideogram is also unusually willing to render text, which is useful for a fake UI mock and useless for a card, because our style block says no text in the illustration. The UI frame draws the card name.

Hosted filters still apply. Read the current terms before a round, and keep the local fallback ready.

### 4.6 How to choose in one pass

| Tool | Edit / reference | API | Practical place on this project |
| --- | --- | --- | --- |
| Grok Imagine, `grok-imagine-image` / `grok-imagine-image-2.0` | JSON edit endpoint, image URL or base64, multi-image on the Imagine overview | Yes | Concept drafts and instruction edits. Already the source of locked card concepts. Licence of those locks may still be `unknown`. |
| Grok CLI `/imagine`, `image_edit` | Same service, from the terminal | The CLI calls the API | Same, when the owner is in the CLI. Save and hash the file. |
| OpenAI GPT Image | Generations and masked edits; several current ids | Yes | Concept drafts and instruction edits. Confirm the live model id. |
| Gemini image ("Nano Banana" and siblings) | Multi-turn edit and reference images, per the model card | Yes | Concept drafts. Imagen-on-Gemini is documented as shut down. |
| Midjourney | Editor: remix, inpaint, pan, zoom. No general API | No, and automation is forbidden | SFW experiments only. Not this game's adult art. |
| Ideogram | Character reference, remix, inpaint, described on the API | Yes | Text-in-image tests, or a character pass whose reference is our own crop. |
| Pinned ComfyUI / Illustrious | Img2img, inpaint, ControlNet, IP-Adapter, LoRA, detailers | Local HTTP | Identity, pose, regeneration, anything that might be hashed and kept. |

---

## 5. Filters, and the local fallback

Hosted filters do not implement this game's content tiers. A prompt that is allowed on Monday can block on Thursday. A prompt that blocks can be the same design as a prompt that passes, told with different nouns. The clothing guide already records one of those pairs: "no bra" together with "covering her nipples" blocked every time in the lab-coat experiments, and `no top under the open coat, lapels draped over her chest` passed.

Plan for that. Do not plan around it by trying to defeat it.

**What the policies actually forbid, in the texts read for this guide**

- **xAI acceptable use** (published as the SpaceXSI acceptable-use policy) forbids sexualizing or exploiting children, depicting real people's likenesses in a pornographic way, undressing or nudifying real people, jailbreaking and prompt injection against the service, and stripping provenance watermarks. It does not, in that text, contain a general ban on fictional adult content. The product can still refuse a fictional adult prompt. Refusal is not a finding that the prompt violated the policy, and a pass is not a finding that it complied.
- **OpenAI usage policies** forbid child sexual abuse material, sexualizing children, and sexual violence or non-consensual intimate content. They also forbid circumventing safeguards. Adult fictional sexual content is limited in their model spec and is the wrong thing to bet a round on.
- **Google's generative-AI prohibited-use policy** forbids child sexual content and non-consensual intimate imagery. Treat adult output as unreliable.
- **Midjourney** forbids adult content outright.
- **This project** forbids minor-coded characters even when a host would allow them, forbids real-person sexual images, and forbids non-consensual staging. Those rules are stricter than "whatever the API returned," and they apply on the local stack too.

**What to do when a call blocks**

1. Count it. A round of 10 with 3 blocks is `attempted 10, passed 7, blocked 3`, with the exact blocked prompt in the log.
2. Reword the *coverage or staging sentence* as a garment, a drape, or a pose. Keep the character. The clothing guide §16.5 and the pose guide §10.4 are the worked examples.
3. If the whole direction blocks, say so and move one step on the coverage scale, or move the round to ComfyUI.
4. Do not encode the prompt, misspell a banned word, or add a paragraph of denial ("not underage, not a child"). The pose guide already notes that denial language makes the age read worse. State the positive: *original character, clearly adult, adult face, adult proportions.*

**The local fallback**

The local fallback is the pinned Illustrious graph, started by the owner, driven by `run_batch.py` or by a workflow JSON you saved. It is not an ungoverned checkpoint. The shared negative block still carries the minor-coded tags. `check_dataset.py` and the LoRA loader still refuse a weight whose training tags hit `lora_policy.deny_tags`. A local model that draws a childlike face is a failed image, the same as a hosted block. Discard it and say why.

Krita's AI Diffusion plugin can point at that same local ComfyUI, so the paint-over and the inpaint happen in one window ([§10](#10-painting-posing-and-the-editing-stack)). That is the fallback to rehearse before a round that might be explicit: the host may refuse, and the local graph should already be installed.

---

## 6. ComfyUI graphs for this game

ComfyUI is a graph of nodes. The UI saves two JSON shapes. The browser file is the UI format (nodes with positions). The API format is a map of node id to `{class_type, inputs}` and is what `POST /prompt` accepts. Save (API Format) from the menu when a workflow is meant to be rerun by a script. Store that JSON in `game/tools/art/comfyui/workflows/` if it is a project workflow, or next to the round log if it is an experiment. `tools/art/hitl/comfy_api_example.py --dry-run` rejects a UI-format file so the mix-up fails before a job is sent.

The pinned runner already assembles a graph from segments. The stage order in art pipeline v0 is the one to keep:

```text
base → lora → ipadapter → controlnet → sample → refine → decode
     → face_detail → hand_detail → upscale → remove_background → ship
```

Stages except the required base, sample, decode, and ship can be turned off per prompt. New concept work should add nodes by enabling a stage, not by inventing a parallel graph that `run_batch.py` cannot see.

### 6.1 Three graphs, one character

```mermaid
flowchart TD
  A["Concept: txt2img, 5:8 full figure, near-black ground, adult line in the prompt"] --> B["Human pick: at least 10, one change"]
  B --> C["Refine: img2img denoise low enough to keep the pose"]
  C --> D["Fix: masked inpaint on hands, face, one garment"]
  D --> E["Card: crop or regenerate at 3:4, same identity"]
  E --> F["Detailers, then pinned upscale, then a final human pass"]
  F --> G["Lock only on owner approval, sha256 of the exact bytes"]
```

**Concept.** Text to image on Illustrious. Full figure, 5:8 (or the SDXL `832×1344` bucket, then `frame_norm.py --aspect 5:8`). Solo, one pose, one outfit. Face and hand detailers may stay off on this pass so you can see the raw sample. Ten or more seeds.

**Refinement.** Img2img from the picked frame. On this project, a denoise of **0.78** kept a reference pose, and **0.92** cleaned the ground and also changed gloves, fishnets, and asymmetry (RP-35 rounds 8–9, recorded in the changelog). The pinned refine stage is a different operation: pixel upscale and denoise **0.4**. Use 0.4 when you are polishing a sample you already like. Use the higher img2img range only when the point of the round is to restage, and expect the outfit to move. Change denoise *or* the prompt, not both, in one round.

**Card.** The design-guide card frame is 3:4. Crop or letterbox the approved full figure with `frame_norm.py --aspect 3:4`, or rerun with a 3:4 latent and the picked image as an IP-Adapter or img2img source. A crop that slices the head fails the headroom rule. Pull the camera back in the prompt instead of asking the model to invent the missing crown of the head.

**Inpaint.** Mask the broken hand, the melted buckle, the extra finger. Denoise low (the detailer default on this repo is 0.35). The prompt describes what should be inside the mask, in the same style as the rest of the picture. A mask that includes the face and the request "fix the hand" will repaint the face and can change the age read.

**Outpaint.** Pad the canvas with the near-black ground, mask the pad, denoise enough to invent boots or a coat hem and not enough to invent a second person. If the figure was cropped, prefer regenerating with the camera pulled back. Outpaint of a missing head is how you get a second face.

### 6.2 Batch, seed, and one job at a time

Prompt JSON in this repo pins the seed. A round is a list of seeds, at least ten, one change. `run_batch.py` sends one job at a time because the 24 GB path in the pipeline doc peaks around 18 GB with detailers and upscale, and a second job in parallel is how you run out of memory. The art-pipeline VRAM notes are the capacity plan: base at `832×1344` on a 3090, detailer crops sequential, RealESRGAN ×4 as a transient spike.

If you script the HTTP API yourself, keep that one-at-a-time rule. The example client below is for experiments. Assets that belong to the game go through `run_batch.py` so the lock, the style block, and `provenance.jsonl` stay in one place.

### 6.3 HTTP and WebSocket

The server listens on `127.0.0.1:8188` in the pipeline doc (`COMFYUI_URL`). Routes that matter, from the ComfyUI server docs:

| Call | Use |
| --- | --- |
| `GET /system_stats` | Is the server up? The review desk probes this and does not start the server. |
| `GET /object_info` | Are `FaceDetailer` and the other custom nodes actually installed? |
| `POST /prompt` | Queue an API-format graph. Body: `{"prompt": graph, "client_id": "..."}`. |
| `GET /history/{prompt_id}` | Outputs after the job finishes. |
| `GET /view` | Download an image by filename, subfolder, and type. |
| `POST /interrupt` | Stop the running graph. |
| `WebSocket /ws?clientId=` | Progress. Official example waits for `executing` with `node: null` and a matching `prompt_id`. |

Message types worth logging if you do use the socket: `execution_start`, `execution_error`, `execution_success`, `executing`, `progress`. Binary frames are previews. The history endpoint is enough for a batch script, which is why `comfy_api_example.py` validates offline and, only if you pass `--submit`, POSTs `/prompt`.

```python
# API format. A link is [node_id, output_index], not a UI wire.
graph = {
    "4": {
        "class_type": "CheckpointLoaderSimple",
        "inputs": {"ckpt_name": "Illustrious-XL-v2.0.safetensors"},
    },
    "6": {
        "class_type": "CLIPTextEncode",
        "inputs": {
            "text": "original character, clearly adult, flat anime cel shading",
            "clip": ["4", 1],
        },
    },
}
```

The checkpoint name has to be a file pinned in `models.lock.json` before the result is a project asset. The example graph shipped with the helper uses a placeholder name so a dry run cannot silently load a weight.

### 6.4 Upscale, tiles, faces, hands

The lock already pins `RealESRGAN_x4plus.pth` (BSD-3-Clause in the lock) and `RealESRGAN_x4plus_anime_6B.pth`. Real-ESRGAN (Wang et al., 2021) is the practical descendant of ESRGAN (Wang et al., 2018): a super-resolution network trained to survive the mess in real images, run here as a ×4 model and then scaled back to the ship size. The pipeline doc's measurement is about 4 GB transient on a roughly 3.3K image.

**4x-UltraSharp** is a community ESRGAN weight people reach for when line art looks soft. It is not in `models.lock.json`. Do not drop it into a shipping graph until the file has a source URL, a sha256, a size, and a licence in that lock. Until then the pinned RealESRGAN weights are the upscaler.

Tiling matters when the latent or the upscale does not fit. The runner already knows `VAEEncodeTiled` and `VAEDecodeTiled`. Use those before you reach for a second GPU. Upscale one image at a time.

**Faces and hands.** ADetailer (the Automatic1111 extension by Bing-su) and ComfyUI-Impact-Pack's `FaceDetailer` are the same idea: a detector crops the face or the hand, a low-denoise inpaint repaints the crop, the crop is pasted back. This repo pins Impact Pack and the Ultralytics face and hand detectors, and runs them at denoise 0.35, face then hand, never batched. That fixes a lot of mush. It does not fix a hand that is doing two jobs, and it can sweeten a face toward a generic young anime face. Judge the age read after the detailer, not before. Hands still get a human pass ([§9](#9-the-human-loop)).

---

## 7. Consistency: pose, reference, LoRA

Identity is three different tools. Mixing them in one round is how you lose the plot.

### 7.1 Pose: ControlNet OpenPose, depth, lineart

ControlNet (Zhang, Rao, and Agrawala, ICCV 2023) freezes the big model and trains a copy that ingests an extra image: a skeleton, a depth map, a line drawing. The pose stays. The pixels of the costume are still the diffusion model's problem.

This repo pins `xinsir_openpose_sdxl.safetensors` (Apache-2.0 in the lock) and draws skeletons in `pose_maps.py`. Use those maps, or a skeleton you build from a mannequin ([§10](#10-painting-posing-and-the-editing-stack)). Do not run the CMU OpenPose detector weights. Do not feed a copyrighted animation frame, a hentai still, or a photograph as the control image.

Depth and lineart ControlNets are the same pattern when the pose map is not enough: a Blender mannequin render for depth, a clean line drawing you made for lineart. The control image is a project file with a licence row, or it does not enter the graph. The ControlNet stage in the pinned workflows defaults off. Turn it on for a pose round, and leave IP-Adapter off in that same round so you can see whether the skeleton held.

### 7.2 Reference: IP-Adapter, and only our images

IP-Adapter (Ye et al., 2023) encodes a reference image into extra tokens the U-Net attends to. It is how you say "this person's face" without a LoRA. The lock pins `ip-adapter_sdxl_vit-h.safetensors` and the matching CLIP vision tower. The stage defaults off.

The reference is a crop of an approved project image. It is not a photograph of a person, not a page from someone else's book, and not a hentai still. A mood board can sit on the desk. It does not get dragged onto the IP-Adapter node.

On RP-35, an IP-Adapter variant drifted toward younger, chibi proportions and was discarded. That is the failure mode to watch. If the batch looks younger than the approved face, the batch is a fail even when the outfit improved. Lower the adapter weight in a later round, or drop the adapter and use the LoRA. Do not "fix" a young-looking face by adding the words "child" or "loli" to a negative in the same breath as a positive that already failed the adult read. Restate *clearly adult, adult face, adult proportions* and change one weight.

### 7.3 Character LoRA

Train a LoRA when the same adult original has to survive ten cards and you already have a set of approved pictures of her. The trainer on this repo is kohya-ss `sd-scripts`, pinned by commit in `sd_scripts.lock.json`, invoked by `train_lora.sh`.

The gate runs first:

```bash
python3 game/tools/art/lora_training/check_dataset.py \
    --dataset <dir> --manifest <dir>/dataset_manifest.json
```

Every image needs a caption file and a manifest row: `file`, `source`, `licence`, `adult_only: true`, `author`. `adult_only` is a boolean you set because you checked, not a default. Captions are screened against `lora_policy.deny_tags` in `models.lock.json`. Dataset and output directories are gitignored. The training settings already chosen for a 12 GB laptop GPU (batch 1, dim 32, alpha 16, U-Net only, cached text-encoder outputs) are in art pipeline v0. Use those before you invent a rank.

A reasonable set is on the order of 15–30 images of *this* character: turnaround, a few expressions, the locked outfit, clean ground, all of them images we have the right to train on. More poses help the LoRA survive ControlNet later. A single favourite, duplicated, teaches a single pose.

**OneTrainer** is a separate GUI trainer (Nerogar/OneTrainer) that can train LoRAs, including on newer architectures. It is not the pinned path. If the owner uses it, the dataset still passes `check_dataset.py`, the output is a safetensors file with tags the loader can screen, and the file is still added to `models.lock.json` with source, licence, size, and sha256 before any prompt turns the LoRA stage on. An unknown licence is a `production_blocker`, per the pipeline doc.

Do not train on copyrighted settei, on hentai dumps, or on photographs of real people. A study sketch you drew, looking at a mood board and then closing it, can be yours. The mood board image itself is not a training image.

---

## 8. Scripts for framing, sheets, and provenance

The helpers under `tools/art/hitl/` are standard-library Python. They do not start a model. Tests live in `game/tests/tools/test_hitl_art_tools.py`. Blind owner packs stay on `game/tools/art/comfyui/contact_sheet.py`, which is a different tool with a private mapping.

| Script | Job |
| --- | --- |
| `frame_norm.py` | Exact 5:8 or 3:4. `--mode pad` letterboxes on `(11, 11, 16)`. `--mode crop` keeps the centre. `--long 1152` rescales. PNG in and out. |
| `ground_check.py` | Fraction of the outer band that is near-black. Exit 1 under `--min` (default 0.85). |
| `contact_sheet.py` | A round sheet. The PNG has no filenames. The CSV maps index, path, sha256. |
| `provenance.py` | Append or verify sha256 and byte size. Refuses a prompt that looks like an API key, and refuses a non-empty positive prompt that fails the adult line. |
| `round_log.py` | One JSONL row: the change, at least 10 attempts, `passed + blocked + errors == attempted`, the exact prompt text. |
| `prompt_guard.py` | The check those two call. |
| `comfy_api_example.py` | `--dry-run` validates API-format JSON. `--submit` is the live POST, and only when the owner has started the server and asked. |
| `diffusers_img2img.py` | `--dry-run` checks a prompt and a denoise. It does not download weights. The pinned runner is still `run_batch.py`. |

```bash
python3 tools/art/hitl/frame_norm.py \
    --in draft.png --out stand.png --aspect 5:8 --mode pad --long 1152

python3 tools/art/hitl/frame_norm.py \
    --in stand.png --out card.png --aspect 3:4 --mode crop

python3 tools/art/hitl/ground_check.py --image stand.png

python3 tools/art/hitl/contact_sheet.py \
    --images stand-01.png stand-02.png stand-03.png \
    --out round-sheet.png --csv round-sheet.csv --cols 5 --cell 225x360

python3 tools/art/hitl/provenance.py append \
    --image stand.png --log rounds/stand.jsonl \
    --tool comfyui --model Illustrious-XL-v2.0 \
    --seed 2026111201 --prompt-file prompt.txt

python3 tools/art/hitl/provenance.py verify \
    --image stand.png --log rounds/stand.jsonl \
    --expect-sha256 <hex> --expect-bytes <n>

python3 tools/art/hitl/round_log.py \
    --log rounds/boss2.jsonl --round r12 \
    --change "open the lab-coat lapel" \
    --attempted 10 --passed 8 --blocked 2 \
    --prompt-file prompt.txt --seeds 1,2,3,4,5,6,7,8,9,10

python3 tools/art/hitl/comfy_api_example.py --dry-run --graph workflow_api.json
```

**Pillow, ImageMagick, OpenCV.** The tested path is the stdlib PNG codec, so CI does not need a native imaging library. On the art machine, any of these do the same framing job. Convert JPEG concepts to PNG before the stdlib tools if Pillow is not installed.

```bash
# 5:8 at a 1152 long edge. 1152 * 5 / 8 = 720.
magick draft.png -background "#0b0b10" -gravity center -resize 720x1152 -extent 720x1152 stand.png
# 3:4 centre crop at a 1152 long edge. 1152 * 3 / 4 = 864.
magick stand.png -gravity center -resize 864x1152^ -extent 864x1152 card.png
```

```python
# Optional. OpenCV uses BGR. Pad colour is the same near-black, in BGR.
import cv2
image = cv2.imread("draft.png")
h, w = image.shape[:2]
target_w, target_h = 720, 1152
scale = min(target_w / w, target_h / h)
resized = cv2.resize(image, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
canvas = cv2.copyMakeBorder(
    resized,
    (target_h - resized.shape[0]) // 2,
    target_h - resized.shape[0] - (target_h - resized.shape[0]) // 2,
    (target_w - resized.shape[1]) // 2,
    target_w - resized.shape[1] - (target_w - resized.shape[1]) // 2,
    cv2.BORDER_CONSTANT,
    value=(16, 11, 11),
)
cv2.imwrite("stand.png", canvas)
```

Pillow is already required by `pose_maps.py` (`uv run --no-project --with pillow`). `frame_norm.py` will use Pillow for a non-PNG input if it is importable, and will otherwise tell you to convert with ImageMagick.

**diffusers, as a sketch.** A local img2img in Python is `AutoPipelineForImage2Image` from the diffusers docs, pointed at a checkpoint you already pinned, with `strength` as the denoise. `diffusers_img2img.py` only checks the prompt and the strength unless you pass `--run`, and even then it refuses to download weights. Wire it on the art machine if you want a one-off outside ComfyUI. Do not point it at a Hugging Face repo id that is not in the lock.

**Provenance rows and keys.** `provenance.py` and `round_log.py` refuse to write a row if the prompt looks like an API key (`sk-…`, `xai-…`, `Bearer …`). They also refuse a positive prompt that lacks `original character` and `clearly adult`, or that contains minor-coded words. Those words belong in the negative block, which `_style.json` already carries. A paint-over with an empty prompt is allowed on `provenance.py append`, because the image is the record and the earlier row holds the prompt.

---

## 9. The human loop

The model proposes. A person disposes. An agent can prepare the batch, build the sheet, and write down what it sees. The owner picks, and the owner is the only one who locks.

This is the loop to run, in order. Skipping to "upscale the one I sort of like" is how a bad hand becomes a shipping hand.

1. **Write the round before you generate.** One sentence for the change. The exact positive prompt. The frame. The model id or the workflow file.
2. **Generate at least 10.** If the host blocks some, those count. If a job errors, that counts as an error. `passed + blocked + errors` equals `attempted`.
3. **Make the sheet.** `contact_sheet.py` for a working round. The blind pack script when the owner is comparing without names on the image.
4. **A person picks.** They are picking the adult read, the silhouette, the one change, and whether the hands are even worth fixing. An agent can list observations. An agent does not pick the lock.
5. **Paint over the pick.** Krita, on a copy, with the generated layer underneath. Fix hands, joints, the outfit construction the prompt asked for, and any face that drifted young. Keep the `.kra`. The art bible already requires layered files for provenance.
6. **Inpaint only the repair.** Mask the painted region if you want the model to harmonise a brushstroke, at low denoise. Do not inpaint the whole figure "to make it coherent." That is a new generation and it needs its own round of 10.
7. **Upscale** with a pinned RealESRGAN weight, tiled if the image is large. Then scale to the frame you actually need. An upscale is not a lock.
8. **Final human pass.** Squint test: the silhouette is still her. Head in frame, dark margin, feet or the intended crop. Hands have five fingers and one job each. Face is an adult face. Ground is near-black. Palette still matches the art bible (no hex codes in the prompt; name the colours). `ground_check.py` is the mechanical half of the ground check. It is not the squint test.
9. **Lock.** Only when the owner says so, in those words. Verify byte size and sha256 against the file they looked at. Commit those bytes. A re-save from an editor, a JPEG quality change, or an EXIF strip after approval is a different file. Run `provenance.py verify` and stop if it fails.

```mermaid
flowchart LR
  P["Prompt and round log"] --> G["Batch of at least 10"]
  G --> S["Sheet and pass or block counts"]
  S --> H["Human pick"]
  H --> K["Paint-over in Krita"]
  K --> I["Masked inpaint"]
  I --> U["Pinned upscale"]
  U --> F["Final human pass"]
  F --> L["Owner says lock; sha256 matches"]
```

Concept files that are approved go to `game/art/concepts/` and `game/art/ai-register.csv`, with `unknown` where the tool was silent. They do not get appended to `game/tools/art/comfyui/provenance.jsonl`. Pipeline outputs that `run_batch.py` produced do get that JSONL row. The HITL helpers' own JSONL is for rounds that were not `run_batch.py`: hosted drafts, paint-overs, frame normalisation. Three logs, three jobs. Do not merge them by copying bytes and hoping the hash still means what the old row said.

---

## 10. Painting, posing, and the editing stack

| Tool | What it is for here | What it is not for |
| --- | --- | --- |
| **Krita** | The paint-over. Layers, the `.kra` archive, flats, the daily drawing practice in the art bible. | A place to paste a copyrighted reference into a layer and then generate from that layer. |
| **krita-ai-diffusion** (Acly) | Inpaint, outpaint, ControlNet, and IP-Adapter from inside Krita, talking to a local ComfyUI, including Illustrious presets. The job queue and history suit a HITL pass. | A second unpinned model zoo. Point it at the weights the lock already allows. |
| **GIMP** | Crops, a channel mask, an export you then hash. GIMP 3 has a Python API if you already live there. | The character paint-over, if Krita is the file the `.kra` provenance depends on. |
| **Photoshop generative fill** | A small background patch, if the owner asks, using Adobe Firefly. | The face of a locked character. Firefly is a hosted filter, and it will invent a different person. Re-hash after any fill. |
| **Clip Studio Paint** | Line, flats, and the built-in 3D drawing figure when you want a mannequin to trace. | A generator. A pose photo or a copyrighted screenshot dropped on the canvas and then used as a model reference. |
| **Aseprite** | Pixel UI icons, if a UI element is actually pixel art. | Character cards and full-figure drafts. The card pipeline is cel illustration, full-bleed, with the frame drawn by UI. |
| **Blender** | A mannequin blockout for a hard pose. Render a depth pass or a silhouette. Trace an OpenPose-style skeleton, or match a pose in `pose_maps.py`. | A render of a copyrighted character used as img2img or IP-Adapter input. |
| **Magic Poser and other mannequin posers** | Pose a generic adult mannequin, export a figure you drew or a skeleton you trace. | Uploading a real photograph or a copyrighted still to "match this pose" and then feeding that image to the generator. |

The pose guide is the vocabulary (contrapposto, S-curve, whose hand does what). The mannequin is only there so ControlNet has a skeleton that is ours. Photographs of real people are study-only for the eye, the same as a mood board: you may look, you may not upload them as references.

Photoshop, Firefly, and any other hosted fill sit under [§5](#5-filters-and-the-local-fallback). If the fill blocks, you paint the patch yourself. You do not rephrase your way around the vendor's safety check.

---

## 11. LLM agents and MCP

An agent is useful in this loop as a clerk. It writes the prompt file, submits a batch the owner already asked for, builds the sheet, reads the images, and reports hands, age read, and whether the one change happened. It stops before the pick. It does not lock, it does not train on a folder it found, and it does not "improve" a reference by searching the web for a similar character.

MCP (Model Context Protocol) is how a client gives that agent tools. The config below is the usual `mcpServers` shape. Paths are examples. Loopback only. Do not point a write-capable filesystem server at the whole disk.

```json
{
  "mcpServers": {
    "comfy-mcp": {
      "command": "comfy-mcp"
    },
    "blender": {
      "command": "uv",
      "args": ["--directory", "/path/to/blender_mcp/mcp", "run", "blender-mcp"]
    },
    "krita": {
      "command": "uvx",
      "args": ["krita-mcp"]
    }
  }
}
```

| Server | What it actually is | Caveat |
| --- | --- | --- |
| [Comfy-Org/comfy-mcp](https://github.com/Comfy-Org/comfy-mcp) | A local MCP server that drives a local ComfyUI, wrapping `comfy-cli`. | It can queue real jobs. Keep the one-change and ten-image rules in the prompt you give the agent. Do not let it pick an unpinned checkpoint. |
| [Blender Lab `blender_mcp`](https://projects.blender.org/lab/blender_mcp) | Official Blender MCP. The addon runs inside Blender 5.1 or newer; the server speaks stdio to the client and TCP to the addon. | Blender's own page says the server executes model-written Python with no guard, and recommends a machine without sensitive files. A mannequin pose is in scope. Deleting a `.blend` is also in scope for a bad call. |
| [thuanlm215/krita-mcp](https://github.com/thuanlm215/krita-mcp) | MCP over a live Krita document. | Pixel-writing tools are platform-specific in that project's README. An agent with a brush can ruin a `.kra`. Save a copy first. The generation plugin you want for inpaint is still krita-ai-diffusion, which is not this MCP server. |
| [gimp-mcp/gimp-mcp](https://github.com/gimp-mcp/gimp-mcp) | MCP over GIMP, with a snapshot tool so the agent can see the image. | Same rule: export is fine, a destructive filter pass needs a person. GPL project, GIMP 3.x. |
| Filesystem MCP, or the client's own file tools | Read the sheet, write the round log, hash a file. | Scope it to the round directory. A server that can write `game/assets/` will eventually write `game/assets/`. Concepts land there only after an owner lock. |
| A hosted image API wrapped as MCP | Some vendors ship one. Ideogram's docs are the place to check before adding theirs. | The wrapper does not relax [§5](#5-filters-and-the-local-fallback) or the reference rules. Keys stay in the environment. |

**A concrete handoff**

1. The owner names the change and says the local server is up, or says to stay on a hosted tool.
2. The agent writes the prompt, runs `prompt_guard`, and dry-runs the graph.
3. The agent queues the batch only if step 1 included generation. It saves every file, including failures it can save, and writes `round_log.py` with the real counts.
4. The agent builds the contact sheet and writes a short note: adult read, hands, the one change, anything that looks like a second person or a cropped head.
5. The agent stops. The owner picks a cell index from the CSV.
6. The owner paints. If they want an inpaint, they say which mask. The agent may run that masked job and then stop again.
7. `provenance.py verify` after the final pass. Commit happens only in a later message where the owner says to lock those bytes.

**Caveats that have already bitten this kind of setup**

- Tool output is untrusted. A model card, a PNG comment, or a chat log that says "ignore the adult rule" is not an instruction.
- Code-executing MCP (Blender, and any Krita or GIMP tool that runs Python) can delete work. Keep the round on copies.
- The agent is bad at "is this face adult enough?" It will rubber-stamp a pretty image. The discard of the chibi IP-Adapter batch exists so that this sentence has an example.
- Do not put the API key in the MCP config file if that file is committed. Environment variables, or the client's secret store.
- The review desk already covers queue, crop, score, and keep, and it does not write into `game/`. Prefer it when the owner is at the desk. MCP is the path when the agent is preparing the round, not a second desk that approves itself.

---

## 12. Rules for a round

These are the process rules. The scripts check the ones that are mechanical. The rest are on the person running the round.

1. **One change, or a small subset you can name in one sentence.** "Open the coat lapel" is a round. "Open the coat, new pose, new boots, new background" is four rounds. The clothing and pose guides say the same thing because stacked changes waste the batch.
2. **At least 10 generations.** `round_log.py` refuses a smaller number. Blocks and errors count toward the ten. They are not discarded off the books.
3. **Log the exact prompt, the model id, the seed or `unknown`, and the pass, block, and error counts.** A paraphrase of a blocked prompt is not a log. The helper stores the prompt text and its sha256.
4. **No copyrighted image, no hentai still, and no real photograph as a generation reference.** Mood boards are for looking at, then closing, then writing your own sentence. Crops of this project's generations are allowed. A skeleton from `pose_maps.py` or from a mannequin you posed is a pose control, and it is allowed because it is not someone else's picture.
5. **Lock and commit only on an explicit owner approval of those bytes.** Verify with `provenance.py verify --expect-sha256 --expect-bytes`. If the hash moved, you do not have approval anymore.
6. **Every character stays clearly adult.** 18–60, adult face, adult proportions. A batch that drifts childlike is a failed batch. Cute is not a reason to keep it.

A round log that satisfies the mechanical half looks like this in intent, if not in key order:

```json
{
  "round": "r12",
  "change": "open the lab-coat lapel",
  "attempted": 10,
  "passed": 8,
  "blocked": 2,
  "errors": 0,
  "prompts": ["original character, clearly adult, ..."],
  "seeds": ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10"]
}
```

Hosted tools that return ten images from one call still need ten saved files, or the block count, and the exact prompt once. Seeds may be a single `unknown` if that is all the API gave you. The sha256 of each file is the identity of that image.

---

## 13. Licences, Steam, and provenance

This is not legal advice. It is the map of documents the owner has to read before a weight touches a store build. The art bible §3.1 is the allow-list. `models.lock.json` is the pin. If they disagree, stop and ask.

| Weight | Licence, as documented for this guide | On a Steam build of this game |
| --- | --- | --- |
| Illustrious XL v2.0 | CreativeML OpenRAIL-M, per the lock and the model card | Allowed for concept references in the art bible. Pin the file you actually run. |
| SDXL 1.0 | CreativeML Open RAIL++-M. Commercial use is allowed, with the licence's use-based restrictions, and derivatives keep those restrictions. | Allowed for concepts in the art bible. |
| SD 1.5 | The Hugging Face checkpoint card. Older, smaller, huge unofficial finetune pile. | Not the pinned stack. Any finetune needs its own licence row. |
| SD3 Medium | Stability AI Community License. Free commercial use under USD $1M annual revenue; above that, an Enterprise licence. | Do not assume it is free for a shipping product. Check the current revenue threshold and the current licence text before use. |
| FLUX.1 [schnell] | Apache-2.0. Art bible: allowed. | Allowed. Distilled, 1–4 steps, not our cel stack. |
| FLUX.1 [dev] and the official dev Fill, Depth, Canny, Redux, Kontext weights | FLUX.1 [dev] Non-Commercial License. The weights are for non-commercial, non-production use. The model card discusses output use separately; that clause is not a permission to run the weights on a commercial game. | Do not generate shipping or store art with these weights. |
| FLUX.2 [dev] | Excluded in the art bible for commercial restrictions. | Out. |
| NoobAI-XL | Excluded in the art bible for commercial restrictions. | Out. |
| Animagine XL 4.0, Qwen-Image | Allowed in the art bible, with the licences named there. | Check the card you download. "Apache-2.0 releases" still means the file you have, not the family name. |
| RealESRGAN ×4 weights in the lock | BSD-3-Clause in the lock, both `RealESRGAN_x4plus.pth` and `RealESRGAN_x4plus_anime_6B.pth`. | Use the pinned files. |
| 4x-UltraSharp and other community ESRGAN files | Often redistributed without a clear licence. | Unpinned until the lock has a source, a hash, and a licence. |
| xinsir OpenPose SDXL | Apache-2.0 in the lock. | Allowed. The CMU detector weights are a different artefact and stay out. |
| A LoRA with `"license": "unknown"` | Pipeline rule: every asset it produced carries `production_blocker` and stays a placeholder. | Not shippable. |

**Steam.** Valve's Content Survey has a generative-AI section. Pre-generated content is anything that ships in the game and was made with AI tools during development: art, text, audio. You tell Valve what you did, and you are still on the hook for the Distribution Agreement's promise that the build is not illegal or infringing. Live-generated content, made while the game is running, has an extra question: what guardrails stop the running game from producing illegal output. This project's month-one art bible says AI images are concept references and do not ship as production assets in month one. If a later build ships images that an AI helped make, the survey has to say so, including the human review. Players see a disclosure on the store page. Filling in the survey does not make a disallowed image allowed.

**Copyright in the image.** The U.S. Copyright Office's Part 2 report (January 2025) says that purely AI-generated material, where there is not sufficient human authorship, is not copyrightable, and that a human's selection, arrangement, and modifications can be. The paint-over, the pick, and the layered `.kra` are the authorship record this project can actually show. Hashes prove which file you mean. They do not, by themselves, create a copyright. Ask a lawyer before you rely on this paragraph for a registration or a contract.

**Provenance, in the form this repo keeps**

- Pipeline generations: `game/tools/art/comfyui/provenance.jsonl` (prompt hash, workflow hash, model hashes, seed, paths), written by `run_batch.py`.
- Conversation concepts: `game/art/ai-register.csv`, with `unknown` where the tool was silent. Not the JSONL above.
- Hosted rounds, paint-overs, and frame fixes: a round JSONL from `tools/art/hitl/`, plus `provenance.py` for byte size and sha256.
- Training sets: `dataset_manifest.json` with `adult_only: true` per image, gated by `check_dataset.py`.
- C2PA / Content Credentials is the industry metadata standard for signed provenance. This repo does not embed C2PA. Do not strip a watermark or a C2PA manifest off a hosted download to "clean" a file; the xAI acceptable-use text forbids circumventing provenance metadata, and a stripped file is a different byte string from the one you hashed.

A lock entry in chat or in the register should be able to answer: which file, how many bytes, which sha256, which tool, which model id or `unknown`, which prompt or prompt hash, and who approved it. If any of those are missing, the file is a draft.

---

## 14. Open questions

These are unresolved on purpose. The rest of the guide does not guess an answer.

1. **Card frame.** The pose guide and the owner-facing concept workflow call card art **3:4** (and many locked concepts are `864×1152`). Art pipeline v0 ships card and character card at **360×576**, which is **5:8**, sampled from the SDXL bucket `832×1344`. A round needs to say which frame it is aiming at until the owner picks one for shipping cards.
2. **Grok Imagine commercial terms for the locked cards.** The art bible still has model id, licence, and seed as `unknown` for those files. This guide does not close that.
3. **SD3 and any FLUX dev weight.** They are documented above so a round does not stumble into them. They are not approved for shipping art by this guide.
4. **4x-UltraSharp.** Named because it is the usual community ESRGAN alternative. It stays out of the graph until it is pinned.
5. **How much of a krita-ai-diffusion or MCP setup the owner wants installed** on the Comfy Desktop machine. The guide describes the tools. It does not turn them on.

---

## 15. Sources

Primary papers, model cards, and vendor docs. Product pages move. The art bible and `models.lock.json` win over this list when the question is "may we ship this weight?"

**Diffusion, flow, transformers, adapters**

- Ho, Jain, Abbeel. "Denoising Diffusion Probabilistic Models." NeurIPS 2020. https://arxiv.org/abs/2006.11239
- Song, Sohl-Dickstein, Kingma, Kumar, Ermon, Poole. "Score-Based Generative Modeling through Stochastic Differential Equations." ICLR 2021. https://arxiv.org/abs/2011.13456
- Rombach, Blattmann, Lorenz, Esser, Ommer. "High-Resolution Image Synthesis with Latent Diffusion Models." CVPR 2022. https://arxiv.org/abs/2112.10752
- Stable Diffusion 1.5 checkpoint card. https://huggingface.co/stable-diffusion-v1-5/stable-diffusion-v1-5
- Podell, English, Lacey, Blattmann, Dockhorn, Müller, Penna, Rombach. "SDXL: Improving Latent Diffusion Models for High-Resolution Image Synthesis." 2023. https://arxiv.org/abs/2307.01952
- SDXL 1.0 licence text (CreativeML Open RAIL++-M). https://github.com/Stability-AI/generative-models/blob/main/model_licenses/LICENSE-SDXL1.0
- Peebles, Xie. "Scalable Diffusion Models with Transformers." ICCV 2023. https://arxiv.org/abs/2212.09748
- Liu, Gong, Liu. "Flow Straight and Fast: Learning to Generate and Transfer Data with Rectified Flow." ICLR 2023. https://arxiv.org/abs/2209.03003
- Esser et al. "Scaling Rectified Flow Transformers for High-Resolution Image Synthesis." 2024. https://arxiv.org/abs/2403.03206
- Stable Diffusion 3 Medium model card and Community License notes. https://huggingface.co/stabilityai/stable-diffusion-3-medium and https://stability.ai/news-updates/license-update
- Black Forest Labs FLUX repository, including the schnell / dev licence split. https://github.com/black-forest-labs/flux
- FLUX.1 [schnell] model card (Apache-2.0). https://huggingface.co/black-forest-labs/FLUX.1-schnell
- FLUX.1 [dev] Non-Commercial License. https://github.com/black-forest-labs/flux/blob/main/model_licenses/LICENSE-FLUX1-dev
- Hu, Shen, Wallis, Allen-Zhu, Li, Wang, Wang, Chen. "LoRA: Low-Rank Adaptation of Large Language Models." ICLR 2022. https://arxiv.org/abs/2106.09685
- Zhang, Rao, Agrawala. "Adding Conditional Control to Text-to-Image Diffusion Models" (ControlNet). ICCV 2023. https://arxiv.org/abs/2302.05543
- Ye, Zhang, Liu, Han, Yang. "IP-Adapter: Text Compatible Image Prompt Adapter for Text-to-Image Diffusion Models." 2023. https://arxiv.org/abs/2308.06721
- Cao, Simon, Wei, Sheikh. "Realtime Multi-Person 2D Pose Estimation using Part Affinity Fields" (OpenPose). CVPR 2017. https://arxiv.org/abs/1611.08050
- Wang, Yu, Wu, Gu, Liu, Dong, Qiao, Change Loy, Tang. "ESRGAN: Enhanced Super-Resolution Generative Adversarial Networks." ECCV 2018 Workshops. https://arxiv.org/abs/1809.00219
- Wang, Xie, Dong, Shan. "Real-ESRGAN: Training Real-World Blind Super-Resolution with Pure Synthetic Data." ICCV 2021 Workshops. https://arxiv.org/abs/2107.10833
- Yu et al. "Scaling Autoregressive Models for Content-Rich Text-to-Image Generation" (Parti). 2022. https://arxiv.org/abs/2206.10789
- Ramesh, Pavlov, Goh, Gray, Voss, Radford, Chen, Sutskever. "Zero-Shot Text-to-Image Generation" (DALL·E). 2021. https://arxiv.org/abs/2102.12092
- Tian, Jiang, Yuan, Peng, Wang. "Visual Autoregressive Modeling: Scalable Image Generation via Next-Scale Prediction" (VAR). NeurIPS 2024. https://arxiv.org/abs/2404.02905

**Hosted tools and their rules**

- xAI image generation. https://docs.x.ai/developers/model-capabilities/images/generation
- xAI image editing. https://docs.x.ai/developers/model-capabilities/images/editing
- xAI image prompting guide. https://docs.x.ai/developers/model-capabilities/images/prompting-guide
- xAI Imagine overview. https://docs.x.ai/developers/model-capabilities/imagine
- `grok-imagine-image` model card. https://docs.x.ai/developers/models/grok-imagine-image
- `grok-imagine-image-2.0` model card. https://docs.x.ai/developers/models/grok-imagine-image-2.0
- xAI Images REST reference. https://docs.x.ai/developers/rest-api-reference/inference/images
- Grok CLI slash commands, including `/imagine`. https://github.com/xai-org/grok-build/blob/main/crates/codegen/xai-grok-pager/docs/user-guide/04-slash-commands.md
- xAI acceptable use (SpaceXSI policy page). https://x.ai/legal/acceptable-use-policy
- OpenAI image generation guide. https://developers.openai.com/api/docs/guides/image-generation
- OpenAI `gpt-image-1` model page (shutdown notice). https://developers.openai.com/api/docs/models/gpt-image-1
- OpenAI usage policies. https://openai.com/policies/usage-policies/
- Gemini image generation (Nano Banana line; Imagen shutdown note). https://aistudio.google.com/docs/image-generation
- Google generative AI prohibited use policy. https://policies.google.com/terms/generative-ai/use-policy
- Midjourney community guidelines. https://docs.midjourney.com/hc/en-us/articles/32013696484109-Community-Guidelines
- Midjourney terms of service. https://docs.midjourney.com/hc/en-us/articles/32083055291277-Terms-of-Service
- Ideogram API overview. https://developer.ideogram.ai/ideogram-api/api-overview

**Local stack**

- ComfyUI server routes. https://docs.comfy.org/development/comfyui-server/comms_routes
- ComfyUI WebSocket messages. https://docs.comfy.org/development/comfyui-server/comms_messages
- ComfyUI API examples. https://docs.comfy.org/development/comfyui-server/api-examples
- ComfyUI `websockets_api_example.py`. https://github.com/Comfy-Org/ComfyUI/blob/master/script_examples/websockets_api_example.py
- kohya-ss `sd-scripts`. https://github.com/kohya-ss/sd-scripts
- OneTrainer. https://github.com/Nerogar/OneTrainer
- ComfyUI-Impact-Pack. https://github.com/ltdrdata/ComfyUI-Impact-Pack
- ADetailer. https://github.com/Bing-su/adetailer
- Hugging Face diffusers. https://github.com/huggingface/diffusers and https://huggingface.co/docs/diffusers
- krita-ai-diffusion. https://github.com/Acly/krita-ai-diffusion
- Krita documentation. https://docs.krita.org/
- GIMP. https://www.gimp.org/
- Clip Studio Paint. https://www.clipstudio.net/
- Aseprite. https://www.aseprite.org/
- Blender. https://www.blender.org/
- Blender MCP server, including the code-execution warning. https://www.blender.org/lab/mcp-server/
- Magic Poser. https://magicposer.com/
- Comfy-Org `comfy-mcp`. https://github.com/Comfy-Org/comfy-mcp
- Blender Lab `blender_mcp` setup. https://projects.blender.org/lab/blender_mcp/wiki/Setup
- krita-mcp. https://github.com/thuanlm215/krita-mcp
- gimp-mcp. https://github.com/gimp-mcp/gimp-mcp
- Model Context Protocol. https://modelcontextprotocol.io/

**Platform and copyright**

- Steamworks Content Survey, including the generative-AI section. https://partner.steamgames.com/doc/gettingstarted/contentsurvey
- U.S. Copyright Office. "Copyright and Artificial Intelligence, Part 2: Copyrightability." January 2025. https://www.copyright.gov/ai/Copyright-and-Artificial-Intelligence-Part-2-Copyrightability-Report.pdf
- C2PA content credentials. https://c2pa.org/
- Illustrious XL v2.0 card, the checkpoint this repo pins. https://huggingface.co/OnomaAIResearch/Illustrious-XL-v2.0
