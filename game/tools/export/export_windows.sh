#!/usr/bin/env bash
# Windows x86_64 playtest export.
# Never fetches, configures, or builds godot-cpp. Never downloads templates.
# Restores or deletes game/scripts/build_stamp.json on every exit.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
GAME="$ROOT/game"
OUT="$GAME/build/export"
STAMP="$GAME/scripts/build_stamp.json"
PRESET="$GAME/export_presets.cfg"
GODOT="${GODOT:-godot}"
PRESET_NAME="Windows"
DEST_DLL="$GAME/bin/librogue_play_core.windows.x86_64.dll"
EXPORT_BIN="$OUT/rogue-play.exe"

# Release only when the path itself says so. The gdextension file uses one
# DLL name for both windows.debug and windows.release, so an unlabeled file
# is the debug fallback and does not claim a template_release link.
RELEASE_CANDIDATES=(
	"$GAME/bin/librogue_play_core.windows.template_release.x86_64.dll"
	"$GAME/build/librogue_play_core.windows.template_release.x86_64.dll"
	"$GAME/build/export-release/librogue_play_core.windows.template_release.x86_64.dll"
	"$GAME/build/export-release/rogue_play_core.dll"
	"$GAME/build/export-release/librogue_play_core.dll"
	"$GAME/build/Release/rogue_play_core.dll"
	"$GAME/build/Release/librogue_play_core.dll"
)
DEBUG_CANDIDATES=(
	"$GAME/bin/librogue_play_core.windows.x86_64.dll"
	"$GAME/bin/librogue_play_core.windows.template_debug.x86_64.dll"
	"$GAME/build/librogue_play_core.windows.x86_64.dll"
	"$GAME/build/librogue_play_core.windows.template_debug.x86_64.dll"
	"$GAME/build/rogue_play_core.dll"
	"$GAME/build/librogue_play_core.dll"
	"$GAME/build/Debug/rogue_play_core.dll"
	"$GAME/build/Debug/librogue_play_core.dll"
)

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
	if [[ -n "$STAMP_BACKUP" ]]; then
		rm -f "$STAMP_BACKUP"
	fi
	if [[ -f "$PRESET_BACKUP" ]]; then
		cp -a "$PRESET_BACKUP" "$PRESET"
		rm -f "$PRESET_BACKUP"
	fi
	exit "$status"
}
trap restore_inputs EXIT

fail_no_dll() {
	cat >&2 <<EOF
Cannot produce a Windows extension library with this tree.

rogue_play_core.gdextension loads:
  res://bin/librogue_play_core.windows.x86_64.dll
for both windows.debug.x86_64 and windows.release.x86_64. No such DLL is
already built. This script will not create one.

game/CMakeLists.txt builds rogue_play_core only by FetchContent of godot-cpp
(tag godot-4.5-stable) and linking godot::cpp. Configuring that file fetches
godot-cpp. Building the extension compiles it. That is a godot-cpp rebuild.
This script does not configure or build it, and the Windows job does not either.

game/tools/export/CMakeLists.txt imports a prebuilt Linux archive
(libgodot-cpp.linux.template_release.x86_64.a) and defines LINUX_ENABLED and
UNIX_ENABLED. It is not a Windows toolchain. No mingw toolchain and no
godot-cpp FetchContent override are added.

CMake in this tree therefore cannot produce
librogue_play_core.windows.x86_64.dll without a godot-cpp rebuild or a new
toolchain. Refusing to export. A Godot-only package will not be uploaded.
EOF
	exit 2
}

DLL=""
CONFIGURATION=""
for path in "${RELEASE_CANDIDATES[@]}"; do
	if [[ -f "$path" ]]; then
		DLL="$path"
		CONFIGURATION="release"
		break
	fi
done
if [[ -z "$DLL" ]]; then
	for path in "${DEBUG_CANDIDATES[@]}"; do
		if [[ -f "$path" ]]; then
			DLL="$path"
			CONFIGURATION="debug"
			break
		fi
	done
fi
if [[ -z "$DLL" ]]; then
	fail_no_dll
fi

if ! command -v "$GODOT" >/dev/null 2>&1 && [[ ! -e "$GODOT" ]]; then
	echo "GODOT binary not found: $GODOT" >&2
	echo "Set GODOT to the Godot 4.7.x editor binary." >&2
	exit 1
fi

GODOT_VERSION_RAW="$("$GODOT" --version | tr -d '\r')"
GODOT_VERSION="${GODOT_VERSION_RAW%%$'\n'*}"
TEMPLATE_VER="$(printf '%s\n' "$GODOT_VERSION" | sed -E 's/^([0-9]+\.[0-9]+\.[0-9]+\.[A-Za-z]+).*/\1/')"
RELEASE_TAG="$(printf '%s\n' "$TEMPLATE_VER" | sed -E 's/^([0-9]+\.[0-9]+\.[0-9]+)\.([A-Za-z]+)$/\1-\2/')"
TPZ_NAME="Godot_v${RELEASE_TAG}_export_templates.tpz"
TPZ_URL="https://github.com/godotengine/godot-builds/releases/download/${RELEASE_TAG}/${TPZ_NAME}"
if [[ -n "${APPDATA:-}" ]]; then
	DEFAULT_TEMPLATES="${APPDATA//\\//}/Godot/export_templates"
else
	DEFAULT_TEMPLATES="${HOME}/.local/share/godot/export_templates"
fi
TEMPLATES_ROOT="${GODOT_EXPORT_TEMPLATES:-$DEFAULT_TEMPLATES}"

