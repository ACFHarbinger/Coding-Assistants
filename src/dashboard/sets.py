"""Curation sets. Files move between inbox, kept, and rejected. Nothing is deleted."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from datetime import datetime, timezone

from src.artlab.jobs import JobError, data_root, repo_root
from src.artlab.png_edit import crop, decode_png, encode_png, rotate

_LOCK = threading.Lock()
_SET = re.compile(r"^[a-z0-9][a-z0-9-]{0,48}$")
_IMAGE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,64}\.png$")
_BUCKETS = ("inbox", "kept", "rejected")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _root():
    path = data_root() / "dashboard" / "sets"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _folder(set_id: str):
    if not _SET.fullmatch(set_id or ""):
        raise JobError("unknown set", 404)
    folder = (_root() / set_id).resolve()
    if folder.parent != _root().resolve():
        raise JobError("unknown set", 404)
    if not (folder / "set.json").is_file():
        raise JobError("unknown set", 404)
    return folder


def _slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:40] or "set"


def _check_name(image: str) -> str:
    if not isinstance(image, str) or not _IMAGE.fullmatch(image):
        raise JobError("image name is not a png token")
    return image


def _meta_path(folder, image: str):
    return folder / "meta" / f"{image[:-4]}.json"


def _load_meta(folder, image: str) -> dict:
    path = _meta_path(folder, image)
    if not path.is_file():
        return {"caption": "", "tags": [], "sha256": "", "width": None, "height": None, "overseer_rating": None}
    return json.loads(path.read_text(encoding="utf-8"))


def _save_meta(folder, image: str, meta: dict) -> None:
    path = _meta_path(folder, image)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def _find(folder, image: str) -> tuple[str, object]:
    for bucket in _BUCKETS:
        path = folder / bucket / image
        if path.is_file():
            return bucket, path
    raise JobError("unknown image", 404)


def _public_image(folder, image: str, bucket: str) -> dict:
    meta = _load_meta(folder, image)
    return {
        "name": image,
        "bucket": bucket,
        "caption": meta.get("caption") or "",
        "tags": list(meta.get("tags") or []),
        "width": meta.get("width"),
        "height": meta.get("height"),
        "sha256": meta.get("sha256") or "",
        "overseer_rating": meta.get("overseer_rating"),
    }


def list_sets() -> list[dict]:
    found = []
    with _LOCK:
        for entry in sorted(_root().iterdir()):
            record_path = entry / "set.json"
            if not _SET.fullmatch(entry.name) or not record_path.is_file():
                continue
            record = json.loads(record_path.read_text(encoding="utf-8"))
            counts = {bucket: len(list((entry / bucket).glob("*.png"))) if (entry / bucket).is_dir() else 0 for bucket in _BUCKETS}
            found.append({"id": record["id"], "name": record["name"], "created": record["created"], "counts": counts})
    return found


def create_set(name: str) -> dict:
    if not isinstance(name, str) or not name.strip() or len(name) > 48:
        raise JobError("set name is empty")
    base = _slug(name)
    with _LOCK:
        set_id = base
        counter = 2
        while (_root() / set_id).exists():
            set_id = f"{base}-{counter}"
            counter += 1
            if not _SET.fullmatch(set_id):
                set_id = uuid.uuid4().hex[:12]
                break
        folder = _root() / set_id
        for bucket in _BUCKETS:
            (folder / bucket).mkdir(parents=True)
        (folder / "meta").mkdir()
        record = {"id": set_id, "name": name.strip(), "created": _now()}
        (folder / "set.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


def get_set(set_id: str) -> dict:
    with _LOCK:
        folder = _folder(set_id)
        record = json.loads((folder / "set.json").read_text(encoding="utf-8"))
        images = []
        for bucket in _BUCKETS:
            for path in sorted((folder / bucket).glob("*.png")):
                if _IMAGE.fullmatch(path.name):
                    images.append(_public_image(folder, path.name, bucket))
        record["images"] = images
        return record


def add_image(set_id: str, data: bytes, name: str | None = None) -> dict:
    try:
        width, height, _bpp, _rows = decode_png(data)
    except ValueError as exc:
        raise JobError(str(exc)) from exc
    image = _check_name(name) if name else f"img-{uuid.uuid4().hex[:8]}.png"
    with _LOCK:
        folder = _folder(set_id)
        for bucket in _BUCKETS:
            if (folder / bucket / image).exists():
                raise JobError("an image with that name is already in the set")
        (folder / "inbox" / image).write_bytes(data)
        _save_meta(
            folder,
            image,
            {
                "caption": "",
                "tags": [],
                "sha256": hashlib.sha256(data).hexdigest(),
                "width": width,
                "height": height,
                "overseer_rating": None,
            },
        )
        return _public_image(folder, image, "inbox")


def image_bytes(set_id: str, image: str, bucket: str) -> bytes:
    image = _check_name(image)
    if bucket not in _BUCKETS:
        raise JobError("unknown bucket")
    with _LOCK:
        path = _folder(set_id) / bucket / image
        if not path.is_file():
            raise JobError("unknown image", 404)
        return path.read_bytes()


def move_image(set_id: str, image: str, destination: str) -> dict:
    image = _check_name(image)
    if destination not in _BUCKETS:
        raise JobError("unknown bucket")
    with _LOCK:
        folder = _folder(set_id)
        bucket, path = _find(folder, image)
        target = folder / destination / image
        if bucket != destination:
            if target.exists():
                raise JobError("an image with that name is already in the set")
            shutil.move(path, target)
        return _public_image(folder, image, destination)


def set_caption(set_id: str, image: str, text: str) -> dict:
    image = _check_name(image)
    if not isinstance(text, str) or len(text) > 4000:
        raise JobError("caption is too long")
    with _LOCK:
        folder = _folder(set_id)
        bucket, _path = _find(folder, image)
        meta = _load_meta(folder, image)
        meta["caption"] = text
        _save_meta(folder, image, meta)
        return _public_image(folder, image, bucket)


def set_tags(set_id: str, image: str, tags: object) -> dict:
    image = _check_name(image)
    if not isinstance(tags, list) or len(tags) > 40:
        raise JobError("tags must be a short list")
    clean = []
    for tag in tags:
        if not isinstance(tag, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,32}", tag):
            raise JobError("a tag is not a short token")
        clean.append(tag.strip())
    with _LOCK:
        folder = _folder(set_id)
        bucket, _path = _find(folder, image)
        meta = _load_meta(folder, image)
        meta["tags"] = clean
        _save_meta(folder, image, meta)
        return _public_image(folder, image, bucket)


def rate_image(set_id: str, image: str, overseer_rating: object) -> dict:
    image = _check_name(image)
    if isinstance(overseer_rating, bool) or not isinstance(overseer_rating, int) or not 1 <= overseer_rating <= 5:
        raise JobError("overseer rating must be an integer from 1 to 5")
    with _LOCK:
        folder = _folder(set_id)
        bucket, _path = _find(folder, image)
        meta = _load_meta(folder, image)
        meta["overseer_rating"] = overseer_rating
        _save_meta(folder, image, meta)
        return _public_image(folder, image, bucket)


def edit_image(set_id: str, image: str, bucket: str, *, x=None, y=None, w=None, h=None, rotate_degrees=None) -> dict:
    image = _check_name(image)
    if bucket not in _BUCKETS:
        raise JobError("unknown bucket")
    wants_crop = any(value is not None for value in (x, y, w, h))
    if wants_crop and any(value is None for value in (x, y, w, h)):
        raise JobError("crop needs x, y, w, and h")
    if not wants_crop and rotate_degrees is None:
        raise JobError("edit needs a crop or a rotation")
    with _LOCK:
        folder = _folder(set_id)
        path = folder / bucket / image
        if not path.is_file():
            raise JobError("unknown image", 404)
        original = folder / "meta" / f"{image[:-4]}.original.png"
        if not original.is_file():
            original.write_bytes(path.read_bytes())
        try:
            width, height, bpp, rows = decode_png(path.read_bytes())
            if wants_crop:
                width, height, rows = crop(width, height, bpp, rows, int(x), int(y), int(w), int(h))
            if rotate_degrees is not None:
                width, height, rows = rotate(width, height, bpp, rows, int(rotate_degrees))
            encoded = encode_png(width, height, bpp, rows)
        except (ValueError, TypeError) as exc:
            raise JobError(str(exc)) from exc
        path.write_bytes(encoded)
        meta = _load_meta(folder, image)
        meta.update({"sha256": hashlib.sha256(encoded).hexdigest(), "width": width, "height": height})
        _save_meta(folder, image, meta)
        return _public_image(folder, image, bucket)


def undo_image(set_id: str, image: str, bucket: str) -> dict:
    image = _check_name(image)
    if bucket not in _BUCKETS:
        raise JobError("unknown bucket")
    with _LOCK:
        folder = _folder(set_id)
        path = folder / bucket / image
        original = folder / "meta" / f"{image[:-4]}.original.png"
        if not path.is_file() or not original.is_file():
            raise JobError("image has no original", 404)
        data = original.read_bytes()
        path.write_bytes(data)
        width, height, _bpp, _rows = decode_png(data)
        meta = _load_meta(folder, image)
        meta.update({"sha256": hashlib.sha256(data).hexdigest(), "width": width, "height": height})
        _save_meta(folder, image, meta)
        return _public_image(folder, image, bucket)


def warnings(set_id: str) -> dict:
    with _LOCK:
        folder = _folder(set_id)
        found = []
        digests: dict[str, str] = {}
        for bucket in _BUCKETS:
            for path in sorted((folder / bucket).glob("*.png")):
                meta = _load_meta(folder, path.name)
                caption = str(meta.get("caption") or "")
                if not caption.strip():
                    found.append({"image": path.name, "bucket": bucket, "code": "missing_caption", "message": "caption is empty"})
                digest = str(meta.get("sha256") or "")
                if digest and digest in digests:
                    found.append({"image": path.name, "bucket": bucket, "code": "duplicate", "message": f"same pixels as {digests[digest]}"})
                elif digest:
                    digests[digest] = path.name
                width = meta.get("width") or 0
                height = meta.get("height") or 0
                if isinstance(width, int) and isinstance(height, int) and min(width, height) < 256:
                    found.append({"image": path.name, "bucket": bucket, "code": "short_side", "message": "short side is under 256"})
        return {"warnings": found}


def diversity(set_id: str) -> dict:
    with _LOCK:
        folder = _folder(set_id)
        buckets = {bucket: 0 for bucket in _BUCKETS}
        tags: dict[str, int] = {}
        digests = set()
        images = 0
        for bucket in _BUCKETS:
            for path in (folder / bucket).glob("*.png"):
                buckets[bucket] += 1
                images += 1
                meta = _load_meta(folder, path.name)
                if meta.get("sha256"):
                    digests.add(meta["sha256"])
                for tag in meta.get("tags") or []:
                    tags[str(tag)] = tags.get(str(tag), 0) + 1
        return {"buckets": buckets, "tags": tags, "unique_sha": len(digests), "images": images}


def _training_rows(files: list[str]) -> list[dict]:
    return [
        {
            "file": name,
            "source": "overseer",
            "licence": "overseer",
            "adult_only": True,
            "author": "overseer",
        }
        for name in files
    ]


def _promote_payload_bytes(staged: list[tuple], *, adult_confirmed: bool) -> int:
    """Bytes the ready-dir copy will add: image, caption, and optional manifest."""
    total = 0
    files: list[str] = []
    for path, caption in staged:
        total += path.stat().st_size
        total += len((caption + "\n").encode("utf-8"))
        files.append(path.name)
    if adult_confirmed:
        total += len((json.dumps(_training_rows(files), indent=2) + "\n").encode("utf-8"))
    return total


def _enforce_storage_guard(needed_bytes: int) -> None:
    """Refuse the copy when the hot-tier storage guard says no (#60).

    The control API does not import the pipeline package. The check runs in a
    short subprocess, the same boundary the catalog broker uses, and a tripped
    guard becomes HTTP 409. Any other failure refuses the copy as well.
    """
    if needed_bytes < 0:
        raise JobError("storage guard needed a negative size")
    script = (
        "import sys\n"
        "from pipeline.src.storage.tiers import BYTES_PER_GB, StorageGuardError, guard\n"
        "needed = int(sys.argv[1]) / BYTES_PER_GB\n"
        "try:\n"
        "    guard('hot', needed)\n"
        "except StorageGuardError as exc:\n"
        "    sys.stderr.write(str(exc))\n"
        "    raise SystemExit(3)\n"
    )
    root = str(repo_root())
    env = os.environ.copy()
    previous = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = root if not previous else root + os.pathsep + previous
    try:
        proc = subprocess.run(
            [sys.executable, "-c", script, str(int(needed_bytes))],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise JobError("storage guard could not be checked", 503) from exc
    if proc.returncode == 0:
        return
    if proc.returncode == 3:
        message = (proc.stderr or "storage guard tripped").strip()
        raise JobError(message[:500], 409)
    raise JobError("storage guard could not be checked", 503)


def promote(set_id: str, *, adult_confirmed: bool = False) -> dict:
    with _LOCK:
        folder = _folder(set_id)
        kept = sorted((folder / "kept").glob("*.png"))
        if not kept:
            raise JobError("nothing kept to promote")
        staged = []
        for path in kept:
            meta = _load_meta(folder, path.name)
            caption = str(meta.get("caption") or "")
            if not caption.strip():
                raise JobError(f"{path.name} has no caption")
            staged.append((path, caption))
        needed = _promote_payload_bytes(staged, adult_confirmed=adult_confirmed)
        _enforce_storage_guard(needed)
        ready = data_root() / "dashboard" / "ready" / set_id
        if ready.exists():
            shutil.rmtree(ready)
        ready.mkdir(parents=True)
        files = []
        for path, caption in staged:
            shutil.copy2(path, ready / path.name)
            (ready / f"{path.stem}.txt").write_text(caption + "\n", encoding="utf-8")
            files.append(path.name)
        wrote_manifest = False
        if adult_confirmed:
            body = json.dumps(_training_rows(files), indent=2) + "\n"
            (ready / "dataset_manifest.json").write_text(body, encoding="utf-8")
            wrote_manifest = True
        return {"ready_dir": str(ready), "files": files, "training_manifest": wrote_manifest}
