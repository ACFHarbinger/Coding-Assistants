#!/usr/bin/env bash
# Smoke test for control/: start the loopback API on a free port against a
# throwaway data root, drive the main routes with curl, run the task CLI against
# the same store, then stop the server by its own PID.
#
# Never touches ~/RoguePlay-Data: every ROGUE_PLAY_* data/media path is pointed
# at a temp dir. The overseer's own server on 127.0.0.1:8877 is left alone.
#
# Usage: bash control/.claude/skills/run-control/smoke.sh   (from any directory)
#   SMOKE_DIR=/some/dir   keep the sandbox there instead of a mktemp dir
#   KEEP=1                don't delete the sandbox on exit (always kept on failure)
#   PYTHON=python3        interpreter (stdlib only; any Python >= 3.11)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONTROL="$(cd "$HERE/../../.." && pwd)"          # .../control
PYTHON="${PYTHON:-python3}"
SB="${SMOKE_DIR:-$(mktemp -d -t rp-control-smoke.XXXXXX)}"
mkdir -p "$SB"
REAL_TASKS="$HOME/RoguePlay-Data/dashboard/tasks.json"
real_sum() { [ -f "$REAL_TASKS" ] && sha256sum "$REAL_TASKS" | cut -d' ' -f1 || echo absent; }
BEFORE="$(real_sum)"

# --- sandbox env: every store and media root under $SB ---------------------
export ROGUE_PLAY_DATA="$SB/data"
export ROGUE_PLAY_HOT="$SB/data/hot"
export ROGUE_PLAY_PACKS="$SB/packs"
for r in CONCEPTS CLIPS UI MODELS ART_MODELS OUTFITS; do
  mkdir -p "$SB/media/${r,,}"
  export "ROGUE_PLAY_MEDIA_$r=$SB/media/${r,,}"
done
export PYTHONPATH="$CONTROL"
cd "$CONTROL"

# Fixtures: one concept still (1x1 PNG) and a 4-pair blind pack.
mkdir -p "$SB/media/concepts/smoke"
"$PYTHON" - "$SB" <<'PY'
import sys, zlib, struct
from pathlib import Path
sb = Path(sys.argv[1])
def chunk(t, d): return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) \
    + chunk(b"IDAT", zlib.compress(b"\x00\x80\x80\x80")) + chunk(b"IEND", b"")
(sb / "media/concepts/smoke/a.png").write_bytes(png)
from src.dashboard.sandbox import seed_blind_pack
seed_blind_pack(sb / "packs", "smoke-pack")
PY

PORT="${PORT:-$("$PYTHON" -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')}"
BASE="http://127.0.0.1:$PORT"
export ROGUE_PLAY_CONTROL_URL="$BASE"
LOG="$SB/server.log"

"$PYTHON" -m src.main serve --host 127.0.0.1 --port "$PORT" >"$LOG" 2>&1 &
SERVER_PID=$!
ok=0
cleanup() {
  kill "$SERVER_PID" 2>/dev/null || true
  wait "$SERVER_PID" 2>/dev/null || true
  if [ "$ok" = 1 ] && [ -z "${KEEP:-}" ] && [ -z "${SMOKE_DIR:-}" ]; then rm -rf "$SB"; else echo "sandbox kept: $SB (server log: $LOG)"; fi
}
trap cleanup EXIT

for _ in $(seq 1 50); do
  curl -sf "$BASE/health" >/dev/null 2>&1 && break
  kill -0 "$SERVER_PID" 2>/dev/null || { echo "server died:"; cat "$LOG"; exit 1; }
  sleep 0.2
done

step() { printf '\n== %s\n' "$*"; }
J='Content-Type: application/json'
# curl -f fails the script on any 4xx/5xx.
get()  { curl -sSf "$BASE$1"; }
send() { curl -sSf -X "$1" -H "$J" -d "$3" "$BASE$2"; }

step "GET /health";        get /health | jq -c '{ok, session}'
step "GET /worktrees";     get /worktrees | jq -c '{read, write, n_worktrees: (.worktrees|length)}'
step "GET /media";         get /media | jq -c '.'
step "GET /media/list concepts/smoke"
get "/media/list?root=concepts&dir=smoke" | jq -c '[.files[] | {name, reviewed, seen}]'
step "GET /media/unreviewed"; get /media/unreviewed | jq -c '.'
step "POST /media/verdict";   send POST /media/verdict '{"root":"concepts","path":"smoke/a.png","verdict":"keep","note":"smoke"}' | jq -c '.'
step "GET /media/verdicts";   get "/media/verdicts?root=concepts&dir=smoke" | jq -c '.'
step "GET /blind";            get /blind | jq -c '.'

step "POST /tasks"
# Don't `tee /dev/stderr` here: with `> log 2>&1` it reopens the log with O_TRUNC
# and wipes everything printed so far.
CREATED=$(send POST /tasks '{"title":"smoke task","description":"created by smoke.sh","by":"smoke","items":["art-lab:concepts:smoke/a.png"]}')
echo "$CREATED" | jq -c '{id, status, link, items}'
ID=$(echo "$CREATED" | jq -r .id)
step "GET /tasks?open=1"; get "/tasks?open=1" | jq -c '{open_count: (.tasks|length), titles: [.tasks[].title]}'
step "PATCH /tasks/$ID -> in_progress"; send PATCH "/tasks/$ID" '{"status":"in_progress","note":"started"}' | jq -c '{id, status}'
step "POST /tasks/read"; send POST /tasks/read '{}' | jq -c 'del(.tasks)'

step "403 gate: foreign Host header"
code=$(curl -s -o /dev/null -w '%{http_code}' -H 'Host: evil.example' "$BASE/health"); echo "$code"; [ "$code" = 403 ]
step "403 gate: cross-site write"
code=$(curl -s -o /dev/null -w '%{http_code}' -X POST -H "$J" -H 'Origin: http://evil.example' -d '{}' "$BASE/tasks/read"); echo "$code"; [ "$code" = 403 ]

step "CLI: task add / list / update (same sandbox store, no server needed)"
CLI_ID=$("$PYTHON" -m src.main task add --title "cli smoke" --description "from the CLI" --by smoke \
  --item art-lab:game/art/concepts/smoke/a.png | jq -r .id)
"$PYTHON" -m src.main task update "$CLI_ID" --status done --note ok | jq -c '{id, status}'
"$PYTHON" -m src.main task list --status in_progress,done | jq -c '[.tasks[] | {title, status}]'
step "API sees the CLI task"; get "/tasks/$CLI_ID" | jq -c '{title, status, link}'

step "real store untouched"
AFTER="$(real_sum)"; echo "before=$BEFORE after=$AFTER"
[ -f "$ROGUE_PLAY_DATA/dashboard/tasks.json" ] && echo "sandbox store: $ROGUE_PLAY_DATA/dashboard/tasks.json"
if [ "$BEFORE" != "$AFTER" ]; then
  echo "WARN: real tasks.json changed during the run (the overseer's own server or another agent may have written it)"
fi

ok=1
echo; echo "SMOKE OK (port $PORT, server pid $SERVER_PID)"
