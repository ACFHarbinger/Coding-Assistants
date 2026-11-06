#!/usr/bin/env python3
"""Zip a tester bundle from the Godot user directory for "Rogue Play".

Does not build or download anything. Reads only that directory. Tests point
RP_USER_DIR at a fixture so the real user directory is never touched.
build_info.json comes from user://build_stamp.json in that directory. This
script does not call git and does not probe a Godot binary.
"""

from __future__ import annotations

import json
import os
import platform
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath

PROJECT_NAME = "Rogue Play"
ZIP_NAME = "playtest-bundle.zip"
_UNKNOWN = "unknown"
_SOURCE_DEV = "collected from a development checkout"
_SOURCE_RUNTIME = "runtime stamp"
_NOTE_ON = "included because the opt-in is on"
_NOTE_OFF = "excluded because the opt-in is off"

# Key names, compared case-insensitively. "contains" is a substring.
# "exact" is the whole name.
_KEY_CONTAINS = (
    "hostname",
    "username",
    "user_name",
    "machine",
    "device",
    "email",
    "guid",
    "uuid",
)
_KEY_EXACT = frozenset({"host", "user", "name"})

_SECTION_RE = re.compile(r"^\[([^\[\]]+)\]\s*(?:;.*)?$")
_UNIX_ABS_RE = re.compile(r"(?:^|(?<=[\s\"'=]))(/[^ \t\r\n\"']+)")
_WIN_ABS_RE = re.compile(r"(?:^|(?<=[\s\"'=]))([A-Za-z]:[\\/][^ \t\r\n\"']+)")
_UNC_ABS_RE = re.compile(r"(?:^|(?<=[\s\"'=]))(\\\\[^ \t\r\n\"']+)")


def user_data_dir(
    environ: os._Environ[str] | dict[str, str] | None = None,
    system: str | None = None,
) -> Path:
    """Godot app_userdata for this project, or RP_USER_DIR when that is set."""
    env = os.environ if environ is None else environ
    override = env.get("RP_USER_DIR", "").strip()
    if override:
        return Path(override)
    which = platform.system() if system is None else system
    if which == "Darwin":
        base = _home(env) / "Library" / "Application Support" / "Godot" / "app_userdata"
    elif which == "Windows":
        appdata = env.get("APPDATA", "").strip()
        if not appdata:
            appdata = str(_home(env) / "AppData" / "Roaming")
        base = Path(appdata) / "Godot" / "app_userdata"
    else:
        xdg = env.get("XDG_DATA_HOME", "").strip()
        data = Path(xdg) if xdg else _home(env) / ".local" / "share"
        base = data / "godot" / "app_userdata"
    return base / PROJECT_NAME


def _home(env: os._Environ[str] | dict[str, str]) -> Path:
    raw = env.get("HOME", "").strip() or env.get("USERPROFILE", "").strip()
    if raw:
        return Path(raw)
    return Path.home()


def _stamp_value(value: object) -> str:
    if not isinstance(value, str):
        return ""
    text = value.strip()
    if not text or _leaks_identity(text):
        return ""
    return text


def build_info(user_dir: Path, opted_in: bool) -> dict[str, str | bool]:
    """Version fields from user://build_stamp.json, never from git or Godot."""
    note = _NOTE_ON if opted_in else _NOTE_OFF
    info: dict[str, str | bool] = {
        "source": _SOURCE_DEV,
        "commit": _UNKNOWN,
        "godot_version": _UNKNOWN,
        "os": _UNKNOWN,
        "built_at": _UNKNOWN,
        "configuration": _UNKNOWN,
        "telemetry_included": opted_in,
        "telemetry_note": note,
    }
    stamp = _load_user_stamp(user_dir)
    if stamp is None:
        return info
    commit = _stamp_value(stamp.get("commit_full")) or _stamp_value(stamp.get("commit"))
    if not commit:
        return info
    info["source"] = _SOURCE_RUNTIME
    info["commit"] = commit
    info["godot_version"] = _stamp_value(stamp.get("godot")) or _UNKNOWN
    info["os"] = _stamp_value(stamp.get("os")) or _UNKNOWN
    info["built_at"] = _stamp_value(stamp.get("built_at")) or _UNKNOWN
    info["configuration"] = _stamp_value(stamp.get("configuration")) or _UNKNOWN
    return info


def _leaks_identity(text: str) -> bool:
    if _contains_home(text):
        return True
    host = platform.node()
    if host and host in text:
        return True
    return False


def _home_strings() -> list[str]:
    found: list[str] = []
    try:
        found.append(str(Path.home()))
    except RuntimeError:
        pass
    for key in ("HOME", "USERPROFILE"):
        raw = os.environ.get(key, "").strip()
        if raw:
            found.append(raw)
    unique: list[str] = []
    for item in found:
        norm = item.rstrip("/\\")
        if norm and norm not in unique:
            unique.append(norm)
    return unique


