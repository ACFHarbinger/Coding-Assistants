"""Bench Lab: read ``pipeline.benchmark`` run folders (``run_meta.json`` schema
``rp-benchmark-run@1``) for the Research runs list, lineage and the compare view.

A benchmark run lives in the same runs root as the style-lab runs
(``ROGUE_PLAY_RESEARCH_RUNS``). It writes ``score_<split>_<tier>.json`` (any split and
tier), and its parent is the run whose config was passed as ``--base-config``.

The compare view also works for older style-lab runs: their shots come from the
``images/`` file names and their OG frames from ``research_runs.og_frames()``.

Images are served by name only. The client never sends a path: a generated image is a
``.png`` file name inside the run's image folder; an OG frame is looked up from the run's
own ``og_ref`` for a shot and must sit under ``ROGUE_PLAY_REF_FRAMES`` in
``<split>/<tier>/``. Nothing under ``generation/benchmark/keys/`` (or any ``*KEY*`` file)
is ever read or served here.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

from common.paths import repo_root

from src.core.records import NotServable, read_bundle_file
from src.dashboard.research import runs as rr
from src.shared.errors import JobError

SCHEMA = "rp-benchmark-run@1"
SCALARS = ("composite_score", "dino_style_cos", "dino_cos", "siglip_cos", "dino_style_mmd2",
           "dino_mmd2", "siglip_mmd2", "cel_low_zdist")
PER_IMAGE = ("dino_style_cos", "dino_cos", "siglip_cos")
_SCORE = re.compile(r"^score_([a-z0-9]+)_(t1|t2|all)\.json$")
_OG_REF = re.compile(r"^(dev|eval|heldout|test|e1_candidates)/(t1|t2)/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.(?:png|jpg|jpeg|webp)$")
_PNG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,159}\.(?:png|jpg|jpeg|webp)$")
_SHOT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_SEED_FILE = re.compile(r"^(?P<shot>.+)_s(?P<seed>\d{1,9})\.(?:png|jpg|jpeg|webp)$")


def _finite(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _no_symlinks(path: Path, root: Path) -> bool:
    """True when ``path`` and every component up to ``root`` is non-symlinked and inside ``root``."""
    if not rr._inside(path, root):
        return False
    cur = path
    root_resolved = root.resolve()
    while True:
        if cur.is_symlink():
            return False
        if cur == root or cur.resolve() == root_resolved:
            break
        if cur.parent == cur:
            return False
        cur = cur.parent
    return "key" not in path.resolve().name.lower()


def _valid_og_ref(ref: object) -> bool:
    if not (isinstance(ref, str) and ".." not in ref and "key" not in ref.lower() and _OG_REF.fullmatch(ref)):
        return False
    ref_root = rr.ref_root()
    return _no_symlinks(ref_root / ref, ref_root)


# --------------------------------------------------------------------- detection

def run_meta(run: Path) -> dict | None:
    """``run_meta.json`` when it is a ``rp-benchmark-run@1`` record, else None."""
    data = rr._load_json(run / "run_meta.json")
    if isinstance(data, dict) and data.get("schema") == SCHEMA and isinstance(data.get("images"), list):
        return data
    return None


def is_benchmark(run: Path) -> bool:
    return run_meta(run) is not None


def score_files(run: Path) -> dict[str, dict]:
    """``{"<split>_<tier>": score dict}`` for every ``score_<split>_<tier>.json`` in the run."""
    out: dict[str, dict] = {}
    try:
        names = sorted(p.name for p in run.iterdir() if p.is_file())
    except OSError:
        return out
    for name in names:
        m = _SCORE.fullmatch(name)
        if not m:
            continue
        p = run / name
        if p.is_symlink() or not rr._inside(p, run):
            continue
        data = rr._load_json(p)
        if isinstance(data, dict) and _finite(data.get("composite_score")):
            out[f"{m.group(1)}_{m.group(2)}"] = data
    return out


def scalars(score: dict) -> dict:
    return {k: score[k] for k in SCALARS if _finite(score.get(k))}


def split_score(run: Path, split: str) -> dict | None:
    """The run's score for ``split`` (t1 first, then t2, then all), for the runs list."""
    files = score_files(run)
    for tier in ("t1", "t2", "all"):
        if f"{split}_{tier}" in files:
            return files[f"{split}_{tier}"]
    return None


