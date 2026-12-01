#!/usr/bin/env bash
# Agent driver for the native dashboard (dashboard/, Qt 6 + libmpv).
#
# Runs everything off the overseer's real desktop and data:
#   - a private Xvfb display (default :92), never the real Wayland session
#   - a throwaway sandbox data root seeded with T1 gradient placeholders by
#     control/src/dashboard/sandbox.py (never $ROGUE_PLAY_DATA / ~/RoguePlay-Data)
#   - a control server on a spare loopback port (never 8877)
#   - XDG_CONFIG_HOME/XDG_CACHE_HOME inside the state dir, so QSettings never
#     touches ~/.config/RoguePlay
# Every PID this script starts goes in $RD_STATE/*.pid; `down` kills only those.
#
# Usage: driver.sh <command> [args]   (run `driver.sh help`)
set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$SKILL_DIR/../../../.." && pwd)"          # repo (or worktree) root
BIN="${RD_BIN:-$REPO/dashboard/build/debug/rogue_play_dashboard}"

RD_DISPLAY="${RD_DISPLAY:-:92}"
RD_GEOM="${RD_GEOM:-1680x1050x24}"   # Blind needs >=1609 px wide
RD_STATE="${RD_STATE:-/tmp/rp-run-dashboard-$USER}"
RD_SANDBOX="${RD_SANDBOX:-$RD_STATE/sandbox}"            # must be named sandbox*
RD_PORT="${RD_PORT:-18931}"                              # spare; 8877 is refused
SHOTS="${SCREENSHOT_DIR:-$HOME/RoguePlay-Data/screenshots/claude/dashboard}"

XVFB="${RD_XVFB:-$(command -v Xvfb || echo "$HOME/.local/opt/xvfb/root/usr/bin/Xvfb")}"
XDO_ROOT="${RD_XDO_ROOT:-$HOME/.local/opt/xdotool/root}"
if command -v xdotool >/dev/null; then XDO=(xdotool)
else XDO=(env "LD_LIBRARY_PATH=$XDO_ROOT/usr/lib/x86_64-linux-gnu" "$XDO_ROOT/usr/bin/xdotool"); fi

mkdir -p "$RD_STATE"
export DISPLAY="$RD_DISPLAY"
BASE_URL="http://127.0.0.1:$RD_PORT"

app_env() {
  export PYTHONPATH="$REPO/control${PYTHONPATH:+:$PYTHONPATH}"
  export ROGUE_PLAY_DATA="$RD_SANDBOX"
  export ROGUE_PLAY_PACKS="$RD_SANDBOX/packs"
  export ROGUE_PLAY_CONTROL_URL="$BASE_URL"
  export COMFYUI_URL="http://127.0.0.1:1"   # never probe the overseer's live ComfyUI
  export XDG_CONFIG_HOME="$RD_STATE/xdg-config" XDG_CACHE_HOME="$RD_STATE/xdg-cache"
  export QT_QPA_PLATFORM=xcb
  unset WAYLAND_DISPLAY   # stay off the real desktop session (portal, notifications):
  export DBUS_SESSION_BUS_ADDRESS="unix:path=$RD_STATE/no-dbus"
  mkdir -p "$XDG_CONFIG_HOME" "$XDG_CACHE_HOME"
}

alive() { [ -f "$RD_STATE/$1.pid" ] && kill -0 "$(cat "$RD_STATE/$1.pid")" 2>/dev/null; }
wait_until() { # wait_until <secs> <cmd...>
  local t=$(( $1 * 5 )); shift
  for _ in $(seq "$t"); do "$@" >/dev/null 2>&1 && return 0; sleep 0.2; done; return 1
}
win_id() { "${XDO[@]}" search --onlyvisible --name 'Rogue Play' 2>/dev/null | head -1; }

cmd_xvfb() {
  if alive xvfb; then echo "xvfb already up on $RD_DISPLAY"; return; fi
  [ -e "/tmp/.X11-unix/X${RD_DISPLAY#:}" ] && { echo "ERROR: display $RD_DISPLAY is taken by someone else; set RD_DISPLAY" >&2; exit 1; }
  "$XVFB" "$RD_DISPLAY" -screen 0 "$RD_GEOM" -nolisten tcp >"$RD_STATE/xvfb.log" 2>&1 &
  echo $! >"$RD_STATE/xvfb.pid"
  wait_until 10 test -e "/tmp/.X11-unix/X${RD_DISPLAY#:}" || { echo "ERROR: Xvfb did not start" >&2; cat "$RD_STATE/xvfb.log"; exit 1; }
  echo "xvfb up on $RD_DISPLAY (pid $(cat "$RD_STATE/xvfb.pid"))"
}

cmd_seed() {   # seed the throwaway sandbox (starts+stops its own server on RD_PORT)
  if [ -f "$RD_SANDBOX/.sandbox_seeded.json" ]; then echo "sandbox already seeded: $RD_SANDBOX (driver.sh clean to start over)"; return; fi
  ( cd "$REPO" && PYTHONPATH=control COMFYUI_URL="http://127.0.0.1:1" \
      python3 -m src.dashboard.sandbox run --root "$RD_SANDBOX" --port "$RD_PORT" --seed-only )
}

cmd_server() {
  if alive server; then echo "control server already up at $BASE_URL"; return; fi
  if ss -ltn "sport = :$RD_PORT" | grep -q LISTEN; then echo "ERROR: port $RD_PORT busy; set RD_PORT" >&2; exit 1; fi
  ( app_env; cd "$REPO"; exec python3 -m src.main serve --host 127.0.0.1 --port "$RD_PORT" ) >"$RD_STATE/server.log" 2>&1 &
  echo $! >"$RD_STATE/server.pid"
  wait_until 20 curl -sf "$BASE_URL/health" || { echo "ERROR: control server not healthy" >&2; tail -20 "$RD_STATE/server.log"; exit 1; }
  echo "control server up at $BASE_URL (pid $(cat "$RD_STATE/server.pid"))"
}

