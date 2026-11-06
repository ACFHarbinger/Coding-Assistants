"""One directory level inside the owner's home, the repo, or the data dir."""

from __future__ import annotations

from pathlib import Path

from src.artlab.jobs import JobError
from src.desk.scope import allowed_path

_IMAGES = {".png", ".jpg", ".jpeg", ".webp"}


def browse(path_text: str) -> dict:
    path = Path.home().resolve() if not path_text else allowed_path(path_text)
    if not path.is_dir():
        raise JobError("not a directory", 404)
    directories = []
    images = []
    for child in sorted(path.iterdir(), key=lambda item: item.name.lower()):
        if child.name.startswith(".") or child.is_symlink():
            continue
        if child.is_dir():
            directories.append(child.name)
        elif child.is_file() and child.suffix.lower() in _IMAGES:
            images.append(child.name)
        if len(directories) >= 200 and len(images) >= 200:
            break
    return {"path": str(path), "directories": directories[:200], "images": images[:200]}
