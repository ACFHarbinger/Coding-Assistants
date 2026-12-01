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

import re
from pathlib import Path

from src.artlab.jobs import JobError, repo_root
from src.dashboard import research_runs as rr

SCHEMA = "rp-benchmark-run@1"
SCALARS = ("composite_score", "dino_style_cos", "dino_cos", "siglip_cos", "dino_style_mmd2",
           "dino_mmd2", "siglip_mmd2", "cel_low_zdist")
PER_IMAGE = ("dino_style_cos", "dino_cos", "siglip_cos")
_SCORE = re.compile(r"^score_([a-z0-9]+)_(t1|t2|all)\.json$")
_OG_REF = re.compile(r"^(dev|eval|heldout|test|e1_candidates)/(t1|t2)/[A-Za-z0-9_.-]{1,96}\.png$")
_PNG = re.compile(r"^[A-Za-z0-9_.-]{1,160}\.png$")
_SEED_FILE = re.compile(r"^(?P<shot>.+)_s(?P<seed>\d{1,9})\.png$")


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
        data = rr._load_json(run / name)
        if isinstance(data, dict) and isinstance(data.get("composite_score"), (int, float)):
            out[f"{m.group(1)}_{m.group(2)}"] = data
    return out


def scalars(score: dict) -> dict:
    return {k: score[k] for k in SCALARS if isinstance(score.get(k), (int, float)) and not isinstance(score.get(k), bool)}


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
            "seeds": [s for s in meta.get("seeds") or [] if isinstance(s, int)],
            "n_shots": len(meta.get("shots") or []), "dry_run": bool(meta.get("dry_run")),
            "created_at": meta.get("created_at") if isinstance(meta.get("created_at"), str) else None,
            "base_config": base_config_label(meta),
            "scores": {key: scalars(score) for key, score in files.items()},
            "has_sheet": (run / "contact_sheet.jpg").is_file(),
            "annotations": (run / "annotations.json").is_file(),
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
            vals = {m: row[m] for m in PER_IMAGE if isinstance(row.get(m), (int, float))}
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
            if row["og"] is None and isinstance(og, str) and _OG_REF.fullmatch(og):
                row["og"] = og
            row["variants"].append({
                "seed": rec.get("seed") if isinstance(rec.get("seed"), int) else None,
                "file": file if _PNG.fullmatch(file) else None,
                "exists": bool(image_dir and _PNG.fullmatch(file) and (image_dir / file).is_file()),
                "elapsed_s": rec.get("elapsed_s") if isinstance(rec.get("elapsed_s"), (int, float)) else None,
            })
        for s in by_shot:
            if s not in order:
                order.append(s)
        shots = [by_shot[s] for s in order if s in by_shot]
    from src.dashboard import bench_annotations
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
        "has_sheet": (run / "contact_sheet.jpg").is_file(),
    }


def _og_ref_for(run: Path, shot: str) -> str | None:
    meta = run_meta(run)
    if meta is None:
        return rr.og_frames().get(shot)
    for rec in meta["images"]:
        if isinstance(rec, dict) and rec.get("shot") == shot and isinstance(rec.get("og_ref"), str):
            return rec["og_ref"]
    return None


def image_path(name: str, kind: str, *, file: str = "", shot: str = "") -> Path:
    """Resolve one servable image. ``kind`` is ``gen`` (a png in the run's image folder),
    ``og`` (the OG frame the run recorded for ``shot``) or ``sheet`` (``contact_sheet.jpg``)."""
    run = rr.run_dir(name)
    if kind == "gen":
        if not _PNG.fullmatch(file or ""):
            raise JobError("bad image file", 400)
        folder = rr._images_dir(run)
        path = folder / file if folder else None
        if path is None or not path.is_file() or not rr._inside(path, rr.runs_root()):
            raise JobError("no such image", 404)
        return path
    if kind == "og":
        if not rr._SHOT.fullmatch(shot or ""):
            raise JobError("bad shot", 400)
        ref = _og_ref_for(run, shot)
        if ref is None or not _OG_REF.fullmatch(ref) or "key" in ref.lower():
            raise JobError("no OG frame for this shot", 404)
        root = rr.ref_root()
        path = root / ref
        if not rr._inside(path, root) or not path.is_file():
            raise JobError("no OG frame for this shot", 404)
        return path
    if kind == "sheet":
        path = run / "contact_sheet.jpg"
        if not path.is_file():
            raise JobError("no contact sheet", 404)
        return path
    raise JobError("kind must be gen, og or sheet", 400)


def image_bytes(name: str, kind: str, *, file: str = "", shot: str = "") -> tuple[bytes, str]:
    path = image_path(name, kind, file=file, shot=shot)
    ctype = "image/jpeg" if path.suffix == ".jpg" else "image/png"
    return path.read_bytes(), ctype


_PNG_COLOUR = {0: "grey", 2: "RGB", 3: "palette", 4: "grey+alpha", 6: "RGBA"}


def file_info(data: bytes) -> dict:
    """Header facts the pixel inspector shows (the dashboard decodes to 8-bit RGBA, so a
    16-bit or palette source is worth knowing): format, size, colour type, bit depth, alpha."""
    info: dict = {"bytes": len(data), "format": None, "width": None, "height": None,
                  "colour": None, "bit_depth": None, "alpha": None}
    if data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR" and len(data) >= 29:
        colour = data[25]
        alpha = colour in (4, 6) or b"tRNS" in data[:4096]
        info.update(format="png", width=int.from_bytes(data[16:20], "big"), height=int.from_bytes(data[20:24], "big"),
                    bit_depth=data[24], colour=_PNG_COLOUR.get(colour, str(colour)), alpha=alpha)
    elif data[:2] == b"\xff\xd8":
        info.update(format="jpeg", alpha=False)
        i = 2
        while i + 9 < len(data) and data[i] == 0xFF:
            marker, length = data[i + 1], int.from_bytes(data[i + 2:i + 4], "big")
            if marker in (0xC0, 0xC1, 0xC2):
                info.update(bit_depth=data[i + 4], height=int.from_bytes(data[i + 5:i + 7], "big"),
                            width=int.from_bytes(data[i + 7:i + 9], "big"),
                            colour={1: "grey", 3: "YCbCr", 4: "CMYK"}.get(data[i + 9], str(data[i + 9])))
                break
            i += 2 + length
    return info


def image_info(name: str, kind: str, *, file: str = "", shot: str = "") -> dict:
    path = image_path(name, kind, file=file, shot=shot)
    with path.open("rb") as fh:
        head = fh.read(65536)
    info = file_info(head)
    info["bytes"] = path.stat().st_size
    info["name"] = path.name if kind != "og" else f"OG {shot}"
    return info


def job_result(run: Path) -> dict | None:
    """What a finished benchmark job reports: its scalar scores per ``<split>_<tier>``."""
    files = score_files(run)
    return {"scores": {key: scalars(score) for key, score in files.items()},
            "has_sheet": (run / "contact_sheet.jpg").is_file()} if run.is_dir() else None
