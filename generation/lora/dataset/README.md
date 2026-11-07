# Style LoRA dataset: locked card concepts (RP-32, kimi B5)

Prepared 2026-11-08 by kimi. **Not yet used for any training** — the real run
starts only on claude's go (RP-32 task table).

## Provenance

- 20 images copied unmodified from `game/art/concepts/cards/*-locked.jpg`
  (720×1280 for `strike`/`tempt`, 864×1152 for the other 18).
- Owner decision (RP-32): the Grok Imagine outputs are owned by the owner and
  cleared for commercial use and LoRA training (xAI ToS per owner); all 20
  locked cards incl. T1 are usable for training.
- Captions are factual per-card descriptions from the RP-30G style study
  (`docs/design/card_art_style_study.md` §1.1) plus a shared style tail
  ("crisp anime ink linework, two-tone cel shadows, airbrushed skin gradients,
  linear specular highlights, …") so coverage per card stays labelled by its
  own garment tokens instead of becoming "the look".
- Every caption carries "mature adult woman"; all tags were screened against
  `lora_policy.deny_tags` (same check `check_dataset.py` runs).

## Rows flagged by RP-30G §4 (resolved: owner says both are adults inspired by characters aged 27-31, 2026-11-07; both train)

| file | flag | recommendation |
| --- | --- | --- |
| `weak-locked.jpg` | soft/round face reads late-teens | `train_include: hold for owner review` |
| `withdraw-locked.jpg` | rounder face + kemonomimi reads ~20-22 | `train_include: hold for owner review` |

The gate (`check_dataset.py`) does not read `train_include`; it is a
recommendation for whoever launches the run. Dropping the two rows = delete
their jpg/txt and their manifest rows, then re-run the gate. The 18 clear rows
stand alone as a valid 18-image dataset.

## 12 GB recipe status (kimi-6 from Phase A)

`game/tools/art/lora_training/train_lora.sh` **is already the 12 GB recipe**:
batch 1, gradient checkpointing, latents + text-encoder outputs cached to disk,
U-Net only, AdamW8bit, bf16, network dim 32 / alpha 16. Verified on this
machine (2026-11-08, dry-run only):

- `vendor/sd-scripts` at `690ea7f`, matches `sd_scripts.lock.json`.
- `vendor/sd-scripts/.venv` present; `bitsandbytes 0.50.2` installed
  (AdamW8bit available). Nothing was installed or upgraded.
- Checkpoint `checkpoints/Illustrious-XL-v2.0.safetensors` present in the
  shared store.
- Expected peak VRAM on a 12 GB card: ~10–11 GB (estimate from the flag set;
  not measured — no training was started).

### Delta to apply at train time (kimi-4 recipe)

The stock script does not pass `--noise_offset`; add `--noise_offset=0.03` to
the trainer invocation for the real run (deepens the void blacks without
crushing skin mid-tones; >0.05 grey-washes the cel). Step math as configured:
20 images × `NUM_REPEATS=10` × `MAX_TRAIN_EPOCHS=10` = 2000 optimizer steps at
batch 1 (~1800-step recipe from Phase A; close enough to keep stock values).

## Dry-run results (2026-11-08)

`train_lora.sh` has no `--dry-run` flag, so its preflight was executed step by
step without launching the trainer:

1. trainer venv exists — PASS
2. `sdxl_train_network.py` present — PASS
3. sd-scripts commit == pin — PASS
4. checkpoint found (with `COMFYUI_MODELS=$HOME/ComfyUI-Installs/ComfyUI/ComfyUI/models`;
   the script's default Hyperion path does not exist on this machine — the
   override is required for any run here) — PASS
5. `check_dataset.py --dataset generation/lora/dataset` — PASS

## Real run (requires claude's go)

```bash
COMFYUI_MODELS=$HOME/ComfyUI-Installs/ComfyUI/ComfyUI/models \
  bash game/tools/art/lora_training/train_lora.sh \
  "$PWD/generation/lora/dataset" "$PWD/generation/lora/output"
```

(add `--noise_offset=0.03` to the trainer flags inside the script at go time)
Output: `rogue_play_style_v1.safetensors`. Train on GPU 0; keep 8188/8189
generation queues on their own cards.
