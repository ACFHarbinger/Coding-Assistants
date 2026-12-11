"""Read-only gallery of generated images under game/build/art_samples.

Shows folders and images only. It never serves PRIVATE or reviews folders (the blind
packs' mapping and picks) and never writes anything. File names can reveal which
variant made an image, so blind judging belongs in the Blind pairs screen.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from src.dashboard.files import worktrees
from src.dashboard.review.blind.pairs import packs_root
from src.shared.errors import JobError

_PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
_HIDDEN = {"PRIVATE", "reviews"}
_EXT = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
_MAX = 400


def _packs_override() -> bool:
    return bool(os.environ.get("ROGUE_PLAY_PACKS", "").strip())


def _root_for(worktree_id: str | None) -> Path:
    if _packs_override() or not worktree_id:
        return packs_root()
    return worktrees.path_for(worktree_id) / "game" / "build" / "art_samples"


def _resolve(rel: str, worktree_id: str | None = None) -> Path:
    root = _root_for(worktree_id).resolve()
    parts = [p for p in (rel or "").split("/") if p]
    for part in parts:
        if not _PART.fullmatch(part) or part in _HIDDEN:
            raise JobError("invalid gallery path")
    path = root.joinpath(*parts).resolve()
    if path != root and root not in path.parents:
        raise JobError("invalid gallery path")
    return path


def _list_one(rel: str, worktree_id: str | None) -> dict:
    path = _resolve(rel, worktree_id)
    if not path.is_dir():
        raise JobError("unknown folder", 404)
    dirs, images = [], []
    for item in sorted(path.iterdir(), key=lambda p: p.name):
        if item.name in _HIDDEN or item.name.startswith("."):
            continue
        if item.is_dir() and _PART.fullmatch(item.name):
            dirs.append(item.name)
        elif item.is_file() and item.suffix.lower() in _EXT and _PART.fullmatch(item.name):
            entry = {"name": item.name}
            if worktree_id:
                entry["worktree"] = worktree_id
            images.append(entry)
    base = "/".join(p for p in (rel or "").split("/") if p)
    return {"path": base, "dirs": dirs, "images": images[:_MAX], "truncated": len(images) > _MAX,
            "worktree": worktree_id}


def list_dir(rel: str, worktree_id: str | None = None) -> dict:
    if _packs_override() or worktree_id:
        return _list_one(rel, worktree_id)
    trees = worktrees.read_paths()
    if len(trees) <= 1:
        ident = trees[0][0] if trees else None
        return _list_one(rel, ident)
    dirs: list[str] = []
    images: list[dict] = []
    truncated = False
    seen_dirs: set[str] = set()
    for ident, _path in trees:
        try:
            one = _list_one(rel, ident)
        except JobError:
            if rel:
                continue
            continue
        for name in one["dirs"]:
            if name not in seen_dirs:
                seen_dirs.add(name)
                dirs.append(name)
        images.extend(one["images"])
        truncated = truncated or bool(one["truncated"])
    images = images[:_MAX]
    truncated = truncated or len(images) > _MAX
    base = "/".join(p for p in (rel or "").split("/") if p)
    return {"path": base, "dirs": dirs, "images": images, "truncated": truncated, "worktree": None}


def image_file(rel: str, worktree_id: str | None = None) -> tuple[bytes, str]:
    if not worktree_id and not _packs_override() and len(worktrees.read_paths()) > 1:
        raise JobError("worktree is required")
    path = _resolve(rel, worktree_id)
    if path.suffix.lower() not in _EXT or not path.is_file():
        raise JobError("unknown image", 404)
    return path.read_bytes(), _EXT[path.suffix.lower()]