def _contains_home(text: str) -> bool:
    for home in _home_strings():
        if home in text:
            return True
    stripped = text.strip()
    if stripped == "~" or stripped.startswith("~/") or stripped.startswith("~\\"):
        return True
    if "/~/" in text or " ~/" in text or text.startswith("~/"):
        return True
    return False


def _is_windows_path(value: str) -> bool:
    return value.startswith("\\\\") or (
        len(value) >= 2 and value[0].isalpha() and value[1] == ":"
    )


def _is_absolute_path(value: str) -> bool:
    return value.startswith("/") or _is_windows_path(value)


def _lexical_rel(value: str, root: Path) -> Path | None:
    """Relative path if value is lexically inside root. Does not follow links."""
    if not _is_absolute_path(value):
        return None
    if _is_windows_path(value) and os.name != "nt":
        return None
    root_path = Path(os.path.normpath(str(root)))
    candidate = Path(os.path.normpath(value))
    try:
        rel = candidate.relative_to(root_path)
    except ValueError:
        return None
    if any(part == ".." for part in rel.parts):
        return None
    return rel


def _to_user_url(rel: Path) -> str:
    suffix = rel.as_posix()
    if suffix in ("", "."):
        return "user://"
    return "user://" + suffix


def _embedded_abs_paths(text: str) -> list[str]:
    found: list[str] = []
    for pattern in (_UNIX_ABS_RE, _WIN_ABS_RE, _UNC_ABS_RE):
        found.extend(match.group(1) for match in pattern.finditer(text))
    return found


def _has_outside_absolute(text: str, root: Path) -> bool:
    paths: list[str] = []
    if _is_absolute_path(text):
        paths.append(text)
    paths.extend(_embedded_abs_paths(text))
    for candidate in paths:
        if _lexical_rel(candidate, root) is None:
            return True
    return False


def _identifier_key(name: str) -> bool:
    folded = name.casefold()
    if folded in _KEY_EXACT:
        return True
    return any(token in folded for token in _KEY_CONTAINS)


def _keep_enabled(section: str, key: str) -> bool:
    return section.casefold() == "telemetry" and key.casefold() == "enabled"


def _unescape_godot(body: str) -> str:
    out: list[str] = []
    index = 0
    mapping = {"\\": "\\", '"': '"', "n": "\n", "r": "\r", "t": "\t"}
    while index < len(body):
        char = body[index]
        if char != "\\" or index + 1 >= len(body):
            out.append(char)
            index += 1
            continue
        nxt = body[index + 1]
        out.append(mapping.get(nxt, nxt))
        index += 2
    return "".join(out)


def _is_quoted(text: str) -> bool:
    if len(text) < 2 or text[0] != '"' or text[-1] != '"':
        return False
    slashes = 0
    index = len(text) - 2
    while index >= 0 and text[index] == "\\":
        slashes += 1
        index -= 1
    return slashes % 2 == 0


def _decode_value(raw: str) -> str:
    text = raw.strip()
    if _is_quoted(text):
        return _unescape_godot(text[1:-1])
    return text