def base_run(meta: dict) -> str | None:
    """The run whose config was ``--base-config``: ``<runs root>/<name>/<file>.json`` -> name."""
    raw = meta.get("base_config")
    if not isinstance(raw, str) or not raw:
        return None
    path = Path(raw)
    if not path.is_absolute():
        path = repo_root() / path
    root = rr.runs_root()
    try:
        rel = path.resolve().relative_to(root)
    except (OSError, ValueError):
        return None
    if len(rel.parts) != 2 or not rel.parts[1].endswith(".json"):
        return None
    name = rel.parts[0]
    return name if (root / name).is_dir() and rr._RUN_NAME.fullmatch(name) else None


def base_config_label(meta: dict) -> str | None:
    """A short label for a base config that is not a run (e.g. ``configs/cfg_ipa035.json``)."""
    raw = meta.get("base_config")
    if not isinstance(raw, str) or not raw:
        return None
    path = Path(raw)
    return "/".join(path.parts[-2:])


def list_fields(run: Path) -> dict:
    """Extra fields for one entry of ``research_runs.list_runs`` (``kind`` is always set)."""
    meta = run_meta(run)
    if meta is None:
        return {"kind": "style_lab"}
    files = score_files(run)
    return {
        "kind": "benchmark",
        "bench": {
            "split": meta.get("ref_split"), "tier": meta.get("tier"),
            "seeds": [s for s in meta.get("seeds") or [] if isinstance(s, int) and not isinstance(s, bool)],
            "n_shots": len(meta.get("shots") or []), "dry_run": bool(meta.get("dry_run")),
            "created_at": meta.get("created_at") if isinstance(meta.get("created_at"), str) else None,
            "base_config": base_config_label(meta),
            "scores": {key: scalars(score) for key, score in files.items()},
            "has_sheet": (run / "contact_sheet.jpg").is_file() and _no_symlinks(run / "contact_sheet.jpg", run),
            "annotations": (run / "annotations.json").is_file() and _no_symlinks(run / "annotations.json", run),
        },
    }


# --------------------------------------------------------------------- compare view

def _per_image(files: dict[str, dict]) -> dict[str, dict]:
    """``{png name: {"<split>_<tier>": {metric: value}}}`` from every score file."""
    out: dict[str, dict] = {}
    for key, score in files.items():
        for row in score.get("per_image") or []:
            if not isinstance(row, dict) or not isinstance(row.get("file"), str):
                continue
            name = Path(row["file"]).name
            vals = {m: row[m] for m in PER_IMAGE if _finite(row.get(m))}
            out.setdefault(name, {})[key] = vals
    return out


def _legacy_shots(run: Path) -> tuple[list[dict], dict]:
    images = rr._pngs(rr._images_dir(run))
    og = rr.og_frames()
    shots: dict[str, list[dict]] = {}
    for name in images:
        m = _SEED_FILE.fullmatch(name)
        shot, seed = (m.group("shot"), int(m.group("seed"))) if m else (rr._shot_of(name), None)
        shots.setdefault(shot, []).append({"seed": seed, "file": name, "exists": True})
    rows = [{"shot": s, "og": og.get(s), "variants": sorted(v, key=lambda x: (x["seed"] is None, x["seed"] or 0, x["file"]))}
            for s, v in sorted(shots.items())]
    return rows, {"ref_split": "dev", "tier": "t1"}


def compare(name: str) -> dict:
    """Everything the compare view needs for one run: shots in order, each with its OG ref
    (always listed first by the client) and every generated variant, plus scores."""
    run = rr.run_dir(name)
    meta = run_meta(run)
    files = score_files(run)
    per_image = _per_image(files)
    if meta is None:
        shots, info = _legacy_shots(run)
        kind, base = "style_lab", rr._base(run, rr._load_json(run / "summary.json") if (run / "summary.json").is_file() else None)
    else:
        info = {"ref_split": meta.get("ref_split"), "tier": meta.get("tier")}
        kind, base = "benchmark", base_run(meta)
        order = [s for s in meta.get("shots") or [] if isinstance(s, str)]
        by_shot: dict[str, dict] = {}
        image_dir = rr._images_dir(run)
        for rec in meta["images"]:
            if not isinstance(rec, dict) or not isinstance(rec.get("shot"), str):
                continue
            file = Path(str(rec.get("file") or "")).name
            row = by_shot.setdefault(rec["shot"], {"shot": rec["shot"], "og": None, "variants": []})
            og = rec.get("og_ref")
            if row["og"] is None and _valid_og_ref(og):
                row["og"] = og
            seed_val = rec.get("seed")
            variant_file = file if _PNG.fullmatch(file) else None
            variant_path = (image_dir / file) if (image_dir and variant_file) else None
            exists = bool(variant_path and variant_path.is_file() and _no_symlinks(variant_path, image_dir))
            row["variants"].append({
                "seed": seed_val if isinstance(seed_val, int) and not isinstance(seed_val, bool) else None,
                "file": variant_file,
                "exists": exists,
                "elapsed_s": rec.get("elapsed_s") if _finite(rec.get("elapsed_s")) else None,
            })
        for s in by_shot:
            if s not in order:
                order.append(s)
        shots = [by_shot[s] for s in order if s in by_shot]
    from src.dashboard.bench import annotations as bench_annotations
    notes = bench_annotations.counts(run)
    for row in shots:
        row["og_annotations"] = notes.get(f"og:{row['shot']}", 0)
        for v in row["variants"]:
            v["scores"] = per_image.get(v["file"] or "", {})
            v["annotations"] = notes.get(v["file"] or "", 0)
    return {
        "name": name, "kind": kind, "base": base,
        "ref_split": info.get("ref_split"), "tier": info.get("tier"),
        "seeds": sorted({v["seed"] for r in shots for v in r["variants"] if isinstance(v["seed"], int)}),
        "scores": {key: scalars(score) for key, score in files.items()},
        "shots": shots,
        "has_sheet": (run / "contact_sheet.jpg").is_file() and _no_symlinks(run / "contact_sheet.jpg", run),
    }


