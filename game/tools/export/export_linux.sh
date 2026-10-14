#!/usr/bin/env bash
# Linux x86_64 playtest export. Never builds godot-cpp. Never downloads templates.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
GAME="$ROOT/game"
OUT="$GAME/build/export"
STAMP="$GAME/scripts/build_stamp.json"
PRESET="$GAME/export_presets.cfg"
GODOT="${GODOT:-godot}"
JOBS="${JOBS:-2}"

if ! command -v "$GODOT" >/dev/null 2>&1 && [[ ! -x "$GODOT" ]]; then
	echo "GODOT binary not found: $GODOT" >&2
	echo "Set GODOT to the Godot 4.7.x editor binary." >&2
	exit 1
fi

GODOT_VERSION="$("$GODOT" --version | tr -d '\r')"
TEMPLATE_VER="$(printf '%s\n' "$GODOT_VERSION" | sed -E 's/^([0-9]+\.[0-9]+\.[0-9]+\.[A-Za-z]+).*/\1/')"
RELEASE_TAG="$(printf '%s\n' "$TEMPLATE_VER" | sed -E 's/^([0-9]+\.[0-9]+\.[0-9]+)\.([A-Za-z]+)$/\1-\2/')"
TPZ_NAME="Godot_v${RELEASE_TAG}_export_templates.tpz"
TPZ_URL="https://github.com/godotengine/godot-builds/releases/download/${RELEASE_TAG}/${TPZ_NAME}"
DEFAULT_TEMPLATES="${HOME}/.local/share/godot/export_templates"
TEMPLATES_ROOT="${GODOT_EXPORT_TEMPLATES:-$DEFAULT_TEMPLATES}"

template_dir=""
if [[ -f "${TEMPLATES_ROOT}/linux_release.x86_64" || -f "${TEMPLATES_ROOT}/linux_debug.x86_64" ]]; then
	template_dir="$TEMPLATES_ROOT"
elif [[ -f "${TEMPLATES_ROOT}/${TEMPLATE_VER}/linux_release.x86_64" || -f "${TEMPLATES_ROOT}/${TEMPLATE_VER}/linux_debug.x86_64" ]]; then
	template_dir="${TEMPLATES_ROOT}/${TEMPLATE_VER}"
fi

if [[ -z "$template_dir" ]]; then
	cat >&2 <<EOF
Export templates for ${TEMPLATE_VER} are not installed.
Godot ${GODOT_VERSION} looks in:
  ${DEFAULT_TEMPLATES}/${TEMPLATE_VER}/
Or set GODOT_EXPORT_TEMPLATES to that version directory (or its parent).

Owner install (this script does not download):
  mkdir -p "${DEFAULT_TEMPLATES}/${TEMPLATE_VER}"
  curl -fL -o "/tmp/${TPZ_NAME}" "${TPZ_URL}"
  unzip -j "/tmp/${TPZ_NAME}" 'templates/*' -d "${DEFAULT_TEMPLATES}/${TEMPLATE_VER}"
EOF
	exit 2
fi

mkdir -p "$OUT" "$GAME/bin"

COMMIT="$(git -C "$ROOT" rev-parse --short HEAD)"
FULL_COMMIT="$(git -C "$ROOT" rev-parse HEAD)"
printf '{"version":"0.1.0-playtest","commit":"%s","commit_full":"%s","godot":"%s"}\n' \
	"$COMMIT" "$FULL_COMMIT" "$GODOT_VERSION" >"$STAMP"
cleanup() {
	rm -f "$STAMP"
}
trap cleanup EXIT

RELEASE_LIB="$GAME/build/bin/libgodot-cpp.linux.template_release.x86_64.a"
DEBUG_LIB="$GAME/build/bin/libgodot-cpp.linux.template_debug.x86_64.a"
if [[ -f "$RELEASE_LIB" ]]; then
	echo "Release godot-cpp found at $RELEASE_LIB"
	echo "Building rogue_play_core only (not godot-cpp)."
	nice -n 19 cmake --build "$GAME/build" --target rogue_play_core -j "$JOBS"
	echo "Shipped a release-linked extension."
elif [[ -f "$DEBUG_LIB" ]]; then
	echo "No release godot-cpp library at $RELEASE_LIB"
	echo "Shipping the existing debug extension linked against $DEBUG_LIB"
	if [[ ! -f "$GAME/build/librogue_play_core.so" ]]; then
		echo "Building rogue_play_core only (not godot-cpp)."
		nice -n 19 cmake --build "$GAME/build" --target rogue_play_core -j "$JOBS"
	fi
else
	echo "No godot-cpp library under $GAME/build/bin/. Build the extension first; this script will not fetch godot-cpp." >&2
	exit 1
fi

if [[ ! -f "$GAME/build/librogue_play_core.so" ]]; then
	echo "Missing $GAME/build/librogue_play_core.so" >&2
	exit 1
fi
cp -f "$GAME/build/librogue_play_core.so" "$GAME/bin/librogue_play_core.so"
cp -f "$GAME/build/librogue_play_core.so" "$GAME/bin/librogue_play_core.linux.x86_64.so"

PRESET_BACKUP=""
if [[ -n "${GODOT_EXPORT_TEMPLATES:-}" ]]; then
	PRESET_BACKUP="$(mktemp)"
	cp "$PRESET" "$PRESET_BACKUP"
	restore_preset() {
		if [[ -n "$PRESET_BACKUP" && -f "$PRESET_BACKUP" ]]; then
			mv "$PRESET_BACKUP" "$PRESET"
		fi
		cleanup
	}
	trap restore_preset EXIT
	RELEASE_TEMPLATE="$template_dir/linux_release.x86_64"
	DEBUG_TEMPLATE="$template_dir/linux_debug.x86_64"
	if [[ -f "$RELEASE_TEMPLATE" ]]; then
		sed -i "s|^custom_template/release=.*$|custom_template/release=\"${RELEASE_TEMPLATE}\"|" "$PRESET"
	fi
	if [[ -f "$DEBUG_TEMPLATE" ]]; then
		sed -i "s|^custom_template/debug=.*$|custom_template/debug=\"${DEBUG_TEMPLATE}\"|" "$PRESET"
	fi
fi

EXPORT_BIN="$OUT/rogue-play.x86_64"
echo "Exporting Linux x86_64 to $EXPORT_BIN"
mkdir -p "$GAME/.godot"
if [[ ! -f "$GAME/.godot/extension_list.cfg" ]]; then
	printf 'res://rogue_play_core.gdextension\n' >"$GAME/.godot/extension_list.cfg"
fi

"$GODOT" --headless --path "$GAME" --export-release Linux "$EXPORT_BIN"
chmod +x "$EXPORT_BIN" 2>/dev/null || true
echo "Playtest binary: $EXPORT_BIN"
echo "Headless check: $EXPORT_BIN --headless --script res://scripts/playtest_smoke.gd"
