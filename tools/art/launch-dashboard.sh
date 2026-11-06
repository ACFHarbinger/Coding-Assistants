#!/usr/bin/env bash
# Start the loopback desk API and the React dashboard.
# The API stays on 127.0.0.1:8877. Vite stays on 127.0.0.1:5177.
# Stopping this script stops both.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root"

if [[ ! -d dashboard/node_modules ]]; then
  npm ci --prefix dashboard
fi

PYTHONPATH=control python3 -m artlab --host 127.0.0.1 --port 8877 &
api_pid=$!
cleanup() {
  kill "$api_pid" 2>/dev/null || true
  wait "$api_pid" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

cd dashboard
npm run dev
