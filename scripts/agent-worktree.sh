#!/usr/bin/env bash
# Create (or reuse) one isolated git worktree for one agent (#107).
#
#   bash scripts/agent-worktree.sh <agent> [--base <ref>] [--node] [--no-sync]
#   just worktree <agent> [flags]
#
# The worktree goes next to the main checkout, at
#   <parent>/<repo-name>.worktrees/<agent>
# on the branch agent/<agent>, started from --base (default: main).
# Running it again for the same agent reuses the worktree and changes nothing.
#
# Setup inside the worktree: `uv sync` (skip with --no-sync) and, with --node,
# `npm ci` at the root and in dashboard/. Gitignored folders such as temp/,
# game/build/ and game/.godot/ start empty in each worktree; build or render
# there as needed.
set -euo pipefail

usage() {
    sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
    exit "${1:-0}"
}

agent=""
base="main"
node=0
sync=1
while [[ $# -gt 0 ]]; do
    case "$1" in
        --base) base="${2:?--base needs a ref}"; shift 2 ;;
        --node) node=1; shift ;;
        --no-sync) sync=0; shift ;;
        -h|--help) usage 0 ;;
        -*) echo "unknown flag: $1" >&2; usage 2 ;;
        *)
            [[ -z "$agent" ]] || { echo "only one agent name, got '$agent' and '$1'" >&2; exit 2; }
            agent="$1"; shift ;;
    esac
done
[[ -n "$agent" ]] || usage 2
[[ "$agent" =~ ^[a-z][a-z0-9-]*$ ]] || {
    echo "agent name must be lowercase letters, digits and dashes: '$agent'" >&2
    exit 2
}

# The main checkout is the parent of the shared .git directory, even when this
# script runs from inside another worktree.
common_dir="$(git -C "$(dirname "$0")" rev-parse --path-format=absolute --git-common-dir)"
main_tree="$(dirname "$common_dir")"
dest="$(dirname "$main_tree")/$(basename "$main_tree").worktrees/$agent"
branch="agent/$agent"

if git -C "$main_tree" worktree list --porcelain | grep -qxF "worktree $dest"; then
    echo "Worktree for $agent already exists: $dest"
else
    mkdir -p "$(dirname "$dest")"
    if git -C "$main_tree" show-ref --verify --quiet "refs/heads/$branch"; then
        git -C "$main_tree" worktree add "$dest" "$branch"
    else
        git -C "$main_tree" worktree add -b "$branch" "$dest" "$base"
    fi

    if [[ $sync -eq 1 ]]; then
        if command -v uv >/dev/null 2>&1; then
            (cd "$dest" && uv sync)
        else
            echo "uv not found; skipped uv sync" >&2
        fi
    fi
    if [[ $node -eq 1 ]]; then
        (cd "$dest" && npm ci)
        if [[ -f "$dest/dashboard/package.json" ]]; then
            (cd "$dest/dashboard" && npm ci)
        fi
    fi
fi

cat <<MSG

Agent:     $agent
Worktree:  $dest
Branch:    $branch

Before you change anything:
  1. Read STATUS.md as it is on main:   git show main:STATUS.md
  2. Post your file claims on the bus in the main checkout:
       $main_tree/.agent/cache/AGENT_BUS.md
     (not the copy inside this worktree)
Commit on $branch, rebase onto main before you report, and update STATUS.md
in the same commit series. The owner merges into main and pushes.
MSG
