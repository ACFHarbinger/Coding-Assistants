#!/usr/bin/env bash
# LoRA training wrapper (RP-14E, issue #161).
#
# This is the evolved wrapper from RP-12E. Key differences:
# - Selects checkpoint from pipeline/configs/models.yaml primary instead of
#   asserting exactly one lock key
# - Supports --gpus N wrapping accelerate launch --multi_gpu --num_processes N
# - Supports --dry-run to print the full command and per-rank batch, gradient
#   accumulation, effective batch and learning rate without starting
# - A 2-GPU launch never falls back to 1
#
# Usage: bash game/tools/art/lora_training/train_lora.sh [OPTIONS] [DATASET_DIR] [OUTPUT_DIR]
#
# Options:
#   --gpus N           Number of GPUs for DDP (default: 2 for MVP)
#   --dry-run          Print the full command without starting
#
# Trains an SDXL LoRA on the primary checkpoint from pipeline/configs/models.yaml
#    with settings chosen for multi-GPU DDP: per-rank batch 1, gradient
#    checkpointing, latents and text-encoder outputs cached to disk (so U-Net
#    only, captions unshuffled), bf16, AdamW8bit, network dim 32 / alpha 16.
#    kohya's ss_* metadata stays on (the default).
#
# No dataset is collected and no training is run by this task; the owner
# sources the dataset (each image needs a .txt caption and a manifest row).
set -euo pipefail

# Get the script directory first
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$HERE/../../../.." && pwd)"

# Parse options
DRY_RUN=false
GPUS=2

while [[ $# -gt 0 ]]; do
    case "$1" in
        --gpus)
            GPUS="$2"
            shift 2
            ;;
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        *)
            break
            ;;
    esac
done

# Remaining positional args: DATASET_DIR and OUTPUT_DIR
DATASET_DIR="${1:-$HERE/dataset}"
OUTPUT_DIR="${2:-$HERE/output}"

# Re-define REPO_ROOT now that we know HERE
REPO_ROOT="$(cd "$HERE/../../../.." && pwd)"
SD_SCRIPTS="${SD_SCRIPTS:-$REPO_ROOT/vendor/sd-scripts}"
LOCK_PIN="$HERE/sd_scripts.lock.json"
# Models configuration: read from pipeline/configs/models.yaml
MODELS_YAML="$REPO_ROOT/pipeline/configs/models.yaml"
# Models live in the owner's Comfy Desktop install. Override with COMFYUI_MODELS.
# 2026-11-24 fix (#145): the Hyperion path never existed; the live store is the
# plain ComfyUI-Installs/ComfyUI tree. The script now validates the resolved
# directory and points at the override when it is wrong.
COMFYUI_MODELS="${COMFYUI_MODELS:-$HOME/ComfyUI-Installs/ComfyUI/ComfyUI/models}"
if [[ ! -d "$COMFYUI_MODELS" && -d "$HOME/ComfyUI-Installs/Hyperion/ComfyUI/models" ]]; then
    COMFYUI_MODELS="$HOME/ComfyUI-Installs/Hyperion/ComfyUI/models"
fi

MANIFEST="${MANIFEST:-$DATASET_DIR/dataset_manifest.json}"
RESOLUTION="${RESOLUTION:-1024}"
NUM_REPEATS="${NUM_REPEATS:-10}"
MAX_TRAIN_EPOCHS="${MAX_TRAIN_EPOCHS:-10}"
OUTPUT_NAME="${OUTPUT_NAME:-rogue_play_style_v1}"

# Default training hyperparameters for multi-GPU DDP
PER_RANK_BATCH=1
GRADIENT_ACCUMULATION=1
LEARNING_RATE=1e-4

PY="$SD_SCRIPTS/.venv/bin/python"
ACCELERATE="$SD_SCRIPTS/.venv/bin/accelerate"
TRAINER="$SD_SCRIPTS/sdxl_train_network.py"

# Validate sd-scripts environment
if [[ ! -x "$PY" ]]; then
    echo "train_lora: no venv at $PY; install first (see docs/design/art_pipeline_v0.md)." >&2
    exit 2
fi
if [[ ! -x "$ACCELERATE" ]]; then
    echo "train_lora: no accelerate at $ACCELERATE; install the pinned sd-scripts venv first." >&2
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

# Get the primary checkpoint key from pipeline/configs/models.yaml
CHECKPOINT_KEY="$(python3 -c '
import yaml
with open("'"$MODELS_YAML"'", "r") as f:
    models = yaml.safe_load(f)
primary = models["primary"]
families = models["families"]
if primary not in families:
    raise RuntimeError(f"Primary {primary!r} not found in families")
family = families[primary]
checkpoint_key = family["checkpoint_key"]
print(checkpoint_key)
')"

CHECKPOINT="$COMFYUI_MODELS/$CHECKPOINT_KEY"
if [[ ! -f "$CHECKPOINT" ]]; then
    echo "train_lora: checkpoint not found: $CHECKPOINT" >&2
    echo "train_lora: COMFYUI_MODELS=$COMFYUI_MODELS; set COMFYUI_MODELS to your ComfyUI models dir." >&2
    exit 2
fi

# Compute effective batch size
effective_batch=$(( PER_RANK_BATCH * GRADIENT_ACCUMULATION * GPUS ))

