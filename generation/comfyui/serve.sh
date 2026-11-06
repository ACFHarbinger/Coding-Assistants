#!/usr/bin/env bash
# Start the pinned ComfyUI on loopback. Does not install or download anything.
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
venv="$root/vendor/ComfyUI/.venv/bin/python"
main="$root/vendor/ComfyUI/main.py"
if [[ ! -x "$venv" || ! -f "$main" ]]; then
  echo "serve: ComfyUI venv or main.py is missing under vendor/ComfyUI" >&2
  echo "serve: install steps are in docs/design/art_pipeline_v0.md" >&2
  exit 2
fi
cd "$root/vendor/ComfyUI"
exec "$venv" main.py --listen 127.0.0.1 --port 8188