template_dir=""
if [[ -f "${TEMPLATES_ROOT}/windows_release_x86_64.exe" ]]; then
	template_dir="$TEMPLATES_ROOT"
elif [[ -f "${TEMPLATES_ROOT}/${TEMPLATE_VER}/windows_release_x86_64.exe" ]]; then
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

if ! grep -q '^name="Windows"$' "$PRESET"; then
	echo "Export preset named ${PRESET_NAME} is missing from $PRESET" >&2
	exit 2
fi

mkdir -p "$GAME/bin" "$OUT"
if [[ "$DLL" != "$DEST_DLL" ]]; then
	cp -f "$DLL" "$DEST_DLL"
fi
if [[ ! -f "$DEST_DLL" ]]; then
	echo "Extension library is missing: $DEST_DLL" >&2
	exit 2
fi
echo "Shipping the existing ${CONFIGURATION} extension: $DLL"

json_escape() {
	local s=$1
	s=${s//\\/\\\\}
	s=${s//\"/\\\"}
	s=${s//$'\n'/}
	s=${s//$'\r'/}
	printf '%s' "$s"
}

os_description() {
	local machine raw line desc
	machine="$(uname -m 2>/dev/null || printf '%s' "x86_64")"
	desc=""
	# cmd ver is the OS caption. Do not call hostname or uname -n.
	if command -v cmd.exe >/dev/null 2>&1; then
		raw="$(cmd.exe /d /c ver 2>/dev/null | tr -d '\r' || true)"
		while IFS= read -r line; do
			if [[ -n "${line//[[:space:]]/}" ]]; then
				desc="$line"
				break
			fi
		done <<<"$raw"
	fi
	if [[ -n "$desc" ]]; then
		printf '%s %s\n' "$desc" "$machine"
		return
	fi
	printf '%s %s\n' "$(uname -s 2>/dev/null || printf '%s' "Windows")" "$machine"
}

COMMIT="$(git -C "$ROOT" rev-parse --short HEAD)"
FULL_COMMIT="$(git -C "$ROOT" rev-parse HEAD)"
BUILT_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
OS_DESC="$(os_description)"
case "$CONFIGURATION" in
	release|debug) ;;
	*)
		echo "Refusing stamp with configuration: $CONFIGURATION" >&2
		exit 2
		;;
esac

printf '{"version":"0.1.0-playtest","commit":"%s","commit_full":"%s","godot":"%s","os":"%s","built_at":"%s","configuration":"%s"}\n' \
	"$(json_escape "$COMMIT")" \
	"$(json_escape "$FULL_COMMIT")" \
	"$(json_escape "$GODOT_VERSION")" \
	"$(json_escape "$OS_DESC")" \
	"$(json_escape "$BUILT_AT")" \
	"$CONFIGURATION" >"$STAMP"

if [[ -n "${GODOT_EXPORT_TEMPLATES:-}" ]]; then
	RELEASE_TEMPLATE=""
	DEBUG_TEMPLATE=""
	if [[ -f "$template_dir/windows_release_x86_64.exe" ]]; then
		RELEASE_TEMPLATE="$template_dir/windows_release_x86_64.exe"
	fi
	if [[ -f "$template_dir/windows_debug_x86_64.exe" ]]; then
		DEBUG_TEMPLATE="$template_dir/windows_debug_x86_64.exe"
	fi
	if command -v cygpath >/dev/null 2>&1; then
		if [[ -n "$RELEASE_TEMPLATE" ]]; then
			RELEASE_TEMPLATE="$(cygpath -m "$RELEASE_TEMPLATE")"
		fi
		if [[ -n "$DEBUG_TEMPLATE" ]]; then
			DEBUG_TEMPLATE="$(cygpath -m "$DEBUG_TEMPLATE")"
		fi
	fi
	case "$RELEASE_TEMPLATE$DEBUG_TEMPLATE" in
		*\"*|*$'\n'*)
			echo "Template path contains a quote or newline; not writing the preset." >&2
			exit 2
			;;
	esac
	TMP_PRESET="$(mktemp)"
	awk -v rel="$RELEASE_TEMPLATE" -v dbg="$DEBUG_TEMPLATE" '
		BEGIN { win_opts = "" }
		/^\[preset\.[0-9]+\]$/ { section = $0 }
		/^name="Windows"$/ && section ~ /^\[preset\.[0-9]+\]$/ {
			idx = section
			sub(/^\[preset\./, "", idx)
			sub(/\]$/, "", idx)
			win_opts = "[preset." idx ".options]"
		}
		/^\[/ { in_opts = 0 }
		win_opts != "" && $0 == win_opts { in_opts = 1 }
		in_opts && rel != "" && /^custom_template\/release=/ {
			print "custom_template/release=\"" rel "\""
			next
		}
		in_opts && dbg != "" && /^custom_template\/debug=/ {
			print "custom_template/debug=\"" dbg "\""
			next
		}
		{ print }
	' "$PRESET" >"$TMP_PRESET"
	mv "$TMP_PRESET" "$PRESET"
fi

mkdir -p "$GAME/.godot"
if [[ ! -f "$GAME/.godot/extension_list.cfg" ]]; then
	printf 'res://rogue_play_core.gdextension\n' >"$GAME/.godot/extension_list.cfg"
fi

echo "Exporting Windows x86_64 preset ${PRESET_NAME} to $EXPORT_BIN"
"$GODOT" --headless --path "$GAME" --export-release "$PRESET_NAME" "$EXPORT_BIN"
if [[ ! -f "$EXPORT_BIN" ]]; then
	echo "Export did not write $EXPORT_BIN" >&2
	exit 1
fi
echo "Playtest binary: $EXPORT_BIN"
