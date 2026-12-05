"""Shape checks for the Tauri config and capability files that ship in git.

The generated desktop schema under src-tauri/gen/ is not in git, so a
`$schema` path that points there is skipped. Icon paths must exist.
"""

from __future__ import annotations

import json
from pathlib import Path


def _load(path: Path) -> tuple[object | None, str | None]:
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except json.JSONDecodeError as exc:
        return None, f"{path}: invalid JSON ({exc})"


def check(root: Path) -> list[str]:
    errors: list[str] = []
    conf_path = root / "src-tauri" / "tauri.conf.json"
    conf, err = _load(conf_path)
    if err:
        return [err]
    if not isinstance(conf, dict):
        return [f"{conf_path}: expected an object"]
    for key in ("productName", "identifier"):
        if not isinstance(conf.get(key), str) or not conf[key].strip():
            errors.append(f"tauri.conf.json: `{key}` must be a non-empty string")
    build = conf.get("build")
    if not isinstance(build, dict) or not isinstance(build.get("frontendDist"), str):
        errors.append("tauri.conf.json: `build.frontendDist` must be a string")
    bundle = conf.get("bundle")
    icons = bundle.get("icon") if isinstance(bundle, dict) else None
    if not isinstance(icons, list) or not icons:
        errors.append("tauri.conf.json: `bundle.icon` must be a non-empty list")
    else:
        for icon in icons:
            if not isinstance(icon, str):
                errors.append(f"tauri.conf.json: icon entry is not a string: {icon!r}")
                continue
            if not (root / "src-tauri" / icon).is_file():
                errors.append(f"tauri.conf.json: icon file is missing: {icon}")

    cap_dir = root / "src-tauri" / "capabilities"
    caps = sorted(cap_dir.glob("*.json"))
    if not caps:
        errors.append("src-tauri/capabilities: no capability JSON files")
    for path in caps:
        data, err = _load(path)
        if err:
            errors.append(err)
            continue
        if not isinstance(data, dict):
            errors.append(f"{path.name}: expected an object")
            continue
        if not isinstance(data.get("identifier"), str) or not data["identifier"].strip():
            errors.append(f"{path.name}: `identifier` must be a non-empty string")
        windows = data.get("windows")
        permissions = data.get("permissions")
        if not isinstance(windows, list) or not all(isinstance(item, str) and item for item in windows):
            errors.append(f"{path.name}: `windows` must be a non-empty list of strings")
        if not isinstance(permissions, list) or not all(
            isinstance(item, str) and item for item in permissions
        ):
            errors.append(f"{path.name}: `permissions` must be a non-empty list of strings")
    return errors
