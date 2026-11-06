#!/usr/bin/env bash
# Start the loopback control API and a dashboard shell.
# desktop (default): Tauri on the Vite dev server.
# browser: Vite only, at http://127.0.0.1:5177.
# The API stays on 127.0.0.1:8877. Stopping this script stops both.
set -euo pipefail

mode="${1:-desktop}"
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root"

if [[ ! -d dashboard/node_modules ]]; then
  npm ci --prefix dashboard
fi

PYTHONPATH=control python3 -m src.main serve --host 127.0.0.1 --port 8877 &
api_pid=$!
cleanup() {
  kill "$api_pid" 2>/dev/null || true
  wait "$api_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

cd dashboard
if [[ "$mode" == "browser" ]]; then
  npm run dev
else
  npm run tauri:dev
fi