def _quote_godot(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _scrub_value(raw: str, root: Path) -> str | None:
    """Return the value to keep, or None to drop the key.

    An absolute path inside the user directory is rewritten first. That
    directory lives under the home directory, so the home check has to run
    after the rewrite or it would drop every user:// path.
    """
    text = raw.strip()
    decoded = _decode_value(text)
    if _is_absolute_path(decoded):
        rel = _lexical_rel(decoded, root)
        if rel is not None:
            return _quote_godot(_to_user_url(rel))
    if _contains_home(decoded) or _has_outside_absolute(decoded, root):
        return None
    return text


def _parse_settings(text: str) -> list[tuple[str, list[tuple[str, str]]]]:
    if text.startswith("\ufeff"):
        text = text[1:]
    sections: list[tuple[str, list[tuple[str, str]]]] = []
    current_name = ""
    current_keys: list[tuple[str, str]] | None = None
    index: dict[str, list[tuple[str, str]]] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(";") or stripped.startswith("#"):
            continue
        section = _SECTION_RE.match(stripped)
        if section:
            current_name = section.group(1).strip()
            if len(current_name) >= 2 and current_name[0] == '"' and current_name[-1] == '"':
                current_name = _unescape_godot(current_name[1:-1])
            existing = index.get(current_name.casefold())
            if existing is None:
                current_keys = []
                sections.append((current_name, current_keys))
                index[current_name.casefold()] = current_keys
            else:
                current_keys = existing
            continue
        if "=" not in stripped or current_keys is None:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        if not key:
            continue
        current_keys.append((key, value.strip()))
    return sections


def _section_header(name: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        return f"[{name}]"
    return f"[{_quote_godot(name)}]"


def strip_settings(text: str, user_dir: Path) -> str:
    """Drop identifier keys and paths that do not belong in a tester zip."""
    root = user_dir.resolve(strict=False)
    chunks: list[str] = []
    for name, pairs in _parse_settings(text):
        kept: list[tuple[str, str]] = []
        for key, raw in pairs:
            if _keep_enabled(name, key):
                kept.append((key, raw.strip()))
                continue
            if _identifier_key(key):
                continue
            scrubbed = _scrub_value(raw, root)
            if scrubbed is None:
                continue
            kept.append((key, scrubbed))
        if not kept:
            continue
        chunks.append(_section_header(name))
        chunks.append("")
        for key, value in kept:
            chunks.append(f"{key}={value}")
        chunks.append("")
    rendered = "\n".join(chunks)
    if rendered and not rendered.endswith("\n"):
        rendered += "\n"
    return rendered


def _resolve_inside(root: Path, path: Path) -> Path | None:
    """Resolved path of an existing file or dir, or None if it leaves root.

    Symlinks that resolve outside the user directory are not followed.
    """
    try:
        root_real = root.resolve(strict=True)
        path.lstat()
        resolved = path.resolve(strict=True)
        resolved.relative_to(root_real)
    except (OSError, ValueError, RuntimeError):
        return None
    return resolved


def _safe_zip_name(name: str) -> bool:
    if not name or "\\" in name or any(ch in name for ch in "\n\r\0"):
        return False
    pure = PurePosixPath(name)
    if pure.is_absolute():
        return False
    return all(part not in ("", ".", "..") for part in pure.parts)


def _read_inside(root: Path, path: Path) -> bytes | None:
    resolved = _resolve_inside(root, path)
    if resolved is None:
        return None
    try:
        if not resolved.is_file():
            return None
        return resolved.read_bytes()
    except OSError:
        return None


def _jsonl_members(root: Path) -> list[tuple[str, bytes]]:
    telemetry = root / "telemetry"
    if _resolve_inside(root, telemetry) is None:
        return []
    try:
        if not telemetry.is_dir():
            return []
    except OSError:
        return []
    found: list[tuple[str, bytes]] = []
    seen: set[str] = set()
    for dirpath, dirnames, filenames in os.walk(telemetry, followlinks=False):
        current = Path(dirpath)
        if _resolve_inside(root, current) is None:
            dirnames.clear()
            continue
        dirnames[:] = [
            name
            for name in dirnames
            if _resolve_inside(root, current / name) is not None
        ]
        for filename in filenames:
            if not filename.endswith(".jsonl"):
                continue
            path = current / filename
            data = _read_inside(root, path)
            if data is None:
                continue
            try:
                rel = path.relative_to(root)
            except ValueError:
                continue
            name = rel.as_posix()
            if not _safe_zip_name(name) or name in seen:
                continue
            seen.add(name)
            found.append((name, data))
    found.sort(key=lambda item: item[0])
    return found


def _load_user_stamp(root: Path) -> dict[str, object] | None:
    raw = _read_inside(root, root / "build_stamp.json")
    if raw is None:
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    return parsed


def _telemetry_opt_in(text: str) -> bool:
    enabled = ""
    for name, pairs in _parse_settings(text):
        if name.casefold() != "telemetry":
            continue
        for key, raw in pairs:
            if key.casefold() == "enabled":
                enabled = _decode_value(raw).strip().casefold()
    return enabled == "true"


def collect_entries(user_dir: Path) -> list[tuple[str, bytes]]:
    root = user_dir.resolve(strict=True)
    entries: list[tuple[str, bytes]] = []
    log = _read_inside(root, root / "logs" / "godot.log")
    if log is not None:
        entries.append(("logs/godot.log", log))
    opted_in = False
    settings = _read_inside(root, root / "settings.cfg")
    settings_entry: tuple[str, bytes] | None = None
    if settings is not None:
        try:
            text = settings.decode("utf-8")
        except UnicodeDecodeError:
            text = ""
        if text:
            opted_in = _telemetry_opt_in(text)
            stripped = strip_settings(text, root)
            settings_entry = ("settings.cfg", stripped.encode("utf-8"))
    if opted_in:
        entries.extend(_jsonl_members(root))
    if settings_entry is not None:
        entries.append(settings_entry)
    payload = json.dumps(build_info(root, opted_in), indent=2) + "\n"
    entries.append(("build_info.json", payload.encode("utf-8")))
    return [(name, data) for name, data in entries if _safe_zip_name(name)]


def write_bundle(user_dir: Path, dest: Path) -> None:
    entries = collect_entries(user_dir)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries:
            archive.writestr(name, data)


def main() -> int:
    user_dir = user_data_dir()
    try:
        exists = user_dir.is_dir()
    except OSError:
        exists = False
    if not exists:
        print("playtest bundle: user directory does not exist", file=sys.stderr)
        return 1
    dest = Path.cwd() / ZIP_NAME
    try:
        write_bundle(user_dir, dest)
    except OSError as exc:
        print(f"playtest bundle: {exc}", file=sys.stderr)
        return 1
    print(dest.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())