def _og_ref_for(run: Path, shot: str) -> str | None:
    meta = run_meta(run)
    if meta is None:
        return rr.og_frames().get(shot)
    for rec in meta["images"]:
        if isinstance(rec, dict) and rec.get("shot") == shot and _valid_og_ref(rec.get("og_ref")):
            return rec["og_ref"]
    return None


def _bundle_ref(name: str, kind: str, *, file: str = "", shot: str = "") -> tuple[Path, str, Path, str]:
    """``(bundle root, relative path, symlink-check root, 404 message)`` for one servable
    image. ``kind`` is ``gen`` (an image in the run's image folder), ``og`` (the OG frame
    the run recorded for ``shot``) or ``sheet`` (``contact_sheet.jpg``)."""
    run = rr.run_dir(name)
    if kind == "gen":
        if not _PNG.fullmatch(file or "") or ".." in (file or "") or "key" in (file or "").lower():
            raise JobError("bad image file", 400)
        folder = rr._images_dir(run)
        if folder is None:
            raise JobError("no such image", 404)
        return folder, file, folder, "no such image"
    if kind == "og":
        if not _SHOT.fullmatch(shot or "") or ".." in (shot or ""):
            raise JobError("bad shot", 400)
        ref = _og_ref_for(run, shot)
        if not _valid_og_ref(ref):
            raise JobError("no OG frame for this shot", 404)
        assert ref is not None
        root = rr.ref_root()
        parts = ref.split("/")
        return root, ref, root / parts[0] / parts[1], "no OG frame for this shot"
    if kind == "sheet":
        return run, "contact_sheet.jpg", run, "no contact sheet"
    raise JobError("kind must be gen, og or sheet", 400)


def image_path(name: str, kind: str, *, file: str = "", shot: str = "") -> Path:
    """Resolve one servable image (validated; see :func:`_bundle_ref`)."""
    root, rel, check_root, not_found = _bundle_ref(name, kind, file=file, shot=shot)
    path = root / rel
    if not path.is_file() or not _no_symlinks(path, check_root):
        raise JobError(not_found, 404)
    return path


_CONTENT_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".png": "image/png"}


def image_bytes(name: str, kind: str, *, file: str = "", shot: str = "") -> tuple[bytes, str]:
    """Serve one image, opened via :func:`src.core.records.read_bundle_file` so a
    symlinked or escaping path can never be read (lane 1g working example)."""
    root, rel, _check_root, not_found = _bundle_ref(name, kind, file=file, shot=shot)
    ctype = _CONTENT_TYPES.get(Path(rel).suffix.lower(), "image/png")
    try:
        data = read_bundle_file(root, rel)
    except NotServable as exc:
        raise JobError(not_found, 404) from exc
    return data, ctype


_PNG_COLOUR = {0: "grey", 2: "RGB", 3: "palette", 4: "grey+alpha", 6: "RGBA"}
_JPEG_STANDALONE = frozenset({0x00, 0x01, *range(0xD0, 0xDA)})


