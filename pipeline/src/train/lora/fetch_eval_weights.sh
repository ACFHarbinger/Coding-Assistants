#!/usr/bin/env bash
# Fetch the advisory eval weights listed in eval_weights_manifest.json (#165).
# DO NOT RUN without the owner's explicit go (AGENTS.md: no downloads without owner go).
# Usage: fetch_eval_weights.sh --i-have-owner-go [TARGET_DIR]
set -euo pipefail
if [[ "${1:-}" != "--i-have-owner-go" ]]; then
    echo "fetch_eval_weights: refusing to download. Pass --i-have-owner-go after the owner approves." >&2
    exit 2
fi
shift
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET="${1:-$HOME/RoguePlay-Data/models/eval}"
mkdir -p "$TARGET"
python3 - "$HERE/eval_weights_manifest.json" "$TARGET" <<'PY'
import json, subprocess, sys
manifest, target = sys.argv[1], sys.argv[2]
for w in json.load(open(manifest))["weights"]:
    if w["repo"].startswith("pip:"):
        print(f"skip {w['id']}: install {w['repo'][4:]} into the eval venv yourself")
        continue
    subprocess.run(["huggingface-cli", "download", w["repo"], "--local-dir", f"{target}/{w['target']}"], check=True)
PY
