#!/usr/bin/env bash
# Linux x86_64 playtest export.
# Never fetches, configures, or builds godot-cpp. Never downloads templates.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
GAME="$ROOT/game"
OUT="$GAME/build/export"
STAMP="$GAME/scripts/build_stamp.json"
PRESET="$GAME/export_presets.cfg"
GODOT="${GODOT:-godot}"
JOBS="${JOBS:-2}"
OWNER_BUILD="nice -n 19 cmake --build game/build --target rogue_play_core -j 2"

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

RELEASE_LIB="$GAME/build/bin/libgodot-cpp.linux.template_release.x86_64.a"
GODOT_CPP_SRC="$GAME/build/_deps/godot-cpp-src"
GODOT_CPP_GEN="$GAME/build/_deps/godot-cpp-build/gen/include"
DEBUG_SO="$GAME/build/librogue_play_core.so"
BIN_SO="$GAME/bin/librogue_play_core.linux.x86_64.so"

godot_cpp_stamp() {
	find "$GAME/build" -name 'libgodot-cpp*.a' -printf '%p %T@ %s\n' 2>/dev/null | sort
}

headers_ready() {
	[[ -d "$GODOT_CPP_SRC/include" && -d "$GODOT_CPP_GEN" && -d "$GODOT_CPP_SRC/gdextension" ]]
}

json_escape() {
	local value=$1
	value=${value//\\/\\\\}
	value=${value//\"/\\\"}
	value=${value//$'\n'/\\n}
	value=${value//$'\r'/\\r}
	value=${value//$'\t'/\\t}
	printf '%s' "$value"
}

SO=""
CONFIGURATION="debug"
if [[ -f "$RELEASE_LIB" ]]; then
	if ! headers_ready; then
		echo "Release archive exists at $RELEASE_LIB but godot-cpp headers are missing." >&2
		echo "Looked for $GODOT_CPP_SRC/include, $GODOT_CPP_GEN, and $GODOT_CPP_SRC/gdextension." >&2
		echo "Refusing to fetch or build godot-cpp." >&2
		exit 2
	fi
	echo "Release godot-cpp found at $RELEASE_LIB"
	echo "Configuring isolated build $GAME/build/export-release (imported archive; godot-cpp is not built)."
	BEFORE="$(godot_cpp_stamp)"
	mkdir -p "$GAME/build"
	cmake -S "$GAME/tools/export" -B "$GAME/build/export-release" -G Ninja -DCMAKE_BUILD_TYPE=Release \
		-DRP_GODOT_CPP_LIB="$RELEASE_LIB" \
		-DRP_GODOT_CPP_SRC="$GODOT_CPP_SRC" \
		-DRP_GODOT_CPP_GEN="$GODOT_CPP_GEN"
	BUILD_LOG="$GAME/build/export-release-build.log"
	nice -n 19 cmake --build "$GAME/build/export-release" --target rogue_play_core -j "$JOBS" | tee "$BUILD_LOG"
	if grep -qE 'godot-cpp-build/|Scanning dependencies of target godot-cpp|Building CXX object .*godot-cpp' "$BUILD_LOG"; then
		echo "godot-cpp compile step appeared in $BUILD_LOG" >&2
		exit 1
	fi
	AFTER="$(godot_cpp_stamp)"
	if [[ "$BEFORE" != "$AFTER" ]]; then
		echo "A libgodot-cpp archive under $GAME/build changed during the release build." >&2
		exit 1
	fi
	SO="$GAME/build/export-release/librogue_play_core.so"
	CONFIGURATION="release"
	echo "Shipped a release-linked extension from the isolated build."
else
	echo "No release godot-cpp library at $RELEASE_LIB"
	echo "Debug fallback: copying the existing debug extension. CMake is not invoked."
	if [[ -f "$DEBUG_SO" ]]; then
		SO="$DEBUG_SO"
	elif [[ -f "$BIN_SO" ]]; then
		SO="$BIN_SO"
	else
		echo "Missing debug extension." >&2
		echo "Looked for $DEBUG_SO and $BIN_SO." >&2
		echo "Build it from the repository root with:" >&2
		echo "  $OWNER_BUILD" >&2
		exit 2
	fi
	echo "Shipping the existing debug extension: $SO"
fi

if [[ ! -f "$SO" ]]; then
	echo "Extension library is missing: $SO" >&2
	exit 2
fi
mkdir -p "$GAME/bin" "$OUT"
# Only the release entry in rogue_play_core.gdextension; the editor's debug
# library under bin/ is left as it is.
cp -f "$SO" "$GAME/bin/librogue_play_core.linux.template_release.x86_64.so"

template_dir=""
if [[ -f "${TEMPLATES_ROOT}/linux_release.x86_64" ]]; then
	template_dir="$TEMPLATES_ROOT"
elif [[ -f "${TEMPLATES_ROOT}/${TEMPLATE_VER}/linux_release.x86_64" ]]; then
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

STAMP_BACKUP=""
STAMP_EXISTED=0
if [[ -f "$STAMP" ]]; then
	STAMP_BACKUP="$(mktemp)"
	cp -a "$STAMP" "$STAMP_BACKUP"
	STAMP_EXISTED=1
fi
PRESET_BACKUP="$(mktemp)"
cp -a "$PRESET" "$PRESET_BACKUP"

restore_inputs() {
	local status=$?
	if [[ "$STAMP_EXISTED" -eq 1 ]]; then
		cp -a "$STAMP_BACKUP" "$STAMP"
	else
		rm -f "$STAMP"
	fi
	rm -f "$STAMP_BACKUP"
	if [[ -f "$PRESET_BACKUP" ]]; then
		cp -a "$PRESET_BACKUP" "$PRESET"
		rm -f "$PRESET_BACKUP"
	fi
	exit "$status"
}
trap restore_inputs EXIT

COMMIT="$(git -C "$ROOT" rev-parse --short HEAD)"
FULL_COMMIT="$(git -C "$ROOT" rev-parse HEAD)"
# uname -srm is sysname, release, and machine. No hostname and no home path.
GODOT_LINE="${GODOT_VERSION%%$'\n'*}"
OS_LINE="$(uname -srm)"
BUILT_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
printf '{"version":"0.1.0-playtest","commit":"%s","commit_full":"%s","godot":"%s","os":"%s","built_at":"%s","configuration":"%s"}\n' \
	"$(json_escape "$COMMIT")" \
	"$(json_escape "$FULL_COMMIT")" \
	"$(json_escape "$GODOT_LINE")" \
	"$(json_escape "$OS_LINE")" \
	"$(json_escape "$BUILT_AT")" \
	"$(json_escape "$CONFIGURATION")" >"$STAMP"

if [[ -n "${GODOT_EXPORT_TEMPLATES:-}" ]]; then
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
