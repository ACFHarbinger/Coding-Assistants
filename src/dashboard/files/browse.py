"""One directory level inside the overseer's home, the repo, or the data dir."""

from __future__ import annotations

from pathlib import Path

from src.dashboard.scope import allowed_path
from src.shared.errors import JobError

_IMAGES = {".png", ".jpg", ".jpeg", ".webp"}


def browse(path_text: str) -> dict:
    path = Path.home().resolve() if not path_text else allowed_path(path_text)
    if not path.is_dir():
        raise JobError("not a directory", 404)
    directories = []
    images = []
    for entry in sorted(path.iterdir(), key=lambda item: item.name.lower()):
        if entry.name.startswith(".") or entry.is_symlink():
            continue
        if entry.is_dir():
            directories.append(entry.name)
        elif entry.is_file() and entry.suffix.lower() in _IMAGES:
            images.append(entry.name)
        if len(directories) >= 200 and len(images) >= 200:
            break
    return {"path": str(path), "directories": directories[:200], "images": images[:200]}
