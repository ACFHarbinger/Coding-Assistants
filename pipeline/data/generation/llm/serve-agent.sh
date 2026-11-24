#!/usr/bin/env bash
# 27B gatekeeper on both GPUs. Stop ComfyUI before this. Does not download weights.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
if ! command -v llama >/dev/null 2>&1; then
  echo "serve-agent: llama is not on PATH" >&2
  exit 2
fi
exec env CUDA_VISIBLE_DEVICES=0,1 llama serve \
  --port 9932 \
  --models-preset "$root/pipeline/data/generation/llm/presets.ini" \
  --models-max 1
