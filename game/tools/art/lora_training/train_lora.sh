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
# 1. Runs the dataset gate (check_dataset.py) first and refuses to start when
#    it fails: captions present, no lora_policy.deny_tags tag in any caption,
#    and a licence row per image.
# 2. Trains an SDXL LoRA on the primary checkpoint from pipeline/configs/models.yaml
#    with settings chosen for multi-GPU DDP: per-rank batch 1, gradient
#    checkpointing, latents and text-encoder outputs cached to disk (so U-Net
#    only, captions unshuffled), bf16, AdamW8bit, network dim 32 / alpha 16.
#    kohya's ss_* metadata stays on (the default), so the output .safetensors
#    embeds ss_tag_frequency and run_batch.py can screen it.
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
MODELS_LOCK="$REPO_ROOT/game/tools/art/comfyui/models.lock.json"
# Models live in the owner's Comfy Desktop install; vendor/ComfyUI reads them
# through its extra_model_paths.yaml. Override with COMFYUI_MODELS.
COMFYUI_MODELS="${COMFYUI_MODELS:-$HOME/ComfyUI-Installs/Hyperion/ComfyUI/models}"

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

# Build the accelerate launch command
# Note: accelerate launch --multi_gpu --num_processes N never falls back to 1
# Accelerate comes from the pinned venv; its first positional is the trainer
# script itself (passing the Python executable there breaks the launch).
ACCELERATE_CMD=("$ACCELERATE" "launch" "--multi_gpu" "--num_processes" "$GPUS")

# Build the full training command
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
    "--cache_text_encoder_outputs"
    "--cache_text_encoder_outputs_to_disk"
    "--network_train_unet_only"
    "--optimizer_type=AdamW8bit"
    "--network_module=networks.lora"
    "--network_dim=32"
    "--noise_offset=0.03"
    "--network_alpha=16"
    "--learning_rate=$LEARNING_RATE"
    "--lr_scheduler=cosine"
    "--max_train_epochs=$MAX_TRAIN_EPOCHS"
    "--seed=42"
)

# Create dataset config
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
batch_size = $PER_RANK_BATCH

[[datasets.subsets]]
image_dir = "$DATASET_DIR"
num_repeats = $NUM_REPEATS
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
    echo ""
    echo "train_lora: [DRY-RUN] 2-GPU launch will NOT fall back to 1 GPU."
    exit 0
fi

# Run the dataset gate before training
echo "train_lora: running the dataset gate."
python3 "$HERE/check_dataset.py" --dataset "$DATASET_DIR" --manifest "$MANIFEST" --lock "$MODELS_LOCK"

echo "train_lora: training on $CHECKPOINT_KEY from pipeline/configs/models.yaml primary; output $OUTPUT_DIR/$OUTPUT_NAME.safetensors"
echo "train_lora: starting with ${GPUS} GPUs, effective batch ${effective_batch}"

# Run the training command
nice -n 19 "${FULL_CMD[@]}"

echo "train_lora: done. Screen the output before use: game/tools/art/comfyui/run_batch.py --dry-run"
