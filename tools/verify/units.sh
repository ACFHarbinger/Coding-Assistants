#!/usr/bin/env bash
# Pure unit tests that do not build the Tauri app.
# Turn markers and the memory budget compile with rustc alone.
# The hub library suite is included here: it already compiles for these
# checks, and the tests themselves finish in seconds. Hub links keyring's
# secret-service backend, so the runner needs pkg-config and libdbus-1-dev.
set -euo pipefail
cd "$(dirname "$0")/../.."

run_rustc() {
  local source="$1"
  local bin
  bin="$(mktemp)"
  rustc --edition 2021 --test "$source" -o "$bin"
  "$bin"
  rm -f "$bin"
}

# Prefer the stable toolchain when rustup is installed. The default `cargo`
# on a developer machine may be older than the lockfile's edition.
if command -v rustup >/dev/null 2>&1; then
  cargo() { command cargo +stable "$@"; }
fi

run_rustc src-tauri/src/agent/turn_markers.rs
run_rustc src-tauri/src/agent/memory_format.rs
cargo test -p hub --lib
