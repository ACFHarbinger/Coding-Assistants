"""Owner-folder import of Character 1 renders and the kohya snapshot export (§6.6, §7.3).

``import_folder`` walks an owner-approved folder of renders and builds §7.1
image rows: sha256 content address, pure-Python dHash, dimensions, and the
owner provenance block (``source_site: owner``, ``licence: owner``,
``author: owner``, ``adult_only: true``, ``content_tier``). Rows are written
through :meth:`catalog.db.Catalog.insert_image` — idempotent on sha256 — or
through an injected callback. The bytes stay in the owner folder;
``blob_path`` records where they were found.

Hash honesty (round rule: stdlib only, no new dependency):

- sha256 is exact over the file bytes.
- dHash is computed for real, but **PNG only**: the decoder is pure Python
  over zlib-inflated scanlines. There is no JPEG decoder in the stdlib, so
  JPEG contributes dimensions (parsed from the SOF marker) but no dHash.
- pHash has no stdlib implementation (DCT); it is a documented stub
  returning ``None`` until a pinned backend lands in
  ``configs/pipeline.lock.json``.

``export_snapshot`` writes the kohya tree — numbered images, ``.txt``
captions with the ``rp_<name>`` trigger first and count/gender tags kept,
``dataset_manifest.json`` in the §7.3 schema, and a regularisation folder
stub — inside a storage root, after the storage guard, and then runs the
dataset gate (:func:`run_dataset_gate`); a gate failure raises
:exc:`DatasetGateError` and refuses the snapshot. The 40–60 image target is
a warning, not a refusal.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import shutil
import struct
import uuid
import zlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pipeline.src.catalog import db
from pipeline.src.filter import banned_tags
from pipeline.src.storage import tiers as storage

IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp"})
SET_TARGET = (40, 60)
DEFAULT_TRIGGER = "rp_charlotte"  # Character 1 (§6.6); the desk passes the right trigger
REGULARISATION_NOTE = (
    "kohya regularisation images go in this folder (owner-supplied, one class "
    "folder per concept). They are not part of the identity set count and must "
    "pass the same dataset gate before training."
)


class DatasetImportError(ValueError):
    """The import or export input is malformed or breaks a §7 invariant."""


class DatasetGateError(DatasetImportError):
    """The pre-training dataset gate refused the snapshot; training must not start.

    The gate is an injected callable (or a subprocess) supplied by the caller;
    the historical ``check_dataset.py`` was removed in 2026-11 (#145) —
    :func:`run_dataset_gate` (the banned-tag rule) is the built-in gate, and
    this class keeps its role for the export path.
    """


@dataclass(frozen=True)
class ImportResult:
    folder: Path
    rows: tuple[dict, ...]          # §7.1 row dicts incl. tags and adult_only
    new: int                        # rows newly inserted into the catalog
    already_known: int              # rows the catalog already held (by sha256)
    duplicates: int                 # duplicate files inside one import run
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class SnapshotResult:
    out_dir: Path
    manifest_path: Path
    images: int
    manifest: tuple[dict, ...]      # dataset_manifest.json rows (§7.3 schema)
    gate_summary: str               # the pre-training gate pass line
    warnings: tuple[str, ...]


# --------------------------------------------------------------------------
# Image probing: sha256, dimensions, dHash
# --------------------------------------------------------------------------

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _png_gray(data: bytes) -> tuple[int, int, list[int]] | None:
    """Decode an 8-bit non-interlaced grayscale/RGB/RGBA PNG to a gray raster.

    Pure stdlib: IDAT chunks are zlib-inflated and scanlines unfiltered.
    Anything else (bit depth, colour type, interlace, corrupt stream) returns
    ``None`` rather than guessing.
    """
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    pos = 8
    idat = bytearray()
    width = height = colour = depth = interlace = None
    while pos + 8 <= len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        name = data[pos + 4:pos + 8]
        if pos + 12 + length > len(data):
            return None
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if name == b"IHDR":
            if length != 13:
                return None
            width, height, depth, colour, _comp, _filt, interlace = struct.unpack(
                ">IIBBBBB", chunk)
        elif name == b"IDAT":
            idat += chunk
        elif name == b"IEND":
            break
    if (width is None or depth != 8 or colour not in (0, 2, 6) or interlace != 0
            or not idat):
        return None
    channels = {0: 1, 2: 3, 6: 4}[colour]
    stride = width * channels
    try:
        raw = zlib.decompress(bytes(idat))
    except zlib.error:
        return None
    if len(raw) < (stride + 1) * height:
        return None
    raster = bytearray()
    prev = bytearray(stride)
    offset = 0
    for _y in range(height):
        filter_kind = raw[offset]
        offset += 1
        line = bytearray(raw[offset:offset + stride])
        offset += stride
        try:
            if filter_kind == 0:
                pass
            elif filter_kind == 1:  # Sub
                for i in range(channels, stride):
                    line[i] = (line[i] + line[i - channels]) & 0xFF
            elif filter_kind == 2:  # Up
                for i in range(stride):
                    line[i] = (line[i] + prev[i]) & 0xFF
            elif filter_kind == 3:  # Average
                for i in range(stride):
                    left = line[i - channels] if i >= channels else 0
                    line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
            elif filter_kind == 4:  # Paeth
                for i in range(stride):
                    a = line[i - channels] if i >= channels else 0
                    b = prev[i]
                    c = prev[i - channels] if i >= channels else 0
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                    line[i] = (line[i] + pred) & 0xFF
            else:
                return None
        except IndexError:
            return None
        raster += line
        prev = line
    gray: list[int] = []
    for y in range(height):
        base = y * stride
        for x in range(width):
            i = base + x * channels
            if channels == 1:
                gray.append(raster[i])
            else:
                gray.append((raster[i] * 299 + raster[i + 1] * 587
                             + raster[i + 2] * 114) // 1000)
    return width, height, gray


def _dhash(gray: Sequence[int], width: int, height: int) -> int:
    """64-bit difference hash over a 9x8 box-downsampled gray raster."""
    grid: list[list[int]] = []
    for cy in range(8):
        y0 = cy * height // 8
        y1 = max((cy + 1) * height // 8, y0 + 1)
        row: list[int] = []
        for cx in range(9):
            x0 = cx * width // 9
            x1 = max((cx + 1) * width // 9, x0 + 1)
            total = count = 0
            for y in range(y0, min(y1, height)):
                base = y * width
                for x in range(x0, min(x1, width)):
                    total += gray[base + x]
                    count += 1
            row.append(total // count if count else 0)
        grid.append(row)
    value = 0
    for row in grid:
        for left, right in itertools.pairwise(row):
            value = (value << 1) | int(left > right)
    return value


def _jpeg_dims(data: bytes) -> tuple[int, int] | None:
    """Parse JPEG dimensions from a SOF marker; no pixel decode in the stdlib."""
    if not data.startswith(b"\xff\xd8"):
        return None
    pos = 2
    sof = frozenset({0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                     0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF})
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            pos += 1
            continue
        marker = data[pos + 1]
        pos += 2
        if marker == 0x00 or marker == 0xFF or marker == 0xD8 or 0xD0 <= marker <= 0xD7:
            continue
        if pos + 2 > len(data):
            return None
        length = int.from_bytes(data[pos:pos + 2], "big")
        if marker in sof and pos + 7 <= len(data):
            height = int.from_bytes(data[pos + 3:pos + 5], "big")
            width = int.from_bytes(data[pos + 5:pos + 7], "big")
            return width, height
        pos += max(length, 2)
    return None


def probe_image(data: bytes) -> tuple[str | None, int | None, int | None, str | None]:
    """Return ``(mime, width, height, dhash_hex)`` for PNG/JPEG bytes.

    dHash is PNG-only (see module docstring); unsupported or undecodable
    input yields ``None`` fields instead of raising, so one bad file cannot
    stop an import.
    """
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        decoded = _png_gray(data)
        if decoded is None:
            return "image/png", None, None, None
        width, height, gray = decoded
        return "image/png", width, height, f"{_dhash(gray, width, height):016x}"
    if data.startswith(b"\xff\xd8"):
        dims = _jpeg_dims(data)
        width, height = dims if dims else (None, None)
        return "image/jpeg", width, height, None
    return None, None, None, None


# --------------------------------------------------------------------------
# Owner-folder import
# --------------------------------------------------------------------------

def _sidecar_caption(path: Path) -> str | None:
    sidecar = path.with_suffix(".txt")
    if not sidecar.is_file():
        return None
    text = sidecar.read_text(encoding="utf-8", errors="replace").strip()
    return text or None


def _owner_tags(caption: str | None) -> tuple[dict, ...]:
    if not caption:
        return ()
    return tuple(
        {"tag": tag, "category": "general", "confidence": None, "origin": "owner"}
        for tag in banned_tags.parse_tags(caption)
    )


def _target_warning(count: int, target: tuple[int, int]) -> str | None:
    low, high = target
    if count < low:
        return (f"identity set has {count} images; the target is {low}-{high} "
                "(warning only, not a refusal)")
    if count > high:
        return (f"identity set has {count} images; the target is {low}-{high} "
                "(warning only, not a refusal)")
    return None


def import_folder(
    folder: Path | str,
    *,
    catalog: db.Catalog | None = None,
    on_row: Callable[[Mapping], str] | None = None,
    content_tier: str = "T1",
    media_type: str = "generated",
    adult_only: bool = True,
    job_id: str | None = None,
    set_target: tuple[int, int] = SET_TARGET,
) -> ImportResult:
    """Import an owner-approved folder of renders into the catalog.

    Idempotent on sha256: re-importing the same folder adds no rows and
    returns the same image ids. Rows carry the §7.1 owner provenance block
    and are inserted through ``catalog.insert_image`` (a temp catalog in
    tests) or ``on_row``; when neither is given the production catalog at
    ``catalog.db.default_path()`` is opened. Bytes are not copied — the
    owner folder is the source of truth and ``blob_path`` records it.
    """
    folder = Path(folder)
    if not folder.is_dir():
        raise DatasetImportError(f"import folder not found: {folder}")
    if content_tier not in db.CONTENT_TIERS:
        raise DatasetImportError(
            f"content_tier must be one of {sorted(db.CONTENT_TIERS)}, got {content_tier!r}")
    if media_type not in db.MEDIA_TYPES:
        raise DatasetImportError(
            f"media_type must be one of {sorted(db.MEDIA_TYPES)}, got {media_type!r}")
    if catalog is None and on_row is not None:
        insert = on_row
        before = None
    else:
        if catalog is None:
            catalog = db.connect(db.default_path())
        insert = catalog.insert_image
        before = catalog.stats()["images"]

    images = sorted(
        path for path in folder.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )
    rows: list[dict] = []
    warnings: list[str] = []
    by_sha: dict[str, dict] = {}
    duplicates = 0
    for path in images:
        data = path.read_bytes()
        sha256 = sha256_bytes(data)
        if sha256 in by_sha:
            duplicates += 1
            continue
        mime, width, height, dhash = probe_image(data)
        caption = _sidecar_caption(path)
        row: dict = {
            "id": str(uuid.uuid4()),
            "sha256": sha256,
            "phash": None,  # documented stub: no DCT in the stdlib (module docstring)
            "dhash": dhash,
            "width": width,
            "height": height,
            "mime": mime,
            "bytes": len(data),
            "media_type": media_type,
            "source_site": "owner",
            "source_url": None,
            "source_post_id": None,
            "artist": "owner",
            "author": "owner",
            "copyright": None,
            "licence": "owner",
            "site_score": None,
            "site_rating": None,
            "content_tier": content_tier,
            "review_state": "kept",
            "adult_review": {
                "state": "passed",
                "at": datetime.now(UTC).isoformat(),
                "by": "owner",
                "notes": "owner folder import",
            },
            "owner_rating": None,
            "aesthetic_waifu_v3": None,
            "aesthetic_v25": None,
            "caption": caption,
            "caption_origin": "owner" if caption else None,
            "embeddings": None,
            "parent_video_id": None,
            "t_start": None,
            "t_end": None,
            "storage_tier": None,  # bytes stay in the owner folder (module docstring)
            "blob_path": str(path),
            "age_signal": None,
            "filter_version": None,
            "created_at": datetime.now(UTC).isoformat(),
            "ingested_by_job": job_id,
            "adult_only": adult_only,
            "tags": _owner_tags(caption),
        }
        final_tags = [t["tag"] for t in row.get("tags") or ()]
        hit = banned_tags.check(final_tags)
        if hit is not None:
            ref = f"owner:{sha256[:12]}"
            banned_tags.log_hit(source="owner", item=ref, line=hit)
            warnings.append(f"skipped {path.name}: banned tag at deny line {hit}")
            continue
        row["id"] = str(insert(row))
        by_sha[sha256] = row
        rows.append(row)

    if before is not None and catalog is not None:
        new = catalog.stats()["images"] - before
        already_known = len(rows) - new
    else:
        new = len(rows)
        already_known = 0
    if warning := _target_warning(len(rows), set_target):
        warnings.append(warning)
    return ImportResult(
        folder=folder,
        rows=tuple(rows),
        new=new,
        already_known=already_known,
        duplicates=duplicates,
        warnings=tuple(warnings),
    )


# --------------------------------------------------------------------------
# Kohya snapshot export with the dataset gate
# --------------------------------------------------------------------------

def build_caption(row: Mapping, trigger: str) -> str:
    """``trigger`` first, then the row's caption/site tags; count tags kept."""
    normalized_trigger = banned_tags.normalize(trigger)
    tokens = [trigger]
    for tag in banned_tags.parse_tags(str(row.get("caption") or "")):
        if tag != normalized_trigger and tag not in tokens:
            tokens.append(tag)
    for item in row.get("tags") or ():
        tag = banned_tags.normalize((item or {}).get("tag"))
        if tag and tag != normalized_trigger and tag not in tokens:
            tokens.append(tag)
    return ", ".join(tokens)


def run_dataset_gate(out_dir: Path, manifest_path: Path) -> str:
    """The dataset gate: the banned-tag rule over every row's final tags.

    Kohya captions are tag serializations, so they are parsed as tags. Returns
    "" on pass, or a refusal message.
    """
    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    for index, row in enumerate(manifest):
        tags = banned_tags.parse_tags(row.get("caption") or "")
        for item in row.get("tags") or ():
            tag = banned_tags.normalize((item or {}).get("tag"))
            if tag and tag not in tags:
                tags.append(tag)
        hit = banned_tags.check(tags)
        if hit is not None:
            return f"row {index + 1} ({row.get('file')}): banned tag at deny line {hit}"
    return ""


def _snapshot_provenance(row: Mapping, index: int) -> dict:
    """Export recorded evidence without substituting owner claims."""
    source = row.get("source_url") or row.get("source_site")
    fields = {"source": source, "licence": row.get("licence"), "author": row.get("author")}
    for field, value in fields.items():
        if not isinstance(value, str) or not value.strip():
            raise DatasetGateError(f"row {index} lacks explicit {field}")
    if row.get("adult_only") is not True:
        raise DatasetGateError(f"row {index} must explicitly confirm adult_only: true")
    review = row.get("adult_review")
    if (row.get("review_state") == "needs_adult_review"
            or review is not None and (not isinstance(review, Mapping) or review.get("state") != "passed")):
        raise DatasetGateError(f"row {index} has no passed adult review")
    return {**fields, "artist": row.get("artist"), "adult_only": row["adult_only"]}


def export_snapshot(
    rows: Sequence[Mapping],
    out_dir: Path | str,
    trigger: str = DEFAULT_TRIGGER,
    *,
    cfg: Mapping | None = None,
    statvfs: Callable[[Path | str], object] | None = None,
    gate: Callable[[Path, Path], str] | None = None,
    set_target: tuple[int, int] = SET_TARGET,
) -> SnapshotResult:
    """Write the kohya tree for ``rows`` and refuse unless the dataset gate passes.

    ``out_dir`` must resolve inside a configured storage root; the storage
    guard runs before anything is written. The destination must not exist;
    failures remove only this call's new tree. Rows must supply provenance and
    literal adult-only confirmation; pending reviews cannot be exported.
    The tree is numbered images with
    ``.txt`` captions (trigger first, count tags kept), the §7.3
    ``dataset_manifest.json``, and a ``regularisation/`` stub folder. The
    gate is ``check_dataset.py`` as a subprocess (or an injected callable
    returning violation text); a non-empty result raises
    :exc:`DatasetGateError`. A 40–60 image count outside the target adds a
    warning, never a refusal.
    """
    rows = [dict(row) for row in rows]
    if not rows:
        raise DatasetImportError("nothing to export: rows is empty")
    trigger = trigger.strip()
    if not trigger.startswith("rp_") or "," in trigger or "\n" in trigger:
        raise DatasetImportError(
            f"trigger must look like rp_<name> with no commas, got {trigger!r}")

    requested = Path(out_dir).expanduser()
    if requested.exists() or requested.is_symlink():
        raise DatasetImportError(f"snapshot destination already exists: {requested}")
    provenance = [_snapshot_provenance(row, index) for index, row in enumerate(rows, start=1)]
    roots = storage.resolve_roots(cfg)
    tier, out = storage.assert_within_any_root(requested, roots)
    needed_gb = 0.0
    for row in rows:
        blob = row.get("blob_path")
        size = row.get("bytes")
        if size is None and blob:
            size = Path(str(blob)).stat().st_size
        needed_gb += (int(size or 0) + 256) / storage.BYTES_PER_GB
    storage.guard(tier, needed_gb, cfg, statvfs=statvfs)
    try:
        out.mkdir(parents=True, exist_ok=False)
    except FileExistsError as exc:
        raise DatasetImportError(f"snapshot destination already exists: {out}") from exc

    try:
        manifest_rows: list[dict] = []
        for index, row in enumerate(rows, start=1):
            blob = Path(str(row.get("blob_path") or ""))
            if not blob.is_file():
                raise DatasetImportError(f"row {index} has no readable blob_path: {blob!r}")
            suffix = blob.suffix.lower() if blob.suffix.lower() in IMAGE_SUFFIXES else ".png"
            name = f"{index:04d}{suffix}"
            shutil.copyfile(blob, out / name)
            caption_name = f"{index:04d}.txt"
            (out / caption_name).write_text(build_caption(row, trigger) + "\n",
                                            encoding="utf-8")
            manifest_rows.append({
                "file": name,
                **provenance[index - 1],
                "content_tier": row.get("content_tier"),
                "image_id": str(row.get("id") or ""),
                "caption_file": caption_name,
            })
        manifest_path = out / "dataset_manifest.json"
        manifest_path.write_text(json.dumps(manifest_rows, indent=2) + "\n", encoding="utf-8")
        reg_dir = out / "regularisation"
        reg_dir.mkdir(exist_ok=True)
        (reg_dir / "README.txt").write_text(REGULARISATION_NOTE + "\n", encoding="utf-8")

        violations = (gate or run_dataset_gate)(out, manifest_path)
        if violations:
            raise DatasetGateError(f"dataset gate refused the snapshot:\n{violations}")
    except BaseException:
        # Only this call's newly created directory is removed on refusal/failure.
        shutil.rmtree(out)
        raise

    warnings: list[str] = []
    if warning := _target_warning(len(rows), set_target):
        warnings.append(warning)
    return SnapshotResult(
        out_dir=out,
        manifest_path=manifest_path,
        images=len(rows),
        manifest=tuple(manifest_rows),
        gate_summary=(f"dataset gate: PASS ({len(rows)} images, captions and "
                      "licence rows screened)"),
        warnings=tuple(warnings),
    )
