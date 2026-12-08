"""Overseer-only, read-only server-side file browser for the dashboard pickers.

Lists names, sizes and mtimes only; never file contents. Routes (claimed in
dashboard/api.py, overseer-gated in server/handler.py): ``GET /fs/roots`` and
``GET /fs/list``.
"""

from __future__ import annotations

import getpass
import os
from pathlib import Path

from src.shared.errors import JobError

MAX_ENTRIES = 2000
_REFUSED = ("/proc", "/sys", "/dev")
KIND_EXT = {
    "video": {"mkv", "mp4", "webm", "avi", "mov", "m4v", "ogv", "ts", "wmv", "flv", "mpg", "mpeg"},
    "image": {"png", "jpg", "jpeg", "webp", "bmp", "gif", "tif", "tiff"},
}


def _kind_of(name: str) -> str:
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    for kind, exts in KIND_EXT.items():
        if ext in exts:
            return kind
    return "other"


def roots() -> dict:
    home = Path.home()
    out: list[dict] = []
    seen: set[str] = set()

    def add(label: str, path: Path) -> None:
        try:
            if not path.is_dir():
                return
            real = str(path.resolve())
        except OSError:
            return
        if real in seen:
            return
        seen.add(real)
        out.append({"label": label, "path": real})

    add("Home", home)
    add("Downloads/Data", home / "Downloads" / "Data")
    add("Downloads", home / "Downloads")
    add("Videos", home / "Videos")
    add("RoguePlay-Data", home / "RoguePlay-Data")
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001
        user = os.environ.get("USER", "")
    bases = [Path("/run/media") / user, Path("/media"), Path("/mnt")]
    for base in bases:
        try:
            children = sorted(base.iterdir(), key=lambda p: p.name.lower())
        except OSError:
            continue
        for child in children:
            add(f"{child.name} ({base})", child)
    return {"roots": out}


def listing(path: str, kinds: str = "any", hidden: bool = False) -> dict:
    if not path or not os.path.isabs(path):
        raise JobError("path must be absolute", 400)
    if kinds not in {"video", "image", "any"}:
        raise JobError("kinds must be video, image or any", 400)
    try:
        real = Path(path).resolve()
    except (OSError, RuntimeError):
        raise JobError("path not found", 404) from None
    text = str(real)
    if any(text == bad or text.startswith(bad + "/") for bad in _REFUSED):
        raise JobError("this location cannot be listed", 403)
    if not real.exists():
        raise JobError("path not found", 404)
    if not real.is_dir():
        raise JobError("path is a file, not a directory", 400)
    dirs: list[dict] = []
    files: list[dict] = []
    truncated = False
    try:
        with os.scandir(real) as it:
            for entry in it:
                name = entry.name
                if not hidden and name.startswith("."):
                    continue
                try:
                    if entry.is_dir():
                        dirs.append({"name": name})
                    elif entry.is_file():
                        kind = _kind_of(name)
                        if kinds != "any" and kind != kinds:
                            continue
                        st = entry.stat()
                        files.append({"name": name, "size": st.st_size,
                                      "mtime": st.st_mtime, "kind": kind})
                except OSError:
                    continue
    except PermissionError:
        raise JobError("permission denied", 403) from None
    dirs.sort(key=lambda d: (d["name"].lower(), d["name"]))
    files.sort(key=lambda f: (f["name"].lower(), f["name"]))
    if len(dirs) + len(files) > MAX_ENTRIES:
        truncated = True
        dirs = dirs[:MAX_ENTRIES]
        files = files[:MAX_ENTRIES - len(dirs)]
    parent = str(real.parent) if real.parent != real else None
    return {"path": text, "parent": parent, "dirs": dirs, "files": files, "truncated": truncated}
