"""Read-only browser for generated clips, stills and 3D assets, plus the owner's verdicts.

Three named roots, each one folder in the repo: ``clips`` (``temp/renders/clips``),
``concepts`` (``game/art/concepts``) and ``models`` (``temp/renders/models``). Nothing
outside a root is reachable, nothing is written to a root, and the only write is the
verdict log under the data dir. A verdict is the owner's call; the desk never makes one.

Environment overrides ``ROGUE_PLAY_MEDIA_CLIPS`` / ``_CONCEPTS`` / ``_MODELS`` point a
root somewhere else (tests, a second checkout).
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

from src.artlab.jobs import JobError, data_root, repo_root

_PART = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ ()-]{0,120}$")
_KINDS = {
    ".mp4": ("video", "video/mp4"),
    ".webm": ("video", "video/webm"),
    ".ogv": ("video", "video/ogg"),
    ".png": ("image", "image/png"),
    ".jpg": ("image", "image/jpeg"),
    ".jpeg": ("image", "image/jpeg"),
    ".webp": ("image", "image/webp"),
    ".glb": ("model", "model/gltf-binary"),
}
_MAX = 500
_VERDICTS = {"keep", "maybe", "reject"}
_RELATIVE = {
    "clips": ("temp", "renders", "clips"),
    "concepts": ("game", "art", "concepts"),
    "models": ("temp", "renders", "models"),
}


def roots() -> dict[str, Path]:
    out: dict[str, Path] = {}
    for name, parts in _RELATIVE.items():
        raw = os.environ.get(f"ROGUE_PLAY_MEDIA_{name.upper()}", "").strip()
        out[name] = (Path(raw).expanduser() if raw else repo_root().joinpath(*parts)).resolve()
    return out


def _root(name: str) -> Path:
    table = roots()
    if name not in table:
        raise JobError("unknown media root", 404)
    return table[name]


def _resolve(root_name: str, rel: str) -> Path:
    root = _root(root_name)
    parts = [p for p in (rel or "").split("/") if p]
    for part in parts:
        if not _PART.fullmatch(part):
            raise JobError("invalid media path")
    path = root.joinpath(*parts).resolve()
    if path != root and root not in path.parents:
        raise JobError("invalid media path")
    return path


def list_roots() -> dict:
    return {"roots": [{"id": name, "present": path.is_dir()} for name, path in roots().items()]}


def list_dir(root_name: str, rel: str) -> dict:
    path = _resolve(root_name, rel)
    if not path.exists() and not rel:
        return {"root": root_name, "path": "", "dirs": [], "files": [], "truncated": False}
    if not path.is_dir():
        raise JobError("unknown folder", 404)
    dirs: list[str] = []
    files: list[dict] = []
    for item in sorted(path.iterdir(), key=lambda p: p.name.lower()):
        if item.name.startswith(".") or item.is_symlink() or not _PART.fullmatch(item.name):
            continue
        if item.is_dir():
            dirs.append(item.name)
        elif item.is_file() and item.suffix.lower() in _KINDS:
            stat = item.stat()
            files.append({
                "name": item.name,
                "kind": _KINDS[item.suffix.lower()][0],
                "size": stat.st_size,
                "mtime": int(stat.st_mtime),
                "has_record": item.with_suffix(".take.json").is_file(),
            })
    base = "/".join(p for p in (rel or "").split("/") if p)
    return {"root": root_name, "path": base, "dirs": dirs, "files": files[:_MAX], "truncated": len(files) > _MAX}


def file_info(root_name: str, rel: str) -> tuple[Path, str]:
    path = _resolve(root_name, rel)
    kind = _KINDS.get(path.suffix.lower())
    if kind is None or not path.is_file() or path.is_symlink():
        raise JobError("unknown media file", 404)
    return path, kind[1]


def record(root_name: str, rel: str) -> dict:
    """The take record beside a clip, when there is one. Read as data, never executed."""
    path, _ = file_info(root_name, rel)
    sidecar = path.with_suffix(".take.json")
    out: dict = {"size": path.stat().st_size, "record": None}
    if sidecar.is_file() and sidecar.stat().st_size < 200_000:
        try:
            value = json.loads(sidecar.read_text(encoding="utf-8"))
            out["record"] = value if isinstance(value, dict) else None
        except (OSError, ValueError):
            out["record"] = None
    return out


def _log() -> Path:
    path = data_root() / "media" / "verdicts.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _read_log() -> list[dict]:
    path = _log()
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def latest_verdicts(root_name: str, rel_dir: str = "") -> dict:
    """Newest verdict per file, for one root (optionally one folder)."""
    _root(root_name)
    prefix = "/".join(p for p in (rel_dir or "").split("/") if p)
    latest: dict[str, dict] = {}
    for row in _read_log():
        if row.get("root") != root_name:
            continue
        rel = str(row.get("path") or "")
        if prefix and not rel.startswith(prefix + "/"):
            continue
        latest[rel] = row
    return {"root": root_name, "verdicts": latest}


def save_verdict(root_name: str, rel: str, verdict: str, note: str, watched_all: bool) -> dict:
    path, _ = file_info(root_name, rel)
    if verdict not in _VERDICTS:
        raise JobError("verdict must be keep, maybe or reject")
    if len(note) > 2000:
        raise JobError("note is too long")
    row = {
        "ts": int(time.time()),
        "root": root_name,
        "path": "/".join(p for p in rel.split("/") if p),
        "size": path.stat().st_size,
        "verdict": verdict,
        "watched_all": bool(watched_all),
        "note": note.strip(),
    }
    with _log().open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row