# Print DDP configuration info
echo "train_lora: DDP configuration:"
echo "  GPUs: $GPUS"
echo "  Per-rank batch: $PER_RANK_BATCH"
echo "  Gradient accumulation: $GRADIENT_ACCUMULATION"
echo "  Effective batch: $effective_batch"
echo "  Learning rate: $LEARNING_RATE"
echo "  Checkpoint: $CHECKPOINT_KEY (from pipeline/configs/models.yaml primary)"

# Build the accelerate launch command.
# 2026-11-24 fix (#145): --multi_gpu only makes sense with >= 2 processes; a
# --gpus 1 run now launches single-process (multi_gpu + num_processes 1 would
# still spawn the distributed path and pay the NCCL tax for nothing).
ACCELERATE_CMD=("$ACCELERATE" "launch")
if [[ "$GPUS" -ge 2 ]]; then
    ACCELERATE_CMD+=("--multi_gpu" "--num_processes" "$GPUS")
fi

# Build the full training command
# 2026-11-24 fix (#145): the text-encoder output cache trades caption
# shuffling/dropout for speed. CACHE_TE=0 opts out (kept for small datasets
# where caption augmentation matters more than cache time); the TOML below
# enables shuffle_caption + caption_dropout only in that mode.
CACHE_TE="${CACHE_TE:-1}"

TRAIN_CMD=(
    "$TRAINER"
    "--pretrained_model_name_or_path=$CHECKPOINT"
    "--output_dir=$OUTPUT_DIR"
    "--output_name=$OUTPUT_NAME"
    "--save_model_as=safetensors"
    "--mixed_precision=bf16"
    "--gradient_checkpointing"
    "--cache_latents"
    "--cache_latents_to_disk"
    "--network_train_unet_only"
    "--optimizer_type=AdamW8bit"
    "--network_module=networks.lora"
    "--network_dim=32"
    "--noise_offset=0.03"
    "--network_alpha=16"
    "--learning_rate=$LEARNING_RATE"
    "--lr_scheduler=cosine"
    "--lr_warmup_steps=${LR_WARMUP_STEPS:-100}"
    "--min_snr_gamma=${MIN_SNR_GAMMA:-5}"
    "--save_every_n_epochs=${SAVE_EVERY_N_EPOCHS:-2}"
    "--max_train_epochs=$MAX_TRAIN_EPOCHS"
    "--seed=42"
)
if [[ "$CACHE_TE" == "1" ]]; then
    TRAIN_CMD+=("--cache_text_encoder_outputs" "--cache_text_encoder_outputs_to_disk")
else
    echo "train_lora: CACHE_TE=0 — text-encoder outputs NOT cached; captions will be shuffled/dropped."
fi

# Create dataset config
mkdir -p "$OUTPUT_DIR"
DATASET_CONFIG="$OUTPUT_DIR/dataset_config.toml"
# 2026-11-24 fixes (#145): enable_bucket + bucket_no_upscale stop kohya from
# centre-cropping 3:4 portrait stills (864x1152) to square — they bucket down
# instead. flip_aug stays off: the characters carry strict left/right
# asymmetry (Charlotte's gloves/skirt/thigh-high per character_1_brief).
CAPTION_AUG=$([[ "$CACHE_TE" == "1" ]] && echo "false" || echo "true")
cat > "$DATASET_CONFIG" <<EOF
[general]
caption_extension = ".txt"
enable_bucket = true
bucket_no_upscale = true
# Text-encoder outputs are cached by default, so captions cannot be shuffled
# or dropped (sdxl_train_network.py asserts this at startup). CACHE_TE=0 opts
# out of the cache and turns caption augmentation on.
shuffle_caption = $CAPTION_AUG
caption_dropout_rate = $( [[ "$CACHE_TE" == "1" ]] && echo "0.0" || echo "${CAPTION_DROPOUT_RATE:-0.05}" )

[[datasets]]
resolution = [$RESOLUTION, $RESOLUTION]
batch_size = $PER_RANK_BATCH

[[datasets.subsets]]
image_dir = "$DATASET_DIR"
num_repeats = $NUM_REPEATS
flip_aug = false
EOF

# Add dataset_config to the command
TRAIN_CMD+=("--dataset_config=$DATASET_CONFIG")

# Full command: accelerate launch ... trainer ... (per-rank batch comes from
# the [[datasets]] batch_size in dataset_config.toml, not a trainer flag)
FULL_CMD=("${ACCELERATE_CMD[@]}" "${TRAIN_CMD[@]}")

if $DRY_RUN; then
    echo "train_lora: [DRY-RUN] Full command:"
    echo "  ${FULL_CMD[*]}"
    echo ""
    echo "train_lora: [DRY-RUN] DDP details:"
    echo "  Per-rank batch: $PER_RANK_BATCH"
    echo "  Gradient accumulation: $GRADIENT_ACCUMULATION"
    echo "  Process count: $GPUS"
    echo "  Effective batch: $effective_batch"
    echo "  Learning rate: $LEARNING_RATE"
    echo "  Text-encoder cache: $CACHE_TE"
    echo ""
    if [[ "$GPUS" -ge 2 ]]; then
        echo "train_lora: [DRY-RUN] multi-GPU launch will NOT fall back to 1 GPU."
    fi
    exit 0
fi

echo "train_lora: training on $CHECKPOINT_KEY from pipeline/configs/models.yaml primary; output $OUTPUT_DIR/$OUTPUT_NAME.safetensors"
echo "train_lora: starting with ${GPUS} GPUs, effective batch ${effective_batch}"

# Run the training command
nice -n 19 "${FULL_CMD[@]}"

echo "train_lora: done."
