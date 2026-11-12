# Art Pipeline v0: ComfyUI + Illustrious XL v2.0

> RP-10E, 2026-10-14. Owner decision (#65): AI-assisted art with **Illustrious XL
> v2.0**, anime style per the art bible, high quality and fidelity. All
> card-art prompts carry the **T0** asset tag (no nudity, no sexual content).
> Character and enemy art in the Steam base game may be suggestive or explicit
> where it serves the Allure and gameplay hooks; every character is an adult.
> T0 is a manifest tag, not a cut of the game (ROADMAP D8, 2026-11-10).
> Generation itself is the owner's run: this document
> prepares, pins and validates everything so the owner only has to start a
> server and run one script. The wider loop (hosted drafters, batches of at
> least ten, paint-over, and the sha256 lock) is
> [`image_generation_hitl_guide.md`](image_generation_hitl_guide.md).
> For the review, crop, and curation desk interface,
> see the art desk documentation in [ARCHITECTURE.md](../ARCHITECTURE.md#4-art-desk-control-service-control-dashboard) and [DEVELOPMENT.md](../DEVELOPMENT.md#art-desk-control-service-control-dashboard).

## Layout

```
game/tools/art/comfyui/
├── models.lock.json        every model file, sha256, size, licence, source URL
├── custom_nodes.lock.json  node packs pinned by repo + commit
├── workflows/              one staged workflow per asset type (rp-comfy-segments@1)
│   ├── card_art.json         card illustrations
│   ├── character_card.json   enemy portrait cards (1:1.6)
│   ├── enemy_sprite.json     standing arena sprites (alpha PNG)
│   └── background.json       16:9 screen backgrounds
├── prompts/
│   ├── _style.json           shared style prefix + T0 negative block
│   └── <asset_id>.json       one file per prototype asset (38)
└── run_batch.py              validate, submit, save, provenance
```

## Install

1. **ComfyUI** at the pinned commit (`custom_nodes.lock.json`), GPU build.
   Portable or git checkout both work. One RTX 3090 (24 GB) runs the whole
   chain at batch 1.
2. **Custom nodes** in `custom_nodes/`: ComfyUI-Impact-Pack (FaceDetailer),
   ComfyUI-Impact-Subpack (UltralyticsDetectorProvider) and ComfyUI_IPAdapter_plus,
   each at its pinned commit. Background removal uses ComfyUI's built-in BiRefNet
   nodes, so no rembg pack is needed.

   Python environment (uv, not pip), from `vendor/ComfyUI`:

   ```bash
   uv venv --python 3.12 .venv
   SAM2_BUILD_CUDA=0 uv pip install --python .venv/bin/python -r requirements.txt \
     -r custom_nodes/ComfyUI-Impact-Pack/requirements.txt \
     -r custom_nodes/ComfyUI-Impact-Subpack/requirements.txt
   .venv/bin/python main.py --listen 127.0.0.1 --port 8188
   ```

   `.venv/`, `models/`, `custom_nodes/` and `user/` are ignored by the submodule.
3. **Models**: download every file listed in `models.lock.json` from its
   `source` URL into the matching subdirectory of ComfyUI's `models/`:

   | Lock key | Destination |
   | --- | --- |
   | `checkpoints/Illustrious-XL-v2.0.safetensors` | `models/checkpoints/` |
   | `vae/sdxl_vae.safetensors` | `models/vae/` |
   | `controlnet/…fp16.safetensors` | `models/controlnet/` (optional stage) |
   | `ipadapter/…vit-h.safetensors` | `models/ipadapter/` (optional stage) |
   | `clip_vision/CLIP-ViT-H-14-…safetensors` | `models/clip_vision/` (optional stage) |
   | `ultralytics/bbox/face_yolov8m.pt`, `hand_yolov8n.pt` | `models/ultralytics/bbox/` |
   | `upscale_models/RealESRGAN_x4plus.pth` | `models/upscale_models/` |
   | `background_removal/birefnet.safetensors` | `models/background_removal/` (sprites) |

   Verify with: `python3 game/tools/art/comfyui/run_batch.py --dry-run
   --models-root /path/to/ComfyUI/models` — presence and SHA-256 are checked
   against the lock and mismatches fail the run.

### Model location

On the owner's machine the models live in one shared store, the Comfy Desktop
install at `~/ComfyUI-Installs/Hyperion/ComfyUI/models/` (moved there
2026-10-16). `vendor/ComfyUI/extra_model_paths.yaml` (untracked; ComfyUI
ignores it) points the repository's ComfyUI at that store, and the
Image-Toolkit repository's ComfyUI uses the same file. Pass that directory as
`--models-root`, and as `COMFYUI_MODELS` to `train_lora.sh` (its default).

## Stage diagram

Every workflow is a linear chain of segments; each segment except the two
`required` ones (base, sample, decode, ship) can be bypassed per prompt:

```
base ──▶ [lora] ──▶ ipadapter ──▶ controlnet ──▶ sample ──▶ refine ──▶ decode ──▶ face_detail ──▶ hand_detail ──▶ upscale ──▶ [remove_background] ──▶ ship
  ckpt + VAE +     patch MODEL from   wrap cond.   latent     decode →       VAE decode      detector crop +     detector crop +    Real-ESRGAN   sprites only:        downscale to
  CLIP encodes +   a reference photo  in canny      1.0        lanczos ×1.5   to pixels       low-denoise         low-denoise        ×4 then        rembg u2net →        target size
  KSampler at      (consistency,      of the        denoise    in pixels →    (after the       face repaint        hand repaint       ship           alpha PNG            and save
  SDXL-native      default off)       owner's       (always    re-encode →    refine pass)     (characters)       (default on)
  resolution       (default off)      thumbnail      on)        resample 0.4
                                                                  (default on)
```

- Card and character card base: 832×1344 (SDXL-native 1:1.6), shipped 360×576.
- Sprite base: 832×1344, shipped 360×576 with alpha.
- Background base: 1344×768, shipped 1920×1080.
- Sampler defaults (Illustrious XL v2.0): `dpmpp_2m`, `karras`, 28 steps,
  CFG 5.0. Refine decodes the sampled latent, upscales in pixel space with
  lanczos ×1.5, re-encodes, and resamples at denoise 0.4 for 16 steps; the
  first style sample showed blocky noise from the old latent `nearest-exact`
  upscale, so refine works in pixels. Detailers resample crops at denoise 0.35.

## How to add an asset

1. Copy any `prompts/<asset_id>.json`, rename it to the new manifest id, and
   edit the subject, seed, sizes and `target` path.
2. `python3 game/tools/art/comfyui/run_batch.py --dry-run` must pass.
3. Register the asset in `game/data/assets/manifest.json` (status
   `placeholder`, origin `ai_generated` with the provenance fields) **after**
   generation, and commit the `.import` sidecar with the PNG.

## How to regenerate one asset exactly

Prompt files pin seed, sampler, steps, CFG and sizes; the model lock pins
every weight. Re-running `python3 game/tools/art/comfyui/run_batch.py
--only <asset_id>` reproduces the image as long as the locks are unchanged
(SDXL sampling is deterministic per ComfyUI version; the workflow and node
commits are pinned for that reason). The provenance row for every run is
appended to `game/tools/art/comfyui/provenance.jsonl` (asset id, prompt and
workflow hashes, model hashes, seed, output paths).

## Review desk

`just art-serve` opens the loopback API at `http://127.0.0.1:8877` and, when
`dashboard/dist` is present, serves the React desk there. `just dashboard`
starts that API and the Tauri shell. `just dashboard-browser` starts the API
and the Vite page at `http://127.0.0.1:5177`. The desk lists
workflows, prompts, the model lock, and provenance; screens a prompt against
the T0 rules; and stores review jobs and curation sets under `$ROGUE_PLAY_DATA`
(default `~/RoguePlay-Data`). The owner attaches or edits a PNG (crop, or a
0/90/180/270 turn), scores it from 1 to 5, then keeps or rejects it. A keep
copies the bytes to `$ROGUE_PLAY_DATA/artlab/approved/` or, for a curation set,
to `$ROGUE_PLAY_DATA/desk/ready/`. The desk does not write into `game/`. A
training manifest is written only when the owner confirms the kept images are
of adults. The training screen shows `train_lora.sh`, LoHa and LoKr plans from the pinned
trainer, and a DoRA plan that stays not runnable until `networks/dora.py` exists
in that pin. It can run the dataset gate. It does not start training. Stats
ingest local telemetry JSONL. The monetization ledger stores only figures the
owner enters. The asset studio queues a prompt only after a human accepts it.

Probe Comfy records whether `COMFYUI_URL` (default `http://127.0.0.1:8188`)
answers `/system_stats`, and the `run_batch.py` command for the job's asset id.
The desk does not start ComfyUI and does not run the batch. Generation stays
the owner's run.

Local llama.cpp presets live in `generation/llm/presets.ini`. They draft
captions and prompts. The desk lists them and does not ask a model to approve
an image. The 27B preset needs both GPUs and stays down while ComfyUI is
running. The 9B preset is the caption assistant on the card ComfyUI is not
using. ComfyUI itself is started with `bash generation/comfyui/serve.sh`. See
`generation/README.md`.

## VRAM notes (one RTX 3090, 24 GB)

- Base pass at 832×1344: checkpoint 6.5 GB + activations ≈ 11–13 GB peak.
- Refine at 1.5× in pixel space: the lanczos resize is CPU-side and cheap; the
  re-encode plus resample adds roughly the same ~2 GB as the old latent path
  (not re-measured on the 12 GB laptop since the fix).
- Detailers crop to ≤1024 px guides: ~1 GB each; face and hand run
  sequentially, never batched.
- Real-ESRGAN ×4 on a ~3.3K image: ~4 GB transient.
- Rembg u2net: <1 GB.
- The runner sends one job at a time and the chain peaks around 18 GB —
  comfortable on a 3090, but do not enable a second job in parallel.

## Owner questions carried from RP-10E

- ControlNet and IP-Adapter stages are authored but default off; the owner
  decides whether thumbnail-driven composition (ControlNet) and cross-asset
  character consistency (IP-Adapter) are worth their model downloads.
- The style sample (E1 sprite + character card, Strike and Tempt) should be
  reviewed before any more assets are generated.

## Fixes from the first no-LoRA style sample (RP-12F, 2026-10-14)

The owner's first run (`game/build/art_samples/style-sample-1/`, kept outside
git) produced a usable RGBA sprite chain but four fixable problems. All are
fixed in the workflows and prompts; the runner enforces them offline:

1. **Pixel-space refine.** `LatentUpscaleBy` `nearest-exact` followed by a
   0.4-denoise resample caused blocky noise. Every workflow's refine segment
   now decodes, scales with `ImageScaleBy` lanczos ×1.5, re-encodes with
   `VAEEncode`, and resamples at denoise 0.4. An offline test fails if any
   workflow contains `LatentUpscaleBy`.
2. **`filename_prefix` substitution.** `rp/${asset_id}` was sent to ComfyUI
   unsubstituted, so files landed as `rp/${asset_id}_0000N_.png`. The runner
   now substitutes every `${…}` token embedded in a node input and refuses
   the assembled graph if any `${` remains (offline test).
3. **Single-figure sprites.** "sprite" read as sprite sheet and produced a
   3×3 grid of nine figures. The `enemy_sprite` workflow carries a
   workflow-level block: `solo, single character, one figure` in the positive
   and `multiple views, sprite sheet, character sheet, reference sheet,
   multiple persons` in the negative, for every sprite prompt.
4. **Style wording.** "high contrast" and raw hex colour codes crushed and
   posterised the palette; the style prefix names the colours in words (deep
   indigo night, paper white) instead.
5. **E1 is not a person.** Both E1 prompt files describe it explicitly as a
   non-human object — `no humans, object, wooden training dummy` — so the
   character card no longer invents a human swordsman.

Regeneration for the second style sample (`style-sample-2/`) is the owner's
run: start ComfyUI, then re-run the E1 sprite, E1 character card, Strike and
Tempt prompts with `--only`. Generated files must be copied out of the
placeholder targets and the placeholders restored before any commit.


## Review status (RP-10)

Offline graph assembly now emits integer socket indices, keeps conditioning
links distinct from prompt text, uses `ControlNetLoader`, and supplies the
resize method. `COMFYUI_URL` selects the server. Live generation requires
`--models-root` and successful model hash checks; missing models are errors.
The runner checks `/object_info` for installed node interfaces before any job.
A dry-run is structural validation, not proof that the pinned custom-node
packs supply every optional/default node. In particular detector and background
removal providers must pass that server check. No new images were generated
or model licences re-audited during review.

## LoRA stage

`base` loads the checkpoint and VAE and encodes the prompt. The optional `lora` stage (off by
default) loads one LoRA and re-encodes the prompt with the LoRA's CLIP. `sample` runs after the
LoRA, IP-Adapter and ControlNet stages, so all three steer the base image and not only the
refine pass.

To use a LoRA:

1. Put the file in `~/ComfyUI-Installs/Hyperion/ComfyUI/models/loras/` (the shared model store; see "Model location").
2. Add an entry to `models.lock.json` under `models` with the key `loras/<file>`, and fill in
   source, licence, licence URL, size and sha256. A LoRA with no entry fails `--dry-run`.
3. Set `lora.name`, the two strengths and the trigger word in `prompts/_style.json`.
4. Turn the stage on: `"lora": true` in a workflow's `stage_defaults`, or in one prompt's
   `stages`.

Rules (ROADMAP §7, owner decision 2026-10-14): anime LoRAs trained on adult NSFW art are
allowed. With `--models-root`, `run_batch.py` reads the LoRA's training tags from its own
safetensors metadata and refuses it if any tag is on `lora_policy.deny_tags` (minors and
minor-coded tags). A LoRA without tag metadata needs a `training_screen_waiver` entry stating
why it is safe. If the licence is unknown, set `"license": "unknown"` in the lock, and record
`lora`, `lora_licence: "unknown"`, `lora_source` and a `production_blocker` on every manifest
entry it produced; `rp_validate_assets` rejects an unknown licence without a blocker, and a
blocker on a `production_ready` asset. To list blocked assets:
`jq -r '.assets[] | select(.production_blocker) | .id' game/data/assets/manifest.json`.

The local ComfyUI is the submodule `vendor/ComfyUI`. Verify local files against the lock with
`python3 game/tools/art/comfyui/run_batch.py --dry-run --models-root ~/ComfyUI-Installs/Hyperion/ComfyUI/models`.

## LoRA training (RP-12E, in-house style LoRA)

The owner wants an in-house style LoRA to replace third-party ones; this is
the training infrastructure. No dataset has been collected and no training
has been run — dataset sourcing is an owner decision.

### Trainer and pin

The trainer is kohya-ss `sd-scripts`, cloned at `vendor/sd-scripts` and pinned
by commit in `game/tools/art/lora_training/sd_scripts.lock.json` (read from
the repository with `git rev-parse HEAD`, currently
`690ea7f96c23182352ec63def76d431c6120bd2f`). `vendor/sd-scripts` is untracked;
the owner may commit it as a submodule like `vendor/ComfyUI`. Its uv venv lives
at `vendor/sd-scripts/.venv` (`uv venv --python 3.12`, then
`uv pip install -r requirements.txt`). This revision's `requirements.txt`
does not list `torchvision` even though `library/utils.py` imports it, so
`torchvision 0.29.1` was installed explicitly; the venv otherwise matches
`requirements.txt` (torch 2.14.1+cu130, transformers 5.17.0, diffusers 0.40.0,
accelerate 1.15.0, bitsandbytes 0.50.2).

### Dataset layout and the gate

A dataset is a flat or nested directory of images with one kohya caption per
image (`<image>.txt`, comma-separated tags) and a `dataset_manifest.json`
next to it: a JSON array with one row per image —

```json
[{"file": "0001.png", "source": "where it came from", "licence": "CC0-1.0",
  "adult_only": true, "author": "who made it"}]
```

`adult_only` must be the boolean `true` — a per-image adult-content
confirmation, not a default. Datasets and training outputs are gitignored
(`game/tools/art/lora_training/dataset/`, `.../output/`).

`check_dataset.py` is the gate and runs before any training starts:

```
python3 game/tools/art/lora_training/check_dataset.py \
    --dataset <dir> --manifest <dir>/dataset_manifest.json
```

It fails (exit 1) when an image has no caption, when any caption tag is on
`lora_policy.deny_tags` in `game/tools/art/comfyui/models.lock.json` (the
single source of truth, screened with the same normalization as
`run_batch.py`'s LoRA screen: strip, lowercase, underscores to spaces), or
when an image lacks a complete licence row. Offline coverage lives in
`game/tests/tools/test_lora_dataset_gate.py`.

### Training

`bash game/tools/art/lora_training/train_lora.sh [DATASET_DIR] [OUTPUT_DIR]`
refuses to start when the gate fails, then trains with the locked checkpoint
(the single `checkpoints/` entry in `models.lock.json`) and settings chosen
for one 12 GB RTX 4080 Laptop GPU: batch 1, gradient checkpointing, latents
and text-encoder outputs cached to disk, bf16, AdamW8bit (bitsandbytes),
LoRA network dim 32 / alpha 16, cosine schedule, seed 42, kohya `ss_*`
metadata left on. Because text-encoder outputs are cached, the LoRA trains
the U-Net only (`--network_train_unet_only`) and captions are not shuffled:
`sdxl_train_network.py` asserts both at startup. Each flag exists in the
pinned revision's argument parsers; the combination has not been run yet.
Expected VRAM and wall time: not measured (no training run
has happened); SDXL LoRA training at batch 1 with these caches typically
fits 12 GB, but treat that as unverified until the owner runs it.

The output `rogue_play_style_v1.safetensors` embeds `ss_tag_frequency`, so
`run_batch.py --dry-run --models-root ~/ComfyUI-Installs/Hyperion/ComfyUI/models` screens it
against `deny_tags` before use. To adopt it: move it to
`~/ComfyUI-Installs/Hyperion/ComfyUI/models/loras/`, add a `loras/<file>` entry to
`models.lock.json` (source, licence, size, sha256 — see "LoRA stage" above
for the unknown-licence rules), set the trigger word in `prompts/_style.json`,
and enable the `lora` stage.

## Character 1 concept references (#42)

These are concept references, not shipping card art. They are not in
`game/data/assets/manifest.json` and they do not replace anything under
`game/assets/`. `run_batch.py` reads prompt JSON in subdirectories of
`prompts/` (files whose names start with `_` are still skipped), so
`prompts/character1/` is included in `--dry-run` alongside the original 38.

24 prompts use the `character_card` workflow and Illustrious XL v2.0 only.
The LoRA stage is off. This ComfyUI install has no Impact Pack nodes
(`FaceDetailer`, `UltralyticsDetectorProvider`), so `face_detail` and
`hand_detail` are off; refine and upscale stay on. Each prompt's `target`
is `art/concepts/character-1/cNN.png`, which is where the runner writes the
shipped PNG. Do not copy these onto placeholder asset paths.

The design is a proposal, not a locked character: an adult anime duelist,
feminine presentation, dark hair, deep indigo and paper-white costume
accents, two moods (composed and abandoned) that differ by pose and colour
accent, not by explicit content. Shots vary across portrait, three-quarter
and full body. Every prompt states an adult in her late twenties; the shared
T0 negative block plus each file's `negative_extra` exclude nudity, sexual
content, school uniforms and minor-coded traits.

`game/art/ai-register.csv` logs each file with the checkpoint's model, the
licence version and URL read from `models.lock.json`, and the seed from the
prompt file. `use` is `character-1 concept reference, not a shipping asset`.
The same proposal note is in the register `notes` column.

## Character 1 teasing-state lock

`game/art/concepts/character-1/teasing-locked.jpg` is the owner-locked
Character 1 teasing-state visual (approved conversation take teasing HQ
v8b). It replaces the previous v122b file (sha256
`b379c8a3de2b6961ea75a5b6f3e39c330596951a05413035a027273c9c06fbaf`,
412998 bytes). The current file is sha256
`96c0c753b1d7a30509aa148ced44bf1fe1bc800a9fe2fe6ba56a15f318957693`,
324510 bytes, 864×1152 RGB JPEG, stored as provided and not resized.
HQ v8b is a full-body palace-corridor regeneration of the locked teasing
outfit, with hat and shoes fully in frame. This is a character-state
reference, not a card lock, not `game/art/concepts/cards/tease-locked.jpg`,
and not a `provenance.jsonl` row. The ComfyUI `cNN.png` proposal set above
is unchanged, and nothing under `game/assets/cards/` changes.

## Character 1 neutral-state lock

`game/art/concepts/character-1/neutral-locked.jpg` is the owner-locked
Character 1 neutral-state visual (approved conversation sketch v40a).
The file is sha256
`fb36f3bb048060fd3e577a2084dfcba4033b65d5e0522c9c033d1403d6d96fee`,
219202 bytes, 864×1152 RGB JPEG, stored as provided and not resized.
This is a character-state reference, not a card lock, not
`game/art/concepts/character-1/teasing-locked.jpg`, and not a
`provenance.jsonl` row. The ComfyUI `cNN.png` proposal set above is
unchanged, and nothing under `game/assets/cards/` changes.

## Character 2 design draft

`game/art/concepts/character-2/character_2-draft.jpg` is an owner-approved
conversation concept draft for Character 2 (GenerateImage sketch v82a).
It is a design draft, not a final lock. Status is `owner_approved_draft`,
origin `conversation_concept`, tool `Cursor GenerateImage`, and
`pipeline_output` is false. The file is sha256
`546ce438bd77caa5faf9fbf8978649912a204916fc16aa3122526330b0f3c255`,
390988 bytes, 864×1152 RGB JPEG, stored as provided and not resized.
It is not a ComfyUI or Illustrious render, not a card lock, and not a
`provenance.jsonl` row. Nothing under `game/assets/` changes.

Character 2 is an original adult character, a haughty blonde narcissist
with a sadomasochistic streak, and a germophobic killer who lets only
her very few equals touch her. She has fairer warm skin, bright golden
blonde long wavy hair, teal-blue eyes and plum-violet lipstick, and is
shown reclining on a crimson bed against a dim crimson wall. Her tongue
is out but her eyes stay cold and bored, with no blush. Wax droplets
with short drips, from a candle, cross her collarbone and the top of
her bust. She wears a spiked black choker with a chain held in her bare
hand that runs to a gold-cased ruby barbell piercing on one breast, a
black lace cup on the other breast, self-kiss marks on both breasts,
and a single matte red diagonal welt on her left breast, a crimson
lace-up underbust corset, an open crimson coat, one long black opera
glove, small ruby drop earrings, and a thin crimson belt with gold
O-rings above her hips. The gloved hand holds a lit red candle raised
beside her face, and that glove's fingers and palm are covered in
glossy dark red paint that reads as blood, while her bare hand stays
spotless and clean. Below that are a glowing red heart crest on her
lower belly, a thin black hip strap with a gold clasp and a single
pearl strand down the middle, garter straps, a grid of red spike-dot
marks on her inner thigh, sheer black pants with the bottom-up zippers
opened to her thighs, crimson stiletto heels, and a black cane with a
ruby head lying on the bed. Anime cel-shaded.

## Boss 1 design draft

`game/art/concepts/thalassa/thalassa-draft.jpg` is an owner-approved
conversation concept draft for Boss 1, Grand Arbiter Thalassa
(GenerateImage sketch v85c). It is a design draft, not a final lock.
Status is `owner_approved_draft`, origin `conversation_concept`, tool
`Cursor GenerateImage`, and `pipeline_output` is false. The file is
sha256
`dc63e6d5026691e215d09546c1d2a64c1918aed201b00322d9ffd5ecca553f6c`,
329185 bytes, 864×1152 RGB JPEG, stored as provided and not resized.
It is not a ComfyUI or Illustrious render, not a card lock, and not a
`provenance.jsonl` row. Nothing under `game/assets/` changes.

Grand Arbiter Thalassa is an original adult woman, fully human-bodied,
a tomboyish ex-soldier (`enemy_bible.md` §5.1). Sketch v85c is
full-body. A modest number of violet suckered kraken tentacles fan from
her back; she stays confident and in control of them. The tentacles act
as her bust cups and as full-coverage panties. Tongue tendrils sit at
her mouth. She wears small dogtags on a neck chain, a neck heart mark,
black combat boots and fingerless gloves, and holds a raised pistol
wreathed in green flame. A violet scales-of-justice tattoo under the
collarbone is the Arbiter mark. Below the navel the text reads
"Master NYX" with a pink heart. Dark skin, violet tentacle glow, green
flame accent, near-black ground. Anime cel-shaded.

## Character 3 design draft

`game/art/concepts/character-3/character_3-draft.jpg` is an owner-approved
conversation concept draft for Character 3 (GenerateImage sketch v37j).
It is a design draft, not a final lock. Status is `owner_approved_draft`,
origin `conversation_concept`, tool `Cursor GenerateImage`, and
`pipeline_output` is false. The file is sha256
`cf1397714199b79bf99a56ee62afeaa44693ab2e20a0c5726a9c7603e76253c6`,
354150 bytes, 864×1152 RGB JPEG, stored as provided and not resized.
It is not a ComfyUI or Illustrious render, not a card lock, and not a
`provenance.jsonl` row. Nothing under `game/assets/` changes.

Character 3 is an original adult character, a masochistic catgirl who
deliberately invites pain. Drawn in the same mature anime cel-shaded
style as Thalassa and Character 2, solo, full body. She has long
voluminous curly magenta-pink hair with two braids, pink cat ears and
a pink cat tail, pink eyes, a heavy blush and her tongue out, and tan
skin with stitched scar lines. She reclines on dark red cushions with
her knees spread wide; one hand holds a black riding crop to her lips
and the other rests on her inner thigh helping spread her knees. She
wears a black strap web across her chest and torso, white heart-shaped
pasties set in silver metal hearts with silver ball ends, a black
choker with silver heart rings, a navel heart piercing, an open
magenta coat slipping off her arms, a black belt with a silver buckle,
a heart-padlock pouch and a pouch holding small purple and green
vials, a hanging silver chain, navy lace-up panties with a silver
heart charm hanging from the bottom of the laces, and black stirrup
thigh-high stockings with bare feet. Anime cel-shaded.

## Twin Sovereigns design drafts

`game/art/concepts/twin-sovereigns/nyxara-draft.jpg` and
`game/art/concepts/twin-sovereigns/twin_sovereigns-duo-draft.jpg` are
owner-approved conversation concept drafts for Boss 3, the Twin
Sovereigns, Vaelen and Nyxara (GenerateImage sketches v17a and v3d).
They are design drafts, not final locks. Status is
`owner_approved_draft`, origin `conversation_concept`, tool
`Cursor GenerateImage`, and `pipeline_output` is false. Nyxara solo
v17a is sha256
`933944370f1be5250c210b5bbc6cb4c00ced388f09018799b5259662309af937`,
146879 bytes, 864×1152 RGB JPEG, stored as provided and not resized.
The pair draft v3d is sha256
`5807cfec3576df90293a12e299c6e4e29d477921b0ed920952031118f7ec407e`,
229460 bytes, 864×1152 RGB JPEG, stored as provided and not resized.
They are not ComfyUI or Illustrious renders, not card locks, and not
`provenance.jsonl` rows. Nothing under `game/assets/` changes. Vaelen's
approved v9c design is described in `boss_3_brief.md`. Its solo image
is not in the repo.

Nyxara and Vaelen are original characters, clearly adult. They are
twins and share a face. The palette is deep crimson / oxblood mixed
with black, with neither colour dominating. No green; green is
Thalassa's power colour. Nyxara (v17a) has long black straight hair
with blunt bangs, red eyes, black lipstick, and a playful smirk. She
wears black studded heart bra cups with a black heart lock, a crimson
brocade underbust corset strapped to garters, a glowing red heart
tattoo on heart panties, fishnets with crimson thigh bands, padlocked
crimson ankle cuffs, black platform heels, purple drop earrings, and a
black/red feathered long coat. A red multi-tail flogger sits on one
strap on her left thigh: black leather with crimson trim, a crimson/red
heart buckle, and a black holster sheath with crimson trim and
stitching. One arm is a violet grafted tentacle ending in five small
soft tentacle fingers, not claws. That violet is Thalassa's, the shared
kraken-flesh link. The pair draft (v3d) puts Nyxara on the left,
leaning close, her human hand on Vaelen's arm, and Vaelen on the right
with the claw lowered, with the same flogger strap and holster. Vaelen,
as approved in v9c and shown in that pair draft, has silver/white long
straight hair with bangs, red eyes, black lipstick, and a stoic
expression. She wears a black latex cutout bodysuit, a sleeveless long
coat with crimson lining, black opera gloves, a thin black garter belt
with a crimson lace frill and a red gem, double thigh straps with a
scalpel holster and crimson vials, black thigh-high stockings, and
black heeled boots. Her left hand is a bone claw with scalpel tips and
crimson suture thread wrapped at the wrist with a trailing end, a
mid-surgery look, with no blood on the tips. Anime cel-shaded.

## Boss 2 design draft — Aster Kensington, PhD

`game/art/concepts/boss-2/boss_2-draft.jpg` is an owner-approved
conversation concept draft for Boss 2, **Aster Kensington, PhD**, stage
2, The Quicksilver Gallery (GenerateImage sketch v18a). Full name Aster
Kensington. She is a doctor. Short form Aster. She was formerly the
Lady Séraphine slot. It is a design draft, not a final lock. Status is
`owner_approved_draft`, origin `conversation_concept`, tool
`Cursor GenerateImage`, and `pipeline_output` is false. The file is
sha256
`886532abec4c06c0d36deffc263fdbf70d976ab34bfa78dbb07b201de28e257d`,
362712 bytes, 864×1152 RGB JPEG, stored as provided and not resized.
It is not a ComfyUI or Illustrious render, not a card lock, and not a
`provenance.jsonl` row. Nothing under `game/assets/` changes. The fight
notes are in `boss_2_brief.md` and `enemy_bible.md` §6.1.

Aster is this slot. The silver-haired glass-rapier virtuoso,
the mercury mirror, and that personality are replaced. She is an
original character, clearly adult, a mad-scientist/engineer woman, the
machine boss. She fights with technology. That contrasts with
Thalassa's living kraken tentacles and the Twin Sovereigns'
flesh-grafting. The appeal is cute-plus-hot: freckles and a big grin,
plus a curvy figure. Cute is welcome. Nothing chibi, and nothing that
could appeal to children. She must clearly read as adult. Sketch v18a
is full-body. Orange hair in twin braids, freckles, blue eyes, and a
big confident grin. Lab goggles are pushed up on her forehead. An open
white lab coat is slipped off her shoulders. She wears red combat boots
and denim cutoff shorts with an open fly over fishnet. A control
gauntlet crackles with blue electricity. A battery cell sits on her
thigh with a coiled cable. A small yellow high-voltage warning triangle
sticker is on her upper left breast. X-tape crosses her chest. She
commands ground drones and aerial drones, and that drone design is
settled. Lineage: v15e, then v16b (goggles and the thigh battery), then
v17a (coat off the shoulders), then v18a (the high-voltage sticker). A
shorter micro-denim was explored and not adopted. Anime cel-shaded.

## Locked card conversation concepts (Strike, Tempt, Block, Tease, Energy, Draw, Advance, Weave Guard, Weave Strike, Afterglow, Escalate, Break Point, Focus, Hold Back, Soften, Mutual Gaze, Pressure, Weak, Recover, Withdraw, Anchor, Lunge, Pivot, Tempo, Cross, Measured Cut, Feint, and Parry)

These files are owner-locked conversation concepts. They are not
ComfyUI or Illustrious outputs, and they are not shipping card art.

| File | Card |
| --- | --- |
| `game/art/concepts/cards/strike-locked.jpg` | Strike |
| `game/art/concepts/cards/tempt-locked.jpg` | Tempt |
| `game/art/concepts/cards/block-locked.jpg` | Block |
| `game/art/concepts/cards/tease-locked.jpg` | Tease |
| `game/art/concepts/cards/energy-locked.jpg` | Energy |
| `game/art/concepts/cards/draw-locked.jpg` | Draw |
| `game/art/concepts/cards/advance-locked.jpg` | Advance |
| `game/art/concepts/cards/weave_guard-locked.jpg` | Weave Guard |
| `game/art/concepts/cards/weave_strike-locked.jpg` | Weave Strike |
| `game/art/concepts/cards/afterglow-locked.jpg` | Afterglow |
| `game/art/concepts/cards/escalate-locked.jpg` | Escalate |
| `game/art/concepts/cards/break_point-locked.jpg` | Break Point |
| `game/art/concepts/cards/focus-locked.jpg` | Focus |
| `game/art/concepts/cards/hold_back-locked.jpg` | Hold Back |
| `game/art/concepts/cards/soften-locked.jpg` | Soften |
| `game/art/concepts/cards/mutual_gaze-locked.jpg` | Mutual Gaze |
| `game/art/concepts/cards/pressure-locked.jpg` | Pressure |
| `game/art/concepts/cards/weak-locked.jpg` | Weak |
| `game/art/concepts/cards/recover-locked.jpg` | Recover |
| `game/art/concepts/cards/withdraw-locked.jpg` | Withdraw |
| `game/art/concepts/cards/anchor-locked.jpg` | Anchor |
| `game/art/concepts/cards/lunge-locked.jpg` | Lunge |
| `game/art/concepts/cards/pivot-locked.jpg` | Pivot |
| `game/art/concepts/cards/tempo-locked.jpg` | Tempo |
| `game/art/concepts/cards/cross-locked.jpg` | Cross |
| `game/art/concepts/cards/measured_cut-locked.jpg` | Measured Cut |
| `game/art/concepts/cards/feint-locked.jpg` | Feint |
| `game/art/concepts/cards/parry-locked.jpg` | Parry |

The owner (Afonso / ACFHarbinger) locked Strike, Tempt, Block, Tease, and
Energy on 2026-11-06, relocked Tease on 2026-11-07, and locked Draw,
Advance, Weave Guard, Weave Strike, Afterglow, Escalate, Break Point,
Focus, Hold Back, Soften, Mutual Gaze, Pressure, Weak, Recover, Withdraw,
and Anchor on 2026-11-07, and Lunge, Pivot, Tempo, and Cross on 2026-11-08, and Measured Cut on 2026-11-09, and Feint and Parry on 2026-11-10, from Grok Imagine conversations (generated by the owner; Cursor
only opened the PRs that stored them). The tool did not
return a model id, licence, seed, or workflow.
`game/art/ai-register.csv` records the tool as `Grok Imagine`, with
version, licence, and seed `unknown` / `none`, and an empty prompt file.
The image sha256 is in the register `notes`. Strike and Tempt are 720×1280
JPEGs, stored as provided. Block, Energy, Draw, Advance, Weave Guard,
Weave Strike, Afterglow, Escalate, Break Point, Focus, Hold Back, Soften,
Mutual Gaze, Pressure, Weak, Recover, Withdraw, Anchor, Lunge, Cross, Measured Cut, Feint, and Parry are 864×1152 RGB JPEGs, also stored as provided and not
resized to 720×1280.
Tease is a 1296×1711 RGB JPEG, stored as provided and not resized.
Pivot is a 1384×1846 RGB JPEG, stored as provided and not resized.
Tempo is a 1395×1856 RGB JPEG, stored as provided and not resized.
They are not the 360×576 PNGs the card workflow ships.
Block is the updated Strike fighter for this card: deeper crimson-red hair
matching Strike, warm tan skin matching Strike, blue eyes, a ready combat
stance, a steel-blue kite/heater shield, a black leather strap harness,
arm guards, heeled boots, and a starry night sky. It replaces the previous
bronze standing pose. Its sha256 is
`7f2e4e33ded0df7094b2a8ed1a80b21ea8b93aaa478101a672b086f90ccfdace`.
Tease is the approved standing-hug redesign, relocked on 2026-11-07.
Allure shares this same file. Two adult women stand full-body from the top
of their hair to both heeled boots. The purple-haired woman wears black
stickers with ring piercings. The orange-haired woman wears a black strap
with piercing rings and chains. Both wear long black gloves and glossy
black thigh-high heeled boots, in a dark interior with hanging chains. It
replaces the previous Allure concept. Its sha256 is
`87878722987ae81d238ecc99181d52eaa33d4786f2a5483eddbc94a0b0745efd`.
Energy is an adult anime woman with longer reddish-brown hair in a
ponytail with a pink ribbon bow, reddish-purple eyes, gold heart earrings,
a lace choker, a large bust, an ornate lace magenta brassiere and panties
with gold details, decorative arm and wrist pieces, ornate dark-purple
thigh-high stockings with lace tops and gold garters, ruffled magenta side
drapes, holding an ornate gold-filigree jeweled orb with a heart motif and
rose-magenta glow, against a starry night sky. Its sha256 is
`7e56d686ec6a58d79e1d6acab38fa56b6a780023fc1338b901961dc4d021615b`.
Draw is an adult anime woman with long loose dark burgundy hair, purple
eyes, a slight smile looking back over her shoulder with one knee raised,
warm tan skin, a lace choker with a dangling chain, a large bust, a
burgundy lace brassiere and panties with fine chains, a decorative arm
band with a dangling chain, a fingerless burgundy lace glove with gold
rings, fishnet thigh-high stockings with ornate lace tops, crisscross
burgundy ankle straps and heeled sandals, holding a fan of ornate
dark-patterned playing cards with metallic borders amid amber motion
streaks, against a starry night sky. Its sha256 is
`6f5089e09f5871c67cadc60a9e78900bf5e0f44c14ec982a659409a8d6703426`.
Advance is an adult anime crimson-and-gold duelist woman with long flowing
fiery crimson-red hair, golden-amber eyes, a confident expression, warm tan
skin, a very large bust and generous backside, shown full-body from her
hair to both heeled boots. She wears a moderately ornate small crimson bra
with a thin gold rim and light gold scrollwork only around the cup edges,
a gold chain with a fleur-de-lis between the cups, and thin crimson
straps; high-cut crimson panties with gold trim; gold filigree garter
straps; a long open crimson coat-cape with gold embroidery; crimson
gauntlets; and tall crimson heeled boots with gold filigree. She holds an
ornate gold-hilted sword in her right hand. The setting is a dark night
sky with a huge glowing orange diamond frame and rocky ember ground, and
there is no gold picture frame around the image. Its sha256 is
`91de3343917dc1f8ef7ef1d4e78766c2819288bc7e352384ce2405f50b39bd51`.
Weave Guard and Weave Strike are matching adult weaver-fighter sketches:
long crimson-and-sapphire hair, violet eyes, warm tan skin, a large bust,
a shared black lace-and-strap outfit (lace brassiere and panties, a lace
choker, lattice arm guards, fingerless gloves, garter straps, lattice
thigh bands with lace tops, and lattice-pattern knee-high heeled boots),
a sapphire-and-crimson lattice motif, and a starry night sky, with no gold
picture frame. Weave Guard stands in a wide guard stance and holds a woven
lattice shield of sapphire and crimson. Its sha256 is
`fd24ecf6453e69223d6a561ef2ad98b49a51ce49286cd9e502fab61061ed9701`.
Weave Strike matches that fighter and outfit and lunges with a braided
lattice energy trail of sapphire and crimson. Its sha256 is
`791e34a3343b612a6369387a8d0956cc9639670d3ed2d5b929db97f497cebc8b`.
Afterglow is an adult anime woman with pale champagne-blonde hair in a
thick braid over one shoulder and soft wisps around her face, sage-green
eyes looking toward the breaking sun, a hopeful smile, fair warm-peach
skin, a very large bust and generous backside, shown full-body from her
hair to both bare feet. She wears a narrow peach-ivory strapless cloth
bandeau with a gathered knot at the center, no shoulder straps and no neck
straps; a short moss-green cloth hip sash knotted at one hip; a sheer ivory
veil billowing from one arm; a gold filigree armlet on one upper arm; and a
gold chain anklet. She is barefoot, walking through tall grass on rolling
green hills at sunset with the sun breaking through clouds, and there is no
gold picture frame around the image. Its sha256 is
`d56a0b0d28b37329c11afb19db24bc0c2c61661ba1e53ff45ab900144d82b681`.
Escalate is an adult anime woman with long wavy copper-amber hair lifting
in heat, intense crimson-orange eyes, warm tan skin, a confident
expression, a slimmer figure with a full bust, shown full-body from her
hair to both heeled boots. She wears a smaller crimson-and-amber flame
bandeau covering her chest with gold filigree; an ornate flaming layered
flame-feather skirt with gold trim, a high slit, and a trailing fire
train; gold armbands; and heeled crimson-brown boots. She stands on
glowing lava fire stairs with wrapping fire and molten ground, gauge tick
marks along one side, and there is no gold picture frame around the image.
Its sha256 is
`1d6f9ba5d52dafb2f1a17cf11ed8133d0b547670cbdfd8f7977eaa71c415268e`.
Break Point is an adult anime woman with long sleek midnight-black hair
with deep crimson undertones, sharp gold-amber eyes, fair cool-ivory skin,
a confident slight smile, a large bust and generous backside, shown
full-body from her hair to both gold faceted heeled boots. She wears a
narrow crimson crystal-scaled bandeau with gold faceted trim and a gold
collar; long crimson opera gloves with gold crystal shoulder ornaments; and
a short high-cut gold faceted hip sash with a star knot and trailing gold
and burgundy panels. She holds in her right hand a large faceted gem
cracked crimson above and gold below, with floating gem shards. The setting
is a dark starry gem-lit background, and there is no gold picture frame
around the image. Its sha256 is
`300c0d1d33560017ae8dbf0a421b588e5ffebd21c22342e871246c4268951aef`.
Focus is an adult anime marksman woman with long sleek silver-white hair
looking back over her shoulder, one visible steel-blue eye, fair skin, a
full bust and generous backside, shown full-body from her hair to both
gold-and-black heeled boots. She wears a gold bandeau covering the front
of her chest showing some underboob and side; ornate gold-filigree black
high-cut shorts; and long ornate black-and-gold gloves. She holds a
black-and-gold sniper rifle. Her socks are mismatched: the nearer leg
(viewer's left) is a tight black thigh-high with a gold cross motif, and
the farther leg is a short black ankle sock above the matching heeled
boot. Gold concentric crosshair rings with a glowing center sit behind
her, and there is no gold picture frame around the image. Its sha256 is
`f70a9734d8f716baf612a0f87cb49ea103a8d9eafdc7886ab44cf2e9d059d047`.
Hold Back is an adult anime woman with long wavy navy-black hair,
sapphire-blue eyes, and a larger full bust, shown full-body from the
entire top of her hair to both entire heeled boots. She wears an ornate
revealing sapphire-blue bra with gold filigree and sapphire jewels. Gold
chains run from the inner bottom of each bra cup to a gold navel piercing
in her belly button, and a large gold-and-sapphire diamond jewel sits at
her hips. She wears a long trailing navy-sapphire hip cloth with a high
slit, and a decorative sapphire-and-gold jeweled strap on the exposed
thigh. A coiled dark-blue rope is around her waist. She holds a heavy
sapphire locking bar. She wears dark ornate arm sleeves and gloves, and
thigh-high heeled navy-black boots with gold and sapphire details. There
is no gold picture frame around the image. Its sha256 is
`6e162d9bc9b151d3640d74661f3c2f48b6d49055cd61c09d9b0437c547cd5174`.
Soften is an adult anime woman with long wavy muted-rose hair, warm
rose-amber eyes, a gentle smile, fair skin, and a large bust, shown
full-body from the top of her hair to both floral heeled sandals. She wears
a gold hair-chain ornament, a gold choker with a pendant, an ornate
rose-pink lace brassiere with gold trim and a fine gold chain to a small
navel jewel, and a gold floral armlet on one upper arm. A draped rose-pink
petal hip cloth has gold edging, a high slit, floral ornaments, and a long
trailing panel. Rose lace straps with flower ornaments wrap one thigh and
both lower legs. A large melting rose petal drapes from one arm and drips
like liquid. A pale dissolving shield outline sits behind her on a muted
rose wash, and there is no gold picture frame around the image. Its sha256
is `50e06123922e0b16a628dbf412bf3d0e4d6096d331aeec2d66cefe6e89e0951e`.
Mutual Gaze is an adult anime woman with long wavy deep-rose hair, glowing
rose eyes, a slight smile, warm skin, and a large bust, shown full-body
from the top of her hair to both heeled sandals, standing between two adult
duelist profile silhouettes. She wears ornate dangling earrings, a gold
choker with a dark gem pendant, and a burgundy circular-cup top joined by a
thin gold chain. A long burgundy drape has gold edging, a high front slit,
and trains pooling on both sides. Crisscross gold-studded burgundy straps
wrap one leg from the sandal to the thigh. The other leg wears a strappy
heeled sandal and a thin anklet. One silhouette wears a fedora and a long
coat; the other has long hair. Both are in profile, facing each other, with
glowing rose eye lines. Rose petals float over a cracked dark ground, and
there is no gold picture frame around the image. Its sha256 is
`3842bd6cc2ca8ed639da461e77ba7883dbce3a9dd9fb3f470bd6b42b024faa0f`.
Pressure is an adult anime woman with long wavy dark navy-blue hair,
glowing violet eyes, warm tan skin, and a large bust, shown full-body
from the top of her hair to both heeled boots. She wears a dark burgundy
strapless brassiere with gold trim, matching high-cut bottoms with gold
geometric trim, and a long open burgundy cape that trails to the ground
on both sides. Thigh-high armored boots have a diamond lattice, gold
edges, and heels. One arm reaches toward the viewer with an open palm
and a red-glowing glove; the other arm hangs at her side in a long dark
glove. Concentric crimson impact rings radiate behind her on a black
field, with crack-like spark bursts in the corners, and there is no gold
picture frame around the image. Its sha256 is
`05acb84dfe97e7156ba4579839b3cc3258bbe907d90818ff770cf3dba400073f`.
Weak is an adult anime woman with short layered dark-violet hair and
bangs, light purple eyes, a small smile, flushed cheeks, fair skin, and a
large bust, shown full-body from the top of her hair to both bare feet.
She reclines on a dark navy drape. A dark metal collar sits at her neck,
and heavy iron chains wrap her chest, waist, hips, and upper thighs. One
hand holds a hanging chain that ends in a cracked grey-steel sword with a
brown wrapped hilt and crimson chevrons on the blade. An ornate dark
filigree mark sits on her lower abdomen. There is no gold picture frame
around the image. Its sha256 is
`765e077fe0cb29df6982d05ea45afadc81adb239c05c438e5f608177679eb20c`.
Recover is an adult anime woman with long golden-blonde hair in a high
ponytail with long loose strands, bright blue eyes, a gentle smile, fair
skin, and a large bust, shown full-body from the top of her hair to the hem
of a sheer white floor-length gown. She wears a white wimple and veil with
a gold cross on the forehead band and a green-lined hood, a high collar
with a green gem and a gold cross pendant, and gold trim on the gown. A
sheer white cape has gold embroidery and a small gold cross. Her right hand
holds an ornate gold-and-emerald staff topped with a glowing cross. Emerald
crystals float around her. A glowing green cross of light sits behind her
on a dark starry field, and there is no gold picture frame around the
image. Its sha256 is
`43bdc27dcd9a94815a9221a03cac4f92e6edc67020de97bb88ee7925f45121c9`.
Withdraw is an adult anime woman with long flowing crimson-red hair,
matching cat ears, magenta eyes, fair skin, and a large bust, shown
full-body from the top of her hair to both heeled boots. A solid figure
stands in front and a faded afterimage stands behind her to the viewer's
left. She wears a black lattice high collar, a black lattice bandeau,
high-cut black bottoms with a lattice front, garter straps with buckles,
long black opera gloves, and glossy black thigh-high heeled boots. A purple
curved retreat arrow sweeps upward to the right across a black starry field,
and there is no gold picture frame around the image. Its sha256 is
`68d254440dd52e490eb1407dc24883a061b8d0804f5eba07c7b535f8874aa562`.
Withdraw stays cost 1: Gain 6 block. Discard 1 card.
Anchor is an adult anime woman with long dark hair in two thick braids, a
pale lavender headband, purple eyes, a playful tongue-out expression, warm
skin, and a large bust, shown full-body from the top of her hair to both
heeled boots. A long thick purple tongue curls from her mouth down her
chest and around her waist. A small black anchor mark sits on her lower
abdomen. She wears a gold segmented pauldron on one shoulder and gold
vambraces over black fishnet sleeves, a long deep-purple cape with gold
trim, black fishnet thigh-high stockings, and gold thigh-high heeled
boots. Her torso and hips are otherwise bare. She stands on a wooden ship
deck at sunset, a sailing ship on the water to one side and a purple
banner with a gold anchor on the other, and there is no gold picture frame
around the image. Its sha256 is
`13186e758865344f4266a3d3b5cd9c972dca8a9a670d2940ce279abac9093e38`.
Lunge is an adult anime woman with long brown hair in a high ponytail
tied with a red ribbon, red eyes, flushed cheeks, a tongue-out expression,
warm tan skin, and a large bust, shown kneeling on one knee with the other
foot planted, from the top of her hair to both heeled shoes. She wears a
black choker, a brown string brassiere and matching bottoms with thin
straps and small gold rings, garter straps, long brown opera gloves, brown
thigh-high stockings, and dark heeled shoes. She holds a fencing foil with
a round bell guard and licks the blade, with a strand of saliva from her
tongue to the blade. The setting is an indoor gymnasium with a polished
wooden floor, white court lines, and dark paneled walls, and there is no
gold picture frame around the image. Its sha256 is
`71f68f963072ab615caa659b67bbbece9af2e99c5823fc0f5f9f1e2e4e1bf2a5`.
Pivot is an adult anime woman with short dark brown hair and bangs, amber
eyes, a slight smile, fair skin, and a large bust, shown standing with her
back mostly turned and looking back over her shoulder, from the top of her
hair to both heeled shoes. A small red heart mark sits on her upper chest.
She wears a white bandeau with a small gold clasp, a black strappy harness
with heart-shaped garter rings, black thigh-high stockings, and white
lace-up high-heeled ankle boots. She holds a long white ribbon patterned
with pale purple diamonds, the ribbon streaming out to either side. The
background is a plain light grey field with small black corner crop marks,
and there is no gold picture frame around the image. Its sha256 is
`0874acc58cda31be531936c6ed84859881fd45d80fbbc019f65ef2683d0da45e`.
Tempo is an adult anime woman with long straight dark purple-black hair
and blunt bangs, bright blue eyes, a slight smile, flushed cheeks, fair
skin, and a large bust, shown kneeling on a wooden floor with one knee
down and the other leg bent, from the top of her hair to both feet. She
wears a black mesh choker with a teal gem and layered gold necklaces with
teal gems. A grey open robe slips off her shoulders and is held by one
hand. A gold body chain with teal gems and rings runs down her torso. One
thigh wears a lace garter with a teal gem and a fishnet stocking; the
other leg is bare. The setting is a Victorian interior with a teal
patterned sofa, a wooden hourglass, and a grandfather clock, and there is
no gold picture frame around the image. Its sha256 is
`5f683743f0b7b617b7fc368dba0d5fd597857fc4ff2c4d477036d0d3a94d94c4`.
Cross is an adult anime woman with reddish-pink twin tails, red bows, and
a white frilly maid headdress, blue eyes, a slight smile, fair skin, and a
large bust, shown full-body from the top of the headdress to both heels.
She wears a red-and-gold idol jacket with gold epaulettes, a silver chain
bra with two gold star covers, a red plaid miniskirt with a gold buckle
belt and garter straps, glossy purple thigh-high stockings with dark
vertical stripes, white gloves, black heeled shoes, and black wrist and
ankle cuffs with chains connecting the handcuffs to both sword hilts, plus
a hip chain with a heart. She dual-wields a sapphire-blue sword and a
crimson-red sword. A large round blue fleur-de-lis shield with a gold rim
is strapped to her left forearm. The setting is a dark stage with
spotlights, and there is no gold picture frame around the image. Its
sha256 is
`501c62ff93723c8f9607b5aa15ca69a815dee57e802d1ff9aa871a859221160d`.
Measured Cut is an adult anime woman with long dark purple hair in a high
ponytail and a large pink bow, purple eyes, a calm expression, fair skin,
and a large bust, shown standing in a wide stance from the top of her hair
to both heeled boots. She wears a mustard-yellow blazer open over a white
collared shirt tied under the bust, a magenta scalloped brassiere with
heart cutouts and small heart charms, a magenta heart choker, a long dark
navy pleated skirt open down the front with high slits, magenta
heart-cutout panties, black knee-high socks, and black heeled ankle boots
with pale toe caps. Her right hand holds a short blade forward; her left
hand rests at her side. The setting is a traditional Japanese room with
tatami and shoji screens in sunset light, and there is no gold picture
frame around the image. It is approved conversation sketch v18b. Its sha256
is
`4edc7273c2f033a76d8393b75cd39c1589f217f9ad3a95a3d534b62de091cf34`.
Feint is an original adult maid rogue with long wavy pink hair and a
white frilled headdress, shown full-body. She winks with a finger to her
lips and holds a dagger. She wears a red collar bow, white ruffled puffy
sleeves, a red ribbon string top with small bows, a short olive pleated
skirt with a white ruffle hem and red side bows, a red string bottom, and
sheer dark thigh-highs with white and red ruffled tops and black heels.
The setting is a candlelit chandelier ballroom with crimson drapes, a
checkered marble floor and dark red slashes. Full body, natural balanced
colors. It is approved conversation sketch v63b. Its sha256 is
`e1dd48d33dbcda9b31ee12af08b699710187f09a7abe423353da19d3715b9246`.
Parry is an original adult swordswoman with a long navy braid tied with a
blue ribbon and purple eyes, shown in a low-angle wide crouching stance,
flushed with an open-mouthed gasp. She wears a white lace bustier with
blue lacing, a white lace thong, white lace thigh-highs with blue bows and
tassels, an off-shoulder white robe with blue lining and silver
embroidery, and white platform block-heel ankle-strap shoes. Her raised
katana parries an opponent's katana coming in from the right; the blades
cross in an X far out toward her blade's tip with a white-blue spark, and
the opponent's blade stays clear of her body. The setting is a night room
with glowing cyan shoji panels. Full body, anime cel-shaded. It is
approved conversation sketch v23g. Its sha256 is
`83654046033803c59f4bd4d96b2a5ea5e708b6dc0ed4966fc739df7a542dae99`.

They are not rows in `game/tools/art/comfyui/provenance.jsonl`. That log is
only for ComfyUI runs. Do not add a row that pretends a workflow, model
hash, or seed produced these files.

`card.strike.art.json`, `card.tempt.art.json`, `card.block.art.json`,
`card.tease.art.json`, `card.energy.art.json`, `card.draw.art.json`,
`card.advance.art.json`, `card.weave_guard.art.json`,
`card.weave_strike.art.json`, `card.afterglow.art.json`,
`card.escalate.art.json`, `card.break_point.art.json`,
`card.focus.art.json`, `card.hold_back.art.json`,
`card.soften.art.json`, `card.mutual_gaze.art.json`,
`card.pressure.art.json`, and `card.weak.art.json`, and `card.recover.art.json`, and `card.withdraw.art.json`, and `card.anchor.art.json`, and `card.lunge.art.json`, and `card.pivot.art.json`, and `card.tempo.art.json`, and `card.cross.art.json`, and `card.measured_cut.art.json`, and `card.feint.art.json`, and `card.parry.art.json` stay the T0
Illustrious recipes (slash emblem,
thorned rose, layered hex shield, folding fan, faceted amber crystal orb,
fanned cards with motion streaks, layered sapphire-and-crimson lattice
shield, crossing sapphire and crimson slash arcs with a flip chevron, sun
rays breaking through a parting storm cloud onto a small green horizon
disc, rising tiers of flame growing upward like steps, crimson and amber,
small gauge marks at the side, a faceted gem cracked in two, one gold half
below and one crimson half above the fracture line, concentric crosshair
rings with a glowing center dot, muted gold, a coiled rope under tension
beneath a heavy locking bar, sapphire accents, a drooping petal melting
over a dissolving shield outline, muted rose, two adult duelist profile
silhouettes facing each other with glowing rose eyes connected by a thin
gaze line, radiating impact rings from a central point reaching to all
four corners, corner spark bursts, crimson, a sagging cracked sword with a drooping tip,
desaturated grey steel, a small crimson down-chevron, melancholy
composition, an emerald mending cross with soft healing rays, gentle green
glow, three receding afterimage silhouettes of a duelist stepping back
with a curved retreat arrow, sapphire rim light, a heavy anchor set over
a sapphire shield, steady defensive emblem, a long forward blade with
three crimson impact sparks trailing the lunge, dynamic card illustration, a circular turning arrow between a folded card and an amber crystal, motion emblem, card illustration, a pendulum beside two fanned cards and one amber energy spark, rhythm emblem, card illustration, two blades crossed in an X, one sapphire and one crimson, over a small blue shield, card illustration, a short precise blade beside measure ticks and a small blue block bar, controlled strike, card illustration, a dashed zigzag lunge trail with an afterimage blade, deceptive motion lines, crimson accents, card illustration, two crossed blades meeting at a bright spark star, steel blue and white, card illustration). Each has a
`locked_reference` object pointing at the JPEG.
`run_batch.py` does not read that field, and the `positive` text is
unchanged. The placeholder PNGs under `game/assets/cards/` stay in place.
Their manifest entries stay `status: placeholder`, `origin: human`, and
the notes only point at the locked files. Do not copy these JPEGs onto
the placeholder paths, and do not register them as `ai_generated` shipping
assets.

The figures are adults. The art bible's ban on school-uniform and juvenile
tropes applies. These references are T1, not T0-tagged neutral assets.