def _png_info(data: bytes, info: dict) -> dict | None:
    if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 33 or data[12:16] != b"IHDR":
        return None
    ihdr_len = int.from_bytes(data[8:12], "big")
    if ihdr_len < 13:
        return None
    colour = data[25]
    alpha = colour in (4, 6)
    pos = 8
    while pos + 12 <= len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        ctype = data[pos + 4:pos + 8]
        if ctype == b"tRNS":
            alpha = True
            break
        if ctype in (b"IDAT", b"IEND"):
            break
        nxt = pos + 12 + length
        if nxt <= pos or nxt > len(data):
            break
        pos = nxt
    info.update(format="png", width=int.from_bytes(data[16:20], "big"), height=int.from_bytes(data[20:24], "big"),
                bit_depth=data[24], colour=_PNG_COLOUR.get(colour, str(colour)), alpha=alpha)
    return info


def _jpeg_info(data: bytes, info: dict) -> dict | None:
    if data[:2] != b"\xff\xd8":
        return None
    info.update(format="jpeg", alpha=False)
    i, n = 2, len(data)
    while i + 2 <= n:
        while i < n and data[i] != 0xFF:
            i += 1
        while i < n and data[i] == 0xFF:
            i += 1
        if i >= n:
            break
        marker = data[i]
        i += 1
        if marker in _JPEG_STANDALONE:
            if marker == 0xD9:  # EOI
                break
            continue
        if marker == 0xDA:  # SOS: image scan starts, SOF must precede it
            break
        if i + 2 > n:
            break
        length = int.from_bytes(data[i:i + 2], "big")
        if length < 2 or i + length > n:
            break
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB) and length >= 8:
            info.update(bit_depth=data[i + 2], height=int.from_bytes(data[i + 3:i + 5], "big"),
                        width=int.from_bytes(data[i + 5:i + 7], "big"),
                        colour={1: "grey", 3: "YCbCr", 4: "CMYK"}.get(data[i + 7], str(data[i + 7])))
            break
        i += length
    return info


def _webp_info(data: bytes, info: dict) -> dict | None:
    if len(data) < 25 or data[:4] != b"RIFF" or data[8:12] != b"WEBP":
        return None
    chunk = data[12:16]
    if chunk == b"VP8X" and len(data) >= 30:
        flags = data[20]
        w = 1 + int.from_bytes(data[24:27], "little")
        h = 1 + int.from_bytes(data[27:30], "little")
        info.update(format="webp", width=w, height=h, bit_depth=8,
                    colour="RGBA" if (flags & 0x10) else "RGB", alpha=bool(flags & 0x10))
        return info
    if chunk == b"VP8 " and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
        w = int.from_bytes(data[26:28], "little") & 0x3FFF
        h = int.from_bytes(data[28:30], "little") & 0x3FFF
        info.update(format="webp", width=w, height=h, bit_depth=8, colour="RGB", alpha=False)
        return info
    if chunk == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
        b = int.from_bytes(data[21:25], "little")
        w = (b & 0x3FFF) + 1
        h = ((b >> 14) & 0x3FFF) + 1
        has_alpha = bool((b >> 28) & 1)
        info.update(format="webp", width=w, height=h, bit_depth=8,
                    colour="RGBA" if has_alpha else "RGB", alpha=has_alpha)
        return info
    return None


def file_info(data: bytes) -> dict:
    """Header facts the pixel inspector shows (the dashboard decodes to 8-bit RGBA, so a
    16-bit or palette source is worth knowing): format, size, colour type, bit depth, alpha."""
    info: dict = {"bytes": len(data), "format": None, "width": None, "height": None,
                  "colour": None, "bit_depth": None, "alpha": None}
    return _png_info(data, info) or _jpeg_info(data, info) or _webp_info(data, info) or info


def _read_header_bytes(path: Path) -> bytes:
    """Read enough header bytes to reach PNG IDAT / JPEG SOF even with large EXIF/tEXt blocks."""
    with path.open("rb") as fh:
        head = fh.read(65536)
        if len(head) == 65536 and (head[:2] == b"\xff\xd8" or head[:8] == b"\x89PNG\r\n\x1a\n"):
            extra = fh.read(512 * 1024)
            head += extra
    return head


def image_info(name: str, kind: str, *, file: str = "", shot: str = "") -> dict:
    path = image_path(name, kind, file=file, shot=shot)
    head = _read_header_bytes(path)
    info = file_info(head)
    info["bytes"] = path.stat().st_size
    info["name"] = path.name if kind != "og" else f"OG {shot}"
    return info


def job_result(run: Path) -> dict | None:
    """What a finished benchmark job reports: its scalar scores per ``<split>_<tier>``."""
    files = score_files(run)
    return {"scores": {key: scalars(score) for key, score in files.items()},
            "has_sheet": (run / "contact_sheet.jpg").is_file()} if run.is_dir() else None
