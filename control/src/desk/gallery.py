"""Read-only gallery of generated images under game/build/art_samples.

Shows folders and images only. It never serves PRIVATE or reviews folders (the blind
packs' mapping and picks) and never writes anything. File names can reveal which
variant made an image, so blind judging belongs in the Blind pairs screen.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.artlab.jobs import JobError
from src.desk.blind import packs_root

_PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
_HIDDEN = {"PRIVATE", "reviews"}
_EXT = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
_MAX = 400


def _resolve(rel: str) -> Path:
    root = packs_root()
    parts = [p for p in (rel or "").split("/") if p]
    for part in parts:
        if not _PART.fullmatch(part) or part in _HIDDEN:
            raise JobError("invalid gallery path")
    path = root.joinpath(*parts).resolve()
    if path != root and root not in path.parents:
        raise JobError("invalid gallery path")
    return path


def list_dir(rel: str) -> dict:
    path = _resolve(rel)
    if not path.is_dir():
        raise JobError("unknown folder", 404)
    dirs, images = [], []
    for item in sorted(path.iterdir(), key=lambda p: p.name):
        if item.name in _HIDDEN or item.name.startswith("."):
            continue
        if item.is_dir() and _PART.fullmatch(item.name):
            dirs.append(item.name)
        elif item.is_file() and item.suffix.lower() in _EXT and _PART.fullmatch(item.name):
            images.append(item.name)
    base = "/".join(p for p in (rel or "").split("/") if p)
    return {"path": base, "dirs": dirs, "images": images[:_MAX], "truncated": len(images) > _MAX}


def image_file(rel: str) -> tuple[bytes, str]:
    path = _resolve(rel)
    if path.suffix.lower() not in _EXT or not path.is_file():
        raise JobError("unknown image", 404)
    return path.read_bytes(), _EXT[path.suffix.lower()]
