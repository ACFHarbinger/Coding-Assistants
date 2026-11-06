"""Curation sets. Files move between inbox, kept, and rejected. Nothing is deleted."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import threading
import uuid
from datetime import datetime, timezone

from src.artlab.artgate import screen_prompt
from src.artlab.jobs import JobError, data_root
from src.artlab.png_edit import crop, decode_png, encode_png, rotate
from src.desk.scope import denied_in_text

_LOCK = threading.Lock()
_SET = re.compile(r"^[a-z0-9][a-z0-9-]{0,48}$")
_IMAGE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,64}\.png$")
_BUCKETS = ("inbox", "kept", "rejected")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _root():
    path = data_root() / "desk" / "sets"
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
        return {"caption": "", "tags": [], "sha256": "", "width": None, "height": None, "owner_rating": None}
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
        "owner_rating": meta.get("owner_rating"),
    }


def list_sets() -> list[dict]:
    found = []
    with _LOCK:
        for child in sorted(_root().iterdir()):
            record_path = child / "set.json"
            if not _SET.fullmatch(child.name) or not record_path.is_file():
                continue
            record = json.loads(record_path.read_text(encoding="utf-8"))
            counts = {bucket: len(list((child / bucket).glob("*.png"))) if (child / bucket).is_dir() else 0 for bucket in _BUCKETS}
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
                "owner_rating": None,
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
    refusal = screen_prompt(text)
    if refusal:
        raise JobError(refusal, 422)
    denied = denied_in_text(text)
    if denied:
        raise JobError("caption hits the training deny list", 422)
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
        if screen_prompt(tag) or denied_in_text(tag):
            raise JobError("a tag is outside the T0 pipeline", 422)
        clean.append(tag.strip())
    with _LOCK:
        folder = _folder(set_id)
        bucket, _path = _find(folder, image)
        meta = _load_meta(folder, image)
        meta["tags"] = clean
        _save_meta(folder, image, meta)
        return _public_image(folder, image, bucket)


def rate_image(set_id: str, image: str, owner_rating: object) -> dict:
    image = _check_name(image)
    if isinstance(owner_rating, bool) or not isinstance(owner_rating, int) or not 1 <= owner_rating <= 5:
        raise JobError("owner rating must be an integer from 1 to 5")
    with _LOCK:
        folder = _folder(set_id)
        bucket, _path = _find(folder, image)
        meta = _load_meta(folder, image)
        meta["owner_rating"] = owner_rating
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
                for term in denied_in_text(caption):
                    found.append({"image": path.name, "bucket": bucket, "code": "denied_tag", "message": f"deny list hit: {term}"})
                if screen_prompt(caption):
                    found.append({"image": path.name, "bucket": bucket, "code": "t0", "message": "caption is outside the T0 pipeline"})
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
            if screen_prompt(caption) or denied_in_text(caption):
                raise JobError(f"{path.name} caption is outside the pipeline", 422)
            staged.append((path, caption))
        ready = data_root() / "desk" / "ready" / set_id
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
            rows = [
                {"file": name, "source": "owner", "licence": "owner", "adult_only": True, "author": "owner"}
                for name in files
            ]
            (ready / "dataset_manifest.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
            wrote_manifest = True
        return {"ready_dir": str(ready), "files": files, "training_manifest": wrote_manifest}
