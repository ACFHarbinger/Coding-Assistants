#!/usr/bin/env bash
# Print the path of an art tool. Version tokens change, so this globs (AGENTS.md section 6).
# Usage: .agent/tools/find-tool.sh blender|krita|comfyui-desktop|godot|inkscape|ffmpeg|opentoonz
set -euo pipefail
A="$HOME/Downloads/Apps"
pick() { ls -d $1 2>/dev/null | sort -V | tail -1; }
case "${1:-}" in
  blender)         p=$(pick "$A/blender-*-linux-x64/blender") ;;
  krita)           p=$(pick "$A/krita-*-x86_64.appimage") ;;
  comfyui-desktop) p=$(pick "$A/comfyui-desktop-*-x86_64.AppImage") ;;
  godot)           p=$(pick "$A/Godot_v*-stable_linux.x86_64") ;;
  inkscape|ffmpeg|gimp) p=$(command -v "$1") ;;
  opentoonz)       echo "flatpak run io.github.OpenToonz"; exit 0 ;;
  *) echo "usage: $0 blender|krita|comfyui-desktop|godot|inkscape|ffmpeg|gimp|opentoonz" >&2; exit 2 ;;
esac
[ -n "${p:-}" ] || { echo "not found: $1" >&2; exit 1; }
echo "$p"
