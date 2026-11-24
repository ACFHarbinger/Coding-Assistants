#!/usr/bin/env bash
# 9B caption assistant on GPU 1, the card ComfyUI should not be using.
# Does not download weights.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
if ! command -v llama >/dev/null 2>&1; then
  echo "serve-caption: llama is not on PATH" >&2
  exit 2
fi
exec env CUDA_VISIBLE_DEVICES=1 llama serve \
  --port 9933 \
  --models-preset "$root/pipeline/data/generation/llm/presets.ini" \
  --models-max 1
