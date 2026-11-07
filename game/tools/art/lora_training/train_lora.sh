#!/usr/bin/env bash
# LoRA training wrapper (RP-12E, issue #65).
#
# Usage: bash game/tools/art/lora_training/train_lora.sh [DATASET_DIR] [OUTPUT_DIR]
#
# 1. Runs the dataset gate (check_dataset.py) first and refuses to start when
#    it fails: captions present, no lora_policy.deny_tags tag in any caption,
#    and a licence row per image.
# 2. Trains an SDXL LoRA on Illustrious XL v2.0 with settings chosen for one
#    12 GB RTX 4080 Laptop GPU: batch 1, gradient checkpointing, latents and
#    text-encoder outputs cached to disk (so U-Net only, captions unshuffled),
#    bf16, AdamW8bit, network dim 32 / alpha 16. kohya's ss_* metadata stays on (the default), so the output
#    .safetensors embeds ss_tag_frequency and run_batch.py can screen it.
#
# No dataset is collected and no training is run by this task; the owner
# sources the dataset (each image needs a .txt caption and a manifest row).
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/../../../.." && pwd)"
SD_SCRIPTS="${SD_SCRIPTS:-$REPO_ROOT/vendor/sd-scripts}"
LOCK_PIN="$HERE/sd_scripts.lock.json"
MODELS_LOCK="$REPO_ROOT/game/tools/art/comfyui/models.lock.json"
# Models live in the owner's Comfy Desktop install; vendor/ComfyUI reads them
# through its extra_model_paths.yaml. Override with COMFYUI_MODELS.
COMFYUI_MODELS="${COMFYUI_MODELS:-$HOME/ComfyUI-Installs/Hyperion/ComfyUI/models}"

DATASET_DIR="${1:-$HERE/dataset}"
OUTPUT_DIR="${2:-$HERE/output}"
MANIFEST="${MANIFEST:-$DATASET_DIR/dataset_manifest.json}"
RESOLUTION="${RESOLUTION:-1024}"
NUM_REPEATS="${NUM_REPEATS:-10}"
MAX_TRAIN_EPOCHS="${MAX_TRAIN_EPOCHS:-10}"
OUTPUT_NAME="${OUTPUT_NAME:-rogue_play_style_v1}"

PY="$SD_SCRIPTS/.venv/bin/python"
TRAINER="$SD_SCRIPTS/sdxl_train_network.py"

if [[ ! -x "$PY" ]]; then
    echo "train_lora: no venv at $PY; install first (see docs/design/art_pipeline_v0.md)." >&2
    exit 2
fi
if [[ ! -f "$TRAINER" ]]; then
    echo "train_lora: $TRAINER not found; clone sd-scripts per $LOCK_PIN." >&2
    exit 2
fi
actual_commit="$(git -C "$SD_SCRIPTS" rev-parse HEAD)"
pinned_commit="$(python3 -c 'import json; print(json.load(open("'"$LOCK_PIN"'"))["commit"])')"
if [[ "$actual_commit" != "$pinned_commit" ]]; then
    echo "train_lora: vendor/sd-scripts is at $actual_commit but $LOCK_PIN pins $pinned_commit." >&2
    echo "train_lora: re-read the pin from the repository before training; not starting." >&2
    exit 2
fi

CHECKPOINT_KEY="$(python3 -c '
import json
models = json.load(open("'"$MODELS_LOCK"'"))["models"]
keys = [k for k in models if k.startswith("checkpoints/")]
assert len(keys) == 1, f"expected exactly one checkpoint in the lock, got {keys}"
print(keys[0])')"
CHECKPOINT="$COMFYUI_MODELS/$CHECKPOINT_KEY"
if [[ ! -f "$CHECKPOINT" ]]; then
    echo "train_lora: checkpoint not found: $CHECKPOINT" >&2
    exit 2
fi

echo "train_lora: running the dataset gate."
python3 "$HERE/check_dataset.py" --dataset "$DATASET_DIR" --manifest "$MANIFEST" --lock "$MODELS_LOCK"

mkdir -p "$OUTPUT_DIR"
DATASET_CONFIG="$OUTPUT_DIR/dataset_config.toml"
cat > "$DATASET_CONFIG" <<EOF
[general]
caption_extension = ".txt"
# Text-encoder outputs are cached, so captions cannot be shuffled or dropped
# (sdxl_train_network.py asserts this at startup).
shuffle_caption = false

[[datasets]]
resolution = [$RESOLUTION, $RESOLUTION]
batch_size = 1

[[datasets.subsets]]
image_dir = "$DATASET_DIR"
num_repeats = $NUM_REPEATS
EOF

echo "train_lora: training on $CHECKPOINT_KEY from the lock; output $OUTPUT_DIR/$OUTPUT_NAME.safetensors"
nice -n 19 "$PY" "$TRAINER" \
    --pretrained_model_name_or_path="$CHECKPOINT" \
    --dataset_config="$DATASET_CONFIG" \
    --output_dir="$OUTPUT_DIR" \
    --output_name="$OUTPUT_NAME" \
    --save_model_as=safetensors \
    --mixed_precision=bf16 \
    --gradient_checkpointing \
    --cache_latents \
    --cache_latents_to_disk \
    --cache_text_encoder_outputs \
    --cache_text_encoder_outputs_to_disk \
    --network_train_unet_only \
    --optimizer_type=AdamW8bit \
    --network_module=networks.lora \
    --network_dim=32 \
    --noise_offset=0.03 \
    --network_alpha=16 \
    --learning_rate=1e-4 \
    --lr_scheduler=cosine \
    --max_train_epochs="$MAX_TRAIN_EPOCHS" \
    --seed=42
echo "train_lora: done. Screen the output before use: game/tools/art/comfyui/run_batch.py --dry-run"