cmd_app() {   # app [screen-uri]
  if alive app; then echo "dashboard already running (pid $(cat "$RD_STATE/app.pid"))"; return; fi
  [ -x "$BIN" ] || { echo "ERROR: $BIN missing; build first (cmake --preset debug && cmake --build --preset debug)" >&2; exit 1; }
  local extra=(); [ -n "${1:-}" ] && extra=(--screen "$1")
  ( app_env; cd "$REPO"; exec "$BIN" --no-autostart "${extra[@]}" ) >"$RD_STATE/app.log" 2>&1 &
  echo $! >"$RD_STATE/app.pid"
  wait_until 30 win_id || { echo "ERROR: no dashboard window appeared" >&2; tail -20 "$RD_STATE/app.log"; exit 1; }
  sleep 1.5   # first paint + /health round-trip of the pill
  local w; w=$(win_id)
  local wh=${RD_GEOM%x*}; "${XDO[@]}" windowmove "$w" 0 0 windowsize "$w" "${wh%x*}" "${wh#*x}" >/dev/null 2>&1 || true
  sleep 0.5
  echo "launched. window $w: $("${XDO[@]}" getwindowname "$w")"
}

cmd_launch() { cmd_xvfb; cmd_seed; cmd_server; cmd_app "${1:-}"; }

cmd_ss() {
  mkdir -p "$SHOTS"
  local f="$SHOTS/${1:-ss-$(date +%s)}.png"
  import -window root "$f"
  echo "screenshot: $f"
}

cmd_goto() {  # goto <screen-id or URI>: single-instance handoff to the running window
  [ -n "${1:-}" ] || { echo "usage: goto <screen|uri>" >&2; exit 2; }
  ( app_env; cd "$REPO"; "$BIN" --no-autostart --screen "$1" ) >>"$RD_STATE/goto.log" 2>&1
  sleep 1.2
  echo "goto $1 -> $("${XDO[@]}" getwindowname "$(win_id)")"
}

cmd_click() { # click X Y [button]  (coords relative to the screen; window sits at 0,0)
  "${XDO[@]}" mousemove --sync "$1" "$2" click "${3:-1}"; sleep 0.6; echo "clicked $1,$2"
}
cmd_key()  { "${XDO[@]}" key --clearmodifiers "$@"; sleep 0.6; echo "key $*"; }
cmd_type() { "${XDO[@]}" type --delay 30 -- "$*"; sleep 0.4; echo "typed"; }
cmd_title() { "${XDO[@]}" getwindowname "$(win_id)"; }
cmd_api() {   # api <path> : GET the sandbox control server (read-only)
  curl -sf "$BASE_URL${1:-/health}" | python3 -m json.tool | head -${RD_API_LINES:-60}
}
cmd_logs() { tail -n "${1:-30}" "$RD_STATE/app.log" "$RD_STATE/server.log"; }
cmd_status() {
  for p in xvfb server app; do
    if alive $p; then echo "$p: up (pid $(cat "$RD_STATE/$p.pid"))"; else echo "$p: down"; fi
  done
  echo "display=$RD_DISPLAY url=$BASE_URL sandbox=$RD_SANDBOX shots=$SHOTS"
}

stop_pid() {
  local n=$1
  if alive "$n"; then
    local pid; pid=$(cat "$RD_STATE/$n.pid"); kill "$pid" 2>/dev/null || true
    for _ in $(seq 25); do kill -0 "$pid" 2>/dev/null || break; sleep 0.2; done
    kill -0 "$pid" 2>/dev/null && kill -9 "$pid" 2>/dev/null || true
    echo "stopped $n ($pid)"
  fi
  rm -f "$RD_STATE/$n.pid"
}
cmd_quit() { stop_pid app; }
cmd_down() { stop_pid app; stop_pid server; stop_pid xvfb; }
cmd_clean() { cmd_down; [[ "$(basename "$RD_SANDBOX")" == sandbox* ]] && rm -rf "$RD_SANDBOX"; rm -rf "$RD_STATE"; echo "removed $RD_STATE"; }

cmd_help() {
  cat <<EOF
driver.sh commands (env: RD_DISPLAY=$RD_DISPLAY RD_PORT=$RD_PORT RD_STATE=$RD_STATE)
  launch [screen]   xvfb + seed sandbox + control server + dashboard (optionally on a screen)
  xvfb | seed | server | app [screen]   the individual launch steps
  ss [name]         screenshot whole virtual screen -> $SHOTS/<name>.png
  goto <screen|uri> navigate the running window (single-instance --screen handoff)
  click X Y [btn] | key <keysym..> | type <text>   xdotool input
  title             window title (constant; proves the window exists)
  api [path]        GET the sandbox control server, pretty JSON (default /health)
  logs [n]          tail app + server logs
  status            which of xvfb/server/app are up
  quit              stop the dashboard only
  down              stop dashboard, control server, Xvfb (only our own PIDs)
  clean             down + delete the state dir and sandbox
EOF
}

c="${1:-help}"; shift || true
case "$c" in
  launch|xvfb|seed|server|app|ss|goto|click|key|type|title|api|logs|status|quit|down|clean|help) "cmd_$c" "$@";;
  *) echo "unknown command: $c" >&2; cmd_help; exit 2;;
esac
